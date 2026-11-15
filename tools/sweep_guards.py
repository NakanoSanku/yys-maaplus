"""Run the guards with real recognition over every local capture (.maaplus/captures).

Read-only and device-free. Use after changing a guard or a shared template:
    uv run python tools/sweep_guards.py
It lists frames where a purchase prompt matches, where the generic confirm would click, and
where the 不再提醒1 marker matches without a 确定 button (candidates for new fixtures).
"""
import sys
from pathlib import Path

sys.path.insert(0, '.')
from maaplus import ExecutionContext, GuardResult, Tick
from yys.diagnostics import image_runtime
from yys.guards import PURCHASE_PROMPTS, popup_guard
from yys.ui import locator
from tests.replay import ReplayDevice, Step

paths = sorted(p for p in Path('.maaplus/captures').rglob('*.png'))
purchase_hits, lone_icon, popup_clicks, skipped = [], [], [], 0
with image_runtime() as native:
    for path in paths:
        try:
            device = ReplayDevice(native, [Step(path, advance='hold')])
            image = device.screenshot()
        except AssertionError:
            skipped += 1
            continue
        tick = Tick(device, image, ExecutionContext('单人副本'))
        for key, _owners in PURCHASE_PROMPTS:
            if tick.match(locator(*key)):
                purchase_hits.append((str(path), key))
        icon = tick.match(locator('单人挑战', '不再提醒1'))
        confirm = tick.match(locator('单人挑战', '确定'))
        if icon and not confirm:
            lone_icon.append((str(path), icon.box))
        popup_guard(tick)
        if device.actions:
            popup_clicks.append((str(path), device.actions[0].point))
print('frames', len(paths), 'skipped(not 1280x720)', skipped)
print('purchase prompt matches:', len(purchase_hits))
for item in purchase_hits:
    print('  ', item)
print('lone 不再提醒1 icon (no 确定):', len(lone_icon))
for item in lone_icon[:10]:
    print('  ', item)
print('popup_guard clicks as 单人副本:', len(popup_clicks))
for item in popup_clicks[:20]:
    print('  ', item)
