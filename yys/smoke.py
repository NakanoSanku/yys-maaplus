"""Allowlisted device and reviewed-image diagnostics without starting scheduled gameplay."""

from __future__ import annotations

import json
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic, perf_counter, sleep

from .atomic_io import atomic_write_bytes


def reviewed_frame(scene):
    from . import assets

    packaged = assets.PACKAGED / 'smoke' / f'{scene.name.lower()}.png'
    if packaged.is_file():
        return packaged
    root = assets.SOURCE_ROOT / 'tests/fixtures/live'
    for manifest in sorted(root.glob('*/expected.json')):
        for name, record in json.loads(manifest.read_text('utf-8')).items():
            if record.get('scene') == scene.name and not record.get('crop'):
                return manifest.parent / name
    raise ValueError(f'缺少 {scene.name} 实拍整屏')


def elapsed(start):
    return round((perf_counter() - start) * 1000, 2)


def _ocr_settings(engine, backend):
    from .bootstrap import QueueResourceCache
    from .ocr_engine import engine_request

    token = engine_request.set(replace(engine, inference_ep=backend))
    try:
        return QueueResourceCache()()
    finally:
        engine_request.reset(token)


def _ocr_comparison(settings, image):
    from maaplus import Tick

    from .diagnostics import image_runtime
    from .ui.screens.courtyard.courtyard import CourtyardEntryUI

    probes = {}
    for backend in ('cpu', 'directml'):
        start = perf_counter()
        try:
            resource = _ocr_settings(settings.engine, backend)
            requested = resource.inference_backend
            with image_runtime(compact=True, resource_loader=lambda resource=resource: resource) as runtime:
                tick = Tick(runtime, image)
                hits = tick.match(CourtyardEntryUI.灯笼文字)
                rows = sorted((row.text, list(row.box)) for row in hits.detail.filtered_results)
            probes[backend] = {
                'selected_backend': requested,
                'warm_and_read_ms': elapsed(start),
                'rows': rows,
            }
        except (ValueError, RuntimeError, OSError) as error:
            probes[backend] = {'error': str(error), 'warm_and_read_ms': elapsed(start)}
    cpu, gpu = probes['cpu'], probes['directml']
    if cpu.get('selected_backend') != 'cpu' or gpu.get('selected_backend') != 'directml':
        status = 'unavailable'
    elif not cpu['rows'] or not gpu['rows']:
        status = 'no_readings'
    else:
        status = 'passed' if cpu['rows'] == gpu['rows'] else 'mismatch'
    return {'status': status, 'backends': probes}


