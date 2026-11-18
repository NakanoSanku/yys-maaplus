"""Real App + graph + guards, scripted semantic frames, no device connections."""
from dataclasses import replace
import pytest
from maaplus import App, TaskFailedError, TaskStatus
from yys.settings import Settings
from yys.navigation import create_navigator
from yys.guards import register_guards
from yys.tasks import register_tasks, find_task
from yys.handlers.common import Status
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence, live, page_label


def run_task(key, frames, clock, *, settings=None, initial=None, status=Status.COMPLETED, times=1):
    settings = settings or Settings()
    config = replace(getattr(settings, key), times=times, prepare_stable_ms=0)
    settings = replace(settings, **{key: config})
    device = FakeDevice(frames, initial or frames[0].name, clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.result.status is status, handler.result
    return device, handler


def explore(**kwargs):
    return Frame('explore', evidence(('加成管理', '探索主界面加成'), **kwargs))


@pytest.mark.parametrize('key', ['secret', 'hero_experience', 'hero_skill'])
def test_dungeon_graph_battle_duplicate_reward_and_return(key, fake_clock):
    spec = find_task(key)
    page = {**evidence((spec.group, spec.challenges[0]), (spec.group, spec.locked[0])), **page_label(key)}
    back = '秘闻界面关闭' if key == 'secret' else '退出'
    frames = [Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/' + spec.success[0])), 'duplicate'),
              Frame('duplicate', evidence(('结算', 'settlements/' + spec.success[0])), 'return'),
              Frame('return', {**page, **evidence((spec.group, back))}, 'selection'),
              Frame('selection', evidence((spec.group, '进入秘闻' if key == 'secret' else '鬼兵演武副本'),
                    (spec.group, '返回二' if key == 'secret' else '退出')), 'explore'), explore()]
    device, handler = run_task(key, frames, fake_clock)
    assert handler.completed == 1
    assert device.current == 'explore'
    assert [name for name, _ in device.actions].count('page') == 1


def test_secret_missed_start_retries_instead_of_hard_stop(fake_clock):
    spec = find_task('secret')
    page = evidence(('秘闻副本', '秘闻挑战'), ('秘闻副本', '秘闻上锁'))
    frames = [Frame('miss', page, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/竞速结算')), 'return'),
              Frame('return', {**page, **evidence(('秘闻副本', '秘闻界面关闭'))}, 'selection'),
              Frame('selection', evidence(('秘闻副本', '进入秘闻'), ('秘闻副本', '返回二')), 'explore'), explore()]
    device, handler = run_task('secret', frames, fake_clock)
    assert handler.completed == 1
    assert [name for name, _ in device.actions][:2] == ['miss', 'page']
    assert handler.result.details['attacks'] == 1
    assert handler.result.details['challenge_clicks'] == 2



def test_secret_first_clear_victory_screen_then_page_counts_once(fake_clock):
    # Live 2026-11-13: first clear shows only 通用胜利结算, then the challenge page; no 竞速结算.
    page = evidence(('秘闻副本', '秘闻挑战'), ('秘闻副本', '秘闻上锁'))
    frames = [Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'victory')),
              Frame('victory', evidence(('结算', 'settlements/通用胜利结算')), 'return'),
              Frame('return', {**page, **evidence(('秘闻副本', '秘闻界面关闭'))}, 'selection'),
              Frame('selection', evidence(('秘闻副本', '进入秘闻'), ('秘闻副本', '返回二')), 'explore'), explore()]
    device, handler = run_task('secret', frames, fake_clock)
    assert handler.completed == 1
    assert handler.result.details['attacks'] == 1


def test_secret_observes_a_one_frame_settlement_after_the_story_click(fake_clock):
    page = evidence(('秘闻副本', '秘闻挑战'), ('秘闻副本', '秘闻上锁'))
    frames = [
        Frame('page', page, 'battle'),
        Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'story')),
        Frame('story', evidence(('secret_story', '秘闻剧情界面')), 'settlement'),
        Frame('settlement', evidence(('结算', 'settlements/竞速结算')), 'return', after_captures=(1, 'return')),
        Frame('return', page | evidence(('秘闻副本', '秘闻界面关闭')), 'selection'),
        Frame('selection', evidence(('秘闻副本', '进入秘闻'), ('秘闻副本', '返回二')), 'explore'),
        explore(),
    ]
    device, handler = run_task('secret', frames, fake_clock)
    assert [name for name, _ in device.actions][:3] == ['page', 'story', 'settlement']
    assert handler.result.details['attacks'] == handler.completed == 1


