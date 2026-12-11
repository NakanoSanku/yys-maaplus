from dataclasses import replace
from maaplus import App, DONE, ExecutionContext, TaskFailedError, Tick, script
import pytest

from yys.guards import invitation_guard
from yys.handlers.bounty import destination, friend_invite_row, invite_collaborator, runnable_cards
from yys.handlers.hero_skill import priority_card
from yys.ui import GROUPS, locator
from yys.ui.screens.hero.hero_skill_upgrade import HeroSkillUpgradeUI
from yys.settings import Settings
from yys.tasks import find_task
from .fakes import FakeDevice, Frame, evidence


def screen(hits, clock):
    device = FakeDevice([Frame('page', hits)], 'page', clock)
    return device, ExecutionContext('测试', started_monotonic=clock[0])


@pytest.mark.parametrize('route,marker', [('exploration', '探索地点'), ('soul', '御魂地点'), ('awakening', '觉醒地点')])
def test_new_bounty_routes_require_a_matching_forward_in_same_row(route, marker, fake_clock):
    button = (1072, 405, 60, 32)
    device, context = screen({id(locator('bounty_locations', marker)): (620, 403, 78, 28),
                              id(locator('悬赏封印', '前往')): button}, fake_clock)
    tick = Tick(device, device.screenshot(), context)
    assert destination(tick, route) == (route, button)
    assert destination(tick, 'auto') is None


@pytest.mark.parametrize('sender,accepted', [('同伴', True), ('同伴2', False)])
def test_bounty_stamina_whitelist_requires_exact_inviter(sender, accepted, fake_clock):
    hits = evidence(('悬赏协作', '悬赏封印'), ('悬赏协作', '悬赏封印接受'), ('悬赏协作', '悬赏封印拒绝'),
                    ('bounty_invitation', '体力'))
    hits[id(locator('bounty_invitation', '邀请来源'))] = {'text': '邀请人：' + sender}
    device, context = screen(hits, fake_clock)
    for _ in range(2):
        invitation_guard(Tick(device, device.screenshot(), context), 'jade_and_stamina', ('同伴',))
    action = '悬赏封印接受' if accepted else '悬赏封印拒绝'
    assert device.actions == [('page', tuple(GROUPS['悬赏协作'].CLICK_AREAS[action]))]


def test_outgoing_bounty_invite_and_skill_priority_use_named_card(fake_clock):
    box = (460, 203, 95, 36)
    invite = (842, 201, 52, 39)
    rows = {'results': [{'text': '同伴', 'box': box}, {'text': '邀请', 'box': invite},
                        {'text': '邀请', 'box': (841, 351, 52, 39)}]}
    hits = evidence(('bounty_list', '邀请列表')) | {id(locator('bounty_list', '好友行')): rows,
        id(HeroSkillUpgradeUI.技能卡名称): {'results': [{'text': '希望技能', 'box': box}, {'text': '普通技能', 'box': invite}]}}
    device, context = screen(hits, fake_clock)
    tick = Tick(device, device.screenshot(), context)
    assert friend_invite_row(tick, ['同伴']) == ('同伴', invite)
    assert friend_invite_row(tick, ['同行']) is None
    assert priority_card(tick, ['未出现', '希望技能', '普通技能']) == ('希望技能', box)


@pytest.mark.parametrize('received', [True, False])
def test_stamina_cooperation_requires_own_progress_and_card_specific_receipt(received, fake_clock):
    board = evidence(('bounty_list', '悬赏封印界面')) | {
        id(locator('bounty_list', '体力悬赏')): {'text': '体力', 'box': (210, 545, 55, 34)},
        id(locator('bounty_list', '卡片邀请')): (210, 405, 60, 30),
        id(locator('bounty_list', '委托进度')): {'text': '1/3', 'box': (220, 472, 46, 24)}}
    friend = evidence(('bounty_list', '邀请列表')) | {id(locator('bounty_list', '好友行')): {'results': [
        {'text': '同伴', 'box': (400, 253, 80, 34)}, {'text': '邀请', 'box': (822, 252, 65, 37)}]}}
    ack = {**board, id(locator('bounty_list', '卡片已邀请')): {'text': '已邀请', 'box': (209 if received else 506, 405, 74, 30)}}
    device = FakeDevice([Frame('board', board, 'friends'), Frame('friends', friend, 'return'), Frame('return', ack)], 'board', fake_clock)

    @script
    def run(s):
        assert not runnable_cards(s.tick, 'fight', ())
        card, = runnable_cards(s.tick, 'fight', ('同伴',))
        assert (yield from invite_collaborator(s, card, ('同伴',), 2500)) == '同伴'
        return DONE

    with App.from_runtime(device) as app:
        app.task('悬赏协作专项', run, retries=0).submit()
        if received:
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='未见回执'):
                app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('board', (210, 405, 60, 30)), ('friends', (822, 252, 65, 37))]


