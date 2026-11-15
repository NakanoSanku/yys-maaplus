import pytest
from maaplus import Tick, NavigationState
from yys.navigation import Scene, create_navigator
from yys.settings import Settings
from yys.ui.live import LiveUI
from .fakes import FakeDevice, Frame, evidence


@pytest.mark.parametrize('target,frames', [
    (Scene.SOUGENBI, [
        ('home', [('庭院灯笼','加成'),('庭院灯笼','庭院灯笼')]),
        ('explore', [('加成管理','探索主界面加成'),('业原火','御魂入口')]),
        ('selection', [('业原火','御魂选择界面')]),
        ('challenge', [('业原火','业原火式神录')])]),
    (Scene.SPIRIT, [
        ('home', [('庭院灯笼','加成'),('庭院灯笼','庭院灯笼')]),
        ('explore', [('加成管理','探索主界面加成'),('御灵','御灵入口')]),
        ('selection', [('御灵','御灵选择界面')]),
        ('challenge', [('御灵','御灵挑战按钮')])]),
    (Scene.AWAKENING, [
        ('home', [('庭院灯笼','加成'),('庭院灯笼','庭院灯笼')]),
        ('explore', [('加成管理','探索主界面加成'),('觉醒副本','觉醒入口')]),
        ('selection', [('觉醒副本','觉醒之塔'),('觉醒副本','选择火麒麟')]),
        ('challenge', [('觉醒副本','觉醒挑战界面')])]),
])
def test_courtyard_routes(target, frames):
    script = [Frame(name, evidence(*hits), frames[i+1][0] if i+1 < len(frames) else None) for i,(name,hits) in enumerate(frames)]
    if target is Scene.SPIRIT:
        script[-1].hits[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
    device = FakeDevice(script, 'home')
    nav = create_navigator(Settings())
    results = [nav.ensure(target, Tick(device, device.screenshot())) for _ in range(4)]
    assert results == [NavigationState.WAITING]*3 + [NavigationState.READY]
    assert len(device.actions) == 3


def test_returns_through_hub_for_another_task():
    frames = [Frame('s', evidence(('业原火','业原火式神录'),('业原火','业原火返回')), 'selection'),
              Frame('selection', evidence(('业原火','御魂选择界面'),('业原火','业原火返回')), 'explore'),
              Frame('explore', evidence(('加成管理','探索主界面加成'),('进入突破界面','返回庭院')), 'home'),
              Frame('home', evidence(('庭院灯笼','加成')))]
    device = FakeDevice(frames,'s')
    nav = create_navigator(Settings())
    for _ in range(3):
        assert nav.ensure(Scene.COURTYARD, Tick(device,device.screenshot())) is NavigationState.WAITING
    assert nav.ensure(Scene.COURTYARD, Tick(device,device.screenshot())) is NavigationState.READY


def test_unknown_waits_and_manual_solo_has_no_invented_entry():
    nav = create_navigator(Settings())
    device = FakeDevice([Frame('unknown'),Frame('home',evidence(('庭院灯笼','加成')))],'unknown')
    assert nav.ensure(Scene.SOLO,Tick(device,device.screenshot())) is NavigationState.WAITING
    device.current='home'
    assert nav.ensure(Scene.SOLO,Tick(device,device.screenshot())) is NavigationState.FAILED
    with pytest.raises(ValueError,match='not registered'):
        nav.ensure(Scene.SIX_PATHS,Tick(device,device.screenshot()))
    assert not device.actions