@pytest.mark.parametrize('flickers', [False, True])
def test_secret_story_resumes_on_clear_frames_and_does_not_press_again_on_a_flicker(fake_clock, flickers):
    from maaplus import DONE, script
    from yys.handlers.dungeon import Hook, Phase
    from yys.handlers.secret import SecretHook, SecretRun
    from yys.steps import Marking

    story = evidence(('secret_story', '秘闻剧情界面'))
    device = FakeDevice([
        Frame('story', story, 'flash' if flickers else 'ready'),
        Frame('flash', after_captures=(1, 'still')),
        Frame('still', story, 'ready'),
        Frame('ready'),
    ], 'story', fake_clock)
    hook = SecretHook(Marking(False, 1), SecretRun(), '')

    @script
    def run(s):
        while (yield from hook.run(s, Phase.START)) is Hook.HANDLED:
            pass
        assert s.tick.image['frame'] == 'ready'
        return DONE

    with App.from_runtime(device) as app:
        app.task('秘闻剧情确认', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert sorted(device.acted) == ([1, 5] if flickers else [1])
    assert device.captures == (7 if flickers else 3)


@pytest.mark.parametrize(('key', 'button_moves'), [
    ('secret', False), ('secret', True), ('hero_experience', False), ('hero_skill', False),
])
def test_dungeon_waits_for_a_stable_return_before_counting_the_next_battle(key, button_moves, fake_clock):
    spec = find_task(key)
    page = evidence((spec.group, spec.challenges[0]), (spec.group, spec.locked[0])) | page_label(key)
    back = '秘闻界面关闭' if key == 'secret' else '退出'
    battle = evidence(('副本组队', '检测在战斗场景'))
    reward = evidence(('结算', 'settlements/' + spec.success[0]))
    frames = [
        Frame('first-page', page, 'first-battle'),
        Frame('first-battle', battle, after_captures=(2, 'first-reward')),
        Frame('first-reward', reward, 'transient-page'),
        Frame('transient-page', page, after_captures=(1, 'reappeared-reward')),
        Frame('reappeared-reward', reward, 'moving' if button_moves else 'second-page'),
        Frame('second-page', page, 'second-battle'),
        Frame('second-battle', battle, after_captures=(2, 'second-reward')),
        Frame('second-reward', reward, 'return'),
        Frame('return', page | evidence((spec.group, back)), 'selection'),
        Frame('selection', evidence((spec.group, '进入秘闻' if key == 'secret' else '鬼兵演武副本'),
                                   (spec.group, '返回二' if key == 'secret' else '退出')), 'explore'),
        explore(),
    ]
    if button_moves:
        target = id(locator(spec.group, spec.challenges[0]))
        frames.append(Frame('moving', page | {target: (80, 20, 30, 40)}, after_captures=(1, 'second-page')))
    device, handler = run_task(key, frames, fake_clock, times=2)

    assert handler.completed == 2
    assert handler.result.details['attacks'] == handler.result.details['challenge_clicks'] == 2
    assert [name for name, _ in device.actions][:5] == [
        'first-page', 'first-reward', 'reappeared-reward', 'second-page', 'second-reward',
    ]
    first, _, cleared, restarted, *_ = sorted(device.acted)
    assert first == 2
    assert restarted - cleared == (3 if button_moves else 2)
    assert device.current == 'explore'


@pytest.mark.parametrize('role,size', [('leader', 2), ('leader', 3), ('member', 2), ('member', 3)])
def test_team_leader_waits_member_never_challenges(role, size, fake_clock):
    settings = Settings()
    settings = replace(settings, team=replace(settings.team, role=role, size=size))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '组队挑战'))
    waiting = {**room, **evidence(('副本组队', '第二队友空位'))}
    frames = [Frame('wait', waiting, after_captures=(4, 'room')),
              Frame('room', room, 'battle', after_captures=(4, 'battle') if role == 'member' else None),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/组队专用结算')), 'return'),
              Frame('return', {**room, **evidence(('副本组队', '返回'))}, 'exit'),
              Frame('exit', evidence(('副本组队', '确认退出'), ('副本组队', '退出组队确定')), 'explore'), explore()]
    device, handler = run_task('team', frames, fake_clock, settings=settings)
    assert handler.completed == 1
    names = [name for name, _ in device.actions]
    if role == 'member':
        assert 'room' not in names and 'wait' not in names
    if role == 'leader' and size == 3:
        assert 'wait' not in names


