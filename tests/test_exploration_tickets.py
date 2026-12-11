from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from maaplus import App, ExecutionContext, Tick
import pytest

from yys.console.completions import countdown_due
from yys.handlers.exploration import ExploreRun, Phase, experience_target, step
from yys.handlers.personal import PersonalHandler
from yys.handlers.raid import RaidRun
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import find_task, register_tasks
from yys.ui import locator
from .fakes import FakeDevice, Frame, chapter_list, chapter_preview, evidence
from .test_console_plans import NOW, service


@pytest.mark.native
@pytest.mark.parametrize('mode', ['exp_only', 'exp_then_all'])
def test_three_swords_on_captured_map_select_the_exp_scroll(mode, fake_clock):
    from yys.diagnostics import image_runtime
    from .replay import ReplayDevice, Step
    path = next(Path('tests/fixtures/live/exploration_map').glob('*.png'))
    with image_runtime() as native:
        device = ReplayDevice(native, [Step(path, advance=False)], clock=fake_clock)
        tick = Tick(device, device.screenshot(), ExecutionContext('探索', started_monotonic=fake_clock[0]))
        assert len(tick.match(locator('explore_map', '小怪')).boxes) == 3
        assert tick.match(locator('explore_map', '掉落UP'))
        run = ExploreRun(phase=Phase.SEARCH)
        step(tick, run, replace(Settings().exploration, monster_filter=mode))
        assert run.attacks == 1
        assert [action.point for action in device.actions] == [(946, 283)]
    assert experience_target([(920, 259, 45, 48), (930, 259, 45, 48)], [(938, 392, 33, 27)]) is None


def test_exp_only_leaves_after_filtered_sweep_and_closes_experience_buff(fake_clock):
    from yys.ui.screens.battle.buff_panel import BuffRowsUI, ROWS
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, monster_filter='exp_only', buffs=('经验加成',)))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'), ('探索', '探索退出按钮'),
                        ('探索', '大怪'), ('探索', '小怪'))
    label = {id(locator('加成管理', '经验一百')): (350, 135, 100, 30)}
    off = label | {id(BuffRowsUI.OFF_0): ROWS[0][2]}
    on = label | {id(BuffRowsUI.ON_0): ROWS[0][2]}
    frames = [Frame('start', chapter_preview(), 'map'),
              Frame('map', map_hits | evidence(('加成管理', '局内加成')), 'open-off'),
              Frame('open-off', off, 'open-on'), Frame('open-on', on, 'pan0'),
              *(Frame(f'pan{i}', map_hits, f'pan{i + 1}') for i in range(4)),
              Frame('pan4', map_hits, 'confirm'), Frame('confirm', evidence(('探索', '探索退出战斗'), ('探索', '探索_退出确认')), 'chapter'),
              Frame('chapter', chapter_preview(), 'list'), Frame('list', chapter_list(), 'close-on'),
              Frame('close-on', on, 'close-off'), Frame('close-off', off, 'closed'), Frame('closed', chapter_list())]
    device = FakeDevice(frames, 'start', fake_clock)
    device.active_buffs = set()
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        task, handler = register_tasks(app, settings)['exploration']
        task.submit()
        app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == [frame.name for frame in frames[:-1]]
    assert all(isinstance(area[0], tuple) for name, area in device.actions if name in ('pan0', 'pan1', 'pan2', 'pan3'))
    assert handler.completed == 1 and handler.last_run.attacks == 0 and not device.active_buffs


def test_ticket_plan_waits_for_personal_and_resumes_only_remaining_chapters(tmp_path, monkeypatch):
    clock = [NOW]
    svc = service(tmp_path, monkeypatch, [])
    svc._clock = lambda: clock[0]
    try:
        svc.save_preset('清票', [{'task': 'exploration', 'times': 4, 'options': {'monster_filter': 'exp_only'}},
                               {'task': 'mail'}, {'task': 'personal', 'times': 3}], preset_id='tickets')
        svc.apply_preset('d1', 'tickets')

        def next_item(task):
            item = svc._pop_next_pending('d1')
            assert item.task == task and item.round == 1
            return item

        def finish(item, completed, details):
            item.status = 'done' if completed else 'skipped'
            item.completed = completed
            item.result = {'status': 'completed' if completed else 'skipped', 'details': details}
            svc._handle_item_finished('d1', item)

        exploration = next_item('exploration')
        finish(exploration, 1, {'tickets_full': True, 'target': 4, 'completed': 1})
        raid = next_item('personal')
        due = (NOW + timedelta(minutes=5)).timestamp()
        handler = PersonalHandler(find_task('personal'), replace(Settings().personal, times=3))
        run = RaidRun(completed=1, attacks=1, cooldown_until=due)
        handler._finish(run, 'five-minute refresh cooldown')
        finish(raid, 1, run.result.details)
        assert countdown_due(raid.to_dict()) == due
        finish(next_item('mail'), 1, {})
        assert svc._pop_next_pending('d1') is None and svc._pending_delay('d1') == 300
        clock[0] += timedelta(minutes=5)
        raid = next_item('personal')
        assert raid.times == 2
        finish(raid, 0, {'personal_renewal': 'no_tickets'})
        resume = next_item('exploration')
        assert resume.times == 3 and resume.options == {'monster_filter': 'exp_only'}
        finish(resume, 3, {})
        assert svc._pop_next_pending('d1') is None and not svc._plan_runs
        assert not svc.list_schedules()['rules']
    finally:
        svc.close()

def test_coin_and_drop_monsters_are_skipped_in_experience_only_mode(fake_clock):
    swords = [(475, 240, 45, 48), (788, 262, 45, 48)]
    hits = {id(locator('explore_map', '小怪')): {'results': [{'box': b} for b in swords]},
            id(locator('explore_map', '金币UP')): {'box': (485, 368, 40, 40)},
            id(locator('explore_map', '掉落UP')): {'box': (805, 391, 44, 33)}}
    for mode in ('exp_only', 'exp_then_all'):
        device = FakeDevice([Frame('map', hits)], 'map', fake_clock)
        tick = Tick(device, device.screenshot(), ExecutionContext('探索', started_monotonic=fake_clock[0]))
        run = ExploreRun(phase=Phase.SEARCH)
        step(tick, run, replace(Settings().exploration, monster_filter=mode))
        if mode == 'exp_only':
            assert not device.actions
        else:
            assert run.attacks == 1 and device.actions[0][0] == 'map'
