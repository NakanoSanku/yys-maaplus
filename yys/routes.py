"""导航路线：每日（庭院、商店、寄养、结界）、副本（秘闻、英杰、契灵）和组队房间的场景与连线。"""

from .decisions import qiling_map, steady_box
from .dungeon_choices import TEAM_SOUL_DUNGEONS
from .handlers.shop import gift_offer, gift_shelf
from .logic import explain
from .navigation import Scene, SIX_PATHS_LOBBIES, six_paths_hub, six_paths_lobby
from .steps import boxes, close_blessing_dialog, now, region_box
from .ui import any_hit, click, click_any, GROUPS, locator
from .ui.screens.activities.activity_overview import ActivityOverviewUI
from .ui.screens.activities.monthly_genji import MonthlyGenjiUI
from .ui.screens.activities.ultra_campaign import UltraCampaignUI
from .ui.screens.battle.preset import RosterPresetUI
from .ui.screens.bounty.bounty_locations import is_location as bounty_location
from .ui.screens.common.reward_dialog import AGENCY_REWARD_CLOSE_AREAS, agency_reward_visible
from .ui.screens.courtyard.courtyard import CourtyardEntryUI
from .ui.screens.courtyard.martial_hall import MartialHallUI
from .ui.screens.courtyard.town import TownUI
from .ui.screens.courtyard.town_guide import TownGuideUI
from .ui.screens.courtyard.town_mode import TownModeUI
from .ui.screens.daily.blessing_dialog import blessing_dialog_visible
from .ui.screens.daily.gallery import GalleryUI
from .ui.screens.daily.jiwen import CLICK_AREAS as JIWEN_CLICK_AREAS, jiwen_page
from .ui.screens.daily.signin import signin_card_visible
from .ui.screens.duel.duel_match import is_lobby as duel_lobby
from .ui.screens.duel.duel_ranking_prompt import DuelRankingPromptUI
from .ui.screens.duel.duel_win_reward import win_reward_open as duel_reward_open
from .ui.screens.foster.foster_placement import FOSTER_ENTRY_AREA
from .ui.screens.guild.yinjie_challenge import challenge_open as yinjie_challenge_open
from .ui.screens.guild.yinjie_map import YinjieMapUI
from .ui.screens.hero.hero_experience_challenge import HeroExperienceChallengeUI
from .ui.screens.hero.hero_experience_cost import HeroExperienceCostUI
from .ui.screens.hero.hero_skill_challenge import HeroSkillChallengeUI
from .ui.screens.hyakki.hyakki_bet import HyakkiBetUI, exit_prompt as hyakki_exit_prompt
from .ui.screens.hyakki.hyakki_entry import is_entry as hyakki_entry
from .ui.screens.hyakki.hyakki_entry import title_marker as hyakki_title
from .ui.screens.liudao.six_paths_picker import SixPathsPickerUI
from .ui.screens.qiling.qiling_map import QilingMapUI, dismiss_search_card_prompt, map_overlay_open, target_count
from .ui.screens.qiling.qiling_search_settings import QilingSearchSettingsUI, search_settings_open
from .ui.screens.qiling.qiling_team_room import team_room as qiling_team_room
from .ui.screens.secret.secret_selection import SecretSelectionUI
from .ui.screens.team.team_create_dialog import TeamCreateLiveUI


# ── 组队房间路线 ────────────────────────────────────────────────

TARGETS = {'魂十': ('魂十', '魂十层'), '魂土': ('魂土', '魂土一'),
           '魂王': ('魂王', '魂王一'), '虚无': ('御魂虚无', '御魂虚无1')}


def authorized(config):
    if config.role != 'leader' or not config.create_room:
        raise RuntimeError('Room creation disabled; start in an existing team room')


def team_entry(tick, config):
    if not config.create_room:
        return  # members wait for invitations; leaders require an existing room
    authorized(config)
    if not tick.match(locator('team_room', '体力')) and click(tick, 'courtyard', '副本组队_庭院加成'):
        return
    click(tick, 'team_selection', '组队入口')


def select_dungeon(tick, config):
    authorized(config)
    state = tick.state.setdefault('team_selection', {'left_swipes': 0, 'right_swipes': 0})
    if now(tick) < state.get('next', 0):
        return
    normal, selected = TARGETS[config.dungeon]
    ready = any_hit(tick, 'team_selection', ('层',)) and any_hit(tick, 'team_selection', ('御魂',))
    if ready:
        key = selected if tick.match(locator('副本组队', selected)) else normal
    else:
        key = '御魂选择' if tick.match(locator('team_selection', '御魂选择')) else '御魂选择一'
    hit = tick.match(locator('副本组队', key))
    current = boxes(hit)
    target = steady_box(state.get('boxes', ()), current)
    state['boxes'] = current
    if hit and target is None:
        return
    if ready and target and key == selected:
        click(tick, 'team_create_dialog', '创建队伍')
    elif ready and target and click(tick, '副本组队', normal):
        pass
    elif not ready and target and click(tick, 'team_selection', key):
        pass
    else:
        counter = 'right_swipes' if ready else 'left_swipes'
        limit = 10 if ready else 6
        if state[counter] >= limit:
            raise RuntimeError('Team dungeon not found after bounded scrolling')
        count = state[counter]
        x, first, second = (500, 555, 190) if ready else (170, 302, 551)
        if count >= limit // 2:
            first, second = second, first
        tick.swipe([(x, first), (x, second)], duration=650)
        state[counter] += 1
    state['next'] = now(tick) + 1200