@pytest.mark.parametrize('room_flickers', [False, True], ids=['ready', 'transition'])
def test_team_leader_confirms_room_after_enabling_buffs(fake_clock, room_flickers):
    from yys.steps import BuffRowsUI, ROWS
    from yys.ui import locator

    defaults = Settings()
    settings = replace(defaults, team=replace(defaults.team, role='leader', buffs=('御魂加成',)))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '组队挑战'))
    buff_entry = evidence(('加成管理', '组队加成'))
    label = {id(locator('加成管理', '御魂加成')): (350, 135, 100, 30)}
    buff_off = {**label, id(BuffRowsUI.OFF_0): ROWS[0][2]}
    buff_on = {**label, id(BuffRowsUI.ON_0): ROWS[0][2]}
    frames = [
        Frame('lobby', room | buff_entry, 'enable-off'),
        Frame('enable-off', buff_off, 'enable-on'),
        Frame('enable-on', buff_on, 'flash' if room_flickers else 'ready'),
        Frame('flash', room, after_captures=(1, 'loading')),
        Frame('loading', after_captures=(3, 'ready')),
        Frame('ready', room, 'battle'),
        Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
        Frame('reward', evidence(('结算', 'settlements/组队专用结算')), 'return'),
        Frame('return', room | buff_entry, 'disable-on'),
        Frame('disable-on', buff_on, 'disable-off'),
        Frame('disable-off', buff_off, 'leave'),
        Frame('leave', room | evidence(('副本组队', '返回')), 'confirm'),
        Frame('confirm', evidence(('副本组队', '确认退出'), ('副本组队', '退出组队确定')), 'explore'),
        explore(),
    ]
    device, handler = run_task('team', frames, fake_clock, settings=settings)
    assert handler.completed == 1
    assert [name for name, _ in device.actions][:4] == ['lobby', 'enable-off', 'enable-on', 'ready']
    _, _, closed_at, challenged_at, *_ = sorted(device.acted)
    # The challenge step also takes a frame to verify that its button is steady.
    assert challenged_at - closed_at == (7 if room_flickers else 3)


def test_digui_select_one_daily_slot_and_settle(fake_clock, monkeypatch):
    monkeypatch.setattr('yys.handlers.digui.challenge_hour', lambda: True)
    from yys.ui.digui import marker
    home = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'))
    hot = {**home, **evidence(('地域鬼王', '热门'), ('地域鬼王', '未选择'), ('digui_filter', '今日挑战栏已展开'),
                            ('digui_hot_list', '热门列表上半')),
           id(marker('challenge', 0, 0)): (900, 240, 50, 40)}
    page = evidence(('地域鬼王', '地鬼挑战按钮'), ('地域鬼王', '地鬼上锁'), ('地域鬼王', '极'), ('地域鬼王', '一级'))
    frames = [Frame('home', home, 'hot'), Frame('hot', hot, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'return'),
              Frame('return', {**page, **evidence(('地域鬼王', '地鬼红叉'))}, 'home_return'),
              Frame('home_return', {**home, **evidence(('地域鬼王', '返回庭院'))}, 'courtyard'),
              Frame('courtyard', evidence(('庭院灯笼', '加成')))]
    device, handler = run_task('digui', frames, fake_clock)
    assert handler.completed == 1
    assert device.current == 'courtyard'


def test_digui_lazy_selection_remembers_later_bounties():
    from maaplus import Tick
    from yys.handlers.digui import Selection
    from yys.ui.digui import marker

    hits = {
        id(marker(kind, 0, index)): (900, 240, 50, 40)
        for kind, indices in (('bounty', (0, 2)), ('challenge', (0, 1, 2)))
        for index in indices
    }
    device = FakeDevice([Frame('hot', hits)], 'hot')
    selection = Selection(extreme=True)
    assert selection.visible(Tick(device, device.screenshot()), 0, True) == 0
    assert selection.bounties == {0, 2}
    assert (1, id(marker('challenge', 0, 2))) not in device.matches
    selection.selected.add(0)
    assert selection.visible(Tick(device, device.screenshot()), 0, False) == 1
    assert all((2, id(marker('bounty', 0, index))) not in device.matches for index in range(3))


