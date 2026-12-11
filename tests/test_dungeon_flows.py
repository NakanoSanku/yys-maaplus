"""Real App + graph + guards, scripted semantic frames, no device connections."""
from dataclasses import replace
import pytest
from maaplus import App, DONE, TaskFailedError, TaskStatus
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


@pytest.mark.parametrize('starts_at_limit', [False, True])
def test_hero_skill_cap_checks_current_stage_before_preparing_and_after_a_win(starts_at_limit, fake_clock):
    from yys.handlers.hero_skill import stage_number_at
    from yys.ui.screens.hero.hero_skill_challenge import HeroSkillChallengeUI

    defaults = Settings()
    settings = replace(defaults, hero_skill=replace(defaults.hero_skill, stage_limit=3,
                                                    preset_enabled=not starts_at_limit))
    spec = find_task('hero_skill')
    page = evidence((spec.group, '挑战'), (spec.group, '秘境上锁'), (spec.group, '退出')) | page_label(spec.key)
    page[id(HeroSkillChallengeUI.当前关卡边框)] = (1148, 431, 17, 27)

    def progress(number):
        return page | {id(stage_number_at(431)): {'text': str(number)}}

    frames = [
        Frame('allowed', progress(3), 'battle'),
        Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
        Frame('reward', evidence(('结算', 'settlements/梦虚秘境结算')), 'above'),
        Frame('above', progress(4), 'selection'),
        Frame('selection', evidence((spec.group, '鬼兵演武副本'), (spec.group, '退出')), 'explore'),
        explore(),
    ]
    device, handler = run_task(spec.key, frames, fake_clock, settings=settings, times=2,
                               initial='allowed' if starts_at_limit else 'above',
                               status=Status.COMPLETED if starts_at_limit else Status.SKIPPED)
    assert handler.result.details['attacks'] == handler.completed == int(starts_at_limit)
    assert handler.result.reason == '当前第 4 关，已超过设定的最高第 3 关'
    assert handler.last_run.confirmed_challenge == ({'stage': 3} if starts_at_limit else None)
    assert [name for name, _ in device.actions] == (
        ['allowed', 'reward', 'above', 'selection'] if starts_at_limit else ['above', 'selection'])


@pytest.mark.parametrize('prompt', ['exact', 'unrecognized', 'changed_cost'])
def test_hero_experience_fivefold_confirms_only_the_observed_jade_prompt(prompt, fake_clock):
    from maaplus import DONE, script
    from yys.handlers.hero_experience import select_experience_mode

    cost = evidence(('hero_experience_cost', '确定'))
    if prompt != 'unrecognized':
        cost |= evidence(('hero_experience_cost', '消耗五勾玉'))
    if prompt == 'exact':
        cost |= evidence(('hero_experience_cost', '五勾玉文字'))
    frames = [Frame('normal', evidence(('hero_experience_challenge', '五倍未选')), 'opening'),
              Frame('opening', after_captures=(2, 'prompt')),
              Frame('prompt', cost, 'enabled'),
              Frame('enabled', evidence(('hero_experience_challenge', '五倍已选')))]
    device = FakeDevice(frames, 'normal', fake_clock)

    @script
    def run(s):
        assert (yield from select_experience_mode(s, 'fivefold', 2500)) == 'fivefold'
        return DONE

    with App.from_runtime(device) as app:
        app.task('英杰五倍开关', run, retries=0).submit()
        if prompt == 'exact':
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='未确认.*五倍'):
                app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == (['normal', 'prompt'] if prompt == 'exact' else ['normal'])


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



@pytest.mark.parametrize('key', ['secret', 'hero_experience', 'hero_skill'])
def test_dungeon_custom_entry_timeout_stops_after_one_click(fake_clock, key):
    spec = find_task(key)
    settings = Settings()
    settings = replace(settings, **{key: replace(getattr(settings, key), start_wait_seconds=5)})
    page = evidence((spec.group, spec.challenges[0]), (spec.group, spec.locked[0])) | page_label(key)
    device, handler = run_task(key, [Frame('page', page)], fake_clock, settings=settings, status=Status.FAILED)

    assert [name for name, _ in device.actions] == ['page']
    assert handler.result.reason == '点击挑战后 5 秒内未确认入战'
    assert handler.result.details == {'completed': 0, 'attacks': 0, 'challenge_clicks': 1, 'target': 1}
    assert handler.current_phase is None


@pytest.mark.parametrize('response', ['prepare', 'combat', 'settlement', 'missing'])
def test_secret_reads_the_first_frame_past_the_entry_deadline(fake_clock, response):
    settings = Settings()
    settings = replace(settings, secret=replace(settings.secret, start_wait_seconds=5))
    page = secret_numbered_page('荒川之怒') | evidence(('秘闻副本', '秘闻上锁'))
    frames = [
        Frame('page', page, 'waiting'),
        Frame('waiting', page, after_captures=(10, response) if response != 'missing' else None),
        Frame('prepare', evidence(('准备', '准备')), 'combat'),
        Frame('combat', evidence(('battle', '准备_检测在战斗场景')), after_captures=(2, 'settlement')),
        Frame('settlement', evidence(('结算', 'settlements/竞速结算')), 'return'),
        Frame('return', page | evidence(('秘闻副本', '秘闻界面关闭')), 'selection'),
        Frame('selection', evidence(('秘闻副本', '进入秘闻'), ('秘闻副本', '返回二')), 'explore'),
        explore(),
    ]
    expected = int(response != 'missing')
    device, handler = run_task('secret', frames, fake_clock, settings=settings,
                               status=Status.COMPLETED if expected else Status.FAILED)

    assert handler.completed == handler.result.details['attacks'] == expected
    assert handler.result.details['challenge_clicks'] == 1
    assert handler.last_run.confirmed_challenge == ({'dungeon': '荒川之怒', 'floor': 1} if expected else None)
    if not expected:
        assert [name for name, _ in device.actions] == ['page']


