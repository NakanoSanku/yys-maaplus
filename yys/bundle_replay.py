"""Replay a failure report or feedback ZIP using native recognition and recorded-only input."""
from io import BytesIO
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
from maaplus import ExecutionContext, GuardResult, Tick

from yys.diagnostics import image_runtime
from yys.guards import register_guards
from yys.navigation import create_navigator
from yys.replay_bundle import read_frames
from yys.replay_device import ReplayDevice, Step
from yys.settings import Settings
from yys.ui import locator_symbols


class ReplayGuards:
    def __init__(self):
        self.handlers = []

    def guard(self, name, handler, *, priority=0, **_):
        self.handlers.append((priority, name, handler))


def compare(source):
    frames = read_frames(source)
    locators = locator_symbols()
    settings = Settings()
    nav = create_navigator(settings)
    results = []
    with image_runtime(compact=True) as native:
        steps = [Step(f'{index}.png', advance=('captures', 1)) for index in range(len(frames))]
        device = ReplayDevice(native, steps, max_captures=len(frames))
        previous_report = None
        for index, frame in enumerate(frames):
            if frame.report != previous_report:
                context = ExecutionContext(frame.task)
                guards = ReplayGuards()
                register_guards(guards, settings)
                previous_report = frame.report
            with Image.open(BytesIO(frame.pixels)) as image:
                if image.size != (1280, 720):
                    raise ValueError(f'需要完整 1280×720 帧，当前为 {image.size}')
                device._cache[str(steps[index].path)] = np.asarray(image.convert('RGB'))[:, :, ::-1].copy()
            pixels = device.screenshot()
            native.observe_frame(pixels, 'offline replay')
            tick = Tick(device, pixels, context)
            scene = nav.detect(tick)
            old_scene = next((r.get('scene') for r in reversed(frame.events)
                              if r['event'] == 'navigation.scene'), None)
            changed = []
            if old_scene and old_scene not in (getattr(scene, 'name', None), getattr(scene, 'value', None)):
                changed.append({'field': 'scene', 'original': old_scene, 'current': getattr(scene, 'name', None)})
            recorded = {r['name']: r for r in frame.events if r['event'] == 'recognition' and r.get('name') in locators}
            for name, old in recorded.items():
                current = tick.match(locators[name])
                if (old.get('hit') != bool(current)
                        or old.get('box') and tuple(old['box']) != tuple(current.box or ())):
                    changed.append({'field': name, 'original': [old.get('hit'), old.get('box')],
                                    'current': [bool(current), current.box]})
            old_guards = [r['guard'] for r in frame.events if r['event'] in ('guard.handled', 'task.guard') and r.get('guard')]
            guard = None
            guard_outcome = None
            for _, name, handler in sorted(guards.handlers, key=lambda entry: -entry[0]):
                try:
                    result = handler(tick)
                except (RuntimeError, TimeoutError) as error:
                    guard, guard_outcome = name, type(error).__name__
                    break
                if result in (GuardResult.HANDLED, GuardResult.ABORT):
                    guard, guard_outcome = name, result.name
                    break
            if (old_guards or guard) and guard not in old_guards:
                changed.append({'field': 'guard', 'original': old_guards, 'current': guard})
            results.append({'frame': index+1, 'scene': getattr(scene, 'name', None), 'guard': guard,
                            'guard_outcome': guard_outcome, 'recorded_locators': len(recorded), 'changes': changed})
            device._cache.pop(str(steps[index].path))
    return results


def run(source, emit_test=None):
    source = Path(source).resolve()
    rows = compare(source)
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))
    if emit_test:
        destination = Path(emit_test)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            relative = Path(os.path.relpath(source, destination.resolve().parent)).as_posix()
        except ValueError:
            relative = source.as_posix()
        content = ("from pathlib import Path\nfrom yys.bundle_replay import compare\n\n\n"
                   "def test_reviewed_failure_replay():\n"
                   f"    result = compare(Path(__file__).parent / {relative!r})\n"
                   "    assert result\n    for frame in result:\n        assert not frame['changes'], frame\n")
        with destination.open('x', encoding='utf-8') as output:
            output.write(content)
    return int(any(row['changes'] for row in rows))