@pytest.mark.parametrize('response', ['settled', 'missed', 'flicker'])
def test_digui_checks_which_half_is_visible_before_reading_card_coordinates(fake_clock, response):
    from maaplus import script
    from yys.handlers.digui import Selection
    from yys.ui.digui import marker

    panel = evidence(('digui_filter', '热门'))
    target = id(marker('challenge', 1, 3))
    upper = {**panel, **evidence(('digui_hot_list', '热门列表上半')), target: (1060, 420, 90, 44)}
    lower = {**panel, **evidence(('digui_hot_list', '热门列表下半')), target: (1060, 438, 90, 44)}
    device = FakeDevice([
        Frame('upper', upper, {'settled': 'lower', 'flicker': 'flash'}.get(response)),
        Frame('lower', lower),
        Frame('flash', lower, after_captures=(1, 'upper')),
    ], 'upper', fake_clock)
    selection = Selection(extreme=False)
    selection.selected.update({0, 1, 2})

    @script
    def run(s):
        assert (yield from selection.find(s)) == ((1, 3) if response == 'settled' else None)

    with App.from_runtime(device) as app:
        app.task('地域鬼王热门翻页', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert len(device.actions) == 1
    if response == 'settled':
        assert device.captures == 3 and (3, target) in device.matches
    else:
        assert all(marker_id != target for _, marker_id in device.matches)


def test_digui_without_a_mode_switch_can_prepare_immediately(fake_clock):
    from maaplus import script
    from yys.handlers.digui import difficulty

    page = evidence(('digui_challenge', '地鬼挑战按钮'), ('digui_challenge', '一级'))
    device = FakeDevice([Frame('ready', page)], 'ready', fake_clock)

    @script
    def prepare(session):
        yield from difficulty(session, True)

    with App.from_runtime(device) as app:
        app.task('地域鬼王', prepare).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.captures == 1 and not device.actions


@pytest.mark.parametrize('extreme', [False, True])
@pytest.mark.parametrize('response', ['settled', 'flicker', 'unchanged'])
def test_digui_confirms_a_clicked_mode_switch_before_proceeding(fake_clock, extreme, response):
    from maaplus import script
    from yys.handlers.digui import difficulty

    selected, switch = ('普', '极') if extreme else ('极', '普')
    before = evidence(('digui_challenge', switch), ('digui_challenge', '一级'))
    after = evidence(('digui_challenge', selected), ('digui_challenge', '一级'))
    device = FakeDevice([
        Frame('ready', before, {'settled': 'selected', 'flicker': 'transient'}.get(response)),
        Frame('transient', after, after_captures=(1, 'moving')),
        Frame('moving', before, after_captures=(1, 'selected')),
        Frame('selected', after),
    ], 'ready', fake_clock)

    @script
    def prepare(session):
        yield from difficulty(session, extreme)
        assert session.tick.image['frame'] == 'selected'

    with App.from_runtime(device) as app:
        app.task('地域鬼王', prepare, retries=0).submit()
        if response == 'unchanged':
            with pytest.raises(TaskFailedError, match=f'TimeoutError: 地域鬼王难度切换到「{switch}」后未确认生效'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
            assert device.captures - min(device.acted) == (4 if response == 'flicker' else 2)

    assert len(device.actions) == 1


@pytest.mark.parametrize('flickers', [False, True])
def test_digui_can_leave_slider_early_only_after_two_level_one_frames(fake_clock, flickers):
    from maaplus import script
    from yys.handlers.digui import difficulty

    class IntervalDevice(FakeDevice):
        def screenshot(self):
            started = self.clock[0]
            image = super().screenshot()
            self.clock[0] = started + 0.3
            return image

    higher = evidence(('digui_challenge', '极'), ('digui_challenge', '滑块'))
    selected = evidence(('digui_challenge', '极'), ('digui_challenge', '一级'))
    device = IntervalDevice([
        Frame('higher', higher, 'transient' if flickers else 'selected'),
        Frame('transient', selected, after_captures=(1, 'still_moving')),
        Frame('still_moving', higher, after_captures=(1, 'selected')),
        Frame('selected', selected),
    ], 'higher', fake_clock)

    @script
    def prepare(session):
        yield from difficulty(session, False)
        assert session.tick.image['frame'] == 'selected'

    with App.from_runtime(device) as app:
        app.task('地域鬼王一级', prepare).submit()
        app.run(interval=0, raise_on_failure=True)

    assert len(device.acted) == 1
    assert device.captures - min(device.acted) == (3 if flickers else 2)


@pytest.mark.parametrize('pause_on,resume_at', [
    ('list', 'exploration'), ('card', 'exploration'), ('card', 'ready'), ('card', 'disconnected'),
])
def test_digui_recovers_before_attack_without_losing_the_selected_card(
        fake_clock, monkeypatch, pause_on, resume_at):
    from yys.ui.digui import marker
    monkeypatch.setattr('yys.handlers.digui.challenge_hour', lambda: True)
    settings = Settings()
    settings = replace(settings, digui=replace(settings.digui, wait_timeout_ms=12_000),
                       guards=replace(settings.guards, maintenance_check=False))
    home = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'))
    slots = home | evidence(('地域鬼王', '未选择'), ('digui_filter', '今日挑战栏已展开'))
    hot = slots | evidence(('地域鬼王', '热门'), ('digui_hot_list', '热门列表上半'))
    hot[id(marker('challenge', 0, 0))] = (900, 240, 50, 40)
    page = evidence(('地域鬼王', '地鬼挑战按钮'), ('地域鬼王', '地鬼上锁'), ('地域鬼王', '一级'))
    frames = [
        Frame('start', home, 'slots' if pause_on == 'list' else 'first_list'),
        Frame('slots', slots, 'network'), Frame('first_list', hot, 'partial_detail'),
        # 14:53:13: the difficulty slider was loaded but the boss and challenge drum were missing.
        Frame('partial_detail', evidence(('地域鬼王', '一级')), after_captures=(8, 'network')),
        Frame('network', evidence(('监听游戏异常', '正在连接')), after_captures=(70, 'loading')),
        Frame('loading', after_captures=(5, resume_at)),
        Frame('disconnected', evidence(('监听游戏异常', '断开游戏服务器')), 'relogin_home'),
        Frame('relogin_home', evidence(('庭院灯笼', '加成'), ('庭院灯笼', '庭院灯笼')), 'exploration'),
        Frame('exploration', evidence(('加成管理', '探索主界面加成'), ('地域鬼王', '地鬼入口')), 'hub'),
        Frame('hub', home, 'restored_list'), Frame('restored_list', hot, 'ready'),
        Frame('ready', page, 'battle'),
        Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
        Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'return'),
        Frame('return', page | evidence(('地域鬼王', '地鬼红叉')), 'home_return'),
        Frame('home_return', home | evidence(('地域鬼王', '返回庭院')), 'courtyard'),
        Frame('courtyard', evidence(('庭院灯笼', '加成'))),
    ]
    device, handler = run_task('digui', frames, fake_clock, settings=settings)
    action_frames = [name for name, _ in device.actions]
    assert handler.completed == handler.last_run.attacks == action_frames.count('ready') == 1
    assert handler.last_run.selection.selected == {0} and not handler.last_run.selection.rejected
    assert action_frames.count('restored_list') == action_frames.count('exploration') == int(resume_at != 'ready')
    assert not {'partial_detail', 'network', 'loading'}.intersection(action_frames)


def test_digui_verifies_its_named_soul_preset_and_challenge_page_before_fighting(fake_clock, monkeypatch):
    from yys.ui import locator
    from yys.ui.digui import marker
    monkeypatch.setattr('yys.handlers.digui.challenge_hour', lambda: True)
    settings = Settings()
    settings = replace(settings, digui=replace(settings.digui, preset_enabled=True, preset='日常/【地鬼】/【悬赏】'))
    home = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'))
    hot = home | evidence(('地域鬼王', '热门'), ('地域鬼王', '未选择'), ('digui_filter', '今日挑战栏已展开'),
                          ('digui_hot_list', '热门列表上半'))
    hot[id(marker('challenge', 0, 0))] = (900, 240, 50, 40)
    page = evidence(('地域鬼王', '地鬼挑战按钮'), ('地域鬼王', '地鬼上锁'), ('地域鬼王', '一级'))
    ready = page | evidence(('digui_challenge', '地鬼预设'))
    picker = ready | evidence(('preset', '预设滑块'), ('preset', '地鬼预设滑块'), ('preset', '地鬼出战'))
    picker.update({
        id(locator('preset', '地鬼预设组名')): {'box': (630, 261, 72, 34), 'text': '【日常】'},
        id(locator('preset', '地鬼预设队名')): {'box': (799, 349, 154, 24), 'text': '【地鬼】／【悬赏】'},
        id(locator('preset', '地鬼选中小组边框')): (612, 261, 25, 25),
        id(locator('preset', '地鬼选中队伍边框')): (734, 340, 17, 26),
        id(locator('preset', '地鬼御魂快捷更换')): (1072, 350, 29, 29),
    })
    frames = [Frame('home', home, 'hot'), Frame('hot', hot, 'foreign_badge'),
              Frame('foreign_badge', page | evidence(('预设阵容', '御灵预设')), after_captures=(4, 'entry')),
              Frame('entry', ready, 'picker'), Frame('picker', picker, 'receipt'),
              Frame('receipt', picker | evidence(('preset', '预设御魂已使用')), 'deployed'),
              Frame('deployed', evidence(('preset', '预设出战成功')), after_captures=(3, 'foreign_return')),
              Frame('foreign_return', page, after_captures=(4, 'ready')), Frame('ready', ready, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'return'),
              Frame('return', ready | evidence(('地域鬼王', '地鬼红叉')), 'home_return'),
              Frame('home_return', home | evidence(('地域鬼王', '返回庭院')), 'courtyard'),
              Frame('courtyard', evidence(('庭院灯笼', '加成')))]
    device, handler = run_task('digui', frames, fake_clock, settings=settings)
    assert handler.completed == handler.last_run.attacks == 1 and handler.last_run.preset_done
    relevant = [(name, area) for name, area in device.actions if name in
                ('foreign_badge', 'entry', 'picker', 'receipt', 'deployed', 'foreign_return', 'ready')]
    assert [name for name, _ in relevant] == ['entry', 'picker', 'receipt', 'ready']
    assert relevant[1][1] == (1072, 350, 29, 29)


def qiling_count(index, text):
    from yys.ui.ocr import OCR
    return {id(getattr(OCR, f'qiling_count_{index}')): {'box': (10, 20, 30, 40), 'text': text}}


@pytest.mark.parametrize('captured, receipt_stays', [(True, False), (True, True), (False, False)],
                         ids=['captured', 'dismiss-retry', 'unconfirmed'])
def test_qiling_found_target_opens_contract_and_counts_only_confirmed_capture(fake_clock, captured, receipt_stays):
    # Default target 镇墓兽 (平安京 index 0) already found: ×1 on the new map.
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False, times=1))
    selection = {**live('qiling_title'), **qiling_count(0, '×1')}
    page = evidence(('契灵', '契灵上锁'), ('契灵', '挑战'))
    captured_receipt = evidence(('契灵', '捕获成功_图色'))
    reward = evidence(('结算', 'settlements/契灵达摩结算'))
    frames = [Frame('unknown_count', live('qiling_title', 'qiling_search'), after_captures=(4, 'selection')),
              Frame('selection', selection, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')),
                    after_captures=(3, 'capture' if captured else 'reward')),
              Frame('capture', captured_receipt, 'missed-dismissal' if receipt_stays else 'reward'),
              Frame('missed-dismissal', captured_receipt | reward, 'reward'),
              Frame('reward', reward, 'return'),
              Frame('return', {**page, **evidence(('契灵', '契灵返回'))}, 'selection_return'),
              Frame('selection_return', {**selection, **evidence(('契灵', '契灵返回'))}, 'explore'), explore()]
    status = Status.COMPLETED if captured else Status.FAILED
    device, handler = run_task('qiling', frames, fake_clock, settings=settings, status=status)
    assert handler.completed == int(captured)
    assert handler.result.details['searches'] == 0
    clicked = {name: tick for (name, _), tick in zip(device.actions, sorted(device.acted), strict=True)}
    assert 'unknown_count' not in clicked
    if captured:
        actions = dict(device.actions)
        assert actions['capture'] == (41, 533, 516, 170)
        if receipt_stays:
            assert clicked['missed-dismissal'] - clicked['capture'] == 2
            assert actions['missed-dismissal'] == (41, 533, 516, 170)
        final_dismissal = 'missed-dismissal' if receipt_stays else 'capture'
        assert clicked['reward'] - clicked[final_dismissal] == 1
    else:
        assert 'capture' not in clicked
        assert '未确认捕获成功' in handler.result.reason


