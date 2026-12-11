from dataclasses import replace
import pytest
from maaplus import App, DONE, ExecutionContext, NavigationState, TaskFailedError, TaskStatus, Tick
from yys.handlers.exploration import (
    BattleProgress, ChapterEntry, ChapterNavigation, ChapterPhase, ExitReason, ExploreRun, ExplorationHandler, Monster, Phase,
    ensure_exploration_map, exit_step,
)
from yys.navigation import Scene, create_navigator
from yys.settings import Settings
from yys.steps import Outcome
from yys.tasks import find_task, register_tasks
from yys.ui import locator
from .fakes import FakeDevice, Frame, chapter_list, chapter_preview, evidence


def test_exploration_transition_waits_for_its_own_pages_on_an_unrelated_screen(fake_clock):
    settings = Settings()
    navigator = create_navigator(settings)
    request = (settings.exploration.chapter, settings.exploration.difficulty_mode)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    route = ChapterNavigation(request, phase=ChapterPhase.LOADING, entry_input=(0, 1))
    context.state['exploration_chapter_navigation'] = route
    mailbox = locator('mail', '一键领取')
    device = FakeDevice([
        Frame('unrelated', {id(mailbox): (80, 590, 65, 45)}),
        Frame('map', evidence(('探索', '探索界面'), ('探索', '式神录'))),
    ], 'unrelated')
    tick = Tick(device, device.screenshot(), context)
    assert ensure_exploration_map(tick, navigator, *request) is NavigationState.WAITING
    assert exit_step(tick, navigator) is None
    assert (device.captures, id(mailbox)) not in device.matches
    assert route.phase is ChapterPhase.LOADING and route.entry_input == (0, 1)

    device.current = 'map'
    assert ensure_exploration_map(Tick(device, device.screenshot(), context), navigator, *request) is NavigationState.READY
    assert route.entry_input is None

    device.current = 'unrelated'
    assert ensure_exploration_map(Tick(device, device.screenshot(), context), navigator, *request) is NavigationState.WAITING
    assert context.state['last_observed_scene'] is Scene.MAIL
    assert not device.actions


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


