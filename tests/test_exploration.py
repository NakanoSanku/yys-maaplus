from dataclasses import replace
import pytest
from maaplus import App, ExecutionContext, TaskFailedError, TaskStatus, Tick
from yys.handlers.exploration import BattleProgress, ExploreRun, ExplorationHandler, Monster, Phase
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import find_task, register_tasks
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence


def pending_exploration_boss(fake_clock):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), replace(
        settings.exploration, times=6, wait_timeout_ms=2_000, battle_timeout_ms=6_000
    ), create_navigator(settings))
    device = FakeDevice([
        Frame('formation', evidence(('battle_prepare', '探索站位蓝圈'))),
        Frame('unknown'),
        Frame('prepare', evidence(('准备', '准备一'))),
        Frame('combat', evidence(('准备', '检测在战斗场景'))),
        Frame('animation', evidence(('结算', 'settlements/通用胜利结算'))),
        Frame('victory', evidence(('结算', 'settlements/探索结算'))),
        Frame('blocked', evidence(('结算', 'settlements/探索结算'), ('结算', 'guards/默认邀请'))),
        Frame('map', evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '大怪'))),
    ], 'unknown', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    run = ExploreRun(phase=Phase.BATTLE, completed=4, victories=12, attacks=13,
                     progress=BattleProgress(monster=Monster.BOSS))
    context.state['battle'] = run

    def observe(frame):
        device.current = frame
        handler(Tick(device, device.screenshot(), context))

    return device, run, observe


@pytest.mark.parametrize(('frames', 'diagnosis'), [
    (['formation'] * 13, '持续停在站位蓝圈'),
    (['unknown'] * 12 + ['formation'], '等待准备、战斗鬼火或结算超时'),
    (['formation'] * 10 + ['unknown', 'formation', 'formation'], '等待准备、战斗鬼火或结算超时'),
    (['prepare'] + ['formation'] * 12, '已看到准备按钮'),
    (['combat'] + ['formation'] * 12, '已看到战斗鬼火'),
    (['unknown'] * 12 + ['blocked'], '结算界面被弹窗遮挡'),
])
def test_exploration_battle_timeout_preserves_partial_progress(fake_clock, frames, diagnosis):
    device, run, observe = pending_exploration_boss(fake_clock)
    for frame in frames[:-1]:
        observe(frame)
    with pytest.raises(TimeoutError, match='探索进攻结果未知.*' + diagnosis):
        observe(frames[-1])
    assert diagnosis in run.reason
    assert (run.completed, run.victories, run.attacks) == (4, 12, 13)
    assert not device.actions


@pytest.mark.parametrize('frames', [
    ['formation'] * 2 + ['unknown'] * 10,
    ['formation'] * 11 + ['combat'],
])
def test_exploration_accepts_final_result_after_long_animation_even_on_deadline_frame(fake_clock, frames):
    device, run, observe = pending_exploration_boss(fake_clock)
    for frame in frames:
        observe(frame)
    assert run.phase is Phase.BATTLE and not device.actions
    observe('victory')
    assert run.phase is Phase.RESULT and run.completed == 4
    observe('map')
    assert (run.phase, run.completed, run.victories, run.attacks) == (Phase.EXIT, 5, 13, 13)
    assert [frame for frame, _ in device.actions] == ['victory']


def test_exploration_isolated_formation_samples_during_unobserved_interval(fake_clock):
    device, run, observe = pending_exploration_boss(fake_clock)
    observe('formation')
    fake_clock[0] += 6
    with pytest.raises(TimeoutError, match='等待准备、战斗鬼火或结算超时'):
        observe('formation')
    assert '站位蓝圈' not in run.reason
    assert run.attacks == 13 and run.completed == 4 and not device.actions


def test_exploration_victory_animation_without_final_result_keeps_the_chapter_pending(fake_clock):
    device, run, observe = pending_exploration_boss(fake_clock)
    observe('animation')
    fake_clock[0] += 6
    with pytest.raises(TimeoutError, match='已看到胜利动画，等待最终结算超时'):
        observe('unknown')
    assert [frame for frame, _ in device.actions] == ['animation']
    assert run.completed == 4 and run.victories == 12