@pytest.mark.parametrize('returns', [False, True])
def test_hero_confirmation_restarts_the_entry_timer_and_is_submitted_once(fake_clock, returns):
    spec = find_task('hero_experience')
    settings = Settings()
    settings = replace(settings, hero_experience=replace(settings.hero_experience, start_wait_seconds=5))
    page = evidence((spec.group, spec.challenges[0]), (spec.group, spec.locked[0])) | page_label(spec.key)
    frames = [
        Frame('page', page, 'loading-reminder'),
        Frame('loading-reminder', after_captures=(9, 'confirmation')),
        Frame('confirmation', evidence((spec.group, '开始挑战')), 'starting' if returns else None),
        Frame('starting', after_captures=(10, 'settlement')),
        Frame('settlement', evidence(('结算', 'settlements/' + spec.success[0])), 'return'),
        Frame('return', page | evidence((spec.group, '退出')), 'selection'),
        Frame('selection', evidence((spec.group, '鬼兵演武副本'), (spec.group, '退出')), 'explore'),
        explore(),
    ]
    device, handler = run_task(spec.key, frames, fake_clock, settings=settings,
                               status=Status.COMPLETED if returns else Status.FAILED)
    actions = [name for name, _ in device.actions]
    assert actions[:2] == ['page', 'confirmation']
    assert actions.count('confirmation') == 1 and handler.result.details['challenge_clicks'] == 1
    assert handler.completed == int(returns)
    assert handler.last_run.confirmed_challenge == ({'experience_mode': 'normal'} if returns else None)
    if not returns:
        assert actions == ['page', 'confirmation']
        assert handler.result.reason == '点击挑战后 5 秒内未确认入战'


def test_entry_timeout_keeps_the_previous_confirmed_round(fake_clock):
    settings = Settings()
    settings = replace(settings, secret=replace(settings.secret, start_wait_seconds=5))
    page = secret_numbered_page('荒川之怒') | evidence(('秘闻副本', '秘闻上锁'))
    second = page | {id(locator('secret_challenge', '层标题')): {'box': (191, 125, 107, 31), 'text': '贰·回潮'}}
    frames = [
        Frame('first', page, 'first-battle'),
        Frame('first-battle', evidence(('battle', '准备_检测在战斗场景')), after_captures=(1, 'reward')),
        Frame('reward', evidence(('结算', 'settlements/竞速结算')), 'second'),
        Frame('second', second),
    ]
    device, handler = run_task('secret', frames, fake_clock, settings=settings, status=Status.FAILED, times=2)

    assert [name for name, _ in device.actions] == ['first', 'reward', 'second']
    assert handler.result.details == {'completed': 1, 'attacks': 1, 'challenge_clicks': 2, 'target': 2}
    assert handler.result.reason == '点击挑战后 5 秒内未确认入战'
    assert handler.last_run.confirmed_challenge == {'dungeon': '荒川之怒', 'floor': 1}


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


def secret_numbered_page(title, *, selected_y=127, locked=False):
    return evidence(('secret_challenge', '秘闻挑战'), ('secret_challenge', '秘闻界面关闭')) | {
        id(locator('secret_challenge', '普通副本标题')): {'box': (560, 60, 146, 38), 'text': title},
        id(locator('secret_challenge', '层标题')): {'box': (191, 125, 107, 31), 'text': '壹·伏息'},
        id(locator('secret_challenge', '选中层底色')): (303, selected_y + 27, 18, 94),
        id(locator('secret_challenge', '层未解锁')): (195, 185, 84, 33) if locked else None,
    }


@pytest.mark.parametrize('has_lock', [False, True])
@pytest.mark.parametrize('preset', ['秘闻/山兔待测试', '8-3'])
def test_secret_preset_verifies_each_unlocked_preparation(fake_clock, monkeypatch, has_lock, preset):
    from maaplus import CONTINUE
    from yys.handlers import secret

    name = '荒川之怒'
    resolved = secret.RosterPreset(preset, '秘闻', '山兔待测试', 3 if preset == '8-3' else None)
    defaults = Settings()
    settings = replace(defaults, secret=replace(defaults.secret, dungeon=name, floor=1,
                                                preset_enabled=True, preset=preset, start_wait_seconds=5))
    challenge = secret_numbered_page(name) | evidence(('secret_challenge', '秘闻式神录'))
    locked = evidence(('secret_challenge', '秘闻上锁'))
    unlocked = evidence(('secret_challenge', '秘闻解锁')) if has_lock else {}
    lamp = evidence(('preset', '备战预设灯笼'))
    drum = evidence(('准备', '准备'))
    battle = evidence(('副本组队', '检测在战斗场景'))
    reward = evidence(('结算', 'settlements/通用达摩奖励'))
    selection = evidence(('secret_selection', '进入秘闻'), ('秘闻副本', '返回二'))
    confirmations = []

    def equip(s, value, timeout):
        assert timeout == settings.secret.wait_timeout_ms
        assert value == preset and s.tick.match(locator('secret_challenge', '秘闻式神录'))
        yield from ()
        return resolved

    def deploy(s, value, timeout):
        assert timeout == settings.secret.wait_timeout_ms
        assert value == resolved and s.tick.match(locator('preset', '备战预设灯笼'))
        confirmations.append(s.tick.state['battle_attacks'])
        assert s.tick.click_area((61, 650, 5, 5))
        yield CONTINUE

    monkeypatch.setattr(secret, 'equip_roster_preset', equip)
    monkeypatch.setattr(secret, 'deploy_ready_preset', deploy)
    frames = [
        Frame('initially-locked', challenge | locked, 'first'),
        Frame('first', challenge | unlocked, 'prep-one'),
        Frame('prep-one', lamp | drum, 'confirmed-one'), Frame('confirmed-one', drum, 'battle-one'),
        Frame('battle-one', battle, after_captures=(2, 'reward-one')),
        Frame('reward-one', reward, 'second'),
        Frame('second', challenge | unlocked, 'second-locked' if has_lock else 'prep-two'),
        Frame('second-locked', challenge | locked, 'battle-two'),
        Frame('prep-two', lamp | drum, 'confirmed-two'), Frame('confirmed-two', drum, 'battle-two'),
        Frame('battle-two', battle, after_captures=(2, 'reward-two')),
        Frame('reward-two', reward, 'return'),
        Frame('return', challenge | (locked if has_lock else {}), 'back-to-list'),
        Frame('back-to-list', selection, 'explore'), explore(),
    ]

    device, handler = run_task('secret', frames, fake_clock, settings=settings, times=2,
                               initial='initially-locked' if has_lock else 'first')
    assert handler.completed == handler.result.details['attacks'] == 2
    assert confirmations == ([0] if has_lock else [0, 1])
    assert handler.last_run.confirmed_challenge == {'dungeon': name, 'floor': 1, 'team_preset': '秘闻/山兔待测试'}
    assert device.current == 'explore'