@pytest.mark.parametrize('searches, interruption, search_frames', [
    (1, '', 2), (12, '', 2), (2, 'moving', 3), (2, 'network', 4),
], ids=['single-search', 'repeated-searches', 'moving-search-button', 'network-resume'])
def test_qiling_unfound_target_searches_then_contracts(fake_clock, searches, interruption, search_frames):
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False, times=1))
    empty = live('qiling_title', 'qiling_search') | evidence(('qiling_map', 'qiling_empty_0'))
    found = {**live('qiling_title', 'qiling_search'), **qiling_count(0, 'x1')}
    page = evidence(('契灵', '契灵上锁'), ('契灵', '挑战'))
    frames = []
    for i in range(searches):
        map_frame = f'empty{i}'
        if interruption == 'moving' and i == 1:
            moving_map = {**empty, id(locator('qiling_map', 'qiling_search')): (40, 20, 30, 40)}
            frames.append(Frame(map_frame, moving_map, after_captures=(1, 'steady')))
            map_frame = 'steady'
        elif interruption == 'network' and i == 1:
            frames.append(Frame(map_frame, empty, after_captures=(1, 'connecting')))
            frames.append(Frame('connecting', evidence(('监听游戏异常', '正在连接')), after_captures=(1, 'steady')))
            map_frame = 'steady'
        frames.extend([
            Frame(map_frame, empty, f'search_battle{i}'),
            Frame(f'search_battle{i}', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, f'search_win{i}')),
            Frame(f'search_win{i}', evidence(('结算', 'settlements/通用胜利结算')),
                  f'empty{i + 1}' if i + 1 < searches else 'found'),
        ])
    frames += [
              Frame('found', found, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'capture')),
              Frame('capture', evidence(('契灵', '捕获成功_图色')), 'reward'),
              Frame('reward', evidence(('结算', 'settlements/契灵达摩结算')), 'return'),
              Frame('return', {**page, **evidence(('契灵', '契灵返回'))}, 'back'),
              Frame('back', {**found, **evidence(('契灵', '契灵返回'))}, 'explore'), explore()]
    device, handler = run_task('qiling', frames, fake_clock, settings=settings)
    assert handler.completed == 1
    assert handler.result.details['searches'] == searches
    assert handler.result.details['attacks'] == searches + 1
    clicked = {name: tick for (name, _), tick in zip(device.actions, sorted(device.acted), strict=True)}
    for i in range(1, searches):
        map_frame = 'steady' if interruption else f'empty{i}'
        assert clicked[map_frame] - clicked[f'search_win{i - 1}'] == search_frames


