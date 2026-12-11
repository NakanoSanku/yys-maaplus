from yys.console.safety import active_safety_warnings
from yys.handlers.hyakki import THROW
from yys.settings import Settings
from yys.steps import region_box
from yys.ui.screens.hyakki.hyakki_entry import HyakkiAdmissionUI, companion_name
from yys.ui.screens.hyakki.hyakki_throw import HyakkiHUDUI, bean_count_marker

from .fakes import Frame, evidence
from .test_activities import drive, hyakki_tickets, label


def test_dynamic_beans_prioritizes_bubble_then_confirms_high_and_low_throw(fake_clock):
    bubble = (840, 148, 42, 30)
    rare = (424, 354, 58, 32)

    def frames(handler):
        bet = label(handler) | evidence(('准备', '百鬼开始'), ('准备', '百鬼押中'))
        hud = evidence(('hyakki_throw', '百鬼豆袋')) | {id(HyakkiHUDUI.百鬼豆数): {'text': '200'}}
        def slider(level, x):
            return hud | {id(HyakkiHUDUI.投豆滑块): (x - 16, 635, 33, 11),
                          id(bean_count_marker((x, 657))): {'text': str(level)}}
        low, high = slider(1, 228), slider(10, 576)
        return [Frame('entry', hyakki_tickets(3), 'bet'), Frame('bet', bet, 'low'),
                Frame('low', low, 'bubble'), Frame('bubble', low | {id(HyakkiHUDUI.飞行加成): bubble}, 'up'),
                Frame('up', low | {id(HyakkiHUDUI.概率加成中): (40, 45, 34, 19)}, 'rare'),
                Frame('rare', high | {id(HyakkiHUDUI.高价值目标): rare}, 'ordinary'),
                Frame('ordinary', high, 'low-again'), Frame('low-again', low, 'done'),
                Frame('done', evidence(('准备', '百鬼结束')), 'back'), Frame('back', hyakki_tickets(2))]

    device, handler = drive('hyakki', frames, fake_clock, flying_buffs=True, dynamic_beans=True, throw_interval_ms=2500)
    assert handler.completed == 1
    assert device.actions[2:-1] == [
        ('low', region_box(THROW)), ('bubble', bubble), ('up', ((228, 657), (576, 657))),
        ('rare', rare), ('ordinary', ((576, 657), (228, 657))), ('low-again', region_box(THROW))]


def test_invitation_requires_exact_recent_friend_and_verifies_party_before_admission(fake_clock):
    from dataclasses import replace
    name = '同行好友'
    row = (410, 240, 95, 38)
    def frames(handler):
        entry = hyakki_tickets(3)
        return [Frame('invite', entry | {id(HyakkiAdmissionUI.邀请同行): (430, 390, 112, 46)}, 'recent'),
                Frame('recent', {id(HyakkiAdmissionUI.最近好友): (350, 90, 96, 35),
                                 id(companion_name(name, selected=False)): {'text': name, 'box': row}}, 'ready'),
                Frame('ready', entry | {id(companion_name(name, selected=True)): {'text': name, 'box': row}}, 'bet'),
                Frame('bet', label(handler) | evidence(('准备', '百鬼开始'), ('准备', '百鬼押中')), 'ended'),
                Frame('ended', evidence(('准备', '百鬼结束')), 'back'), Frame('back', hyakki_tickets(2))]
    device, handler = drive('hyakki', frames, fake_clock, invite_friend=name)
    assert handler.completed == 1
    assert [scene for scene, _ in device.actions] == ['invite', 'recent', 'ready', 'bet', 'ended']
    settings = Settings()
    settings = replace(settings, hyakki=replace(settings.hyakki, invite_friend=name))
    assert 'hyakki.invite_friend' in {w['key'] for w in active_safety_warnings(settings, 'hyakki')}