@pytest.mark.parametrize('response', ['absent', 'prepare', 'combat', 'animation', 'victory', 'blocked'])
def test_timed_exploration_wait_uses_the_first_confirmation_frame_and_keeps_progress(fake_clock, monkeypatch, response):
    settings = Settings()
    options = replace(settings.exploration, times=6, start_wait_seconds=5, battle_timeout_ms=6_000)
    handler = ExplorationHandler(find_task('exploration'), options, create_navigator(settings))
    device = FakeDevice([
        Frame('map', evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'), ('探索', '大怪'))),
        Frame('formation', evidence(('battle_prepare', '探索站位蓝圈'))),
        Frame('absent'),
        Frame('prepare', evidence(('准备', '准备一'))),
        Frame('combat', evidence(('准备', '检测在战斗场景'))),
        Frame('animation', evidence(('结算', 'settlements/通用胜利结算'))),
        Frame('victory', evidence(('结算', 'settlements/探索结算'))),
        Frame('blocked', evidence(('结算', 'settlements/探索结算'), ('结算', 'guards/默认邀请'))),
    ], 'map')
    start = fake_clock[0]
    context = ExecutionContext('探索', started_monotonic=start)
    run = context.state['battle'] = ExploreRun(phase=Phase.SEARCH, stable_since=0, completed=4, victories=12, attacks=12)

    def observe(seconds, frame):
        fake_clock[0] = start + seconds
        device.current = frame
        handler(Tick(device, device.screenshot(), context))

    observe(1, 'map')
    observe(1.5, 'formation')
    match = device.match

    def slow_match(*args, **kwargs):
        fake_clock[0] = start + 6.2
        return match(*args, **kwargs)

    with monkeypatch.context() as delayed:
        delayed.setattr(device, 'match', slow_match)
        observe(5.8, 'map')
    assert (handler.current_phase, run.completed, run.victories, run.attacks) == ('STARTING', 4, 12, 12)
    assert [name for name, _ in device.actions] == ['map']

    if response in ('absent', 'blocked'):
        reason = '5 秒内未确认入战' if response == 'absent' else '结算界面被弹窗遮挡'
        with pytest.raises(TimeoutError, match=reason):
            observe(6.5, response)
        assert (run.completed, run.victories, run.attacks) == (4, 12, 12)
        assert [name for name, _ in device.actions] == ['map']
        return

    observe(6.5, response)
    assert run.attacks == 13
    if response == 'victory':
        assert handler.current_phase == 'SETTLEMENT'
        assert (run.completed, run.victories) == (4, 12)
        observe(7, 'map')
        assert (run.completed, run.victories) == (5, 13)
    else:
        assert handler.current_phase == 'BATTLE'
        observe(9, 'combat')
        assert (run.phase, run.completed, run.attacks) == (Phase.BATTLE, 4, 13)


@pytest.mark.parametrize('obstruction', ['loading', 'preset', 'fodder', 'unlocked'])
def test_exploration_waits_for_the_map_and_formation_before_searching(fake_clock, obstruction):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), replace(settings.exploration, preset_enabled=False),
                                 create_navigator(settings))
    target = (962, 389, 45, 48)
    monster = {id(locator('explore_map', '小怪')): target}
    base = evidence(('探索', '探索界面'), ('探索', '式神录')) | monster
    locked = base | evidence(('探索', '探索阵容上锁'))
    blocked = {
        'loading': monster,
        'preset': locked | evidence(('preset', '预设滑块')),
        'fodder': locked | evidence(('explore_fodder', '标题')),
        'unlocked': base | evidence(('探索', '阵容未上锁')),
    }[obstruction]
    device = FakeDevice([
        Frame('blocked', blocked, 'map' if obstruction == 'unlocked' else None), Frame('map', locked),
    ], 'blocked', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    context.state['battle'] = ExploreRun()

    handler(Tick(device, device.screenshot(), context))
    lock_clicks = [('blocked', (10, 20, 30, 40))] if obstruction == 'unlocked' else []
    assert device.actions == lock_clicks
    assert (1, id(locator('explore_map', '小怪'))) not in device.matches

    device.current = 'map'
    handler(Tick(device, device.screenshot(), context))
    assert context.state['battle'].phase is Phase.STARTING
    assert device.actions == lock_clicks + [('map', target)]


@pytest.mark.parametrize('transition', ['chapter-entry', 'battle-result'])
def test_exploration_clicks_the_small_enemy_on_the_first_ready_frame(fake_clock, transition):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), replace(settings.exploration, preset_enabled=False),
                                 create_navigator(settings))
    hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'))
    marker = id(locator('探索', '小怪'))
    target = (962, 389, 45, 48)
    incoming = (
        chapter_preview() if transition == 'chapter-entry'
        else hits | evidence(('结算', 'settlements/探索结算'))
    )
    device = FakeDevice([
        Frame('before-map', incoming | {marker: (1000, 394, 45, 48)}, 'map'),
        Frame('map', hits | {marker: target}),
    ], 'before-map', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    after_battle = transition == 'battle-result'
    if after_battle:
        context.state['battle'] = ExploreRun(phase=Phase.RESULT, outcome=Outcome.SUCCESS, attacks=1)

    handler(Tick(device, device.screenshot(), context))
    assert [name for name, _ in device.actions] == ['before-map']
    handler(Tick(device, device.screenshot(), context))

    assert [capture for capture, matched in device.matches if matched == marker] == [2]
    assert device.actions[-1] == ('map', target)
    run = handler.last_run
    assert run.phase is Phase.STARTING and run.victories == int(after_battle)
    assert run.attacks == 1 + int(after_battle) and run.completed == 0


def test_exploration_only_waits_to_slide_when_no_target_is_visible(fake_clock):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), settings.exploration, create_navigator(settings))
    hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'))
    target = (962, 389, 45, 48)
    device = FakeDevice([
        Frame('empty', hits, 'panning'),
        Frame('panning', hits, after_captures=(1, 'target')),
        Frame('target', hits | {id(locator('探索', '小怪')): target}),
    ], 'empty')
    start = fake_clock[0]
    context = ExecutionContext('探索', started_monotonic=start)
    context.state['battle'] = ExploreRun()

    def observe(ms):
        fake_clock[0] = start + ms / 1000
        handler(Tick(device, device.screenshot(), context))

    observe(0)
    observe(500)
    assert not device.actions
    observe(800)
    observe(1100)
    assert device.actions == [('empty', ((1120, 160), (400, 160)))]
    observe(1400)
    assert device.actions[-1] == ('target', target)
    assert handler.last_run.phase is Phase.STARTING and handler.last_run.swipes == 0


