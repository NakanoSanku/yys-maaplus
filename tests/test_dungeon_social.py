from dataclasses import replace
import pytest
from maaplus import App, DONE, TaskFailedError, script
from yys.settings import Settings
from yys.handlers.team import invite_recent
from yys.handlers.qiling import create
from yys.handlers.qiling import Invite
from yys.navigation import create_navigator, Scene
from yys.guards import register_guards
from yys.handlers.common import navigate
from .fakes import Frame, FakeDevice, evidence


def test_team_create_room_graph_requires_setting_and_selected_dungeon(fake_clock):
    base = Settings()
    settings = replace(base, team=replace(base.team, role='leader',create_room=True))
    frames = [Frame('home',evidence(('庭院灯笼','加成'), ('副本组队','体力'), ('副本组队','组队入口')),'list'),
              Frame('list',evidence(('副本组队','组队选择界面'), ('副本组队','御魂选择一')),'soul'),
              Frame('soul',evidence(('副本组队','组队选择界面'), ('副本组队','层'), ('副本组队','御魂'), ('副本组队','魂十')),'selected'),
              Frame('selected',evidence(('副本组队','组队选择界面'), ('副本组队','层'), ('副本组队','御魂'),
                    ('副本组队','魂十层'), ('副本组队','创建队伍')),'permission'),
              Frame('permission',evidence(('副本组队','权限未勾选')),'checked'),
              Frame('checked',evidence(('副本组队','权限已勾选')),'room'),
              Frame('room',evidence(('副本组队','组队界面')))]
    device = FakeDevice(frames,'home',fake_clock)
    with App.from_runtime(device,navigator=create_navigator(settings)) as app:
        app.task('creation',lambda tick:DONE,context=Scene.TEAM_ROOM,navigation_max_steps=100).submit()
        app.run(interval=0,raise_on_failure=True)
    assert [name for name,_ in device.actions] == ['home','list','soul','selected','permission','checked']
    assert dict(device.actions)['checked'] == (818,567,115,47)


def test_invite_friend_disabled_is_zero_input(fake_clock):
    device = FakeDevice([Frame('empty',evidence(('副本组队','第二队友空位')))],'empty',fake_clock)
    @script
    def run(s):
        assert not (yield from invite_recent(s,Settings().team))
        return DONE
    with App.from_runtime(device) as app:
        app.task('invite',run).submit()
        app.run(interval=0,raise_on_failure=True)
    assert not device.actions


@pytest.mark.parametrize('after_invite', ['ready', 'flash', 'stuck'])
def test_two_person_invite_selects_one_recent_friend_and_confirms_return(fake_clock, after_invite):
    config = replace(Settings().team, role='leader', invite_friends=True, wait_timeout_ms=2000)
    panel = evidence(('副本组队','组队邀请'))
    room = evidence(('team_room', '组队界面'))
    destination = {'ready': 'room', 'flash': 'flash', 'stuck': 'blocked'}[after_invite]
    frames = [Frame('empty',evidence(('副本组队','第二队友空位')),'panel'),
              Frame('panel',{**panel,**evidence(('副本组队','组队最近'))},'recent'),
              Frame('recent',panel,'checked'),
              Frame('checked', panel | evidence(('副本组队','组队对勾')), destination),
              Frame('flash', room, after_captures=(1, 'blocked')),
              Frame('blocked', room | panel, after_captures=(1, 'room') if after_invite == 'flash' else None),
              Frame('room', room)]
    device = FakeDevice(frames,'empty',fake_clock)
    @script
    def run(s):
        assert (yield from invite_recent(s,config))
        return DONE
    with App.from_runtime(device) as app:
        app.task('invite', run, retries=0).submit()
        if after_invite == 'stuck':
            with pytest.raises(TaskFailedError, match='提交组队邀请后未确认返回房间'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
            assert device.captures - max(device.acted) == (2 if after_invite == 'ready' else 4)
    assert dict(device.actions)['recent'] == (513,192,112,71)
    assert [name for name,_ in device.actions] == ['empty','panel','recent','checked']


def test_qiling_leader_private_creation_and_friend_invite(fake_clock):
    config = replace(Settings().qiling,mode='leader')
    frames = [Frame('help',evidence(('契灵','求援')),'permission'),
              Frame('permission',evidence(('契灵','不公开_未勾选')),'checked'),
              Frame('checked',evidence(('契灵','不公开_已勾选')),'room'),
              Frame('room',evidence(('契灵','组队挑战'), ('契灵','点击加号')),'invite'),
              Frame('invite',evidence(('契灵','邀请')),'friends'),
              Frame('friends',evidence(('契灵','邀请'), ('契灵','最近组队')),'selected'),
              Frame('selected',evidence(('契灵','邀请')),'joined'),
              Frame('joined',evidence(('契灵','组队挑战'), ('契灵','队友等级框')))]
    device = FakeDevice(frames,'help',fake_clock)
    @script
    def run(s):
        yield from create(s,config)
        yield from Invite().wait(s,config)
        return DONE
    with App.from_runtime(device) as app:
        app.task('leader',run).submit()
        app.run(interval=0,raise_on_failure=True)
    assert device.current == 'joined'
    assert [name for name,_ in device.actions] == ['help','permission','checked','room','invite','friends','selected']
