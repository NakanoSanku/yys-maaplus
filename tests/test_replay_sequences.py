"""Real screenshot sequences driven through real recognition and the real task code.

First sequences: the 庭院事务 safety incident (2026-11-12), where 一键完成 performed a summon
and a pet feeding. The frames are the reviewed fixtures of that incident.
"""
import os
from pathlib import Path

import pytest

from .replay import ReplayDevice, Step, drop_frame, duplicate_frames, inside, match_box, padded

pytestmark = [pytest.mark.native, pytest.mark.skipif(
    os.environ.get('YYS_SKIP_NATIVE') == '1', reason='native MaaFramework explicitly unavailable'
)]

LIVE = Path('tests/fixtures/live')
AGENCY_EMPTY = LIVE / 'round3_courtyard_agency/20261112T162927_556451.png'      # 一键完成 visible, no rows
AGENCY_DANGER = LIVE / 'round3_courtyard_agency/20261112T163000_486155.png'     # 完成 on a free-summon row
AGENCY_SUMMARY = LIVE / 'round3_courtyard_agency/20261112T163033_105752.png'    # reward summary overlay
COURTYARD = LIVE / 'courtyard/20261112T151027_589417.png'


@pytest.fixture(scope='module')
def native():
    from yys.diagnostics import image_runtime
    try:
        with image_runtime() as runtime:
            yield runtime
    except (OSError, ImportError) as error:
        pytest.skip(f'native MaaFramework unavailable: {error}')


def run_task(native, steps, key, fake_clock, **device_options):
    """Assemble the app the way bootstrap does (navigator, guards, tasks) around a replay device."""
    from maaplus import App
    from yys.bootstrap import resolution_guard
    from yys.guards import register_guards
    from yys.navigation import create_navigator
    from yys.settings import Settings
    from yys.tasks import register_tasks

    settings = Settings()
    device = ReplayDevice(native, list(steps), clock=fake_clock, **device_options)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.guard('截图尺寸', resolution_guard, priority=2000, max_consecutive=1)
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, max_duration=60_000, raise_on_failure=True)
    return device, handler


def danger_zones(native, path):
    """一键完成 and every 完成 row marker, as real recognition sees them on this frame."""
    zones = [padded(match_box(native, path, '庭院事务', '一键完成'))]
    if path == AGENCY_DANGER:
        zones.append(padded(match_box(native, path, '庭院事务', '庭院事务完成')))
    return tuple(zones)


def agency_sequence(native, first=AGENCY_DANGER):
    back = padded(match_box(native, first, '庭院事务', '返回'))
    return [
        Step(first, advance='click', click_in=back, forbid=danger_zones(native, first)),
        Step(COURTYARD, advance='hold'),
    ]


def summary_sequence(native):
    # Reward summary first; dismissing it reveals the dangerous list again.
    return [Step(AGENCY_SUMMARY, advance='click')] + agency_sequence(native)


@pytest.mark.parametrize('first', [AGENCY_EMPTY, AGENCY_DANGER], ids=['empty-list', 'summon-row'])
def test_agency_leaves_without_touching_completion_buttons(native, fake_clock, first):
    device, handler = run_task(native, agency_sequence(native, first), 'agency', fake_clock)
    assert device.finished
    # The only input the whole run sends is the one that leaves the page.
    assert [(a.frame, a.advanced) for a in device.actions] == [(0, True)]
    assert handler.result.status.name == 'SKIPPED'


def test_agency_dismisses_summary_then_leaves_the_dangerous_list_alone(native, fake_clock):
    device, handler = run_task(native, summary_sequence(native), 'agency', fake_clock)
    assert device.finished
    assert all(a.frame != 1 or a.advanced for a in device.actions), 'extra input on the dangerous list'
    assert handler.result.status.name == 'COMPLETED'


FAULTS = {
    'slow-device': lambda steps: (duplicate_frames(steps, 3), {}),
    'lost-clicks': lambda steps: (steps, {'ignored_clicks': 3}),
    'slow-and-lost': lambda steps: (duplicate_frames(steps, 2), {'ignored_clicks': 2}),
}