def test_missed_small_enemy_tap_retries_on_the_next_search_tick(fake_clock):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), replace(settings.exploration, preset_enabled=False),
                                 create_navigator(settings))
    hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'))
    marker = id(locator('探索', '小怪'))
    target = (962, 389, 45, 48)
    device = FakeDevice([
        Frame('map', {**hits, marker: (1000, 394, 45, 48)}),
        Frame('moved', {**hits, marker: target}),
    ], 'map')
    start = fake_clock[0]
    context = ExecutionContext('探索', started_monotonic=start)
    run = context.state['battle'] = ExploreRun(phase=Phase.STARTING, attacks=1, stable_since=0)

    def observe(ms):
        fake_clock[0] = start + ms / 1000
        handler(Tick(device, device.screenshot(), context))

    observe(1900)
    assert run.phase is Phase.STARTING
    observe(2100)
    assert run.phase is Phase.SEARCH and run.attacks == 0
    assert not device.actions
    device.current = 'moved'
    observe(2400)
    assert device.actions == [('moved', target)]
    assert run.phase is Phase.STARTING and run.attacks == 1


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
        Frame('preview', chapter_preview(), 'entry'),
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
    ], 'preview', fake_clock)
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
    assert device.actions[1] == ('entry', entry)
    assert device.actions[2] == ('panel', (827, 237, 29, 29))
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
    device = FakeDevice([Frame('preview', chapter_preview(), 'map'), Frame('map', map_hits, 'panel'), Frame('panel')],
                        'preview' if interruption == 'home' else 'map', fake_clock)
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
    for _ in range(4):
        handler(Tick(device, device.screenshot(), context))
        if device.current == 'panel':
            break
    assert run.completed == 3 and run.attacks == 0
    assert run.phase is Phase.PRESET
    assert device.actions == ([('preview', (10, 20, 30, 40))] if interruption == 'home' else []) + [
        ('map', (10, 20, 30, 40)),
    ]


