from dataclasses import replace
import pytest
from maaplus import App, TaskStatus
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from .fakes import FakeDevice, Frame, evidence


def test_exploration_fake_small_boss_chest_and_graph_exit(fake_clock):
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, times=1))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'), ('探索', '探索退出按钮'))
    chapter = evidence(('探索', '探索按钮'), ('探索', '探索退出按钮'))
    main = evidence(('加成管理', '探索主界面加成'), ('探索', '第二十八章'))
    frames = [
        Frame('main', main, 'chapter'),
        Frame('chapter', chapter, 'small'),
        Frame('small', {**map_hits, **evidence(('探索', '小怪'))}, 'prepare'),
        Frame('prepare', evidence(('准备', '准备')), 'fight'),
        Frame('fight', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'small_result')),
        Frame('small_result', evidence(('结算', 'settlements/探索结算')), 'empty_map'),
        Frame('empty_map', map_hits, 'boss'),
        Frame('boss', {**map_hits, **evidence(('探索', '大怪'), ('探索', '小怪'))}, 'boss_fight'),
        Frame('boss_fight', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'boss_result')),
        Frame('boss_result', evidence(('结算', 'settlements/探索结算')), 'duplicate'),
        Frame('duplicate', evidence(('结算', 'settlements/探索结算')), 'map_return'),
        Frame('map_return', map_hits, 'confirm'),
        Frame('confirm', evidence(('探索', '探索退出战斗'), ('探索', '探索_退出确认')), 'chapter_return'),
        Frame('chapter_return', chapter, 'main_chest'),
        Frame('main_chest', {**main, **evidence(('探索', '宝箱'))}, 'chest_reward'),
        Frame('chest_reward', evidence(('结算', 'settlements/宝箱奖励')), 'end'),
        Frame('end', main),
    ]
    device = FakeDevice(frames, 'main', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        from yys.guards import register_guards
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)['exploration']
        assert handler.navigator is app.navigator
        handle.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.completed == 1
        assert handler.last_run.attacks == 2
        assert handler.last_run.victories == 2
        assert device.current == 'end'
    actions = dict(device.actions)
    assert actions['boss'] == (10, 20, 30, 40)
    assert len([name for name, _ in device.actions if name == 'empty_map']) == 1


@pytest.mark.parametrize('chapters', [1, 30])
def test_exploration_finishes_requested_chapters_without_battle_or_entry_caps(fake_clock, chapters):
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, times=chapters))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'),
                        ('探索', '探索退出按钮'), ('探索', '小怪'))
    chapter_hits = evidence(('探索', '探索按钮'), ('探索', '探索退出按钮'))
    main_hits = evidence(('加成管理', '探索主界面加成'), ('探索', '第二十八章'))
    frames = []
    for chapter in range(chapters):
        prefix = f'c{chapter}_'
        for i in range(3):
            frames.append(Frame(f'{prefix}map{i}', map_hits, f'{prefix}fight{i}'))
            frames.append(Frame(f'{prefix}fight{i}', evidence(('准备', '检测在战斗场景')), after_captures=(2, f'{prefix}result{i}')))
            frames.append(Frame(f'{prefix}result{i}', evidence(('结算', 'settlements/探索结算')), f'{prefix}map{i + 1}'))
        frames.extend([
            Frame(prefix+'map3', {**map_hits, **evidence(('探索', '大怪'))}, prefix+'boss_fight'),
            Frame(prefix+'boss_fight', evidence(('准备', '检测在战斗场景')), after_captures=(2, prefix+'boss_result')),
            Frame(prefix+'boss_result', evidence(('结算', 'settlements/探索结算')), prefix+'map_return'),
            Frame(prefix+'map_return', map_hits, prefix+'confirm'),
            Frame(prefix+'confirm', evidence(('探索', '探索退出战斗'), ('探索', '探索_退出确认')), prefix+'chapter'),
            Frame(prefix+'chapter', chapter_hits, prefix+'main'),
            Frame(prefix+'main', main_hits, prefix+'enter' if chapter < chapters-1 else None),
            Frame(prefix+'enter', chapter_hits, f'c{chapter+1}_map0'),
        ])
    device = FakeDevice(frames, 'c0_map0', fake_clock, max_captures=chapters * 100)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['exploration']
        handle.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.completed == chapters
        assert handler.last_run.attacks == chapters * 4
        assert handler.last_run.victories == chapters * 4
        assert handler.last_run.entries == chapters
        assert handler.last_run.reason == ''
        assert device.current == f'c{chapters-1}_main'
