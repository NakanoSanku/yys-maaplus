from dataclasses import replace
from pathlib import Path

import pytest

from tests.test_advanced_encounters import native, screen, script_font
from yys.guards import register_guards
from yys.navigation import NavigationApp, create_navigator
from yys.replay_device import ReplayDevice, Step
from yys.settings import Settings
from yys.tasks import validate_task_run


@pytest.mark.native
@pytest.mark.parametrize('scenario', ['climb_tickets_stamina_boss', 'queue_cap', 'approved_event', 'missed_twice'])
def test_tower_full_loop_and_budgeted_submissions(tmp_path, native, fake_clock, script_font, monkeypatch, scenario):
    from yys.handlers import event_tower
    from yys.handlers.event_tower import EventTowerHandler
    from yys.logic import traced_handler
    profile = Settings()
    config = replace(profile.event_tower, enabled=True, page_title='月度试炼', lock_team=False,
                     ticket_budget=13, stamina_budget=3, boss_budget=1, climb_preset='1-1',
                     ticket_preset='1-2', stamina_preset='1-3', boss_preset='1-4')
    profile = replace(profile, event_tower=config)
    validate_task_run(profile, 'event_tower', None)
    root, button = Path(tmp_path), Path('resource/image/活动/活动挑战一.png')
    host = None
    if scenario == 'approved_event':
        from tests.test_declarative_events import ID, configured, payload
        from yys.plugins import EventStore
        store = EventStore(root)
        store.approve(ID, store.install(ID, payload())['digest'])
        host = store.selected(configured())
        config = replace(config, times=1, page_title='')
    handler = EventTowerHandler(config, root, plugin_host=host)
    calls = []
    def preset(tick, value, entry):
        calls.append((value.preset, entry))
        return True
    monkeypatch.setattr(event_tower, 'optional_step', preset)
    if scenario == 'queue_cap':
        handler.budget_battle_limit = 2
    def floor_page(name, n, mode, *, empty=False, next_mode=None, extra=False):
        rows = [(26,23,'月度试炼'), (165,124,f'第{n}层'), (714,120,mode)]
        if empty:
            rows.append((294,235,'门票不足'))
        if extra:
            rows.append((732,240,'同时消耗体力'))
        if next_mode:
            rows.append((415,516,next_mode))
        return screen(root, script_font, name, *rows, artwork=[(930,510,button)])
    award = screen(root, script_font, 'reward', (38,26,'挑战胜利'), (945,507,'领取奖励'))
    challenge = (930,510,140,94)
    claim = (925,493,206,93)
    steps = []
    def battle(path):
        steps.extend((Step(path, click_in=challenge), Step(award, click_in=claim)))
    if scenario == 'climb_tickets_stamina_boss':
        for level in range(1, 11):
            battle(floor_page('floor'+str(level), level, '门票模式'))
        battle(floor_page('tickets', 10, '门票模式'))
        steps.append(Step(floor_page('no-ticket', 10, '门票模式', empty=True, next_mode='切换体力'),
                          click_in=(397,488,215,109)))
        stamina = floor_page('stamina', 10, '体力模式')
        for _ in range(3):
            battle(stamina)
        steps.append(Step(floor_page('boss-tab', 10, '体力模式', next_mode='二阶段首领'), click_in=(390,490,280,105)))
        boss = floor_page('boss', 10, '首领模式')
        battle(boss)
        end = boss
    elif scenario == 'queue_cap':
        for level in (1, 2):
            battle(floor_page('mixed'+str(level), level, '门票模式', extra=True))
        end = floor_page('stop', 3, '门票模式', extra=True)
    elif scenario == 'missed_twice':
        config = replace(config, times=1)
        handler.settings = config
        target = floor_page('already-top', '拾', '门票模式')
        steps.extend([Step(target, click_in=challenge), Step(target, click_in=challenge)])
        battle(target)
        end = target
    else:
        end = floor_page('approved', 1, '门票模式')
        battle(end)
    steps.append(Step(end, advance='hold', forbid=((0,0,1280,720),)))
    device = ReplayDevice(native, steps, fake_clock, seconds_per_capture=1.8, max_captures=len(steps)*8)
    with NavigationApp.from_runtime(device, navigator=create_navigator(profile)) as app:
        register_guards(app, profile)
        app.task('活动爬塔', traced_handler(handler)).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.finished and all(a.advanced for a in device.actions)
    detail = handler.result.details
    if scenario == 'climb_tickets_stamina_boss':
        assert (detail['floor'], detail['ticket_battles'], detail['stamina_battles'], detail['boss_battles']) == (10,11,3,1)
        assert [ref for ref, _ in calls] == ['1-1', '1-2', '1-3', '1-4']
        assert handler.completed == 15
    elif scenario == 'queue_cap':
        assert handler.stamina_battles == 2 and detail['ticket_battles'] == 2
        assert '预算' in handler.result.reason
    elif scenario == 'missed_twice':
        assert detail['floor'] == 10 and detail['ticket_battles'] == handler.completed == 1
        assert [ref for ref, _ in calls] == ['1-2']
        assert sum(action.kind == 'click' for action in device.actions) == 4
    else:
        assert handler.completed == 1 and detail['ticket_battles'] == 1
def test_withdrawal_stops_uncleared_floor_and_keeps_its_budget(fake_clock):
    from maaplus import Tick
    from tests.fakes import Frame, FakeDevice, evidence
    from yys.handlers.activities import Withdrawal
    from yys.handlers.event_tower import TowerRun, TowerScreens
    from yys.handlers.monthly import MonthlyHandler
    from yys.ui import locator

    run = TowerRun(stage='climb', floor=3, cleared_floor=2, ticket_battles=3, completed=2,
                   active=True, timed_exit=True, withdrawal=Withdrawal.RESULT)
    title = locator('event_tower', '标题')
    frame = Frame('withdrawn', evidence(('活动', '活动挑战一')) | {id(title): (25, 21, 128, 32)})
    device = FakeDevice([frame], 'withdrawn', fake_clock)
    screen = TowerScreens(Tick(device, device.screenshot()), run, Settings().event_tower, MonthlyHandler.policy, title)
    assert screen.results()
    assert (run.phase, run.cleared_floor, run.completed, run.ticket_battles) == ('LEAVE', 2, 2, 3)
    assert '第 3 层限时退战' in run.reason and not device.actions


