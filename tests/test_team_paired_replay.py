"""Two independently scheduled clients against one action-driven, private replay room."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier, BrokenBarrierError, Lock

from maaplus import App
import pytest

from yys.decisions import mark_region
from yys.guards import register_guards
from yys.handlers.common import Status
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from yys.team_dungeons import text_region
from yys.ui import locator
from yys.ui.screens.battle.battle import BloodUI
from yys.ui.screens.team.team_friend_invite import RecentFriendsUI
from yys.ui.screens.team.team_invitation_dialog import InvitationSenderUI
from .fakes import FakeDevice, Frame, evidence
from .test_dungeon_flows import qiling_page
from .test_dungeon_social import qiling_room


NAMES = {'leader': '队长晴明', 'member': '打手神乐'}
ROSTERS = {'leader': '火力', 'member': '辅助'}
POSITIONS = {'leader': 1, 'member': 4}
BARS = [(x - 51, 297, 102, 6) for x in (220, 420, 640, 860, 1060)] + [(589, 437, 102, 6)]
ACCEPT = (46, 218, 34, 22)
START = (1175, 610, 65, 71)
INVITE = (715, 531, 112, 42)
CONFIRM = (732, 543, 86, 39)
SOUL = (861, 287, 27, 26)
DEPLOY = (733, 476, 110, 41)
GROUP = (429, 203, 76, 26)
ROW = (590, 285, 92, 28)


def label(marker, text, box):
    return {id(marker): {'text': text, 'box': box}}


def region(roi, text):
    return label(text_region(roi), text, (*roi[:2], 101, 26))


def creation(dungeon):
    if dungeon == '契灵':
        privacy = evidence(('qiling_team_create', '创建标题'))
        return [
            Frame('home', qiling_page('火灵') | evidence(('契灵', '求援'), ('qiling_challenge', '结契队伍预设')),
                  'pick_group'),
            Frame('help', qiling_page('火灵') | evidence(('契灵', '求援'), ('preset', '预设出战成功')), 'permission'),
            Frame('permission', privacy | evidence(('契灵', '不公开_未勾选')), 'private'),
            Frame('private', privacy | evidence(('契灵', '不公开_已勾选')), 'lobby'),
        ], qiling_room()
    home = Frame('home', evidence(('庭院灯笼', '加成'), ('副本组队', '体力'), ('副本组队', '组队入口')), 'category')
    listing = evidence(('副本组队', '组队选择界面'))
    confirm = evidence(('team_create_dialog', '建房标题'))
    lobby = evidence(('副本组队', '组队界面'), ('team_room', '仅邀请'))
    if dungeon == '魂王':
        cat = evidence(('副本组队', '御魂选择一'))
        header = evidence(('副本组队', '层'), ('副本组队', '御魂'))
        floor = header | evidence(('副本组队', '魂王'))
        selected = header | evidence(('副本组队', '魂王一'))
        confirm |= evidence(('team_create_dialog', '御魂副本'), ('team_create_dialog', '神罚'))
        lobby |= evidence(('team_room', '御魂目标'), ('team_room', '神罚'))
    else:
        category, stage = ('永生之海', '肆层') if dungeon == '永生之海4层' else ('日轮之陨', '叁层')
        target = category + stage
        cat = region((90, 84, 292, 609), category)
        floor = region((383, 100, 264, 78), category) | region((382, 173, 278, 435), stage)
        selected = floor | region((382,100,558,74), '已选' + stage)
        confirm |= region((332, 269, 464, 67), target)
        lobby |= region((818, 628, 310, 67), '目标 ' + target)
    return [
        home, Frame('category', listing | cat, 'floor'), Frame('floor', listing | floor, 'selected'),
        Frame('selected', listing | selected | evidence(('team_create_dialog', '创建队伍')), 'permission'),
        Frame('permission', confirm | evidence(('team_create_dialog', '权限未勾选')), 'private'),
        Frame('private', confirm | evidence(('team_create_dialog', '权限已勾选'),
                                            ('team_create_dialog', '提交建房')), 'unlock'),
    ], lobby


def roster_frames(role, contract):
    prefix = '结契' if contract else ''
    picker = evidence(('preset', '预设滑块')) | label(locator('preset', prefix + '预设组名'), '日常', GROUP)
    if contract:
        picker |= evidence(('preset', '结契预设滑块'))
    group = picker | {id(locator('preset', prefix + '选中小组边框')): GROUP,
                      id(locator('preset', prefix + '御魂快捷更换')): SOUL}
    group |= label(locator('preset', prefix + '预设队名'), ROSTERS[role], ROW)
    selected = group | {id(locator('preset', prefix + '选中队伍边框')): ROW}
    applied = selected | evidence(('preset', '预设御魂已使用')) | {id(locator('preset', '出战')): DEPLOY}
    return [Frame('pick_group', picker, 'pick_team'), Frame('pick_team', group, 'gear'),
            Frame('gear', selected, 'deploy'), Frame('deploy', applied, 'help' if contract else 'receipt')]


class PrivateRoom:
    def __init__(self, disconnect):
        self.lock = Lock()
        self.tick = Barrier(2)
        self.created = False
        self.invitation = None
        self.joined = set()
        self.deployed = set()
        self.rounds = 0
        self.receipts = set()
        self.default_invite = False
        self.disconnect = disconnect
        self.dropped = False
        self.events = []


class RoomClient(FakeDevice):
    def __init__(self, room, dungeon, role, clock):
        self.room, self.dungeon, self.role = room, dungeon, role
        self.round = 0
        self.qiling = dungeon == '契灵'
        pages, lobby = creation(dungeon)
        self.lobby = lobby | evidence(('副本组队', '组队上锁'))
        action_group = '契灵' if self.qiling else '副本组队'
        badge = {'魂王': '御魂邀请', '永生之海4层': '永生之海邀请', '日轮之陨3层': '日轮邀请', '契灵': '契灵邀请'}[dungeon]
        card = label(InvitationSenderUI.邀请来源, NAMES['leader'] + '邀请你加入队伍', (41, 183, 145, 29))
        card |= {id(locator(action_group, badge)): (184, 221, 42, 25), id(locator(action_group, '接受邀请1')): ACCEPT}
        friend = label(RecentFriendsUI.昵称, NAMES['member'], (510, 203, 69, 25))
        action = ('qiling_friend_invite', '邀请') if self.qiling else ('team_friend_invite', '组队邀请')
        friend[id(locator(*action))] = INVITE
        start_key = '组队挑战' if self.qiling else '组队挑战新版'
        occupied = self.lobby | evidence(('契灵' if self.qiling else '副本组队', '队友等级框'))
        default = evidence(('team_auto_invite_dialog', 'guards_默认邀请'))
        default[id(locator('team_create_dialog', '组队确认'))] = CONFIRM
        battle = evidence(('battle', '准备_检测在战斗场景'))
        battle[id(BloodUI.bars)] = {'box': BARS[0], 'results': [{'box': box} for box in BARS]}
        reward = '契灵达摩结算' if self.qiling else '组队专用结算'
        frames = [
            *pages, *roster_frames(role, self.qiling and role == 'leader'),
            Frame('idle'), Frame('disconnected', evidence(('加成管理', '探索主界面加成'))),
            Frame('invitation', card, 'room_preset' if self.qiling else 'unlock'),
            Frame('unlock', lobby | evidence(('副本组队', '组队解锁')), 'room_preset'),
            Frame('room_preset', self.lobby | evidence(('team_room', '队伍预设')), 'pick_group'),
            Frame('receipt', self.lobby | evidence(('preset', '预设出战成功')), after_captures=(2, 'lobby')),
            Frame('lobby', self.lobby),
            Frame('vacancy', self.lobby | evidence(('契灵', '点击加号') if self.qiling
                                                   else ('team_room', '第一队友空位')), 'friends'),
            Frame('friends', friend, 'friend_selected'),
            Frame('friend_selected', friend | {id(locator('team_friend_invite', '组队对勾')): (370, 199, 20, 20)},
                  'lobby'),
            Frame('occupied', occupied), Frame('ready', occupied | {id(locator(action_group, start_key)): START}),
            Frame('battle', battle, after_captures=(18, 'reward')),
            Frame('reward', evidence(('结算', 'settlements/' + reward)), 'returned'),
            Frame('default', default, 'lobby'), Frame('returned', occupied | evidence(('副本组队', '返回')), 'exit'),
            Frame('exit', evidence(('副本组队', '确认退出'), ('副本组队', '退出组队确定')), 'explore'),
            Frame('explore', evidence(('加成管理', '探索主界面加成'))),
        ]
        super().__init__(frames, 'home' if role == 'leader' else 'idle', clock)

    def show(self, page):
        if self.current != page:
            self.current, self.scene_captures = page, 0

    def screenshot(self):
        try:
            self.room.tick.wait(timeout=10)
        except BrokenBarrierError:
            pass  # One client may finish before the other exits its room.
        with self.room.lock:
            room = self.room
            if (room.disconnect and room.default_invite and not room.dropped
                    and all((role, 1) in room.receipts for role in NAMES)):
                room.joined.remove('member')
                if not self.qiling:
                    room.deployed.discard('member')
                room.dropped = True
            if (self.role == 'member' and room.dropped and self.role not in room.joined
                    and self.current in ('lobby', 'occupied', 'returned')):
                self.show('disconnected')
            if self.current in ('idle', 'disconnected') and room.invitation == (NAMES['leader'], NAMES[self.role]):
                self.show('invitation')
            if self.current == 'returned' and self.round == 1 and self.role == 'leader' and not room.default_invite:
                self.show('default')
            if self.current in ('lobby', 'vacancy', 'occupied', 'ready', 'returned'):
                if room.rounds > self.round:
                    self.round = room.rounds
                    self.show('battle')
                elif self.current != 'returned' or self.round < 2:
                    if self.role == 'leader' and 'member' not in room.joined:
                        self.show('lobby' if room.invitation else 'vacancy')
                    elif self.role == 'leader' and room.deployed == {'leader', 'member'} and (
                            self.round == 0 or ('member', self.round) in room.receipts):
                        self.show('ready')
                    else:
                        self.show('occupied')
            return super().screenshot()

    def click_area(self, area, **kwargs):
        with self.room.lock:
            page, room = self.current, self.room
            room.events.append((self.role, page, self.round, tuple(area)))
            if page == 'private':
                assert self.role == 'leader' and not room.created
                room.created = True
                room.joined.add('leader')
            elif page == 'friend_selected':
                assert room.created and self.role == 'leader' and tuple(area) == INVITE
                room.invitation = (NAMES['leader'], NAMES['member'])
            elif page == 'invitation':
                assert room.invitation == (NAMES['leader'], NAMES[self.role]) and tuple(area) == ACCEPT
                room.joined.add(self.role)
                room.invitation = None
                if self.qiling and room.dropped:
                    self.frames['invitation'].next_click = 'lobby'
            elif page == 'deploy':
                assert tuple(area) == DEPLOY
                room.deployed.add(self.role)
            elif page == 'default':
                assert self.role == 'leader' and tuple(area) == CONFIRM
                room.default_invite = True
            elif page == 'ready':
                assert self.role == 'leader' and room.joined == {'leader', 'member'} and tuple(area) == START
                room.rounds += 1
            elif page == 'reward':
                room.receipts.add((self.role, self.round))
            return super().click_area(area, **kwargs)


@pytest.mark.parametrize(('dungeon', 'disconnect'), [
    ('魂王', False), ('永生之海4层', False), ('日轮之陨3层', False), ('契灵', False),
    ('永生之海4层', True), ('契灵', True),
])
def test_two_clients_create_invite_change_rosters_mark_and_repeat(dungeon, disconnect, fake_clock):
    room = PrivateRoom(disconnect)
    base = Settings()
    key = 'qiling' if dungeon == '契灵' else 'team'

    def run(role):
        device = RoomClient(room, dungeon, role, fake_clock)
        leader = role == 'leader'
        options = ({'role': role, 'dungeon': dungeon} if key == 'team' else
                   {'mode': role, 'target': '火灵', 'auto_summon': False})
        config = replace(getattr(base, key), **options, times=2, create_room=leader,
                         auto_invite=leader, trusted_friends=(NAMES['member' if leader else 'leader'],),
                         accept_invites='manual' if leader else 'auto_trusted', teammate_wait_seconds=120,
                         preset_enabled=True, preset='日常/' + ROSTERS[role], mark=True, mark_position=POSITIONS[role])
        settings = replace(base, **{key: config})
        try:
            with App.from_runtime(device, navigator=create_navigator(settings)) as app:
                register_guards(app, settings)
                handle, handler = register_tasks(app, settings)[key]
                handle.submit()
                try:
                    app.run(interval=0, raise_on_failure=True)
                except Exception as exc:
                    exc.add_note(f'{role} at {device.current}, room inputs {room.events}')
                    raise
            return handler.result, device
        finally:
            room.tick.abort()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {role: pool.submit(run, role) for role in NAMES}
        for role, future in futures.items():
            result, device = future.result(timeout=30)
            assert result.status is Status.COMPLETED, (result.reason, room.events)
            assert result.details['completed'] == result.details['attacks'] == 2 and device.current == 'explore'
            prefix = '结契' if dungeon == '契灵' and role == 'leader' else ''
            x, _, width, _ = locator('preset', prefix + '预设队名').roi
            team_row = (x + width - 20, ROW[1], 20, ROW[3])
            for page, box in [('pick_group', GROUP), ('pick_team', team_row), ('gear', SOUL), ('deploy', DEPLOY)]:
                assert (page, box) in device.actions
            marks = [(num, box) for who, page, num, box in room.events if who == role and page == 'battle']
            assert marks == [(i, mark_region(BARS, POSITIONS[role])) for i in (1, 2)]
    assert room.default_invite and room.rounds == 2
    assert room.receipts == {(role, n) for role in NAMES for n in (1, 2)}
    invitations = ['friend_selected', 'invitation']
    observed = [page for _, page, _, _ in room.events if page in ('private', *invitations, 'ready', 'default')]
    assert observed == ['private', *invitations, 'ready', 'default', *(invitations if disconnect else []), 'ready']