def create_room(tick, config):
    authorized(config)
    if now(tick) < tick.state.get('team_create_next', 0):
        return
    difficulty = locator('team_create_dialog', TEAM_SOUL_DUNGEONS[config.dungeon])
    if not tick.match(TeamCreateLiveUI.御魂副本) or not tick.match(difficulty):
        if click(tick, 'team_create_dialog', '取消建房'):
            tick.state['team_create_next'] = now(tick) + 1200
        return
    if click(tick, 'team_create_dialog', '权限未勾选'):
        tick.state['team_create_next'] = now(tick) + 1200
        return
    if tick.match(locator('team_create_dialog', '权限已勾选')) and click(tick, 'team_create_dialog', '提交建房'):
        tick.state['team_create_next'] = now(tick) + 1200
        tick.state['team_create_submitted'] = True


# ── 副本路线 ────────────────────────────────────────────────────
# Round 4 graph. Every new marker/region is UNVERIFIED on live screenshots.

# Observations older than this belong to an earlier visit. It must exceed the slowest
# expected tick: live 2026-11-13 ticks took ~12 s with every debug image saved, and a
# 2.5 s window discarded every observation, so the entry was never clicked.
STALE_OBSERVATION_MS = 15000
RECLICK_DELAY_MS = 4000


class StableLink:
    def __init__(self, group, keys, *, scope=None):
        self.group = group
        self.keys = keys
        self.state_key = ('route', group, keys, scope)

    def __call__(self, tick):
        state = tick.state.setdefault(self.state_key, {})
        if now(tick) - state.get('last', now(tick)) > STALE_OBSERVATION_MS:
            state.clear()
        state['last'] = now(tick)
        if now(tick) < state.get('next', 0):
            return
        key = next((key for key in self.keys if tick.match(locator(self.group, key))), None)
        current = boxes(tick.match(locator(self.group, key))) if key else ()
        target = steady_box(state.get('boxes', ()), current)
        state['boxes'] = current
        if target:
            if state.get('attempts', 0) >= 6:
                raise RuntimeError(f'Navigation unchanged: {self.group}/{key}')
            click(tick, self.group, key)
            state['attempts'] = state.get('attempts', 0) + 1
            # Live 2026-11-13: 1.2 s after the 契灵之境 click the explore page was still shown,
            # and a second click landed on the loaded page and opened 术印联结. Wait longer and
            # require two fresh observations before clicking again.
            state['next'] = now(tick) + RECLICK_DELAY_MS
            state['boxes'] = ()


def register_dungeon_scenes(nav):
    nav.scene(Scene.SIX_PATHS, six_paths_hub)
    for scene, marker in SIX_PATHS_LOBBIES.items():
        nav.scene(scene, lambda tick, marker=marker: six_paths_lobby(tick, marker))
    nav.scene(Scene.CONTRACT_SEARCH_SETTINGS, search_settings_open)
    nav.scene(Scene.CONTRACT_MAP_OVERLAY, map_overlay_open)
    nav.scene(Scene.TEAM_EXIT, locator('副本组队', '确认退出'))
    # The permission artwork can match the exploration map while a dungeon is opening.
    nav.scene(Scene.TEAM_CREATE, lambda tick: any_hit(tick, 'team_create_dialog', ('权限未勾选', '权限已勾选'))
              and bool(tick.match(TeamCreateLiveUI.建房标题)))
    nav.scene(Scene.CONTRACT_SUMMON, lambda tick: any_hit(tick, '契灵', ('全部召唤', '鸣契召唤')))
    nav.scene(Scene.CONTRACT_TEAM, qiling_team_room)
    definitions = (
        (Scene.CONTRACT, '契灵', ('契灵上锁', '契灵解锁', '求援')),
        (Scene.DIGUI_CHALLENGE, '地域鬼王', ('地鬼上锁', '地鬼解锁', '地鬼挑战按钮')),
        (Scene.DIGUI, '地域鬼王', ('筛选',)),
        (Scene.SECRET_STORY, '秘闻副本', ('秘闻剧情界面',)),
        (Scene.SECRET_SELECT, '秘闻副本', ('进入秘闻',)),
        (Scene.TEAM_ROOM, '副本组队', ('组队界面', '组队上锁', '组队解锁')),
        (Scene.TEAM_SELECT, '副本组队', ('组队选择界面',)),
        (Scene.PRESET, '预设阵容', ('预设滑块',)),
    )
    for scene, group, keys in definitions:
        nav.scene(scene, lambda tick, group=group, keys=keys: any_hit(tick, group, keys))
    # The legacy 契灵/契灵之境 template is only the glyph 境: it matched 兵藏秘境 live and no
    # longer matches the current title bar, so it is not a scene marker.
    nav.scene(Scene.CONTRACT_SELECT, lambda tick: bool(tick.match(QilingMapUI.qiling_title)))
    nav.scene(Scene.CONTRACT_REGIONS, QilingMapUI.地域页标题)
    nav.scene(Scene.HERO_EXPERIENCE_COST, HeroExperienceCostUI.消耗五勾玉)
    nav.scene(Scene.HERO_EXPERIENCE, lambda tick: bool(tick.match(HeroExperienceChallengeUI.hero_experience_label))
              and any_hit(tick, 'hero_experience_challenge', ('经验本已上锁', '经验本未上锁')))
    nav.scene(Scene.HERO_SKILL, lambda tick: bool(tick.match(HeroSkillChallengeUI.hero_skill_label))
              and any_hit(tick, 'hero_skill_challenge', ('秘境上锁', '秘境解锁', '梦墟上锁', '梦墟解锁')))
    nav.scene(Scene.HERO_TRIAL, lambda tick: any_hit(tick, 'hero_selection', ('英杰经验本_鬼兵演武副本', '英杰经验本_传承试炼副本'))
              or any_hit(tick, 'hero_selection', ('英杰技能本_鬼兵演武副本', '英杰技能本_传承试炼副本')))