def test_qiling_uses_the_investigation_preset_for_search_and_its_own_for_contract(fake_clock, monkeypatch):
    from maaplus import CONTINUE
    from yys.handlers import qiling
    from yys.steps import CONTRACT_PRESET_ENTRY, INVESTIGATION_PRESET_ENTRY

    defaults = Settings()
    settings = replace(defaults,
        qiling=replace(defaults.qiling, auto_summon=False, times=1, preset_enabled=True, preset='契灵/结契队'),
        investigation=replace(defaults.investigation, preset_enabled=True, preset='契灵/探查'))
    equipped = []

    def apply(s, name, *, entry=None):
        equipped.append((s.tick.image['frame'], name, entry))
        yield CONTINUE

    monkeypatch.setattr(qiling, 'apply', apply)
    empty = live('qiling_title', 'qiling_search') | evidence(('qiling_map', 'qiling_empty_0'), ('探查', '探查上锁'))
    found = live('qiling_title', 'qiling_search') | qiling_count(0, '×1')
    contract = evidence(('契灵', '契灵上锁'), ('契灵', '挑战'))
    battle = evidence(('副本组队', '检测在战斗场景'))
    frames = [Frame('map', empty, 'search_battle'),
              Frame('search_battle', battle, after_captures=(2, 'search_reward')),
              Frame('search_reward', evidence(('结算', 'settlements/探查结算')), 'found'),
              Frame('found', found, 'contract'), Frame('contract', contract, 'contract_battle'),
              Frame('contract_battle', battle, after_captures=(2, 'capture')),
              Frame('capture', evidence(('契灵', '捕获成功_图色')), 'contract_reward'),
              Frame('contract_reward', evidence(('结算', 'settlements/契灵达摩结算')), 'return'),
              Frame('return', contract | evidence(('契灵', '契灵返回')), 'back'),
              Frame('back', found | evidence(('契灵', '契灵返回')), 'explore'), explore()]
    _, handler = run_task('qiling', frames, fake_clock, settings=settings)
    assert equipped == [('map', '契灵/探查', INVESTIGATION_PRESET_ENTRY),
                        ('contract', '契灵/结契队', CONTRACT_PRESET_ENTRY)]
    assert handler.completed == handler.result.details['searches'] == 1