@pytest.mark.parametrize(('interruption', 'before_attack', 'attack_at'), [
    ('none', 600, 900), ('hidden', 1200, 1500), ('reconnected', 900, 1200),
])
def test_exploration_counts_the_locked_map_toward_the_search_wait(
        fake_clock, interruption, before_attack, attack_at):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), replace(settings.exploration, preset_enabled=False),
                                 create_navigator(settings))
    device = FakeDevice([
        Frame('map', evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'), ('探索', '大怪'))),
        Frame('hidden'),
    ], 'map')
    start = fake_clock[0]
    context = ExecutionContext('探索', started_monotonic=start)

    def observe(at, frame='map'):
        fake_clock[0] = start + at / 1000
        device.current = frame
        handler(Tick(device, device.screenshot(), context))

    observe(0)
    if interruption == 'reconnected':
        context.state['network_resumed_from'] = 0
    observe(300, 'hidden' if interruption == 'hidden' else 'map')
    observe(600)
    if before_attack > 600:
        observe(before_attack)
    assert not device.actions

    observe(attack_at)
    assert context.state['battle'].phase is Phase.BATTLE
    assert len(device.actions) == 1


@pytest.mark.parametrize('moves', [False, True])
def test_exploration_observes_small_enemy_during_settle_without_tapping_a_moving_box(fake_clock, moves):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), replace(settings.exploration, preset_enabled=False),
                                 create_navigator(settings))
    hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'), ('探索', '小怪'))
    marker = id(locator('探索', '小怪'))
    target = (110, 220, 30, 40) if moves else hits[marker]
    device = FakeDevice([Frame('previous', hits), Frame('current', {**hits, marker: target})], 'previous')
    start = fake_clock[0]
    context = ExecutionContext('探索', started_monotonic=start)

    def observe(ms, frame):
        fake_clock[0] = start + ms / 1000
        device.current = frame
        handler(Tick(device, device.screenshot(), context))

    for ms in (0, 300, 600):
        observe(ms, 'previous')
    assert not device.actions
    observe(900, 'current')
    if moves:
        assert not device.actions
        observe(1200, 'current')
    assert device.actions == [('current', target)]
    assert context.state['battle'].phase is Phase.BATTLE


def test_missed_small_enemy_tap_reuses_map_stability_and_confirms_new_target(fake_clock):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), replace(settings.exploration, preset_enabled=False),
                                 create_navigator(settings))
    hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '小怪'))
    device = FakeDevice([Frame('map', hits)], 'map')
    start = fake_clock[0]
    context = ExecutionContext('探索', started_monotonic=start)
    run = context.state['battle'] = ExploreRun(phase=Phase.BATTLE, attacks=1, stable_since=0)

    def observe(ms):
        fake_clock[0] = start + ms / 1000
        handler(Tick(device, device.screenshot(), context))

    observe(1900)
    assert run.phase is Phase.BATTLE
    observe(2100)
    assert run.phase is Phase.SEARCH and run.attacks == 0
    observe(2400)
    assert not device.actions
    observe(2700)
    assert device.actions == [('map', hits[id(locator('探索', '小怪'))])]
    assert run.phase is Phase.BATTLE and run.attacks == 1