def test_exploration_does_not_open_another_pages_preset_or_attack_on_missing_entry(fake_clock):
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, preset_enabled=True))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '大怪'),
                        ('探索', '探索阵容上锁'), ('预设阵容', '个突寮突预设'))
    device = FakeDevice([Frame('preview', chapter_preview(), 'map'), Frame('map', map_hits)], 'preview', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        task, handler = register_tasks(app, settings)['exploration']
        task.submit()
        with pytest.raises(TaskFailedError, match='explore_map/队伍预设'):
            app.run(interval=0, raise_on_failure=True)
    assert handler.last_run.attacks == 0 and [frame for frame, _ in device.actions] == ['preview']


def test_exploration_checks_the_requested_chapter_on_a_shared_navigator(fake_clock):
    defaults = Settings()
    settings = replace(defaults.exploration, chapter=14)
    handler = ExplorationHandler(find_task('exploration'), settings, create_navigator(defaults))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'))
    back = (20, 24, 42, 34)
    back_marker = id(locator('探索', '探索退出按钮'))
    boss = (1020, 300, 80, 80)
    frames = [
        Frame('unknown-map', map_hits | {back_marker: back}, 'exit'),
        Frame('exit', evidence(('探索', '探索退出战斗'), ('探索', '探索_退出确认')), 'old-preview'),
        Frame('old-preview', chapter_preview('第一章') | {back_marker: back}, 'list'),
        Frame('list', chapter_list('第十四章'), 'wrong-preview'),
        Frame('wrong-preview', chapter_preview('第十五章') | {back_marker: back}, 'list-again'),
        Frame('list-again', chapter_list('第十四章'), 'right-preview'),
        Frame('right-preview', chapter_preview('第十四章！'), 'loading-list'),
        Frame('loading-list', chapter_list('第十四章'), 'wrong-preview', after_captures=(2, 'target-map')),
        Frame('target-map', map_hits | {id(locator('探索', '大怪')): boss}),
    ]
    device = FakeDevice(frames, 'unknown-map', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    for _ in range(15):
        handler(Tick(device, device.screenshot(), context))
        if handler.last_run.attacks:
            break
    assert handler.last_run.entries == 1 and handler.last_run.attacks == 1
    assert device.actions == [
        ('unknown-map', back), ('exit', (10, 20, 30, 40)), ('old-preview', back),
        ('list', (1066, 454, 109, 32)), ('wrong-preview', back),
        ('list-again', (1066, 454, 109, 32)), ('right-preview', (10, 20, 30, 40)),
        ('target-map', boss),
    ]


def test_exploration_retries_difficulty_input_and_waits_for_the_selected_tab(fake_clock):
    defaults = Settings()
    settings = replace(defaults.exploration, chapter=14, difficulty_mode='normal')
    handler = ExplorationHandler(find_task('exploration'), settings, create_navigator(defaults))
    normal = id(locator('explore_chapter', '普通页签'))
    normal_tab = (70, 226, 63, 36)
    preview = chapter_preview('第十四章') | {normal: normal_tab}
    hard = evidence(('explore_chapter', '困难已选中'))
    ordinary = evidence(('explore_chapter', '普通已选中'))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'))
    frames = [
        Frame('unsettled', preview, after_captures=(1, 'hard')),
        Frame('hard', preview | hard, 'input-ignored'),
        Frame('input-ignored', preview | hard, 'switching'),
        Frame('switching', preview | hard | ordinary, after_captures=(1, 'normal')),
        Frame('normal', preview | ordinary, 'map'),
        Frame('map', map_hits),
    ]
    device = FakeDevice(frames, 'unsettled', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    observed_phases = []
    for _ in range(15):
        handler(Tick(device, device.screenshot(), context))
        observed_phases.append(handler.current_phase)
        if handler.last_run.entries:
            break

    assert handler.last_run.entries == 1
    assert observed_phases[0] == 'EXPLORATION_DIFFICULTY' and 'EXPLORATION_MAP_LOADING' in observed_phases
    assert handler.last_run.chapter_observation == {'chapter': 14, 'difficulty_mode': 'normal'}
    assert handler.last_run.confirmed_challenge is None
    assert device.actions == [('hard', normal_tab), ('input-ignored', normal_tab), ('normal', (10, 20, 30, 40))]


def test_exploration_never_enters_the_other_difficulty_when_the_requested_tab_is_locked(fake_clock):
    defaults = Settings()
    settings = replace(defaults.exploration, difficulty_mode='hard')
    handler = ExplorationHandler(find_task('exploration'), settings, create_navigator(defaults))
    hard_tab = (70, 314, 63, 36)
    hits = chapter_preview() | evidence(('explore_chapter', '普通已选中')) | {
        id(locator('explore_chapter', '困难页签')): hard_tab,
    }
    device = FakeDevice([Frame('normal', hits)], 'normal', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    with pytest.raises(TimeoutError, match='未确认切换到困难'):
        for _ in range(12):
            handler(Tick(device, device.screenshot(), context))
    assert handler.last_run.entries == 0
    assert device.actions == [('normal', hard_tab), ('normal', hard_tab)]


def test_exploration_waits_for_the_requested_row_to_settle_after_scrolling(fake_clock):
    settled = (1066, 211, 67, 30)
    device = FakeDevice([
        Frame('bottom', chapter_list(), 'moving'),
        Frame('moving', chapter_list('第一章', (1066, 256, 67, 30)), after_captures=(1, 'stopped')),
        Frame('stopped', chapter_list('第一章', settled)),
    ], 'bottom', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    select = ChapterEntry(1)
    actions = [select(Tick(device, device.screenshot(), context)) for _ in range(4)]
    assert actions == [True, False, False, True]
    assert device.actions == [('bottom', ((1168, 219), (1168, 630))), ('stopped', settled)]


def test_exploration_fake_small_boss_chest_and_graph_exit(fake_clock):
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, times=1))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'), ('探索', '探索退出按钮'))
    chapter = chapter_preview()
    main = chapter_list()
    frames = [
        Frame('main', main, 'chapter'),
        Frame('chapter', chapter, 'map_chest'),
        Frame('map_chest', map_hits | evidence(('探索', '局内宝箱'), ('探索', '大怪'), ('探索', '小怪')), 'map_reward'),
        Frame('map_reward', evidence(('结算', 'settlements/宝箱奖励')), 'small'),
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
    captures = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
    assert captures['map_chest'] == captures['chapter'] + 1
    assert captures['map_return'] == captures['duplicate'] + 1
    assert captures['confirm'] == captures['map_return'] + 1
    assert actions['map_chest'] == (10, 20, 30, 40)
    assert actions['boss'] == (10, 20, 30, 40)
    assert len([name for name, _ in device.actions if name == 'empty_map']) == 1


@pytest.mark.parametrize('first_position, first_frames, expected_click', [
    ('stable', 1, 2), ('moving', 1, 3), ('missing', 2, 4), ('missing', 4, 6),
])
def test_exploration_collects_a_stable_list_chest_and_waits_out_the_disappearing_icon(
    fake_clock, first_position, first_frames, expected_click,
):
    defaults = Settings()
    handler = ExplorationHandler(find_task('exploration'), defaults.exploration, create_navigator(defaults))
    main = chapter_list()
    marker = id(locator('explore', '宝箱'))
    target = (517, 329, 25, 25)
    ready = main | {marker: target}
    first = {'stable': ready, 'moving': main | {marker: (467, 329, 25, 25)}, 'missing': main}[first_position]
    device = FakeDevice([
        Frame('return', first, after_captures=(first_frames, 'ready')),
        Frame('ready', ready, 'receipt'),
        Frame('receipt', main | evidence(('结算', 'settlements/宝箱奖励')), 'fading'),
        Frame('fading', ready, after_captures=(2, 'clear')),
        Frame('clear', main),
    ], 'return', fake_clock, max_captures=16)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    context.state['battle'] = ExploreRun(phase=Phase.EXIT, exit_reason=ExitReason.BOSS, completed=1)

    while handler(Tick(device, device.screenshot(), context)) is not DONE:
        pass

    assert device.current == 'clear'
    assert device.actions[0] == ('ready', target)
    assert min(device.acted) == expected_click
    assert [frame for frame, _ in device.actions] == ['ready', 'receipt']


@pytest.mark.parametrize('stop', (False, True))
def test_exploration_keeps_the_stop_reason_from_a_single_full_ticket_frame(fake_clock, stop):
    defaults = Settings()
    settings = replace(defaults.exploration, times=2, stop_when_tickets_full=stop)
    handler = ExplorationHandler(find_task('exploration'), settings, create_navigator(defaults))
    main = chapter_list()
    device = FakeDevice([
        Frame('full', main | evidence(('raid_ticket_full_dialog', '突破满票')), after_captures=(1, 'clear')),
        Frame('clear', main, 'next-chapter'),
        Frame('next-chapter', chapter_preview()),
    ], 'full', fake_clock, max_captures=10)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    context.state['battle'] = ExploreRun(phase=Phase.EXIT, exit_reason=ExitReason.BOSS, completed=1)

    for _ in range(6):
        if handler(Tick(device, device.screenshot(), context)) is DONE:
            break

    assert handler.completed == 1
    if stop:
        assert handler.last_run.phase is Phase.FINISHED
        assert handler.last_run.reason == '突破券已满，按设置停止探索'
        assert not device.actions
    else:
        assert handler.last_run.phase is Phase.ENTER
        assert not handler.last_run.reason
        assert device.current == 'next-chapter'


@pytest.mark.parametrize(('reading', 'stop'), [('27/30', True), ('26/30', False), ('27/50', False)])
def test_verified_ticket_threshold_at_chapter_list_uses_two_independent_reads(fake_clock, reading, stop):
    from yys.ui.screens.courtyard.explore import ExploreUI, amount_after_wallet_icon
    settings = Settings()
    config = replace(settings.exploration, stop_when_tickets_full=True, ticket_trigger_threshold=27)
    icon_box = (688, 14, 25, 30)
    first = chapter_list() | {id(ExploreUI.顶栏突破券图标): icon_box,
                              id(amount_after_wallet_icon(icon_box)): {'text': reading}}
    dev = FakeDevice([Frame('list', first, 'chapter'), Frame('chapter', chapter_preview())], 'list', fake_clock)
    handler = ExplorationHandler(find_task('exploration'), config, create_navigator(settings))
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    for _ in range(9):
        if handler(Tick(dev, dev.screenshot(), context)) is DONE or dev.actions:
            break
    if stop:
        assert not dev.actions and dev.captures >= 2
        assert handler.result.details['tickets_full'] and '27' in handler.result.reason
    else:
        assert dev.actions and handler.result is None


@pytest.mark.parametrize('outcome', (Outcome.SUCCESS, Outcome.FAILURE))
def test_exploration_observes_a_full_ticket_return_from_a_small_monster(fake_clock, outcome):
    defaults = Settings()
    settings = replace(defaults.exploration, times=2, stop_when_tickets_full=True)
    handler = ExplorationHandler(find_task('exploration'), settings, create_navigator(defaults))
    scene = evidence(('探索', '探索界面'), ('探索', '式神录'), ('raid_ticket_full_dialog', '结界挑战券满'))
    device = FakeDevice([Frame('map', scene)], 'map', fake_clock)
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    context.state['battle'] = ExploreRun(phase=Phase.RESULT, outcome=outcome)

    handler(Tick(device, device.screenshot(), context))

    assert handler.completed == 0
    assert handler.last_run.phase is Phase.EXIT
    assert handler.last_run.exit_reason is (ExitReason.TICKETS_FULL if outcome is Outcome.SUCCESS else ExitReason.FAILURE)
    assert not device.actions


@pytest.mark.parametrize('chapters', [1, 30])
def test_exploration_finishes_requested_chapters_without_battle_or_entry_caps(fake_clock, chapters):
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, times=chapters))
    map_hits = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'),
                        ('探索', '探索退出按钮'), ('探索', '小怪'))
    chapter_hits = chapter_preview()
    main_hits = chapter_list()
    frames = [Frame('initial-preview', chapter_hits, 'c0_map0')]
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
    device = FakeDevice(frames, 'initial-preview', fake_clock, max_captures=chapters * 100)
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

def test_plan_stamina_limit_counts_small_monsters_within_unfinished_chapter(fake_clock):
    settings = Settings()
    handler = ExplorationHandler(find_task('exploration'), replace(settings.exploration, times=9),
                                 create_navigator(settings))
    handler.budget_battle_limit = 2
    run = ExploreRun(phase=Phase.RESULT, completed=0, victories=1, outcome=Outcome.SUCCESS,
                     progress=BattleProgress(monster=Monster.SMALL))
    context = ExecutionContext('探索', started_monotonic=fake_clock[0])
    context.state['battle'] = run
    device = FakeDevice([Frame('map', evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '小怪')))], 'map', fake_clock)
    tick = Tick(device, device.screenshot(), context)
    handler(tick)
    assert run.phase is Phase.EXIT and run.exit_reason is ExitReason.STAMINA_BUDGET
    assert (run.victories, run.completed) == (2, 0)
    assert not device.actions
    assert handler._finish(tick, run) is DONE and handler.result.details['stamina_battles'] == 2