def test_parse_qiling_count_and_map_action():
    from yys.decisions import QilingMapAction, parse_qiling_count, qiling_map_action
    assert [parse_qiling_count(text) for text in ('x1', '×1', 'X12', ' x 3 ')] == [1, 1, 12, 3]
    assert [parse_qiling_count(text) for text in ('+', 'X', '十', 'Tk', 'f', '', None)] == [0] * 7
    assert qiling_map_action(1) is QilingMapAction.CONTRACT
    assert qiling_map_action(0) is QilingMapAction.SEARCH


@pytest.mark.parametrize('stock_visible', [True, False])
def test_qiling_leaves_fivefold_search_when_cards_run_out(fake_clock, stock_visible):
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False))
    title = live('qiling_title', 'qiling_search')
    map_markers = title | evidence(('qiling_map', 'qiling_empty_0'), ('契灵', '契灵返回'))
    markers = map_markers | evidence(('qiling_map', '五倍已选'))
    if stock_visible:
        markers.update(evidence(('qiling_map', '强力探查符为零')))
    frames = [
        Frame('map', markers, 'explore' if stock_visible else 'prompt'),
        Frame('prompt', title | evidence(('qiling_map', '强力探查符标题')), 'return'),
        Frame('return', map_markers, 'explore'), explore(),
    ]
    device, handler = run_task('qiling', frames, fake_clock, settings=settings, status=Status.SKIPPED)
    assert handler.result.details['attacks'] == handler.result.details['searches'] == 0
    assert '强力探查符已用完' in handler.result.reason
    assert [frame for frame, _ in device.actions] == (['map'] if stock_visible else ['map', 'prompt', 'return'])
    if not stock_visible:
        assert device.actions[1][1] == (940, 345, 80, 80)