def test_registered_hero_skill_selects_priority_card_verifies_mark_and_confirms(fake_clock):
    from .fakes import page_label
    from .test_dungeon_flows import explore, run_task
    spec = find_task('hero_skill')
    page = evidence((spec.group, spec.challenges[0]), (spec.group, spec.locked[0])) | page_label('hero_skill')
    card = (697, 271, 84, 35)
    choice = evidence((spec.group, '技能确定')) | {id(HeroSkillUpgradeUI.技能卡名称): {'results': [
        {'text': '鬼火', 'box': (260, 271, 84, 35)}, {'text': '破势', 'box': card}]}}
    selected = choice | {id(HeroSkillUpgradeUI.选中标记): {'text': '已选', 'box': (701, 301, 81, 30)}}
    frames = [Frame('challenge', page, 'battle'), Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/' + spec.success[0])), 'choose'),
              Frame('choose', choice, 'selected'), Frame('selected', selected, 'back'),
              Frame('back', page | evidence((spec.group, '退出')), 'selection'),
              Frame('selection', evidence((spec.group, '鬼兵演武副本'), (spec.group, '退出')), 'explore'), explore()]
    settings = Settings()
    settings = replace(settings, hero_skill=replace(settings.hero_skill, upgrade_skill=True, skill_priority=('未出现', '破势', '鬼火')))
    device, handler = run_task('hero_skill', frames, fake_clock, settings=settings)
    assert handler.completed == 1
    assert ('choose', card) in device.actions and [n for n, _ in device.actions].count('selected') == 1


def test_registered_digui_skips_reflect_marks_verified_blood_bar_and_favorites_fast_win(fake_clock, monkeypatch):
    from yys.decisions import mark_region
    from yys.steps import BloodUI
    from yys.ui.digui import marker
    from yys.ui.screens.digui.digui_challenge import DiguiChallengeUI as UI
    from .test_dungeon_flows import digui_level, digui_slot_strip, run_task
    monkeypatch.setattr('yys.handlers.digui.challenge_hour', lambda: True)
    defaults = Settings()
    settings = replace(defaults, digui=replace(defaults.digui, mark=True, mark_position=2, avoid_modifiers=('反伤', '魅妖'),
                                                favorite_fast=True, start_wait_seconds=0))
    home = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'), ('地域鬼王', '返回庭院'))
    hot = home | digui_slot_strip(1) | evidence(('地域鬼王', '热门'), ('digui_hot_list', '热门列表上半')) | {
        id(marker('challenge', 0, 0)): (900, 240, 50, 40), id(marker('challenge', 0, 1)): (900, 394, 50, 40)}
    base = digui_level(1) | evidence(('地域鬼王', '地鬼挑战按钮'), ('地域鬼王', '地鬼上锁'), ('地域鬼王', '极'))
    filtered = base | evidence(('地域鬼王', '地鬼红叉')) | {id(UI.挑战词条): {'text': '敌方拥有反伤效果'}}
    allowed = base | {id(UI.挑战词条): {'text': '敌方速度提高'}}
    bars = [(x - 51, 297, 102, 6) for x in (220, 420, 640, 860, 1060)] + [(589, 437, 102, 6)]
    battle = evidence(('副本组队', '检测在战斗场景'), ('battle', '准备_检测在战斗场景')) | {
        id(BloodUI.bars): {'results': [{'box': box, 'text': ''} for box in bars]}}
    frames = [Frame('home', home, 'hot'), Frame('hot', hot, 'blocked'), Frame('blocked', filtered, 'home2'),
              Frame('home2', home, 'hot2'), Frame('hot2', hot, 'allowed'), Frame('allowed', allowed, 'battle'),
              Frame('battle', battle, 'reward'), Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'fast'),
              Frame('fast', allowed | evidence(('digui_challenge', '收藏')), 'favorited'),
              Frame('favorited', allowed | evidence(('digui_challenge', '已收藏'), ('地域鬼王', '地鬼红叉')), 'end'),
              Frame('end', home | digui_slot_strip(0), 'courtyard'), Frame('courtyard', evidence(('庭院灯笼', '加成')))]
    device, handler = run_task('digui', frames, fake_clock, settings=settings)
    assert handler.result.details['filtered'] == handler.result.details['favorites_added'] == 1
    assert ('battle', mark_region(bars, 2)) in device.actions
    assert ('hot', (900, 240, 50, 40)) in device.actions and ('hot2', (900, 394, 50, 40)) in device.actions
