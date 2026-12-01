from dataclasses import replace
import pytest
from maaplus import App, CONTINUE, DONE, TaskFailedError, script
from yys.settings import Settings
from yys.handlers.team import INVITE_ONLY_REQUIRED, TeamHandler
from yys.handlers.qiling import COMPASS_STOCK_REQUIRED, QilingHandler, RoomEntry, create
from yys.navigation import create_navigator, Scene
from yys.guards import register_guards
from yys.handlers.common import Status, navigate
from yys.tasks import register_tasks
from yys.ui import locator
from .fakes import Frame, FakeDevice, evidence


def test_team_create_room_graph_requires_setting_and_selected_dungeon(fake_clock):
    base = Settings()
    settings = replace(base, team=replace(base.team, role='leader',create_room=True))
    frames = [Frame('home',evidence(('庭院灯笼','加成'), ('副本组队','体力'), ('副本组队','组队入口')),'list'),
              Frame('list',evidence(('副本组队','组队选择界面'), ('副本组队','御魂选择一')),'soul'),
              Frame('soul',evidence(('副本组队','组队选择界面'), ('副本组队','层'), ('副本组队','御魂'), ('副本组队','魂十')),'selected'),
              Frame('selected',evidence(('副本组队','组队选择界面'), ('副本组队','层'), ('副本组队','御魂'),
                    ('副本组队','魂十层'), ('副本组队','创建队伍')),'permission'),
              Frame('permission',evidence(('副本组队','权限未勾选'), ('team_create_dialog', '建房标题'),
                    ('team_create_dialog', '御魂副本'), ('team_create_dialog', '拾层')),'checked'),
              Frame('checked',evidence(('副本组队','权限已勾选'), ('team_create_dialog', '建房标题'),
                    ('team_create_dialog', '御魂副本'), ('team_create_dialog', '拾层'), ('team_create_dialog', '提交建房')),'room'),
              Frame('room',evidence(('副本组队','组队界面')))]
    submit = (833, 570, 89, 43)
    frames[-2].hits[id(locator('team_create_dialog', '提交建房'))] = submit
    device = FakeDevice(frames,'home',fake_clock)
    with App.from_runtime(device,navigator=create_navigator(settings)) as app:
        app.task('creation',lambda tick:DONE,context=Scene.TEAM_ROOM,navigation_max_steps=100).submit()
        app.run(interval=0,raise_on_failure=True)
    assert [name for name,_ in device.actions] == ['home','list','soul','selected','permission','checked']
    assert dict(device.actions)['checked'] == submit


@pytest.mark.parametrize(('difficulty', 'private', 'reason'), [
    ('悲鸣', True, '等候队友超过 15 秒，请手动邀请指定队友'),
    ('神罚', True, '建房后未确认目标为御魂悲鸣'),
    ('悲鸣', False, INVITE_ONLY_REQUIRED),
])
def test_team_reselects_wrong_dialog_room_and_exits_without_attacking(difficulty, private, reason, fake_clock):
    base = Settings()
    config = replace(base.team, role='leader', create_room=True, dungeon='魂土', teammate_wait_seconds=15,
                     wait_timeout_ms=6000)
    settings = replace(base, team=config)
    dialog = evidence(('team_create_dialog', '建房标题'), ('team_create_dialog', '御魂副本'),
                      ('team_create_dialog', '权限已勾选'), ('team_create_dialog', '提交建房'))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '返回'),
                    ('契灵', '点击加号'), ('team_room', '御魂目标'), ('team_room', difficulty))
    back = (33, 19, 40, 44)
    room[id(locator('副本组队', '返回'))] = back
    if private:
        room.update(evidence(('team_room', '仅邀请')))
    if difficulty != '悲鸣' or not private:
        room.update(evidence(('副本组队', '组队挑战新版')))
    cancel = (365, 572, 79, 42)
    device = FakeDevice([
        Frame('wrong_dialog', dialog | evidence(('team_create_dialog', '拾层')) |
              {id(locator('team_create_dialog', '取消建房')): cancel}, 'selected_list'),
        Frame('selected_list', evidence(('副本组队', '组队选择界面'), ('副本组队', '层'), ('副本组队', '御魂'),
                                        ('副本组队', '魂土一'), ('副本组队', '创建队伍')), 'correct_dialog'),
        Frame('correct_dialog', dialog | evidence(('team_create_dialog', '悲鸣')), 'room'),
        Frame('room', room, 'leave'),
        Frame('leave', evidence(('副本组队', '确认退出'), ('副本组队', '退出组队确定')), 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'))),
    ], 'wrong_dialog', fake_clock)
    nav = create_navigator(settings)
    handler = TeamHandler(config, nav)
    with App.from_runtime(device, navigator=nav) as app:
        app.task('creation', handler, context=Scene.TEAM_ROOM, navigation_max_steps=100).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.actions[0] == ('wrong_dialog', cancel)
    assert [name for name, _ in device.actions] == ['wrong_dialog', 'selected_list', 'correct_dialog', 'room', 'leave']
    assert device.actions[-2] == ('room', back)
    assert handler.result.status is Status.FAILED
    assert handler.result.details == {'completed': 0, 'attacks': 0, 'target': config.times}
    assert handler.result.reason == reason
    assert device.current == 'explore'


@pytest.mark.parametrize('role', ['leader', 'member'])
def test_team_existing_room_without_invitation_only_permission_does_not_act(role, fake_clock):
    base = Settings()
    config = replace(base.team, role=role, wait_timeout_ms=2000)
    nav = create_navigator(replace(base, team=config))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队解锁'), ('副本组队', '组队挑战新版'),
                    ('team_room', '御魂目标'), ('team_room', '悲鸣'), ('副本组队', '第二队友空位'))
    handler = TeamHandler(config, nav)
    device = FakeDevice([Frame('room', room)], 'room', fake_clock)
    with App.from_runtime(device, navigator=nav) as app:
        app.task('现有房间', handler, context=Scene.TEAM_ROOM).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.actions == []
    assert handler.result.status is Status.FAILED
    assert handler.result.reason == INVITE_ONLY_REQUIRED
    assert handler.result.details['attacks'] == 0