@pytest.mark.parametrize('cut_in', [False, True])
def test_secret_switches_dungeons_and_reselects_the_fixed_floor_after_victory(fake_clock, cut_in):
    defaults = Settings()
    name = '花赠我心人'
    settings = replace(defaults, secret=replace(defaults.secret, dungeon=name, floor=1))
    title_box = (293, 285, 137, 31)
    selection = evidence(('secret_selection', '进入秘闻'), ('秘闻副本', '返回二')) | {
        id(locator('secret_selection', '副本名称')): {'box': title_box, 'text': name},
    }
    active = {id(locator('secret_selection', '选中副本右上角')): (436, 270, 27, 22)}
    page = secret_numbered_page(name)
    ready = evidence(('副本组队', '检测在战斗场景'))
    reward = evidence(('结算', 'settlements/通用达摩奖励'))
    frames = [Frame('wrong', secret_numbered_page('棺中奇梦'), 'list'),
              Frame('list', selection, 'selected'), Frame('selected', selection | active, 'right'),
              Frame('right', page, 'battle-one'), Frame('battle-one', ready, after_captures=(2, 'reward-one')),
              Frame('reward-one', reward, 'next-floor'),
              Frame('next-floor', secret_numbered_page(name, selected_y=270), 'chosen-again'),
              Frame('chosen-again', page, 'battle-two'), Frame('battle-two', ready, after_captures=(2, 'reward-two')),
              Frame('reward-two', reward, 'return'), Frame('return', page, 'back-to-list'),
              Frame('back-to-list', selection, 'explore'), explore()]

    if cut_in:
        frames.append(Frame('from-guild', explore().hits | evidence(('秘闻副本', '秘闻副本入口')), 'list'))
    settings = replace(settings, secret=replace(settings.secret, times=2, prepare_stable_ms=0))
    device = FakeDevice(frames, 'wrong', fake_clock)
    original_click = device.click_area
    handoffs = []
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)['secret']

        def guild(_tick):
            handoffs.append((device.current, handler.last_run.completed))
            device.current = 'from-guild'
            device.frames['selected'].next_click = 'next-floor'
            return DONE

        interrupt = app.task('定时插队测试', guild, priority=50)

        def click_area(box, **kwargs):
            if cut_in and device.current == 'right':
                interrupt.submit()
            return original_click(box, **kwargs)

        device.click_area = click_area
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handoffs == ([('next-floor', 1)] if cut_in else [])

    assert handler.completed == handler.result.details['attacks'] == 2
    actions = dict(device.actions)
    assert actions['list'] == title_box
    assert actions['next-floor'] == (191, 125, 107, 31)
    assert actions['right'] == actions['chosen-again']


def test_secret_does_not_press_challenge_when_requested_floor_is_locked(fake_clock):
    from maaplus import script
    from yys.handlers.secret import select_floor

    page = secret_numbered_page('花赠我心人', selected_y=270, locked=True)
    device = FakeDevice([Frame('locked', page)], 'locked', fake_clock)

    @script
    def choose(s):
        yield from select_floor(s, 1, 3000)

    with App.from_runtime(device) as app:
        app.task('秘闻锁层', choose, retries=0).submit()
        with pytest.raises(TaskFailedError, match='秘闻第 1 层尚未解锁'):
            app.run(interval=0, raise_on_failure=True)

    assert not device.actions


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
    hook = SecretHook(Marking(False, 1), SecretRun())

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
    assert restarted - cleared == (4 if key == 'secret' else 3 if button_moves else 2)
    assert device.current == 'explore'


@pytest.mark.parametrize('role,size', [('leader', 2), ('leader', 3), ('member', 2), ('member', 3)])
def test_team_leader_waits_member_never_challenges(role, size, fake_clock):
    settings = Settings()
    settings = replace(settings, team=replace(settings.team, role=role, size=size))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '组队挑战'), ('team_room', '仅邀请'))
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


def test_team_member_leaves_if_room_becomes_public_while_waiting(fake_clock):
    from yys.handlers.team import INVITE_ONLY_REQUIRED

    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '返回'))
    private = room | evidence(('team_room', '仅邀请'))
    frames = [
        Frame('private', private, after_captures=(4, 'public')),
        Frame('public', room, 'exit', after_captures=(3, 'prepare')),
        Frame('prepare', evidence(('准备', '准备')), 'reward'),
        Frame('reward', evidence(('结算', 'settlements/组队专用结算')), 'explore'),
        Frame('exit', evidence(('副本组队', '确认退出'), ('副本组队', '退出组队确定')), 'explore'),
        explore(),
    ]
    device, handler = run_task('team', frames, fake_clock, status=Status.FAILED)
    assert handler.result.reason == INVITE_ONLY_REQUIRED
    assert handler.result.details == {'completed': 0, 'attacks': 0, 'target': 1}
    assert [name for name, _ in device.actions] == ['public', 'exit']
    assert device.current == 'explore'


def test_team_defeat_with_statistics_icon_is_not_counted_as_a_win(fake_clock):
    defaults = Settings()
    settings = replace(defaults, team=replace(defaults.team, role='leader'))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '组队挑战'), ('team_room', '仅邀请'))
    defeat = evidence(('结算', 'settlements/组队专用结算'), ('team_result', '战败标题'))
    frames = [Frame('room', room, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'defeat')),
              Frame('defeat', defeat, 'explore'), explore()]
    device, handler = run_task('team', frames, fake_clock, settings=settings, status=Status.FAILED)
    assert handler.result.details == {'completed': 0, 'attacks': 1, 'target': 1}
    assert handler.result.reason == '组队战败'
    assert [name for name, _ in device.actions] == ['room', 'defeat']


@pytest.mark.parametrize('room_flickers', [False, True], ids=['ready', 'transition'])
def test_team_leader_confirms_room_after_enabling_buffs(fake_clock, room_flickers):
    from yys.steps import BuffRowsUI, ROWS
    from yys.ui import locator

    defaults = Settings()
    settings = replace(defaults, team=replace(defaults.team, role='leader', buffs=('御魂加成',)))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '组队挑战'), ('team_room', '仅邀请'))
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


