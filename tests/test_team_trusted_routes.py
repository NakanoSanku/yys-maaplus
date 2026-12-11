from dataclasses import replace
from pathlib import Path

from maaplus import ExecutionContext, GuardResult, Tick
import pytest

from yys.console.safety import active_safety_warnings
from yys.guards import team_dialog_guard
from yys.routes import create_room, select_dungeon
from yys.settings import Settings
from yys.team_dungeons import target_confirmed, text_region
from yys.team_invites import FriendInvitation
from yys.ui import locator
from yys.ui.screens.team.team_friend_invite import RecentFriendsUI
from yys.ui.screens.team.team_invitation_dialog import InvitationSenderUI
from .fakes import FakeDevice, Frame, evidence
from .test_advanced_encounters import native, screen, script_font


@pytest.mark.parametrize(('key', 'task', 'group', 'badge'), [
    ('team', '组队战斗', '副本组队', '御魂邀请'), ('qiling', '契灵', '契灵', '契灵邀请'),
])
@pytest.mark.parametrize('sender,accept', [('同伴', True), ('同伴二', False), ('路人', False)])
def test_only_explicit_sender_is_accepted_from_the_expected_invitation(key, task, group, badge, sender, accept, fake_clock):
    defaults = Settings()
    role = {'role': 'member'} if key == 'team' else {'mode': 'member'}
    config = replace(getattr(defaults, key), accept_invites='auto_trusted', trusted_friends=['同伴'], **role)
    settings = replace(defaults, **{key: config})
    assert f'{key}.accept_invites' in {w['key'] for w in active_safety_warnings(settings, key)}
    check = (46, 218, 34, 22)
    hits = {id(locator(group, badge)): (184, 221, 42, 25), id(locator(group, '接受邀请1')): check,
            id(InvitationSenderUI.邀请来源): {'text': sender + '邀请你加入队伍', 'box': (40, 183, 145, 29)}}
    device = FakeDevice([Frame('card', hits)], 'card', fake_clock)
    context = ExecutionContext(task_name=task, started_monotonic=fake_clock[0])
    for _ in range(3):
        result = team_dialog_guard(Tick(device, device.screenshot(), context), settings)
    assert result is GuardResult.IGNORE
    assert device.actions == ([('card', check)] if accept else [])


def test_leader_verifies_selected_recent_friend_before_inviting(fake_clock):
    config = replace(Settings().team, role='leader', auto_invite=True, trusted_friends=('同伴',))
    namebox = (510, 203, 69, 25)
    names = {id(RecentFriendsUI.昵称): {'box': namebox, 'text': '同伴'}}
    panel = names | evidence(('team_friend_invite', '组队邀请'))
    device = FakeDevice([Frame('room', evidence(('team_room', '第一队友空位')), 'friends'),
                         Frame('friends', panel, 'selected'),
                         Frame('selected', panel | {id(locator('team_friend_invite', '组队对勾')): (370, 199, 20, 20)}, 'sent'),
                         Frame('sent', {})], 'room', fake_clock)
    context = ExecutionContext(task_name='组队战斗', started_monotonic=fake_clock[0])
    invite = FriendInvitation()
    for _ in range(25):
        tick = Tick(device, device.screenshot(), context)
        invite.step(tick, config, panel=device.current in ('friends', 'selected'))
        if device.current == 'sent':
            break
    assert [screen for screen, _ in device.actions] == ['room', 'friends', 'selected']
    assert context.state['team_invited_nicknames'] == {'同伴'}