def test_team_member_keeps_waiting_when_only_a_challenge_button_matches(fake_clock):
    settings = Settings()
    config = replace(settings.team, role='member', teammate_wait_seconds=15)
    device = FakeDevice([Frame('solo', evidence(('副本组队', '组队挑战新版')))], 'solo', fake_clock)
    handler = TeamHandler(config, create_navigator(settings))
    observed = []

    def track(tick):
        outcome = handler(tick)
        observed.append(handler.current_phase)
        return outcome

    with App.from_runtime(device) as app:
        app.task('组队战斗', track).submit()
        app.run(interval=0, raise_on_failure=True)

    assert set(observed[:-1]) == {'TEAM_WAIT_INVITATION'} and observed[-1] is None
    assert handler.result.status is Status.SKIPPED
    assert '等候组队邀请超过 15 秒' in handler.result.reason
    assert handler.result.details['attacks'] == 0 and device.actions == []


def test_team_rechecks_invitation_only_permission_before_challenge_input(fake_clock):
    base = Settings()
    config = replace(base.team, role='leader')
    nav = create_navigator(replace(base, team=config))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '组队挑战新版'),
                    ('team_room', '御魂目标'), ('team_room', '悲鸣'))
    private = room | evidence(('team_room', '仅邀请'))
    device = FakeDevice([Frame('private', private, after_captures=(1, 'opened')), Frame('opened', room)], 'private', fake_clock)
    handler = TeamHandler(config, nav)
    with App.from_runtime(device, navigator=nav) as app:
        app.task('队友就绪后开战', handler, context=Scene.TEAM_ROOM).submit()
        with pytest.raises(TaskFailedError, match=INVITE_ONLY_REQUIRED):
            app.run(interval=0, raise_on_failure=True)
    assert device.actions == []