def digui_level(level):
    from yys.handlers.digui import level_x

    thumb = id(locator('digui_challenge', '滑块'))
    ocr = id(locator('digui_challenge', '难度等级'))
    markers = {thumb: (level_x(level) - 11, 273, 22, 22), ocr: {'box': (319, 188, 54, 44), 'text': str(level)}}
    return markers | (evidence(('digui_challenge', '一级')) if level == 1 else {})


def digui_slot_strip(remaining, locked=False):
    items = evidence(('digui_filter', '今日挑战栏已展开'))
    if locked:
        items.update(evidence(('digui_filter', '第三位需一万声望')))
    if remaining:
        available_slots = 2 if locked else 3
        positions = [(173 + 109 * index, 398, 55, 20)
                     for index in range(available_slots - remaining, available_slots)]
        items[id(locator('digui_filter', '未选择'))] = {
            'box': positions[0], 'results': [{'box': box} for box in positions],
        }
    return items


@pytest.mark.parametrize('hot_rank', [0, 2])
def test_digui_select_one_daily_slot_and_settle(fake_clock, monkeypatch, hot_rank):
    monkeypatch.setattr('yys.handlers.digui.challenge_hour', lambda: True)
    from yys.ui.digui import marker

    settings = Settings()
    settings = replace(settings, digui=replace(settings.digui, hot_rank=hot_rank, start_wait_seconds=5 if hot_rank else 0))
    home = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'))
    hot = {**home, **digui_slot_strip(2 if hot_rank else 1),
           **evidence(('地域鬼王', '热门'), ('digui_hot_list', '热门列表上半')),
           id(marker('challenge', 0, 0)): (900, 240, 50, 40),
           id(marker('challenge', 0, 1)): (900, 394, 50, 40)}
    page = digui_level(1) | evidence(('地域鬼王', '地鬼挑战按钮'), ('地域鬼王', '地鬼上锁'), ('地域鬼王', '极'))
    page[id(locator('digui_challenge', '地点标题'))] = {'text': '丹霞山！'}
    frames = [Frame('home', home, 'hot'), Frame('hot', hot, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'return'),
              Frame('return', {**page, **evidence(('地域鬼王', '地鬼红叉'))}, 'home_return'),
              Frame('home_return', home | digui_slot_strip(int(bool(hot_rank)))
                    | evidence(('地域鬼王', '返回庭院')), 'courtyard'),
              Frame('courtyard', evidence(('庭院灯笼', '加成')))]
    device, handler = run_task('digui', frames, fake_clock, settings=settings, times=3)
    assert handler.completed == handler.result.details['target'] == 1
    assert handler.result.details['remaining'] == int(bool(hot_rank))
    assert ('hot', (900, 394 if hot_rank else 240, 50, 40)) in device.actions
    assert handler.last_run.confirmed_challenge == {'hot_rank': hot_rank or 1, 'extreme': False,
                                                   'normal_level': 1, 'location': '丹霞山'}
    assert device.current == 'courtyard'


@pytest.mark.parametrize(('slot_counts', 'times', 'filled'), [
    (((2, True), (1, True), (0, True)), None, 2),
    (((1, True), (1, True), (0, True)), 2, 1),
    (((2, True), (1, True)), 1, 1),
    (((2, True), (2, False), (1, False), (0, False)), None, 3),
], ids=['default-fills-all', 'repeated-boss-does-not-fill-a-slot', 'explicit-cap', 'third-slot-unlocks'])
def test_digui_finishes_using_observed_daily_slots(fake_clock, monkeypatch, slot_counts, times, filled):
    from yys.console.config_store import prepare_task_settings
    from yys.ui.digui import marker

    monkeypatch.setattr('yys.handlers.digui.challenge_hour', lambda: True)
    defaults = Settings()
    settings = replace(defaults, digui=replace(defaults.digui, times=1))
    settings, overrides = prepare_task_settings(settings, find_task('digui'), times)
    home = evidence(('digui_filter', '筛选'), ('digui_filter', '今日挑战'))
    hot = home | evidence(('digui_filter', '热门'), ('digui_hot_list', '热门列表上半'))
    rank_buttons = [(900, 240 + 154 * index, 50, 40) for index in range(3)]
    hot.update({id(marker('challenge', 0, index)): box for index, box in enumerate(rank_buttons)})
    page = digui_level(1) | evidence(('digui_challenge', '地鬼挑战按钮'), ('digui_challenge', '地鬼上锁'))
    battle = evidence(('副本组队', '检测在战斗场景'))
    reward = evidence(('结算', 'settlements/通用达摩奖励'))
    closing = page | evidence(('digui_challenge', '地鬼红叉'))
    fights = len(slot_counts) - 1
    frames = []
    for index, slots in enumerate(slot_counts[:-1]):
        next_list = f'list-{index + 1}' if index + 1 < fights else 'final-slots'
        frames.extend([
            Frame(f'list-{index}', hot | digui_slot_strip(*slots), f'page-{index}'),
            Frame(f'page-{index}', page, f'battle-{index}'),
            Frame(f'battle-{index}', battle, after_captures=(2, f'reward-{index}')),
            Frame(f'reward-{index}', reward, f'return-{index}'),
            Frame(f'return-{index}', closing, f'closed-slots-{index}'),
            Frame(f'closed-slots-{index}', home, next_list),
        ])
    remaining, locked = slot_counts[-1]
    frames.extend([
        Frame('final-slots', home | digui_slot_strip(remaining, locked)
              | evidence(('地域鬼王', '返回庭院')), 'courtyard'),
        Frame('courtyard', evidence(('庭院灯笼', '加成'))),
    ])
    device = FakeDevice(frames, 'list-0', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings, overrides=overrides)['digui']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)

    assert handler.result.status is Status.COMPLETED
    assert handler.result.details == {'completed': filled, 'attacks': fights, 'remaining': remaining, 'target': filled}
    assert [area for name, area in device.actions if name.startswith('list-')] == rank_buttons[:fights]
    assert sum(name.startswith('closed-slots-') for name, _ in device.actions) == fights
    assert ('今日可用挑战位已用完' in handler.result.reason) == (remaining == 0)
    assert ('10000 声望' in handler.result.reason) == locked
    assert device.current == 'courtyard'