def register_dungeon_links(nav, settings):
    def link(source, target, group, *keys):
        nav.link(source, target, StableLink(group, keys, scope=source))

    link(Scene.EXPLORE, Scene.DIGUI, '地域鬼王', '地鬼入口')
    nav.link(Scene.EXPLORE, Scene.SIX_PATHS, StableLink('explore', ('六道快捷入口', '六道之门入口'), scope=Scene.EXPLORE))
    nav.link(Scene.SIX_PATHS, Scene.EXPLORE, six_paths_back_link(Scene.SIX_PATHS))
    for scene, banner in ((Scene.LIUDAO, '月之海'), (Scene.LIUDAO_JUE, '孔雀国')):
        nav.link(Scene.SIX_PATHS, scene, six_paths_lobby_link(banner))
        nav.link(scene, Scene.SIX_PATHS, six_paths_back_link(scene))
    link(Scene.DIGUI_CHALLENGE, Scene.DIGUI, '地域鬼王', '地鬼红叉')
    link(Scene.DIGUI, Scene.EXPLORE, '地域鬼王', '返回庭院')
    nav.link(Scene.DIGUI, Scene.DIGUI_CHALLENGE, digui_target)
    link(Scene.EXPLORE, Scene.SECRET_SELECT, '秘闻副本', '秘闻副本入口')
    nav.link(Scene.SECRET_SELECT, Scene.SECRET, secret_entry)
    nav.link(Scene.SECRET_STORY, Scene.SECRET, secret_story)
    link(Scene.SECRET, Scene.SECRET_SELECT, '秘闻副本', '秘闻界面关闭', '返回一')
    link(Scene.SECRET_SELECT, Scene.EXPLORE, '秘闻副本', '一键返回', '返回二')
    nav.link(Scene.EXPLORE, Scene.HERO_TRIAL, lambda tick: StableLink(
        '英杰技能本' if tick.context.task_name == '英杰技能本' else '英杰经验本', ('英杰试炼入口',),
        scope=Scene.EXPLORE)(tick))
    for scene, group in ((Scene.HERO_EXPERIENCE, '英杰经验本'), (Scene.HERO_SKILL, '英杰技能本')):
        link(Scene.HERO_TRIAL, scene, group, '鬼兵演武副本', '传承试炼副本')
        link(scene, Scene.HERO_TRIAL, group, '退出')
    link(Scene.HERO_EXPERIENCE_COST, Scene.HERO_EXPERIENCE, 'hero_experience_cost', '取消')
    nav.link(Scene.HERO_TRIAL, Scene.EXPLORE, lambda tick: StableLink(
        '英杰技能本' if tick.context.task_name == '英杰技能本' else '英杰经验本', ('退出',),
        scope=Scene.HERO_TRIAL)(tick))
    link(Scene.EXPLORE, Scene.CONTRACT_SELECT, '契灵', '契灵之境入口')
    link(Scene.CONTRACT_REGIONS, Scene.CONTRACT_SELECT, '契灵', '契灵返回')
    nav.link(Scene.CONTRACT_SEARCH_SETTINGS, Scene.CONTRACT_SELECT, close_qiling_search_settings)
    nav.link(Scene.CONTRACT_MAP_OVERLAY, Scene.CONTRACT_SELECT, close_qiling_map_overlay)
    nav.link(Scene.CONTRACT_SELECT, Scene.CONTRACT, lambda tick: contract_entry(tick, settings.qiling.target))
    link(Scene.CONTRACT, Scene.CONTRACT_SELECT, '契灵', '契灵返回')
    link(Scene.CONTRACT_SUMMON, Scene.CONTRACT_SELECT, '契灵', '契灵红叉')
    link(Scene.CONTRACT_SELECT, Scene.EXPLORE, '契灵', '契灵返回')
    link(Scene.CONTRACT_TEAM, Scene.TEAM_EXIT, '副本组队', '取消组队', '返回')
    link(Scene.TEAM_ROOM, Scene.TEAM_EXIT, '副本组队', '取消组队', '返回')
    link(Scene.TEAM_EXIT, Scene.EXPLORE, '副本组队', '退出组队确定')
    link(Scene.TEAM_SELECT, Scene.COURTYARD, '副本组队', '返回')
    nav.link(Scene.COURTYARD, Scene.TEAM_SELECT, lambda tick: team_entry(tick, settings.team))
    nav.link(Scene.TEAM_SELECT, Scene.TEAM_CREATE, lambda tick: select_dungeon(tick, settings.team))
    link(Scene.TEAM_CREATE, Scene.TEAM_SELECT, 'team_create_dialog', '取消建房')
    nav.link(Scene.TEAM_CREATE, Scene.TEAM_ROOM, lambda tick: create_room(tick, settings.team))


def six_paths_back_link(source):
    def back(tick):
        # The navigator already recognized the source page on this screenshot.
        last_page, retry_at, attempts = tick.state.get('six_paths_back', (None, 0, 0))
        current = now(tick)
        if last_page is not source or current - retry_at > STALE_OBSERVATION_MS:
            retry_at = attempts = 0
        if current < retry_at or tick.match(locator('liudao_map', '场景加载')):
            return False
        if attempts >= 6 and tick.match(locator('六道椒图', '左上角返回')):
            raise RuntimeError('Navigation unchanged: 六道椒图/左上角返回')
        if not click(tick, '六道椒图', '左上角返回', post_delay=100):
            return False
        tick.state['six_paths_back'] = (source, now(tick) + RECLICK_DELAY_MS, attempts + 1)
        return True

    return back


def six_paths_lobby_link(banner):
    change = StableLink('six_paths_selection', ('更替副本',))
    choose = StableLink('six_paths_picker', (banner + '图标',))
    enter = StableLink('six_paths_selection', (banner,))

    def advance(tick):
        if tick.match(SixPathsPickerUI.更替标题):
            return choose(tick)
        if tick.match(locator('six_paths_selection', banner)):
            return enter(tick)
        return change(tick)

    return advance