def test_explore_with_permission_lookalike_still_routes_to_hero_trial(fake_clock):
    settings = Settings()
    device = FakeDevice([
        Frame('explore', evidence(('加成管理', '探索主界面加成'), ('副本组队', '权限未勾选'),
                                 ('英杰经验本', '英杰试炼入口')), 'hero'),
        Frame('hero', evidence(('英杰经验本', '鬼兵演武副本'))),
    ], 'explore', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('观察英杰试炼', lambda tick: DONE, context=Scene.HERO_TRIAL).submit()
        app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == ['explore'] and device.current == 'hero'


def test_routing_from_team_creation_to_hero_cancels_instead_of_creating(fake_clock):
    base = Settings()
    settings = replace(base, team=replace(base.team, role='leader', create_room=True))
    cancel = (361, 565, 90, 50)
    modal = evidence(('副本组队', '权限未勾选'), ('team_create_dialog', '建房标题'))
    modal[id(locator('team_create_dialog', '取消建房'))] = cancel
    device = FakeDevice([
        Frame('confirm', modal, 'list'),
        Frame('list', evidence(('副本组队', '组队选择界面'), ('副本组队', '返回')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'), ('庭院灯笼', '庭院灯笼')), 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'), ('英杰经验本', '英杰试炼入口')), 'hero'),
        Frame('hero', evidence(('英杰经验本', '鬼兵演武副本'))),
    ], 'confirm', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('从队伍确认返回英杰', lambda tick: DONE, context=Scene.HERO_TRIAL).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.actions[0] == ('confirm', cancel)
    assert [name for name, _ in device.actions] == ['confirm', 'list', 'home', 'explore']


def qiling_room(*keys, private=True):
    hits = evidence(('qiling_team_room', '契灵目标'), ('team_room', '组队界面'),
                    *(('契灵', key) for key in keys))
    return hits | evidence(('team_room', '仅邀请')) if private else hits


@pytest.mark.parametrize('new_room', [True, False])
def test_qiling_leader_creates_or_reuses_private_room(fake_clock, new_room):
    config = replace(Settings().qiling, mode='leader')
    title = evidence(('qiling_team_create', '创建标题'))
    frames = [Frame('help',evidence(('契灵','求援')),'permission'),
              Frame('permission',title | evidence(('契灵','不公开_未勾选')),'checked'),
              Frame('checked',title | evidence(('契灵','不公开_已勾选')),'room'),
              Frame('room', qiling_room('点击加号'))]
    device = FakeDevice(frames, 'help' if new_room else 'room', fake_clock)
    @script
    def run(s):
        entry = yield from create(s, config)
        assert entry is (RoomEntry.CREATED if new_room else RoomEntry.EXISTING)
        return DONE
    with App.from_runtime(device) as app:
        app.task('leader',run).submit()
        app.run(interval=0,raise_on_failure=True)
    assert device.current == 'room'
    assert [name for name, _ in device.actions] == (['help', 'permission', 'checked'] if new_room else [])


def run_team_task(key, frames, clock, **overrides):
    base = Settings()
    defaults = {'auto_summon': False, 'target': '火灵'} if key == 'qiling' else {}
    config = replace(getattr(base, key), **(defaults | {'times': 1} | overrides))
    settings = replace(base, **{key: config})
    device = FakeDevice(frames, frames[0].name, clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    return device, handler.result


def run_qiling(frames, clock, **overrides):
    return run_team_task('qiling', frames, clock, **overrides)


@pytest.mark.parametrize('key,status', [('team', Status.FAILED), ('qiling', Status.SKIPPED)])
def test_leader_leaves_manual_selection_to_the_player(key, status, fake_clock):
    if key == 'team':
        empty = evidence(('team_room', '仅邀请'), ('副本组队', '组队界面'), ('副本组队', '组队上锁'),
                         ('副本组队', '第二队友空位'))
        panel = evidence(('副本组队', '组队最近'), ('副本组队', '组队邀请'), ('副本组队', '组队界面'))
        role = {'role': 'leader'}
    else:
        empty = qiling_room('点击加号')
        panel = qiling_room('邀请', '最近组队', private=False)
        role = {'mode': 'leader'}
    frames = [Frame('room', empty, 'panel', after_captures=(5, 'panel')), Frame('panel', panel)]
    device, result = run_team_task(key, frames, fake_clock, **role, create_room=False, teammate_wait_seconds=15,
                                   invite_friends=True, auto_invite=True)
    assert result.status is status and '请手动邀请指定队友' in result.reason
    assert result.details['attacks'] == 0 and not device.actions
    assert device.current == 'panel' and device.captures >= 30


@pytest.mark.parametrize('key,handler_type', [('team', TeamHandler), ('qiling', QilingHandler)])
@pytest.mark.parametrize('private', [False, True])
def test_member_observes_manual_acceptance_and_checks_privacy(key, handler_type, private, fake_clock, monkeypatch):
    if key == 'team':
        lobby = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'))
        prompt = evidence(('副本组队', '御魂邀请'), ('副本组队', '自动接受邀请'))
        role = {'role': 'member'}
    else:
        lobby = qiling_room('队友等级框', private=False)
        prompt = evidence(('契灵', '契灵邀请'), ('契灵', '自动接受邀请'))
        role = {'mode': 'member'}
    private_room = lobby | evidence(('team_room', '仅邀请'))
    # The invitation can overlap room markers while the member is deciding.
    frames = [Frame('prompt', prompt | private_room, after_captures=(3, 'room')),
              Frame('room', private_room if private else lobby)]

    def checked_room(handler, s, run):
        assert private and not s.tick.state['team_invitation_visible']
        assert s.tick.match(locator('team_room', '仅邀请'))
        yield CONTINUE
        return handler.finish(Status.COMPLETED, completed=0, attacks=0)

    monkeypatch.setattr(handler_type, 'battle', checked_room)
    device, result = run_team_task(key, frames, fake_clock, **role, wait_timeout_ms=2000,
                                   accept_invites=True, auto_invite=True)
    assert not device.actions and device.current == 'room'
    assert result.status is (Status.COMPLETED if private else Status.FAILED)
    if not private:
        assert result.reason == INVITE_ONLY_REQUIRED


@pytest.mark.parametrize('mode', ['leader', 'member'])
def test_qiling_refuses_existing_room_without_invite_only_permission(fake_clock, mode):
    device, result = run_qiling([Frame('public', qiling_room('队友等级框', private=False))], fake_clock, mode=mode)
    assert result.status is Status.FAILED and result.reason == INVITE_ONLY_REQUIRED
    assert not result.details['invite_only_room'] and result.details['attacks'] == 0
    assert not device.actions


def test_qiling_leader_without_auto_creation_does_not_navigate_or_search(fake_clock):
    device, result = run_qiling([Frame('other_room', evidence(('team_room', '组队界面'), ('team_room', '仅邀请'),
                                                              ('契灵', '点击加号')))],
                                fake_clock, mode='leader', create_room=False)
    assert result.status is Status.SKIPPED and result.reason == '请先创建或通过邀请进入契灵房间'
    assert result.details['attacks'] == result.details['searches'] == 0
    assert not device.actions


@pytest.mark.parametrize('mode', ['leader', 'member'])
def test_qiling_manual_invites_expire_at_configured_limit(fake_clock, mode):
    if mode == 'leader':
        back = {id(locator('副本组队', '返回')): (28, 17, 47, 48)}
        frames = [Frame('room', qiling_room('点击加号') | back, 'confirm'),
                  Frame('confirm', evidence(('副本组队', '确认退出'), ('副本组队', '退出组队确定')), 'explore'),
                  Frame('explore', evidence(('加成管理', '探索主界面加成')))]
    else:
        frames = [Frame('courtyard', evidence(('庭院灯笼', '加成')))]
    device, result = run_qiling(frames, fake_clock, mode=mode, teammate_wait_seconds=30)
    assert result.status is Status.SKIPPED and '超过 30 秒' in result.reason
    assert result.details['teammate_wait_seconds'] == 30 and result.details['attacks'] == 0
    assert result.details['invite_only_room'] is (mode == 'leader')
    assert [name for name, _ in device.actions] == (['room', 'confirm'] if mode == 'leader' else [])
    assert device.captures >= 60


def test_qiling_leader_exits_compass_stock_warning_without_battle_or_exchange(fake_clock):
    dialog = 'battle_reminder_dialog'
    detail = evidence(('契灵', '求援'), ('契灵', '契灵返回')) | {
        id(locator('qiling_challenge', '契灵名称')): {'box': (332, 226, 40, 85), 'text': '火灵'},
    }
    warning = detail | evidence((dialog, '契灵式盘余量提示'), (dialog, '契灵_继续挑战'), ('契灵', '不再提醒1'))
    get_compass = (445, 415, 166, 41)
    warning[id(locator(dialog, '契灵_获取式盘'))] = get_compass
    device, result = run_qiling([
        Frame('detail', detail, 'warning'), Frame('warning', warning, 'exchange'),
        Frame('exchange', evidence(('qiling_compass_exchange', '万象式盘标题')), 'detail_after'),
        Frame('detail_after', detail, 'map'),
        Frame('map', evidence(('qiling_map', 'qiling_title'), ('契灵', '契灵返回')), 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'))),
    ], fake_clock, mode='leader', auto_invite=True)
    assert result.status is Status.SKIPPED and result.reason == COMPASS_STOCK_REQUIRED
    assert result.details['attacks'] == result.details['rooms_created'] == 0
    assert dict(device.actions)['warning'] == get_compass
    assert dict(device.actions)['exchange'] == (908, 318, 34, 32)
    assert [name for name, _ in device.actions] == ['detail', 'warning', 'exchange', 'detail_after', 'map']