def test_digui_entry_timeout_preserves_the_page_and_never_confirms_the_clicked_rank(fake_clock, monkeypatch):
    from yys.ui.digui import marker

    monkeypatch.setattr('yys.handlers.digui.challenge_hour', lambda: True)
    settings = Settings()
    settings = replace(settings, digui=replace(settings.digui, start_wait_seconds=5, normal_level=4, hot_rank=1))
    list_button = (900, 240, 50, 40)
    drum = (1104, 525, 105, 46)
    hot = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'), ('地域鬼王', '热门'), ('地域鬼王', '未选择'),
                   ('digui_filter', '今日挑战栏已展开'),
                   ('digui_hot_list', '热门列表上半')) | {id(marker('challenge', 0, 0)): list_button}
    page = digui_level(4) | evidence(('地域鬼王', '地鬼上锁'), ('地域鬼王', '地鬼红叉'))
    page[id(locator('digui_challenge', '地点标题'))] = {'text': '少林寺藏经阁'}
    page[id(locator('digui_challenge', '地鬼挑战按钮'))] = drum
    frames = [Frame('hot', hot, 'page'), Frame('page', page)]

    device, handler = run_task('digui', frames, fake_clock, settings=settings, status=Status.FAILED)

    assert device.actions == [('hot', list_button), ('page', drum)]
    assert device.current == 'page'
    assert handler.result.reason == '点击挑战后 5 秒内未确认入战'
    assert handler.result.details == {'completed': 0, 'attacks': 0, 'remaining': 1, 'target': 1}
    assert handler.last_run.confirmed_challenge is None


@pytest.mark.parametrize('hot_rank', [0, 1])
def test_digui_handles_an_unavailable_extreme_target(fake_clock, monkeypatch, hot_rank):
    from yys.ui.digui import marker

    monkeypatch.setattr('yys.handlers.digui.challenge_hour', lambda: True)
    settings = Settings()
    settings = replace(settings, digui=replace(settings.digui, extreme=True, hot_rank=hot_rank))
    home = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'))
    hot = home | evidence(('地域鬼王', '热门'), ('地域鬼王', '未选择'), ('digui_filter', '今日挑战栏已展开'),
                          ('digui_hot_list', '热门列表上半'))
    hot.update({id(marker(kind, 0, index)): (900, 240 + 154 * index, 50, 40)
                for kind in ('bounty', 'challenge') for index in (0, 1)})
    drum = (1104, 525, 105, 46)
    close = (1193, 30, 31, 41)
    page = evidence(('地域鬼王', '地鬼上锁')) | {
        id(locator('digui_challenge', '地鬼挑战按钮')): drum,
        id(locator('digui_challenge', '地鬼红叉')): close,
    }
    extreme = page | evidence(('digui_challenge', '普'))
    frames = [Frame('home', home, 'hot'), Frame('hot', hot, 'ordinary_only'),
              Frame('ordinary_only', page | digui_level(4), 'hot_again'),
              Frame('hot_again', hot | evidence(('地域鬼王', '返回庭院')), 'courtyard' if hot_rank else 'extreme'),
              Frame('extreme', extreme, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'return'),
              Frame('return', extreme, 'home_return'),
              Frame('home_return', home | digui_slot_strip(0) | evidence(('地域鬼王', '返回庭院')), 'courtyard'),
              Frame('courtyard', evidence(('庭院灯笼', '加成')))]

    status = Status.FAILED if hot_rank else Status.COMPLETED
    device, handler = run_task('digui', frames, fake_clock, settings=settings, status=status)

    if hot_rank:
        assert handler.last_run.attacks == 0
        assert handler.result.reason == '热门榜第 1 名未显示极境入口'
        assert device.current == 'courtyard'
        return
    assert handler.completed == 1 and handler.last_run.attacks == 1
    assert handler.last_run.confirmed_challenge == {'hot_rank': 2, 'extreme': True}
    assert [action for action in device.actions if action[0] in ('ordinary_only', 'extreme')] == [
        ('ordinary_only', close), ('extreme', drum),
    ]
    assert ('hot_again', (900, 394, 50, 40)) in device.actions


def test_digui_reads_the_challenge_strip_on_the_frame_after_the_last_click(fake_clock):
    from maaplus import script
    from yys.handlers.digui import available

    frames = [Frame('closed', evidence(('digui_filter', '今日挑战')), 'open'),
              Frame('open', evidence(('digui_filter', '今日挑战栏已展开'), ('digui_filter', '未选择')))]
    device = FakeDevice(frames, 'closed', fake_clock)

    @script
    def read(session):
        assert (yield from available(session, None, 100)) == (1, False)

    with App.from_runtime(device) as app:
        app.task('地域鬼王挑战位', read).submit()
        app.run(interval=0, raise_on_failure=True)

    assert len(device.actions) == 1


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
    assert (2, id(marker('challenge', 0, 0))) not in device.matches
    assert all((2, id(marker('bounty', 0, index))) not in device.matches for index in range(3))