def close_qiling_search_settings(tick):
    if tick.match(QilingSearchSettingsUI.搜索规则标题):
        return tick.click_area((628, 508, 26, 22))
    return click(tick, 'qiling_search_settings', '搜索设置取消')


def close_qiling_map_overlay(tick):
    if close := tick.match(QilingMapUI.说明关闭):
        return close.click()
    if tick.match(QilingMapUI.强力探查符标题):
        return dismiss_search_card_prompt(tick)
    if tick.match(locator('reward_dialog', '每周商店_获得奖励')):
        return tick.click_area((609, 480, 64, 40))


def secret_entry(tick):
    state = tick.state.setdefault('secret_entry', {'selected': False})
    if now(tick) < state.get('next', 0):
        return
    corners = boxes(tick.match(SecretSelectionUI.选中副本右上角))
    if corners:
        state['selected'] = any(426 <= x <= 447 and 138 <= y <= 154 for x, y, _, _ in corners)
    key = '进入秘闻' if state['selected'] else '选择秘闻'
    if click(tick, '秘闻副本', key):
        state['selected'] = not state['selected']
        state['next'] = now(tick) + 1500


def secret_story(tick):
    if tick.match(locator('secret_story', '秘闻剧情界面')):
        return tick.click_area(region_box(GROUPS['秘闻副本'].DATA['秘闻剧情点击区域']))


def digui_target(tick):
    marker = tick.state.get('digui_target')
    if marker is None:
        raise RuntimeError('Digui target must be selected by gameplay')
    hit = tick.match(marker)
    if hit:
        return hit.click()


def contract_entry(tick, target):
    """New 契灵之境 map: open the target's 结契 page only when it has been found (×N).

    Searching (探查) spends 体力 and belongs to the qiling flow, never to navigation.
    """
    from .handlers.qiling import TARGET_REGIONS
    in_heian, index = qiling_map(target)
    state = tick.state.setdefault('contract_entry', {})
    if not in_heian or now(tick) < state.get('next', 0):
        return
    if target_count(tick, index) > 0:
        tick.click_area(region_box(TARGET_REGIONS[index]))
        state['next'] = now(tick) + RECLICK_DELAY_MS


# ── 每日路线 ────────────────────────────────────────────────────
# Legacy daily/foster routes; live confidence is documented separately.

def area(tick, group, key):
    left, top, right, bottom = GROUPS[group].DATA[key]
    return tick.click_area((left, top, right - left, bottom - top))


AGENCY_ENTRY_RETRY_MS = 2500
AGENCY_SEARCH_PANS = ((640, 925), (925, 355), (355, 640))


def enter_courtyard_agency(tick):
    state = tick.state.setdefault('courtyard_agency_entry', {'next': 0, 'pan': 0})
    current = now(tick)
    if current < state['next']:
        return False
    state['next'] = current + AGENCY_ENTRY_RETRY_MS
    entry = tick.match(CourtyardEntryUI.庭院事务清单) or tick.match(locator('庭院事务', '庭院事务'))
    if entry:
        explain(tick, '点击小纸人头顶的庭院事务清单', box=entry.box)
        return entry.click()

    # Scan in both directions below the scene's controls when the little paper doll's badge is out of view.
    start, end = AGENCY_SEARCH_PANS[state['pan']]
    state['pan'] = (state['pan'] + 1) % len(AGENCY_SEARCH_PANS)
    explain(tick, '庭院事务清单未显示，横移庭院查找入口', start_x=start, end_x=end)
    return tick.swipe([(start, 550), (end, 550)], duration=550)


def close_agency_reward(tick):
    if signin_card_visible(tick):
        return False
    if not agency_reward_visible(tick):
        tick.state.pop('agency_reward_close', None)
        return False
    attempts, retry_at = tick.state.get('agency_reward_close', (0, 0))
    if now(tick) < retry_at:
        return True
    if attempts >= 4:
        raise TimeoutError('庭院事务领取成功弹窗未能关闭')
    # 换空白位置重试，并给关闭动画和丢失的输入留出余量。
    area = AGENCY_REWARD_CLOSE_AREAS[attempts % len(AGENCY_REWARD_CLOSE_AREAS)]
    if not tick.click_area(area):
        raise RuntimeError('庭院事务领取成功弹窗关闭点击失败')
    tick.state['agency_reward_close'] = attempts + 1, now(tick) + 1000
    return True