@pytest.mark.parametrize('outcome', ['ready', 'ignored_once', 'still_covered', 'map_missing', 'souls_unknown'])
def test_exploration_requires_verified_souls_and_uncovered_map_before_attacking(outcome, fake_clock):
    settings = Settings()
    settings = replace(settings, exploration=replace(
        settings.exploration, preset_enabled=True, preset='日常/探索'))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'),
                        ('探索', '大怪'), ('探索', '探索退出按钮'))
    entry = (712, 645, 38, 37)
    panel = evidence(('preset', '预设滑块'))
    panel.update({
        id(locator('preset', '探索预设组名')): {'box': (380, 339, 87, 47), 'text': '日常'},
        id(locator('preset', '探索预设队名')): {'box': (549, 235, 68, 25), 'text': '探索'},
        id(locator('preset', '探索选中小组边框')): (367, 342, 25, 25),
        id(locator('preset', '探索选中队伍边框')): (489, 227, 17, 26),
        id(locator('preset', '探索御魂快捷更换')): (827, 237, 29, 29),
    })
    toast = {} if outcome == 'souls_unknown' else evidence(('preset', '预设御魂已使用'))
    after_dismiss = {'still_covered': 'covered', 'ignored_once': 'covered', 'map_missing': 'unknown'}.get(outcome, 'map')
    device = FakeDevice([
        Frame('entry', {**map_hits, id(locator('explore_map', '队伍预设')): entry}, 'panel'),
        Frame('panel', panel, 'verified'),
        Frame('verified', panel | toast, after_dismiss),
        Frame('covered', panel | map_hits, 'map' if outcome == 'ignored_once' else None),
        Frame('unknown'),
        Frame('map', map_hits, 'battle'),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'result')),
        Frame('result', evidence(('结算', 'settlements/探索结算')), 'map_return'),
        Frame('map_return', map_hits, 'confirm'),
        Frame('confirm', evidence(('探索', '探索退出战斗'), ('探索', '探索_退出确认')), 'chapter'),
        Frame('chapter', evidence(('探索', '探索按钮'), ('探索', '探索退出按钮')), 'end'),
        Frame('end', evidence(('加成管理', '探索主界面加成'), ('探索', '第二十八章'))),
    ], 'entry', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        task, handler = register_tasks(app, settings)['exploration']
        task.submit()
        if outcome in ('ready', 'ignored_once'):
            app.run(interval=0, raise_on_failure=True)
            assert handler.completed == 1 and handler.last_run.attacks == 1
        else:
            reason = '未出现确认或成功提示' if outcome == 'souls_unknown' else '未确认回到章节地图'
            with pytest.raises(TaskFailedError, match=reason):
                app.run(interval=0, raise_on_failure=True)
            assert handler.last_run.attacks == 0
    assert device.actions[0] == ('entry', entry)
    assert device.actions[1] == ('panel', (827, 237, 29, 29))
    dismissals = [area for frame, area in device.actions if frame in ('verified', 'covered')]
    count = {'ignored_once': 2, 'still_covered': 2, 'souls_unknown': 0}.get(outcome, 1)
    assert dismissals == [(300, 145, 10, 10)] * count


@pytest.mark.parametrize('interruption', ['cut_in', 'network', 'home'])
def test_exploration_rechecks_equipment_after_interruption(interruption, fake_clock):
    settings = Settings()
    config = replace(settings.exploration, preset_enabled=True)
    handler = ExplorationHandler(find_task('exploration'), config, create_navigator(settings))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'),
                        ('探索', '大怪'), ('explore_map', '队伍预设'))
    device = FakeDevice([Frame('map', map_hits, 'panel'), Frame('panel')], 'map', fake_clock)
    context = ExecutionContext('探索')
    run = ExploreRun(phase=Phase.SEARCH, completed=3, suspended_seconds_at_preset=0.0)
    context.state.update(battle=run, preset_application={'done': True})
    if interruption == 'cut_in':
        context.suspend_timeout(0)
        context.resume_timeout(12)
    elif interruption == 'network':
        context.state['network_resumed_from'] = 0
    else:
        context.state['recovered_to_home'] = True
    for _ in range(3):
        handler(Tick(device, device.screenshot(), context))
        if device.actions:
            break
    assert run.completed == 3 and run.attacks == 0
    assert run.phase is Phase.PRESET
    assert device.actions == [('map', (10, 20, 30, 40))]


def test_exploration_does_not_open_another_pages_preset_or_attack_on_missing_entry(fake_clock):
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, preset_enabled=True))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '大怪'),
                        ('探索', '探索阵容上锁'), ('预设阵容', '个突寮突预设'))
    device = FakeDevice([Frame('map', map_hits)], 'map', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        task, handler = register_tasks(app, settings)['exploration']
        task.submit()
        with pytest.raises(TaskFailedError, match='explore_map/队伍预设'):
            app.run(interval=0, raise_on_failure=True)
    assert handler.last_run.attacks == 0 and not device.actions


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