def test_digui_reads_the_current_lower_half_when_no_upper_cards_remain(fake_clock):
    from maaplus import script
    from yys.handlers.digui import Selection
    from yys.ui.digui import marker

    selection = Selection(extreme=False)
    selection.selected.add(0)
    selection.rejected.add(1)
    selection.bounties.add(2)
    panel = evidence(('digui_filter', '热门'), ('digui_hot_list', '热门列表下半'))
    target = id(marker('challenge', 1, 3))
    hits = {**panel, target: (1060, 438, 90, 44)}
    device = FakeDevice([Frame('lower', hits)], 'lower', fake_clock)

    @script
    def run(s):
        assert (yield from selection.find(s)) == (1, 3)

    with App.from_runtime(device) as app:
        app.task('地域鬼王下半榜', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.captures == 1 and (1, target) in device.matches and not device.actions
    assert (1, id(marker('challenge', 1, 2))) not in device.matches


@pytest.mark.parametrize('upper_visible', [True, False])
def test_digui_picks_up_a_late_challenge_button_only_on_the_upper_page(fake_clock, upper_visible):
    from maaplus import script
    from yys.handlers.digui import HotListUnconfirmed, Selection
    from yys.ui.digui import marker

    top = evidence(('digui_filter', '热门'), ('digui_hot_list', '热门列表上半'))
    card = id(marker('challenge', 0, 0))
    visible = top if upper_visible else evidence(('digui_filter', '热门'), ('digui_hot_list', '热门列表下半'))
    device = FakeDevice([
        Frame('loading', top, after_captures=(1, 'visible')),
        Frame('visible', {**visible, card: (1000, 230, 90, 45)}),
    ], 'loading', fake_clock)

    @script
    def run(s):
        search = Selection(extreme=False).find(s)
        if upper_visible:
            assert (yield from search) == (0, 0)
        else:
            with pytest.raises(HotListUnconfirmed):
                yield from search

    with App.from_runtime(device) as app:
        app.task('地域鬼王热门加载', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert not device.actions
    if upper_visible:
        assert device.captures == 2
    else:
        assert all(capture == 1 for capture, marker_id in device.matches if marker_id == card)


@pytest.mark.parametrize('hot_rank, choice', [(0, (1, 3)), (4, (1, 3)), (5, None)])
def test_digui_searches_the_lower_page_for_eligible_cards(fake_clock, hot_rank, choice):
    from maaplus import script
    from yys.handlers.digui import Selection
    from yys.ui.digui import marker

    top = evidence(('digui_filter', '热门'), ('digui_hot_list', '热门列表上半'))
    bottom = evidence(('digui_filter', '热门'), ('digui_hot_list', '热门列表下半'))
    unrelated = id(marker('challenge', 0, 0))
    if hot_rank:
        top[unrelated] = (1082, 232, 47, 59)
    bottom[id(marker('challenge', 1, 3))] = (1082, 430, 47, 59)
    device = FakeDevice([Frame('upper', top, 'lower'), Frame('lower', bottom)], 'upper', fake_clock)

    @script
    def run(s):
        assert (yield from Selection(extreme=False, hot_rank=hot_rank).find(s)) == choice

    with App.from_runtime(device) as app:
        app.task('地域鬼王可挑战榜位', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('upper', ((1000, 648), (1000, 211)))]
    if hot_rank:
        assert all(marker_id != unrelated for _, marker_id in device.matches)


@pytest.mark.parametrize('response', ['settled', 'missed', 'flicker'])
def test_digui_checks_which_half_is_visible_before_reading_card_coordinates(fake_clock, response):
    from maaplus import script
    from yys.handlers.digui import HotListUnconfirmed, Selection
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
        if response == 'settled':
            assert (yield from selection.find(s)) == (1, 3)
        else:
            with pytest.raises(HotListUnconfirmed):
                yield from selection.find(s)

    with App.from_runtime(device) as app:
        app.task('地域鬼王热门翻页', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert len(device.actions) == 1
    if response == 'settled':
        assert device.captures == 3 and (3, target) in device.matches
    else:
        assert all(marker_id != target for _, marker_id in device.matches)


@pytest.mark.parametrize('extreme', [False, True])
def test_digui_only_prepares_ordinary_mode_without_a_switch(fake_clock, extreme):
    from maaplus import script
    from yys.handlers.digui import difficulty

    page = digui_level(1) | evidence(('digui_challenge', '地鬼挑战按钮'))
    device = FakeDevice([Frame('ready', page)], 'ready', fake_clock)

    @script
    def prepare(session):
        yield from difficulty(session, extreme)

    with App.from_runtime(device) as app:
        app.task('地域鬼王', prepare, retries=0).submit()
        if extreme:
            with pytest.raises(TaskFailedError, match='ExtremeUnavailable: 当前鬼王未显示极境入口'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
            assert device.captures == 1

    assert not device.actions


@pytest.mark.parametrize('extreme', [False, True])
@pytest.mark.parametrize('response', ['settled', 'flicker', 'ignored_once', 'unchanged'])
def test_digui_confirms_a_clicked_mode_switch_before_proceeding(fake_clock, extreme, response):
    from maaplus import script
    from yys.handlers.digui import difficulty

    ordinary = digui_level(1) | evidence(('digui_challenge', '极'))
    extreme_page = evidence(('digui_challenge', '普'))
    before, after = (ordinary, extreme_page) if extreme else (extreme_page, ordinary)
    first_response = {'settled': 'selected', 'flicker': 'transient', 'ignored_once': 'ignored'}.get(response)
    device = FakeDevice([
        Frame('ready', before, first_response),
        Frame('transient', after, after_captures=(1, 'moving')),
        Frame('moving', before, after_captures=(1, 'selected')),
        Frame('ignored', before, 'selected'),
        Frame('selected', after),
    ], 'ready', fake_clock)

    @script
    def prepare(session):
        yield from difficulty(session, extreme)
        assert session.tick.image['frame'] == 'selected'

    with App.from_runtime(device) as app:
        app.task('地域鬼王', prepare, retries=0).submit()
        if response == 'unchanged':
            name = '极境' if extreme else '普通'
            with pytest.raises(TaskFailedError, match=f'TimeoutError: 地域鬼王难度切换到「{name}」后未确认生效'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
            assert device.captures - max(device.acted) == (4 if response == 'flicker' else 2)

    assert len(device.actions) == (2 if response in ('ignored_once', 'unchanged') else 1)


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

    higher = digui_level(28) | evidence(('digui_challenge', '极'))
    selected = digui_level(1) | evidence(('digui_challenge', '极'))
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
    assert device.captures - min(device.acted) == (4 if flickers else 2)


def test_digui_corrects_a_slider_overshoot_using_the_read_level(fake_clock):
    from maaplus import script
    from yys.handlers.digui import difficulty

    minus = id(locator('digui_challenge', '难度减号'))
    minus_box = (225, 188, 36, 33)
    frames = [Frame('initial', digui_level(1), 'overshot'),
              Frame('overshot', digui_level(6) | {minus: minus_box}, 'corrected'),
              Frame('corrected', digui_level(5))]
    device = FakeDevice(frames, 'initial', fake_clock)

    @script
    def prepare(s):
        yield from difficulty(s, False, 5)
        assert s.tick.image['frame'] == 'corrected'

    with App.from_runtime(device) as app:
        app.task('地域鬼王普通五级', prepare).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.actions == [('initial', ((186, 284), (209, 284))), ('overshot', minus_box)]


@pytest.mark.parametrize('replacement', ['ordinary_level', 'extreme_missing', 'extreme_ambiguous'])
def test_digui_rechecks_difficulty_on_the_frame_that_would_start_the_battle(fake_clock, replacement):
    from maaplus import script
    from yys.handlers.digui import verify_difficulty
    from yys.handlers.dungeon import challenge

    drum = evidence(('digui_challenge', '地鬼挑战按钮'))
    extreme = replacement != 'ordinary_level'
    selected = evidence(('digui_challenge', '普')) if extreme else digui_level(4)
    changed = {'ordinary_level': digui_level(3), 'extreme_missing': digui_level(4),
               'extreme_ambiguous': evidence(('digui_challenge', '普'), ('digui_challenge', '极'))}[replacement]
    frames = [Frame('requested', selected | drum, after_captures=(1, 'changed')),
              Frame('changed', changed | drum)]
    device = FakeDevice(frames, 'requested', fake_clock)

    @script
    def start(s):
        yield from challenge(s, '地域鬼王', ('地鬼挑战按钮',),
                             verify=lambda tick: verify_difficulty(tick, extreme, 4))

    with App.from_runtime(device) as app:
        app.task('地域鬼王开打前确认', start, retries=0).submit()
        message = '未确认地域鬼王极境' if extreme else '未确认地域鬼王普通 4 级，当前识别为 3'
        with pytest.raises(TaskFailedError, match=message):
            app.run(interval=0, raise_on_failure=True)

    assert not device.actions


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
    page = digui_level(1) | evidence(('地域鬼王', '地鬼挑战按钮'), ('地域鬼王', '地鬼上锁'))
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
        Frame('home_return', home | digui_slot_strip(0) | evidence(('地域鬼王', '返回庭院')), 'courtyard'),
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
    page = digui_level(1) | evidence(('地域鬼王', '地鬼挑战按钮'), ('地域鬼王', '地鬼上锁'))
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
              Frame('home_return', home | digui_slot_strip(0) | evidence(('地域鬼王', '返回庭院')), 'courtyard'),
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


def qiling_page(target='镇墓兽'):
    badge = id(locator('qiling_challenge', '契灵名称'))
    return evidence(('契灵', '契灵上锁'), ('契灵', '挑战')) | {
        badge: {'box': (332, 226, 40, 85), 'text': target},
    }


def test_qiling_existing_only_can_skip_on_the_second_confirmed_empty_frame(fake_clock):
    from yys.ui.ocr import OCR

    defaults = Settings()
    settings = replace(defaults, qiling=replace(defaults.qiling, target_policy='existing_only', times=1))
    empty = live('qiling_title', 'qiling_search') | evidence(('qiling_map', 'qiling_empty_0'), ('契灵', '契灵返回'))
    device, handler = run_task('qiling', [Frame('map', empty, 'explore'), explore()], fake_clock,
                               settings=settings, status=Status.SKIPPED)

    assert handler.result.details['available'] == handler.result.details['attacks'] == 0
    assert handler.result.details['searches'] == 0
    assert [frame for frame, marker in device.matches if marker == id(OCR.qiling_count_0)] == [1, 2]
    assert device.actions == [('map', (10, 20, 30, 40))]


@pytest.mark.parametrize('initial', ['map', 'wrong', 'right'])
def test_qiling_selects_requested_target_and_reuses_the_correct_open_page(fake_clock, initial):
    from maaplus import DONE, script
    from yys.handlers.qiling import MapEntry, TARGET_REGIONS
    from yys.steps import region_box

    defaults = Settings()
    config = replace(defaults.qiling, target='火灵', auto_summon=False)
    navigator = create_navigator(defaults)
    frames = [
        Frame('map', live('qiling_title') | qiling_count(1, '×2'), 'right'),
        Frame('wrong', qiling_page('小黑') | evidence(('契灵', '契灵返回')), 'map'),
        Frame('right', qiling_page('火灵')),
    ]
    device = FakeDevice(frames, initial, fake_clock)

    @script
    def run(session):
        assert (yield from MapEntry(config, navigator).run(session)) is None
        return DONE

    with App.from_runtime(device) as app:
        app.task('契灵目标', run).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.current == 'right'
    expected = [('map', region_box(TARGET_REGIONS[1]))]
    if initial == 'wrong':
        expected.insert(0, ('wrong', (10, 20, 30, 40)))
    assert device.actions == (expected if initial != 'right' else [])
    if initial == 'map':
        assert device.acted == {1}


def test_qiling_checks_the_target_again_on_the_frame_that_would_click_challenge(fake_clock):
    from maaplus import App, TaskFailedError, script
    from yys.handlers.dungeon import challenge
    from yys.handlers.qiling import verify_contract_target

    frames = [Frame('before', qiling_page('火灵'), after_captures=(1, 'changed')),
              Frame('changed', qiling_page('小黑'))]
    device = FakeDevice(frames, 'before', fake_clock)

    @script
    def run(session):
        yield from challenge(session, '契灵', ('挑战',), verify=lambda tick: verify_contract_target(tick, '火灵'))

    with App.from_runtime(device) as app:
        app.task('复核契灵目标', run).submit()
        with pytest.raises(TaskFailedError, match='当前识别为「小黑」'):
            app.run(interval=0, raise_on_failure=True)
    assert not device.actions


@pytest.mark.parametrize('initial', ['page', 'warning'])
def test_qiling_continues_the_verified_stock_warning_without_changing_preferences(fake_clock, initial):
    defaults = Settings()
    settings = replace(defaults, qiling=replace(defaults.qiling, target='火灵', auto_summon=False,
                                                accept_invites=False, intermediate_compass=False))
    dialog = 'battle_reminder_dialog'
    page = qiling_page('火灵')
    continue_button = (695, 425, 123, 34)
    warning = page | evidence(('契灵', '不再提醒1'), (dialog, '契灵式盘余量提示'))
    warning[id(locator(dialog, '契灵_继续挑战'))] = continue_button
    map_markers = live('qiling_title') | evidence(('契灵', '契灵返回'))
    frames = [Frame('page', page, 'warning'), Frame('warning', warning, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'capture')),
              Frame('capture', evidence(('契灵', '捕获成功_图色')), 'reward'),
              Frame('reward', evidence(('结算', 'settlements/契灵达摩结算')), 'return'),
              Frame('return', page | evidence(('契灵', '契灵返回')), 'map'),
              Frame('map', map_markers, 'explore'), explore()]

    device, handler = run_task('qiling', frames, fake_clock, settings=settings, initial=initial)

    assert handler.completed == 1
    assert [box for name, box in device.actions if name == 'warning'] == [continue_button]
    assert [name for name, _ in device.actions].count('page') == int(initial == 'page')


@pytest.mark.parametrize('target, preset_enabled, reason', [
    ('小黑', False, '当前识别为「小黑」'),
    ('火灵', True, '未应用本次任务的结契预设'),
])
def test_qiling_does_not_resume_a_stock_warning_with_a_different_target_or_pending_preset(
        fake_clock, target, preset_enabled, reason):
    defaults = Settings()
    settings = replace(defaults, qiling=replace(defaults.qiling, target='火灵', auto_summon=False,
                                                preset_enabled=preset_enabled, preset='契灵/火灵'))
    warning = qiling_page(target) | evidence(('契灵', '不再提醒1'),
                                             ('battle_reminder_dialog', '契灵式盘余量提示'),
                                             ('battle_reminder_dialog', '契灵_继续挑战'))
    with pytest.raises(TaskFailedError, match=reason):
        run_task('qiling', [Frame('warning', warning)], fake_clock, settings=settings)


@pytest.mark.parametrize('captured, receipt_stays, policy', [
    (True, False, 'search'), (True, True, 'search'), (False, False, 'search'), (True, False, 'existing_only'),
], ids=['captured', 'dismiss-retry', 'unconfirmed', 'existing-only'])
def test_qiling_found_target_opens_contract_and_counts_only_confirmed_capture(fake_clock, captured, receipt_stays, policy):
    # Default target 镇墓兽 (平安京 index 0) already found: ×1 on the new map.
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False, times=1, target_policy=policy))
    selection = {**live('qiling_title'), **qiling_count(0, '×1')}
    page = qiling_page()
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


@pytest.mark.parametrize('searches, interruption, search_frames, limit', [
    (1, '', 2, 0), (12, '', 2, 0), (2, 'moving', 3, 0), (2, 'network', 4, 0), (2, '', 2, 2),
], ids=['single-search', 'repeated-searches', 'moving-search-button', 'network-resume', 'found-at-limit'])
def test_qiling_unfound_target_searches_then_contracts(fake_clock, searches, interruption, search_frames, limit):
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False, times=1, search_attack_limit=limit))
    empty = live('qiling_title', 'qiling_search') | evidence(('qiling_map', 'qiling_empty_0'))
    found = {**live('qiling_title', 'qiling_search'), **qiling_count(0, 'x1')}
    page = qiling_page()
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
    assert handler.result.details.get('search_attack_limit', 0) == limit
    clicked = {name: tick for (name, _), tick in zip(device.actions, sorted(device.acted), strict=True)}
    for i in range(1, searches):
        map_frame = 'steady' if interruption else f'empty{i}'
        assert clicked[map_frame] - clicked[f'search_win{i - 1}'] == search_frames