@pytest.mark.parametrize('key,group,entry', [('secret', '秘闻副本', '秘闻副本入口'),
                                          ('hero_experience', '英杰经验本', '英杰试炼入口'),
                                          ('hero_skill', '英杰技能本', '英杰试炼入口')])
def test_entry_routes_from_explore(key, group, entry, fake_clock):
    spec = find_task(key)
    page = {**evidence((group, spec.locked[0]), (group, spec.challenges[0])), **page_label(key)}
    middle = '进入秘闻' if key == 'secret' else '鬼兵演武副本'
    frames = [Frame('explore', evidence(('加成管理', '探索主界面加成'), (group, entry)), 'select'),
              Frame('select', evidence((group, middle), (group, '选择秘闻' if key == 'secret' else middle)), 'selected'),
              Frame('selected', evidence((group, middle)), 'page') if key == 'secret' else Frame('selected', page, 'battle'),
              Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/' + spec.success[0])), 'return'),
              Frame('return', {**page, **evidence((group, '秘闻界面关闭' if key == 'secret' else '退出'))}, 'back'),
              Frame('back', evidence((group, middle), (group, '返回二' if key == 'secret' else '退出')), 'done'),
              Frame('done', evidence(('加成管理', '探索主界面加成')))]
    device, _ = run_task(key, frames, fake_clock)
    assert device.current == 'done'
