"""The step log explains task logic (phases, rules, decisions), not only clicks: yys/logic.py."""
from dataclasses import replace
from types import SimpleNamespace

from maaplus import App, TaskStatus

from yys.console.narration import StepNarrator
from yys.logic import PhaseTeller, explain
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from .fakes import FakeDevice, Frame, evidence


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
    frames = []
    for i in range(3):
        frames.append(Frame(f'map{i}', map_hits, f'fight{i}'))
        frames.append(Frame(f'fight{i}', evidence(('准备', '检测在战斗场景')), after_captures=(2, f'result{i}')))
        frames.append(Frame(f'result{i}', evidence(('结算', 'settlements/探索结算')), f'map{i + 1}'))
    frames.extend([
        Frame('map3', {**map_hits, **evidence(('探索', '大怪'))}, 'boss_fight'),
        Frame('boss_fight', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'boss_result')),
        Frame('boss_result', evidence(('结算', 'settlements/探索结算')), 'map_return'),
        Frame('map_return', map_hits, 'confirm'),
        Frame('confirm', evidence(('探索', '探索退出战斗'), ('探索', '探索_退出确认')), 'chapter'),
        Frame('chapter', evidence(('探索', '探索按钮'), ('探索', '探索退出按钮')), 'main'),
        Frame('main', evidence(('加成管理', '探索主界面加成'))),
    ])
    device = FakeDevice(frames, 'map0', fake_clock)
    device.trace = Recorder()
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, _ = register_tasks(app, settings)['exploration']
        handle.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
    lines = device.trace.lines()
    text = '\n'.join(lines)
    # The team is already locked, so the lock check passes within the first tick: no line for it.
    assert lines[0].startswith('在地图上找怪（已打 0 场）')
    assert '在地图上找怪（已打 0 场）：优先宝箱，其次首领，再次小怪' in text
    assert '第 1 场（小怪）胜利；累计胜 1 场，通关 0/1 章（只有打赢首领才算通关一章）' in text
    assert '第 3 场（小怪）胜利' in text
    assert '继续找怪（已打 3 场）' in text and text.count('优先宝箱') == 1   # rules once, then progress
    assert '退出本章：首领已击败，本章完成' in text
    assert lines[-1] == '探索结束：通关 1/1 章，共战斗 4 场'
    assert 'max_battles' not in text
    assert 'max_entries' not in text
    # In order: the third battle's result comes before the exit, the exit before the end.
    assert text.index('第 3 场') < text.index('退出本章：') < text.index('探索结束')


def test_a_phase_is_told_once_and_again_only_after_a_change():
    told = []
    trace = SimpleNamespace(write=lambda event, **fields: told.append(fields['message']))
    tick = SimpleNamespace(runtime=SimpleNamespace(trace=trace))
    teller = PhaseTeller(lambda run, phase: f'阶段 {phase}')
    run = SimpleNamespace(phase='A')
    for phase in ('A', 'A', 'B', 'B', 'A'):
        run.phase = phase
        teller(tick, run)
    assert told == ['阶段 A', '阶段 B', '阶段 A']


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
    assert said == ['【逻辑】在地图上找怪', '【逻辑】第 1 场（小怪）胜利']