def _navigation(runtime, capture, tap, *, wait=sleep):
    from maaplus import Tick

    from .navigation import LANTERNS, Scene, create_navigator
    from .settings import Settings
    from .ui import locator, matching_keys

    navigator = create_navigator(Settings())
    steps = []
    for scene, target in ((Scene.COURTYARD, Scene.EXPLORE), (Scene.EXPLORE, Scene.COURTYARD)):
        previous = None
        deadline = monotonic() + 12
        while monotonic() < deadline:
            image = capture()
            runtime.observe_frame(image, 'smoke')
            tick = Tick(runtime, image)
            visible = navigator.detect(tick)
            if visible not in (scene, target, None):
                return {'status': 'blocked', 'reason': f'意外画面 {visible.name}', 'steps': steps}
            box = None
            if visible is scene and scene is Scene.COURTYARD:
                from .ui.skin_calibration import banner_labels

                box = banner_labels(tick).get('探索')
                if not box:
                    key = next(matching_keys(tick, '庭院灯笼', LANTERNS), None)
                    box = tick.match(locator('庭院灯笼', key)).box if key else None
            elif visible is scene:
                box = tick.match(locator('进入突破界面', '返回庭院')).box
            if previous is not None and box and max(abs(a - b) for a, b in zip(previous, box)) <= 4:
                x, y, w, h = box
                tap(x + w // 2, y + h // 2)
                steps.append({'from': scene.name, 'to': target.name, 'box': list(box)})
                break
            previous = tuple(box) if box else None
            wait(0.12)
        else:
            return {'status': 'blocked', 'reason': f'未在 {scene.name} 确认导航控件', 'steps': steps}
    deadline = monotonic() + 8
    while monotonic() < deadline:
        frame = capture()
        runtime.observe_frame(frame, 'smoke')
        if navigator.detect(Tick(runtime, frame)) is Scene.COURTYARD:
            return {'status': 'passed', 'steps': steps}
        wait(0.12)
    return {'status': 'blocked', 'reason': '未观察到返回庭院', 'steps': steps}


def run(settings, *, serial=None, offline=False, navigate=False, cold_start=False, output):
    import numpy as np
    from maaplus import Tick

    from .adb import adb, release_controller, wait_job
    from .bootstrap import (
        _GAME_PACKAGE,
        connect_device,
        device_lease,
        resolve_device_identity,
    )
    from .diagnostics import image_runtime
    from .navigation import Scene, create_navigator
    from .profiler import RunProfiler
    from .replay_device import load_frame
    from .telemetry import sample

    if offline == bool(serial):
        raise ValueError('请选择 --offline 或明确的 --serial')
    if not offline and serial not in settings.device.live_check_serials:
        raise ValueError('设备不在 [device].live_check_serials 白名单')
    if offline and cold_start:
        raise ValueError('离线模式无法冷启应用')
    report = {'schema': 1, 'mode': 'reviewed_replay' if offline else 'live', 'checks': {}, 'passed': False}
    checks = report['checks']
    output = Path(output).resolve()
    profile = output.with_name('profile.json')
    if profile == output:
        raise ValueError('冒烟报告与 profile.json 需要不同路径')
    profiler = RunProfiler()
    started = perf_counter()
    try:
        with ExitStack() as stack:
            if offline:
                court = load_frame(reviewed_frame(Scene.COURTYARD))
                explore = load_frame(reviewed_frame(Scene.EXPLORE))
                frames = [court, explore, court]
                position = [0]

                def capture():
                    return frames[position[0]].copy()

                def tap(x, y):
                    # The reviewed phone images have a known lantern and back arrow placement.
                    regions = ((640, 30, 190, 185), (0, 0, 150, 90))
                    bx, by, w, h = regions[position[0]]
                    if not (bx <= x < bx + w and by <= y < by + h):
                        raise ValueError(f'回放点击落在审核控件外：{x},{y}')
                    position[0] += 1

                checks['connection'] = {
                    'status': 'replay',
                    'fixture_scenes': ['COURTYARD', 'EXPLORE', 'COURTYARD'],
                }
                checks['cold_start'] = checks['emulator_extras'] = {'status': 'requires_device'}
            else:
                from maa.toolkit import Toolkit

                stack.enter_context(device_lease(resolve_device_identity(serial, settings.device.adb_path)))
                Toolkit.init_option(str(output.parent / 'native'), {'save_on_error': False})
                # A smoke read cannot start a stopped emulator or change its Android resolution.
                options = replace(
                    settings,
                    device=replace(settings.device, auto_start_emulator=False, auto_repair_display=False),
                )
                controller, address, adb_path = connect_device(options, serial=serial, repair_transport=False)
                stack.callback(release_controller, controller)
                checks['connection'] = {
                    'status': 'passed',
                    'serial': address,
                    'cold_connect_ms': elapsed(started),
                }

                def capture():
                    job = wait_job(controller.post_screencap())
                    if not job.succeeded:
                        raise RuntimeError('冒烟截图失败')
                    pixels = job.get()
                    if not isinstance(pixels, np.ndarray) or pixels.shape[:2] != (720, 1280):
                        raise ValueError('冒烟截图需要 1280×720')
                    return pixels

                def tap(x, y):
                    if not wait_job(controller.post_click(int(x), int(y))).succeeded:
                        raise RuntimeError('冒烟导航输入失败')

                before = perf_counter()
                capture()
                checks['emulator_extras'] = {
                    'status': 'passed' if getattr(controller, 'software_capture', None) else 'not_selected',
                    'capture_ms': elapsed(before),
                }
                checks['cold_start'] = {'status': 'not_requested'}
                if cold_start:
                    package = settings.device.package
                    if not package or not _GAME_PACKAGE.fullmatch(package):
                        raise ValueError('冷启探测需要配置阴阳师客户端包名')
                    prefix = [str(adb_path), '-s', address, 'shell']
                    running = adb([*prefix, 'ps', '-A'])
                    if any(line.split()[-1:] == [package] for line in running.splitlines()):
                        checks['cold_start'] = {'status': 'already_running'}
                    else:
                        before = perf_counter()
                        adb([*prefix, 'monkey', '-p', package, '-c', 'android.intent.category.LAUNCHER', '1'])
                        deadline = monotonic() + 15
                        while monotonic() < deadline:
                            if any(
                                line.split()[-1:] == [package]
                                for line in adb([*prefix, 'ps', '-A']).splitlines()
                            ):
                                break
                            sleep(0.25)
                        else:
                            raise RuntimeError('启动后未观察到游戏进程')
                        checks['cold_start'] = {'status': 'passed', 'process_ready_ms': elapsed(before)}
            first = capture()
            checks['display'] = {
                'width': int(first.shape[1]),
                'height': int(first.shape[0]),
                'landscape': first.shape[1] > first.shape[0],
            }
            # The offline run uses the actual lantern banner; a live screen without text is inconclusive.
            reference = load_frame(reviewed_frame(Scene.COURTYARD)) if offline else first
            checks['ocr'] = _ocr_comparison(settings, reference)
            with image_runtime(
                compact=True, resource_loader=lambda: _ocr_settings(settings.engine, 'cpu')
            ) as runtime:
                nav = create_navigator(settings)
                agreed = None
                for _ in range(3):
                    before = perf_counter()
                    image = capture()
                    profiler.frame(image)
                    profiler.event('screenshot', {'elapsed_ms': elapsed(before)})
                    runtime.observe_frame(image, 'smoke')
                    tick = Tick(runtime, image)
                    before = perf_counter()
                    scene = nav.detect(tick)
                    profiler.event(
                        'profile.scene',
                        {'scene': getattr(scene, 'name', None), 'elapsed_ms': elapsed(before)},
                    )
                    readings = sample(tick)
                    agreed = (
                        readings
                        if agreed is None
                        else {k: v for k, v in agreed.items() if readings.get(k) == v}
                    )
                checks['scene'] = getattr(scene, 'name', None)
                checks['resource_observer'] = {
                    'status': 'passed' if agreed else 'no_readings',
                    'values': agreed,
                }
                checks['navigation'] = (
                    _navigation(runtime, capture, tap) if offline or navigate else {'status': 'not_requested'}
                )
            report['passed'] = (
                checks['display']['width'] == 1280
                and checks['display']['height'] == 720
                and checks['ocr']['status'] == 'passed'
                and checks['resource_observer']['status'] == 'passed'
                and checks['navigation']['status'] in ('passed', 'not_requested')
            )
            report['status'] = (
                'passed'
                if report['passed']
                else 'inconclusive'
                if checks['ocr']['status'] in ('no_readings', 'unavailable') or not agreed
                else 'failed'
            )
    except (RuntimeError, ValueError, OSError, TimeoutError) as error:
        report['error'] = str(error)
        report['status'] = 'failed'
    output.parent.mkdir(parents=True, exist_ok=True)
    profiler.save(profile)
    report['profile'] = str(profile)
    report['elapsed_ms'] = elapsed(started)
    atomic_write_bytes(output, (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode())
    return report


def parser_into(parser):
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--serial', help='已列入配置白名单的设备')
    mode.add_argument('--offline', action='store_true', help='在实拍回放中复核庭院往返')
    parser.add_argument('--config', type=Path, default=Path('config.toml'))
    parser.add_argument('--navigate', action='store_true', help='允许在已核实的庭院与探索间点击往返')
    parser.add_argument(
        '--cold-start', action='store_true', help='只在游戏进程当前未运行时启动已配置的客户端'
    )
    parser.add_argument('--output', type=Path, help='报告路径，旁边写入 profile.json')


def command(args):
    from .settings import load

    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = args.output or args.config.resolve().parent / '.maaplus/smoke' / stamp / 'report.json'
    report = run(
        load(args.config),
        serial=args.serial,
        offline=args.offline,
        navigate=args.navigate,
        cold_start=args.cold_start,
        output=output,
    )
    print(json.dumps(report, ensure_ascii=False))
    return int(not report['passed'])