@pytest.mark.native
@pytest.mark.parametrize(('dungeon', 'group', 'badge', 'sender', 'accept'), [
    ('魂王', '副本组队', '御魂邀请', '队长晴明', True),
    ('永生之海4层', '副本组队', '永生之海邀请', '队长晴明', True),
    ('日轮之陨3层', '副本组队', '日轮邀请', '队长晴明二', False),
    ('契灵', '契灵', '契灵邀请', '队长晴明', True),
])
def test_native_invite_card_requires_matching_badge_and_exact_ocr_sender(
        dungeon, group, badge, sender, accept, native, script_font, tmp_path, fake_clock):
    from yys.replay_device import ReplayDevice, Step
    from yys.steps import ocr_rows

    base = Settings()
    key = 'qiling' if dungeon == '契灵' else 'team'
    roles = {'mode': 'member'} if key == 'qiling' else {'role': 'member', 'dungeon': dungeon}
    config = replace(getattr(base, key), **roles, accept_invites='auto_trusted', trusted_friends=('队长晴明',))
    settings = replace(base, **{key: config})
    def artwork(key):
        return Path('resource/image') / locator(group, key).template[0]
    card = screen(tmp_path, script_font, 'invite', (9, 175, sender + '邀请你组队'),
                  artwork=[(191, 235, artwork(badge)), (40, 235, artwork('接受邀请1'))])
    blank = screen(tmp_path, script_font, 'joined')
    device = ReplayDevice(native, [Step(card, click_in=(40, 235, 49, 34)),
                                   Step(blank, advance='hold')], fake_clock)
    ctx = ExecutionContext(task_name='契灵' if key == 'qiling' else '组队战斗', started_monotonic=fake_clock[0])
    for _ in range(5):
        tick = Tick(device, device.screenshot(), ctx)
        team_dialog_guard(tick, settings)
    assert bool(device.actions) == accept
    if accept:
        assert len(device.actions) == 1 and device.actions[0].advanced
    friends = screen(tmp_path, script_font, 'friends', (499, 182, '打手神乐'))
    panel = ReplayDevice(native, [Step(friends, advance='hold')], fake_clock)
    assert [name for name, _ in ocr_rows(Tick(panel, panel.screenshot()).match(RecentFriendsUI.昵称))] == ['打手神乐']


@pytest.mark.parametrize(('dungeon', 'category', 'stage', 'target'), [
    ('永生之海4层', '永生之海', '肆层', '永生之海肆层'),
    ('日轮之陨3层', '日轮之陨', '叁层', '日轮之陨叁层'),
    ('觉醒·火麒麟10层', '觉醒', '火麒麟拾层', '觉醒火麒麟拾层'),
])
def test_team_creation_validates_explicit_category_floor_and_private_permission(dungeon, category, stage, target, fake_clock):
    config = replace(Settings().team, role='leader', create_room=True, dungeon=dungeon)
    def text(roi, label):
        return {id(text_region(roi)): {'box': (roi[0], roi[1], 100, 25), 'text': label}}
    selection = text((383, 100, 264, 78), category) | text((382, 173, 278, 435), stage)
    confirm = text((332, 269, 464, 67), target)
    correct = evidence(('team_create_dialog', '提交建房'), ('team_create_dialog', '权限已勾选'))
    frames = [Frame('category', text((90, 84, 292, 609), category), 'floor'),
              Frame('floor', selection, 'create'),
              Frame('create', selection | text((382,100,558,74), '已选' + stage) | evidence(('team_create_dialog', '创建队伍')), 'private'),
              Frame('private', confirm | correct, 'room'),
              Frame('room', text((818, 628, 310, 67), '目标 ' + target))]
    device = FakeDevice(frames, 'category', fake_clock)
    context = ExecutionContext(task_name='组队战斗', started_monotonic=fake_clock[0])
    for _ in range(35):
        tick = Tick(device, device.screenshot(), context)
        if device.current == 'room':
            assert target_confirmed(tick, dungeon, room=True)
            break
        if device.current == 'private':
            create_room(tick, config)
        else:
            select_dungeon(tick, config)
    assert device.current == 'room' and context.state['team_create_submitted']
    assert [screen for screen, _ in device.actions] == ['category', 'floor', 'create', 'private']
