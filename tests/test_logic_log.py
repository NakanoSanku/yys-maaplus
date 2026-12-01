"""The step log explains task logic (phases, rules, decisions), not only clicks: yys/logic.py."""
from dataclasses import replace
from types import SimpleNamespace

from maaplus import App, CONTINUE, TaskStatus

from yys.narration import StepNarrator
from yys.handlers.raid import RaidRun
from yys.logic import explain, traced_handler
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from .fakes import FakeDevice, Frame, chapter_preview, evidence


class Recorder:
    def __init__(self):
        self.events = []

    def write(self, event, **fields):
        self.events.append((event, fields))

    def lines(self):
        return [fields['message'] for event, fields in self.events if event == 'logic.step']


def test_exploration_logs_progress_without_a_battle_cap(fake_clock):
    # Three small battles no longer stop the chapter before its boss.
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, times=1))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'),
                        ('探索', '探索退出按钮'), ('探索', '小怪'))
    frames = [Frame('initial-preview', chapter_preview(), 'map0')]
    for i in range(3):
        frames.append(Frame(f'map{i}', map_hits, f'fight{i}'))
        frames.append(Frame(f'fight{i}', evidence(('准备', '检测在战斗场景')), after_captures=(2, f'result{i}')))
        frames.append(Frame(f'result{i}', evidence(('结算', 'settlements/探索结算')), f'map{i + 1}'))
    chapter = evidence(('探索', '探索按钮'), ('探索', '探索退出按钮'))
    main = evidence(('加成管理', '探索主界面加成'))
    frames.extend([
        Frame('map3', {**map_hits, **evidence(('探索', '大怪'))}, 'boss_fight'),
        Frame('boss_fight', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'boss_result')),
        Frame('boss_result', evidence(('结算', 'settlements/探索结算')), 'map_return'),
        Frame('map_return', map_hits, 'confirm'),
        Frame('confirm', evidence(('探索', '探索退出战斗'), ('探索', '探索_退出确认')), 'chapter'),
        Frame('chapter', chapter, 'brief_map'),
        Frame('brief_map', main, after_captures=(1, 'late_chapter')),
        Frame('late_chapter', chapter, 'main'),
        Frame('main', main),
    ])
    device = FakeDevice(frames, 'initial-preview', fake_clock)
    device.trace = Recorder()
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, _ = register_tasks(app, settings)['exploration']
        handle.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
    phases = [fields['phase'] for event, fields in device.trace.events if event == 'task.phase']
    outcomes = [fields for event, fields in device.trace.events if event == 'task.outcome']
    assert phases[0] == 'ENTER'
    assert {'BATTLE', 'RESULT', 'EXIT', 'LIST_CHEST'}.issubset(phases)
    assert len(outcomes) == 1
    assert outcomes[0]['completed'] == 1
    assert outcomes[0]['attacks'] == outcomes[0]['victories'] == 4
    assert any(frame == 'late_chapter' for frame, _ in device.actions)
    assert device.trace.lines() == ['已确认进入探索第28章']


def test_explain_without_a_trace_or_with_a_broken_one_never_fails_the_task():
    explain(SimpleNamespace(runtime=None), '无记录')

    def broken(event, **fields):
        raise OSError('disk full')
    explain(SimpleNamespace(runtime=SimpleNamespace(trace=SimpleNamespace(write=broken))), '记录失败')


def test_logic_lines_reach_the_step_log_once():
    said = []
    narrator = StepNarrator(lambda **kw: said.append(kw['message']), clock=lambda: 0.0)
    for message in ('在地图上找怪', '在地图上找怪', '第 1 场（小怪）胜利'):
        narrator.feed('logic.step', {'task': '探索', 'message': message})
    assert said == ['开始任务', '在地图上找怪', '第 1 场（小怪）胜利']


def test_raid_failure_keeps_requested_wins_and_attack_count_without_printing_each_attack():
    class Raid:
        settings = SimpleNamespace(times=9)
        last_run = RaidRun(completed=2, target=7, attacks=3)

        def __call__(self, tick):
            return CONTINUE

    trace = Recorder()
    tick = SimpleNamespace(state={}, runtime=SimpleNamespace(trace=trace),
                           context=SimpleNamespace(task_name='个人突破'))
    handler = Raid()
    run = traced_handler(handler)
    run(tick)
    handler.last_run.attacks += 1
    run(tick)
    trace.write('task.failed', task='个人突破', error='等待结算超时')
    entries = []
    narrator = StepNarrator(lambda **entry: entries.append(entry))
    for event, fields in trace.events:
        narrator.feed(event, fields)
    assert [entry['event'] for entry in entries] == ['task.started', 'task.phase', 'task.failed']
    assert (entries[-1]['fields']['completed'], entries[-1]['fields']['target'],
            entries[-1]['fields']['attacks']) == (2, 9, 4)