def register_scenes(nav, settings):
    # The 吉闻 title is still visible behind the greeting dialog.
    nav.scene(Scene.JIWEN_BLESSING_DIALOG, blessing_dialog_visible)
    nav.scene(Scene.JIWEN, jiwen_page)
    nav.scene(Scene.ROSTER_PRESETS, lambda tick: bool(
        tick.match(RosterPresetUI.式神录标题) and tick.match(RosterPresetUI.式神录队伍预设)))
    nav.scene(Scene.ROSTER, RosterPresetUI.式神录标题)
    nav.scene(Scene.ACTIVITY_OVERVIEW, ActivityOverviewUI.标题)
    nav.scene(Scene.ULTRA_CAMPAIGN, UltraCampaignUI.标题)
    nav.scene(Scene.MONTHLY_GENJI, MonthlyGenjiUI.标题)
    nav.scene(Scene.YINJIE_CHALLENGE, yinjie_challenge_open)
    nav.scene(Scene.YINJIE_MAP, YinjieMapUI.标题)
    bet_title = hyakki_title(settings.hyakki.page_title or '百鬼夜行', task_key='hyakki')
    nav.scene(Scene.HYAKKI, lambda tick: hyakki_entry(tick) or (
        tick.context.task_name == '百鬼夜行' and (
            hyakki_exit_prompt(tick) or bool(tick.match(HyakkiBetUI.百鬼开始) and tick.match(bet_title)))))
    nav.scene(Scene.TOWN_MODE, TownModeUI.町中模式标题)
    nav.scene(Scene.TOWN_GUIDE, lambda tick: bool(
        tick.match(TownGuideUI.町中设置路径) and tick.match(TownGuideUI.町中提示继续)))
    nav.scene(Scene.MARTIAL_HALL, lambda tick: bool(
        tick.match(MartialHallUI.武馆返回) and tick.match(MartialHallUI.斗技招牌)))
    nav.scene(Scene.DUEL, duel_lobby)
    nav.scene(Scene.TOWN, lambda tick: bool(
        tick.match(TownUI.町中返回) and tick.match(TownUI.百鬼夜行招牌)))
    # The shrine control stays visible behind both the shelf and the product dialog.
    nav.scene(Scene.MERIT_SHOP_DIALOG, lambda tick: bool(tick.match(locator('merit_shop', '弹窗后货架标题')))
              and bool(tick.match(locator('shop_purchase_dialog', '功勋购买'))))
    nav.scene(Scene.MERIT_SHOP, locator('merit_shop', '货架标题'))
    nav.scene(Scene.BARRIER_INVITES, lambda tick: bool(
        tick.match(locator('barrier_invites', '标题')) and tick.match(locator('barrier_invites', '关闭'))))
    nav.scene(Scene.BARRIER_CARDS, lambda tick: bool(
        tick.match(locator('barrier_cards', '标题'))
        and tick.match(locator('barrier_cards', '关闭'))
        and not tick.match(locator('barrier_invites', '标题'))
        and not tick.match(locator('barrier_invite_edit', '人数标题'))))
    nav.scene(Scene.FOSTER_LIST, lambda tick: bool(
        tick.match(locator('foster_friends', '列表标题')) or tick.match(locator('guild', '进入结界2'))))
    nav.scene(Scene.BOUNTY_LOCATION, bounty_location)
    nav.scene(Scene.SHOP_DIALOG, lambda tick: any_hit(
        tick, 'shop_purchase_dialog', ('金币购买', '勋章购买', '友情点购买'))
        and (bool(tick.match(locator('shop_purchase_dialog', '全买')))
             or bool(tick.match(locator('shop_purchase_dialog', '商品标题')))))
    definitions = (
        (Scene.FOSTER_TIME, '寄养', ('剩余时间',)),
        # The own panel's record sign identifies the page even when the friend's
        # occupied slot also matches the placement success badge.
        (Scene.FOSTER, '寄养', ('寄养界面',)),
        # After a successful placement the slot shows the placed card and 结界好友位 misses
        # (live 2026-11-14); 寄养成功_友 marks the same page.
        (Scene.FOSTER_FRIEND, '寄养', ('结界好友位', '寄养成功_友')),
        (Scene.BARRIER, '寄养', ('结界换肤',)),
        (Scene.MAIL, '领取邮箱', ('一键领取', '一键已读', '删除已读', '无邮件')),
        (Scene.COURTYARD_AGENCY, '庭院事务', ('日常未点击', '日常已点击', '领取成功界面')),
        (Scene.BOUNTY_FRAGMENT, '悬赏封印', ('式神碎片挑战',)),
        # Auto.js 秘闻副本.js:46-48 accepts the formation lock icon (locked or unlocked) or the
        # challenge button; live 2026-11-13 the button template missed while 秘闻解锁 hit.
        (Scene.SECRET, '秘闻副本', ('秘闻上锁', '秘闻解锁', '秘闻挑战')),
        (Scene.BOUNTY, '悬赏封印', ('悬赏封印界面',)),
        (Scene.SHRINE, 'shrine', ('功勋商店卡片', '功勋商店标题')),
        (Scene.GUILD_INFO, '每周商店', ('神社',)),
        (Scene.GUILD, '寄养', ('进入结界',)),
        (Scene.WEEKLY_SHOP, '每周商店', ('特殊', '勋章', '友情页')),
        (Scene.FRIENDS, '一键每日', ('吉闻图色',)),
        (Scene.SHARE, 'share', ('绘卷微信按钮',)),
        (Scene.PAINTING, '一键每日', ('分享蓝票_绘卷分享',)),
        (Scene.FLOWER, '一键每日', ('花合战问号',)),
    )
    for scene, group, keys in definitions:
        nav.scene(scene, lambda tick, group=group, keys=keys: any_hit(tick, group, keys))
    # Dismissing the reward can leave the offer dialog over the daily shelf.
    nav.scene(Scene.SHOP_GIFT_DIALOG, gift_offer)
    nav.scene(Scene.SHOP_GIFT, gift_shelf)
    nav.scene(Scene.SHOP, lambda tick: bool(tick.match(locator('shop_gifts', '礼包屋'))))
    # Live 2026-11-14: after cancelling a foster the game shows the friend's barrier main
    # page; nothing recognised it, so the flow could not return. Title + house icon.
    nav.scene(Scene.FRIEND_BARRIER, lambda tick: bool(tick.match(locator('foster_friends', '好友寄养界面')))
              and bool(tick.match(locator('explore', '寄养_返回庭院'))))
    nav.scene(Scene.GALLERY_DETAIL, lambda tick: bool(tick.match(GalleryUI.首领详情关闭))
              and bool(tick.match(locator('gallery', '分享蓝票_式神绘卷'))))
    nav.scene(Scene.GALLERY, lambda tick: bool(tick.match(GalleryUI.gallery_boss_label))
              or bool(tick.match(locator('gallery', '分享蓝票_图鉴首领'))))