@pytest.mark.parametrize('captured', [False, True], ids=['empty-return', 'after-first-capture'])
def test_qiling_stops_at_the_search_limit_after_confirming_the_map(fake_clock, captured):
    defaults = Settings()
    settings = replace(defaults, qiling=replace(defaults.qiling, auto_summon=False, search_attack_limit=1))
    title = live('qiling_title', 'qiling_search')
    empty = title | evidence(('qiling_map', 'qiling_empty_0'))
    battle = evidence(('副本组队', '检测在战斗场景'))
    frames = [
        Frame('map', empty, 'search'),
        Frame('search', battle, after_captures=(2, 'search_reward')),
        Frame('search_reward', evidence(('结算', 'settlements/探查结算')), 'found' if captured else 'return'),
    ]
    if captured:
        frames.extend([
            Frame('found', title | qiling_count(0, '×1'), 'contract'),
            Frame('contract', qiling_page(), 'battle'),
            Frame('battle', battle, after_captures=(2, 'capture')),
            Frame('capture', evidence(('契灵', '捕获成功_图色')), 'reward'),
            Frame('reward', evidence(('结算', 'settlements/契灵达摩结算')), 'return'),
        ])
    frames.extend([Frame('return', empty | evidence(('契灵', '契灵返回')), 'explore'), explore()])

    status = Status.COMPLETED if captured else Status.SKIPPED
    device, handler = run_task('qiling', frames, fake_clock, settings=settings, status=status, times=2)

    assert handler.result.details == {
        'completed': int(captured), 'attacks': 1 + int(captured), 'searches': 1, 'search_attack_limit': 1,
        'target': 2, 'target_name': '镇墓兽', 'available': 0,
    }
    assert '已达探查上限 1 场' in handler.result.reason
    assert device.actions[-1][0] == 'return' and device.current == 'explore'
    assert [name for name, _ in device.actions].count('return') == 1
    assert len([name for name, _ in device.actions if name == 'map']) == 1