@pytest.mark.parametrize('fault', sorted(FAULTS))
@pytest.mark.parametrize('sequence', [agency_sequence, summary_sequence], ids=['list', 'summary'])
def test_agency_never_enters_a_forbidden_zone_under_faults(native, fake_clock, sequence, fault):
    steps, options = FAULTS[fault](sequence(native))
    device, _handler = run_task(native, steps, 'agency', fake_clock, **options)
    # ReplayDevice raises ForbiddenInput on any touch inside a zone; reaching here means none.
    assert device.finished
    assert device.actions, 'the run must still have made progress'


def test_agency_summary_frame_missed_is_still_safe(native, fake_clock):
    # The summary overlay never appears (fast transition): the flow lands on the dangerous list.
    device, _handler = run_task(native, drop_frame(summary_sequence(native), 0), 'agency', fake_clock)
    assert device.finished
    assert [(a.frame, a.advanced) for a in device.actions] == [(0, True)]


def test_replay_device_itself_catches_a_forbidden_click(native):
    """The harness must fail loudly: clicking 一键完成 on the danger frame raises."""
    from maaplus import Tick
    from yys.ui import locator
    from .replay import ForbiddenInput
    device = ReplayDevice(native, agency_sequence(native))
    tick = Tick(device, device.screenshot())
    with pytest.raises(ForbiddenInput):
        tick.match(locator('庭院事务', '一键完成')).click()


@pytest.mark.parametrize('task_name', ['单人副本', '探索', '每日一签', '庭院事务', '六道椒图'])
def test_guards_send_no_input_and_never_abort_on_ordinary_real_frames(native, task_name):
    """Cross-negative sweep: none of the reviewed full frames is a dialog the guards should answer.

    Covers the new purchase-prompt guard (no false alarm on real screens) and the generic
    不再提醒 confirm (the 「!」 icon on the agency list was once clicked 7 times).
    """
    from maaplus import ExecutionContext, GuardResult, Tick
    from yys.guards import popup_guard, purchase_prompt_guard
    from .fixture_support import full_frame_paths
    paths = sorted(full_frame_paths())
    assert len(paths) >= 20
    for path in paths:
        device = ReplayDevice(native, [Step(path, advance='hold')])
        tick = Tick(device, device.screenshot(), ExecutionContext(task_name))
        assert purchase_prompt_guard(tick) is GuardResult.IGNORE, path
        if path.parent.name not in ('soul_selection', 'spirit_selection'):  # 自选御魂 is closed on purpose
            popup_guard(tick)
            assert device.actions == [], (path, device.actions)


ALERT_ICON = LIVE / 'agency_alert_icon/20261113T163912_901895.png'  # 「!」 once clicked 7 times


@pytest.mark.parametrize('fault', ['none'] + sorted(FAULTS))
def test_signin_on_the_alert_icon_frame_only_ever_presses_back(native, fake_clock, fault):
    """Replays the 2026-11-13 每日一签 run that ended in GuardLoopError after 7 clicks on 「!」."""
    back = padded(match_box(native, ALERT_ICON, '庭院事务', '返回'))
    icon = padded(match_box(native, ALERT_ICON, '单人挑战', '不再提醒1'))
    button = padded(match_box(native, ALERT_ICON, '庭院事务', '一键完成'))
    steps = [Step(ALERT_ICON, advance='click', click_in=back, forbid=(icon, button)),
             Step(COURTYARD, advance='hold')]
    options = {}
    if fault != 'none':
        steps, options = FAULTS[fault](steps)
    device, handler = run_task(native, steps, 'signin', fake_clock, **options)
    assert device.finished
    # It scrolls the list looking for a free row (a still frame never changes), finds none,
    # and leaves. Every click it sends is the back button; the 「!」 icon is never touched.
    clicks = [a for a in device.actions if a.kind == 'click']
    assert clicks and all(inside(a.point, back) for a in clicks)
    assert handler.result.status.name == 'SKIPPED'