def gallery_boss(tick):
    """图鉴 hall -> 首领: legacy markers first, else the icon just above the live 首领 label."""
    if click(tick, 'gallery', '分享蓝票_图鉴首领'):
        return True
    label = tick.match(GalleryUI.gallery_boss_label)
    if not label:
        return False
    x, y, width, height = label.box
    return bool(tick.click_area((x, y - 45, width, 40)))



def shop_gift_entry(tick):
    """商店 -> 礼包屋 -> 日常 tab.

    Live 2026-11-13 (奇惠购物节): extra event tabs pushed 日常 below the visible tab list,
    and re-clicking 礼包屋 forever never revealed it (Auto.js 商店购买.js:107-123 only clicks
    礼包屋 three times). Click 礼包屋 once, then scroll only the right-hand tab list.
    """
    state = tick.state.setdefault('shop_gift_entry', {'opened': False, 'next': 0, 'scrolls': 0})
    current = now(tick)
    if current - state.get('last', current) > STALE_OBSERVATION_MS:
        state.clear()
        state.update(opened=False, next=0, scrolls=0)
    state['last'] = current
    action = state.get('action')
    if action == 'daily' and current < state['next']:
        return False
    previous = state.get('daily_box')
    daily = tick.match(locator('shop_gifts', '商店日常'))
    state['daily_box'] = visible = daily.box if daily else None
    if visible is not None:
        if action in ('open', 'scroll'):
            if previous is None or not steady_box((previous,), (visible,)):
                return False
        elif current < state['next']:
            return False
        if click(tick, 'shop_gifts', '商店日常'):
            state.update(action='daily', next=current + 1500, daily_box=None, scrolls=0)
            return True
        return False
    if current < state['next']:
        return False
    state['next'] = current + 1500
    if not state['opened'] or state.get('scrolls', 0) >= 6:
        if click(tick, 'shop_gifts', '礼包屋'):
            state.update(action='open', opened=True, scrolls=0)
            return True
        return False
    scrolls = state.get('scrolls', 0)
    state['action'] = 'scroll'
    state['scrolls'] = scrolls + 1
    points = [(1210, 520), (1210, 220)] if scrolls < 3 else [(1210, 220), (1210, 520)]
    return bool(tick.swipe(points, duration=700))


def shop_return_home(tick):
    return click_any(tick, '商店购买', ('返回庭院', '返回'))



FOSTER_LIST_RECLICK_MS = 3000


def foster_list_entry(tick):
    """式神育成 + -> friend list. Live 2026-11-14: the list animates in; re-tapping + before
    进入结界2 showed closed it again (14 taps in a loop). Wait between taps."""
    state = tick.state.setdefault('foster_list_entry', {'next': 0})
    if now(tick) < state['next']:
        return False
    state['next'] = now(tick) + FOSTER_LIST_RECLICK_MS
    return bool(tick.click_area(FOSTER_ENTRY_AREA))


FRIEND_ENTER_RECLICK_MS = 3000


def friend_barrier_entry(tick):
    """Friend list -> friend's foster panel. Live 2026-11-16: the navigator tapped 进入结界2
    again while the barrier was loading; the extra tap landed outside the panel that had just
    opened and closed it. Wait between taps, like foster_list_entry."""
    state = tick.state.setdefault('friend_barrier_entry', {'next': 0})
    if now(tick) < state['next']:
        return False
    clicked = click(tick, 'guild', '进入结界2')
    if clicked:
        state['next'] = now(tick) + FRIEND_ENTER_RECLICK_MS
    return clicked


def friend_foster_panel(tick):
    """Friend's barrier main page -> its foster panel: the 式神育成 board, at the same place as
    in one's own barrier (BARRIER -> FOSTER)."""
    state = tick.state.setdefault('friend_foster_panel', {'next': 0})
    if now(tick) < state['next']:
        return False
    state['next'] = now(tick) + FRIEND_ENTER_RECLICK_MS
    return bool(tick.click_area((599, 296, 31, 91)))


def scroll_entry(tick, group, key):
    if group == '寄养' and click(tick, group, key):
        return True
    if tick.match(locator('courtyard', '一键每日_加号按钮')):
        return click(tick, group, key)
    return area(tick, '一键每日', '打开卷轴区域')


def enter_guild(tick):
    # The courtyard can still be visible while the guild is loading. In the
    # 2026-12-05 run, a second tap on the guild icon landed over the guild chat bar.
    if now(tick) < tick.state.get('guild_entry_retry_at', 0):
        return False
    if not scroll_entry(tick, '寄养', '阴阳寮'):
        return False
    tick.state['guild_entry_retry_at'] = now(tick) + RECLICK_DELAY_MS
    return True


def close_jiwen(tick):
    explain(tick, '在吉闻页点击返回好友列表', cleanup=True)
    return tick.click_area(JIWEN_CLICK_AREAS['吉闻界面'])


def close_friends(tick):
    if click(tick, '一键每日', '吉闻图色_关闭'):
        explain(tick, '在好友列表点击返回庭院', cleanup=True)
        return True
    return False