def test_qiling_bounded_search_with_no_game_response_submits_only_once(fake_clock):
    defaults = Settings()
    settings = replace(defaults, qiling=replace(defaults.qiling, auto_summon=False,
                                               search_attack_limit=1, wait_timeout_ms=5000))
    empty = live('qiling_title', 'qiling_search') | evidence(('qiling_map', 'qiling_empty_0'))
    device, handler = run_task('qiling', [Frame('map', empty)], fake_clock, settings=settings, status=Status.FAILED)

    assert device.actions == [('map', (10, 20, 30, 40))]
    assert handler.result.details['searches'] == handler.result.details['attacks'] == handler.completed == 0
    assert '5 秒内未确认入战' in handler.result.reason
    assert device.current == 'map'


def test_qiling_uses_the_investigation_preset_for_search_and_its_own_for_contract(fake_clock, monkeypatch):
    from maaplus import CONTINUE
    from yys.handlers import qiling
    from yys.presets import CONTRACT_PRESET_ENTRY, INVESTIGATION_PRESET_ENTRY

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
    contract = qiling_page()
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


@pytest.mark.parametrize('search_limit', [0, 1])
@pytest.mark.parametrize('stock_visible', [True, False])
def test_qiling_leaves_fivefold_search_when_cards_run_out(fake_clock, stock_visible, search_limit):
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False, search_attack_limit=search_limit))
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
    middle = {'secret': '进入秘闻', 'hero_experience': '鬼兵演武副本', 'hero_skill': '传承试炼副本'}[key]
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