def register_links(nav):
    def link(source, target, group, key):
        nav.link(source, target, lambda tick: click(tick, group, key))

    nav.link(Scene.COURTYARD, Scene.ROSTER, StableLink('courtyard', ('式神录入口', '式神录文字'), scope=Scene.COURTYARD))
    nav.link(Scene.ROSTER, Scene.ROSTER_PRESETS, StableLink('preset', ('式神录预设',), scope=Scene.ROSTER))
    nav.link(Scene.ROSTER, Scene.COURTYARD, StableLink('preset', ('式神录返回',), scope=Scene.ROSTER))
    nav.link(Scene.ROSTER_PRESETS, Scene.COURTYARD, StableLink('preset', ('式神录返回',), scope=Scene.ROSTER_PRESETS))
    open_ultra_activity = StableLink('activity_overview', ('前往活动',), scope=Scene.ULTRA_CAMPAIGN)
    open_genji_activity = StableLink('activity_overview', ('前往活动',), scope=Scene.MONTHLY_GENJI)
    choose_genji = StableLink('activity_overview', ('源氏秘造活动标签', '源氏秘造活动'), scope=Scene.MONTHLY_GENJI)

    def enter_ultra_campaign(tick):
        if tick.match(ActivityOverviewUI.祸至无日横幅):
            return open_ultra_activity(tick)
        hit = tick.match(ActivityOverviewUI.侧栏文字)
        rows = tuple(zip(hit.texts, hit.boxes)) if hit else ()
        if not rows and hit and hit.text and hit.box:
            rows = ((hit.text, hit.box),)
        for text, box in rows:
            if '祸至无日' in text:
                return tick.click_area(box)
        return False

    nav.link(Scene.COURTYARD, Scene.ACTIVITY_OVERVIEW, StableLink('courtyard', ('版本活动入口',), scope=Scene.COURTYARD))
    nav.link(Scene.ACTIVITY_OVERVIEW, Scene.ULTRA_CAMPAIGN, enter_ultra_campaign)
    nav.link(Scene.ACTIVITY_OVERVIEW, Scene.MONTHLY_GENJI,
             lambda tick: open_genji_activity(tick) if tick.match(ActivityOverviewUI.源氏秘造横幅)
             else choose_genji(tick))
    nav.link(Scene.ULTRA_CAMPAIGN, Scene.ACTIVITY_OVERVIEW, StableLink('ultra_campaign', ('返回',), scope=Scene.ULTRA_CAMPAIGN))
    nav.link(Scene.MONTHLY_GENJI, Scene.ACTIVITY_OVERVIEW, StableLink('monthly_genji', ('返回',), scope=Scene.MONTHLY_GENJI))
    nav.link(Scene.ACTIVITY_OVERVIEW, Scene.COURTYARD, StableLink('activity_overview', ('返回',), scope=Scene.ACTIVITY_OVERVIEW))
    nav.link(Scene.COURTYARD, Scene.TOWN, StableLink('courtyard', ('町中招牌',)))
    nav.link(Scene.TOWN_MODE, Scene.TOWN_GUIDE, StableLink('town_mode', ('町中模式关闭',)))
    nav.link(Scene.TOWN_GUIDE, Scene.TOWN, StableLink('town_guide', ('町中提示继续',)))
    nav.link(Scene.TOWN, Scene.COURTYARD, StableLink('town', ('町中返回',)))
    nav.link(Scene.TOWN, Scene.MARTIAL_HALL, StableLink('town', ('町中武馆招牌',)))
    nav.link(Scene.MARTIAL_HALL, Scene.TOWN, StableLink('martial_hall', ('武馆返回',)))
    nav.link(Scene.MARTIAL_HALL, Scene.DUEL, StableLink('martial_hall', ('斗技招牌',)))
    duel_return = StableLink('duel_match', ('斗技返回',))
    duel_dismiss = StableLink('duel_ranking_prompt', ('取消',))
    duel_reward = StableLink('duel_win_reward', ('点击屏幕继续',))

    def leave_duel(tick):
        if tick.match(DuelRankingPromptUI.排名展示提示):
            return duel_dismiss(tick)
        if duel_reward_open(tick):
            return duel_reward(tick)
        return duel_return(tick)

    nav.link(Scene.DUEL, Scene.MARTIAL_HALL, leave_duel)
    nav.link(Scene.TOWN, Scene.HYAKKI, StableLink('town', ('百鬼夜行招牌',)))
    nav.link(Scene.HYAKKI, Scene.TOWN, StableLink('hyakki_entry', ('百鬼入口关闭',)))
    link(Scene.COURTYARD, Scene.MAIL, '领取邮箱', '邮箱入口图片')
    link(Scene.MAIL, Scene.COURTYARD, '领取邮箱', '红叉')
    nav.link(Scene.COURTYARD, Scene.COURTYARD_AGENCY, enter_courtyard_agency)
    nav.link(Scene.COURTYARD_AGENCY, Scene.COURTYARD,
             lambda tick: close_agency_reward(tick) or click(tick, '庭院事务', '返回'))
    nav.link(Scene.COURTYARD, Scene.SHOP, lambda tick: scroll_entry(tick, '每周商店', '加号按钮_商店'))
    nav.link(Scene.SHOP, Scene.SHOP_GIFT, shop_gift_entry)
    link(Scene.SHOP_GIFT_DIALOG, Scene.SHOP, 'shop_gifts', '每日礼包')
    nav.link(Scene.SHOP_GIFT, Scene.COURTYARD, shop_return_home)
    link(Scene.SHOP, Scene.WEEKLY_SHOP, '每周商店', '杂货铺')
    link(Scene.SHOP_GIFT, Scene.WEEKLY_SHOP, '每周商店', '杂货铺')
    link(Scene.WEEKLY_SHOP, Scene.SHOP, '每周商店', '一键返回')
    nav.link(Scene.SHOP, Scene.COURTYARD, shop_return_home)
    nav.link(Scene.SHOP_DIALOG, Scene.WEEKLY_SHOP,
             lambda tick: area(tick, '每周商店', '购买弹窗关闭区域'))
    nav.link(Scene.COURTYARD, Scene.GUILD, enter_guild)
    link(Scene.GUILD, Scene.COURTYARD, '庭院事务', '阴阳寮返回')
    link(Scene.GUILD, Scene.YINJIE_MAP, 'guild', '阴界之门入口')
    link(Scene.YINJIE_MAP, Scene.GUILD, 'yinjie_map', '返回')
    link(Scene.YINJIE_MAP, Scene.YINJIE_CHALLENGE, 'yinjie_map', '阴界之门入口')
    link(Scene.YINJIE_CHALLENGE, Scene.YINJIE_MAP, 'yinjie_challenge', '关闭')
    link(Scene.GUILD, Scene.BARRIER, '寄养', '进入结界')
    link(Scene.BARRIER, Scene.GUILD, '寄养', '一键返回')
    nav.link(Scene.BARRIER, Scene.BARRIER_CARDS, StableLink('barrier', ('结界卡入口',)))
    nav.link(Scene.BARRIER_CARDS, Scene.BARRIER, StableLink('barrier_cards', ('关闭',)))
    nav.link(Scene.BARRIER_INVITES, Scene.BARRIER_CARDS, StableLink('barrier_invites', ('关闭',)))
    link(Scene.FRIEND_BARRIER, Scene.COURTYARD, '寄养', '返回庭院')
    nav.link(Scene.BARRIER, Scene.FOSTER, lambda tick: tick.click_area((599, 296, 31, 91)))
    link(Scene.FOSTER, Scene.BARRIER, '寄养', '寄养界面')
    nav.link(Scene.FOSTER, Scene.FOSTER_LIST, foster_list_entry)
    link(Scene.FOSTER_TIME, Scene.FOSTER, '寄养', '剩余时间')
    link(Scene.FOSTER_LIST, Scene.FOSTER, '寄养', '寄养返回')
    nav.link(Scene.FOSTER_LIST, Scene.FOSTER_FRIEND, friend_barrier_entry)
    nav.link(Scene.FRIEND_BARRIER, Scene.FOSTER_FRIEND, friend_foster_panel)
    # Live 2026-11-14: 寄养返回 here leads to the friend's barrier main page, not the list.
    link(Scene.FOSTER_FRIEND, Scene.FRIEND_BARRIER, '寄养', '寄养返回')
    link(Scene.GUILD, Scene.GUILD_INFO, '每周商店', '寮信息')
    link(Scene.GUILD_INFO, Scene.SHRINE, '每周商店', '神社')
    nav.link(Scene.SHRINE, Scene.MERIT_SHOP,
             lambda tick: click_any(tick, 'shrine', ('功勋商店卡片', '功勋商店标题')))
    nav.link(Scene.SHRINE, Scene.DOJO_OVERVIEW, StableLink('shrine', ('道馆卡片',)))
    nav.link(Scene.DOJO_OVERVIEW, Scene.SHRINE, StableLink('dojo_overview', ('返回',)))
    nav.link(Scene.MERIT_SHOP_DIALOG, Scene.MERIT_SHOP, lambda tick: tick.click_area((237, 115, 20, 16)))
    link(Scene.MERIT_SHOP, Scene.SHRINE, '每周商店', '功勋商店退出')
    link(Scene.SHRINE, Scene.GUILD, '每周商店', '一键返回')
    link(Scene.GUILD_INFO, Scene.GUILD, '每周商店', '一键返回')
    nav.link(Scene.COURTYARD, Scene.BOUNTY, StableLink('courtyard', ('悬赏封印入口', '悬赏对勾入口', '封')))
    link(Scene.BOUNTY, Scene.COURTYARD, '悬赏封印', '悬赏封印界面')
    nav.link(Scene.BOUNTY_LOCATION, Scene.BOUNTY, lambda tick: (
        click(tick, 'bounty_locations', '关闭目标') or click(tick, '悬赏封印', '发现地点')))
    nav.link(Scene.BOUNTY_FRAGMENT, Scene.EXPLORE, lambda tick: (
        click(tick, '进入突破界面', '返回庭院') or click(tick, '悬赏封印', '发现地点关闭')))
    # Round 4 supplies the secret challenge -> selection -> Explore route.
    nav.link(Scene.COURTYARD, Scene.FRIENDS, lambda tick: scroll_entry(tick, '一键每日', '加号按钮_好友'))
    link(Scene.FRIENDS, Scene.JIWEN, '一键每日', '吉闻图色')
    nav.link(Scene.JIWEN_BLESSING_DIALOG, Scene.JIWEN, close_blessing_dialog)
    nav.link(Scene.JIWEN, Scene.FRIENDS, close_jiwen)
    nav.link(Scene.FRIENDS, Scene.COURTYARD, close_friends)
    nav.link(Scene.COURTYARD, Scene.FLOWER, lambda tick: scroll_entry(tick, '一键每日', '加号按钮_花合战'))
    nav.link(Scene.FLOWER, Scene.COURTYARD, lambda tick: area(tick, '一键每日', '花合战返回区域'))
    # The source locates 图鉴 from the opened scroll at this named click region.
    nav.link(Scene.COURTYARD, Scene.GALLERY, gallery_entry)
    nav.link(Scene.GALLERY, Scene.GALLERY_DETAIL, gallery_boss)
    nav.link(Scene.GALLERY_DETAIL, Scene.GALLERY, StableLink('gallery', ('首领详情关闭',)))
    link(Scene.GALLERY_DETAIL, Scene.PAINTING, 'gallery', '分享蓝票_式神绘卷')
    link(Scene.PAINTING, Scene.SHARE, '一键每日', '分享蓝票_绘卷分享')
    link(Scene.SHARE, Scene.PAINTING, '一键每日', '分享蓝票_分享返回')
    nav.link(Scene.PAINTING, Scene.GALLERY_DETAIL, StableLink('share', ('分享蓝票_分享返回',)))
    nav.link(Scene.GALLERY, Scene.COURTYARD, lambda tick: click(tick, 'gallery', '分享蓝票_图鉴返回')
             or bool((hit := tick.match(GalleryUI.gallery_back)) and hit.click()))


def gallery_entry(tick):
    if tick.match(locator('courtyard', '一键每日_加号按钮')):
        return tick.click_area((74, 608, 75, 81))
    return area(tick, '一键每日', '打开卷轴区域')
