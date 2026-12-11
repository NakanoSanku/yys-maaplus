"""导航路线：每日（庭院、商店、寄养、结界）、副本（秘闻、英杰、契灵）和组队房间的场景与连线。"""

from .decisions import qiling_map, steady_box
from .ui.skin_calibration import calibrated_label_box, click_courtyard_label
from .dungeon_choices import TEAM_EXTRA_DUNGEONS, TEAM_SOUL_DUNGEONS
from .team_dungeons import select_target, target_confirmed
from .contract_regions import ContractRegion
from .handlers.shop import gift_offer as gift_offer, gift_shelf as gift_shelf
from .logic import explain
from .navigation import (
    Scene,
    SIX_PATHS_LOBBIES as SIX_PATHS_LOBBIES,
    screen_markers as screen_markers,
    six_paths_hub as six_paths_hub,
    six_paths_lobby as six_paths_lobby,
)
from .steps import InputGate, boxes, close_blessing_dialog as close_blessing_dialog, now, region_box
from .ui import any_hit, click, click_any as click_any, GROUPS, locator
from .ui.screens.activities.activity_overview import ActivityOverviewUI as ActivityOverviewUI
from .ui.screens.activities.monthly_genji import MonthlyGenjiUI as MonthlyGenjiUI
from .ui.screens.activities.ultra_campaign import UltraCampaignUI as UltraCampaignUI
from .ui.screens.battle.preset import RosterPresetUI as RosterPresetUI
from .ui.screens.common.reward_dialog import AGENCY_REWARD_CLOSE_AREAS, agency_reward_visible
from .ui.screens.courtyard.courtyard import CourtyardEntryUI
from .ui.screens.courtyard.martial_hall import MartialHallUI as MartialHallUI
from .ui.screens.courtyard.town import TownUI, town_home as town_home
from .ui.screens.courtyard.town_guide import TownGuideUI as TownGuideUI
from .ui.screens.courtyard.town_mode import TownModeUI as TownModeUI
from .ui.screens.guild.guild_activities import guild_wish_visible
from .ui.screens.daily.blessing_dialog import blessing_dialog_visible as blessing_dialog_visible
from .ui.screens.daily.gallery import GalleryUI
from .ui.screens.daily.jiwen import CLICK_AREAS as JIWEN_CLICK_AREAS, jiwen_page as jiwen_page
from .ui.screens.daily.signin import signin_card_visible
from .ui.screens.digui.digui_filter import DiguiFilterUI
from .ui.screens.duel.duel_ranking_prompt import DuelRankingPromptUI as DuelRankingPromptUI
from .ui.screens.exploration.delegation import delegation_scene as delegation_scene
from .ui.screens.foster.foster_placement import FOSTER_ENTRY_AREA
from .ui.screens.guild.yinjie_map import YinjieMapUI as YinjieMapUI
from .ui.screens.hero.hero_experience_challenge import HeroExperienceChallengeUI as HeroExperienceChallengeUI
from .ui.screens.hero.hero_experience_cost import HeroExperienceCostUI as HeroExperienceCostUI
from .ui.screens.hero.hero_selection import HeroSelectionUI
from .ui.screens.hero.hero_skill_challenge import HeroSkillChallengeUI as HeroSkillChallengeUI
from .ui.screens.hyakki.hyakki_bet import HyakkiBetUI as HyakkiBetUI
from .ui.screens.liudao.six_paths_picker import SixPathsPickerUI
from .ui.screens.qiling.qiling_map import (
    QilingMapUI,
    dismiss_search_card_prompt,
    map_overlay_open as map_overlay_open,
    target_count,
)
from .ui.screens.qiling.qiling_search_settings import (
    QilingSearchSettingsUI,
    search_settings_open as search_settings_open,
)
from .ui.screens.secret.secret_selection import SecretSelectionUI
from .ui.screens.team.team_create_dialog import TeamCreateLiveUI
from .ui.screens.team.yokai_seal import YokaiSealUI as YokaiSealUI
from .ui.screens.bounty import bounty_locations as _bounty_locations
from .ui.screens.duel import duel_match as _duel_match, duel_win_reward as _duel_win_reward
from .ui.screens.guild import yinjie_challenge as _yinjie_challenge
from .ui.screens.hyakki import hyakki_bet as _hyakki_bet, hyakki_entry as _hyakki_entry
from .ui.screens.qiling import qiling_team_room as _qiling_team_room
from .ui.screens.team import yokai_seal as _yokai_seal
from .dungeon_routing import register_dungeon_links as register_dungeon_links
from .dungeon_routing import register_dungeon_scenes as register_dungeon_scenes
from .menu_routing import register_links as register_links
from .menu_routing import register_scenes as register_scenes
from .menu_routing import shop_gift_entry as shop_gift_entry
from .menu_routing import shop_return_home as shop_return_home

# Keep the original callback bindings available to callers and route registration.
bounty_location = _bounty_locations.is_location
duel_lobby = _duel_match.is_lobby
duel_reward_open = _duel_win_reward.win_reward_open
yinjie_challenge_open = _yinjie_challenge.challenge_open
hyakki_exit_prompt = _hyakki_bet.exit_prompt
hyakki_entry = _hyakki_entry.is_entry
hyakki_title = _hyakki_entry.title_marker
qiling_team_room = _qiling_team_room.team_room
yokai_lobby_open = _yokai_seal.lobby_open


# ── 组队房间路线 ────────────────────────────────────────────────

TARGETS = {'魂十': ('魂十', '魂十层'), '魂土': ('魂土', '魂土一'),
           '魂王': ('魂王', '魂王一'), '虚无': ('御魂虚无', '御魂虚无1')}


def shrine_entrance(tick):
    import numpy as np
    if any_hit(tick, 'shrine', ('功勋商店牌题', '功勋商店卡片')):
        return True
    marker = locator('shrine', '功勋商店标题')
    image = getattr(tick, 'image', None)
    if isinstance(image, np.ndarray) and image.shape[:2] == (720, 1280):
        x, y, w, h = marker.roi
        b, g, r = image[y:y+h:2, x:x+w:2, :3].astype(np.int16).transpose(2, 0, 1)
        # The title is written in dark warm ink on a cream shop card.
        paper = (r > 145) & (g > 120) & (r - b > 16) & (r >= g)
        ink = (r < 175) & (g < 120) & (r - b > 15)
        if paper.mean() < .12 or ink.mean() < .025:
            return False
    return bool(tick.match(marker))


def guild_info(tick):
    return bool(tick.match(locator('每周商店', '神社'))) and not (guild_wish_visible(tick) or shrine_entrance(tick))


def courtyard_home(tick):
    return bool(tick.match(locator('庭院灯笼', '加成')) and not tick.match(TownUI.庭院路标))


def authorized(config):
    if config.role != 'leader' or not config.create_room:
        raise RuntimeError('Room creation disabled; start in an existing team room')


def team_entry(tick, config):
    matching = getattr(tick.context, 'task_name', '') == '妖气封印'
    if not matching and not config.create_room:
        return  # members wait for invitations; leaders require an existing room
    if not matching:
        authorized(config)
    if not tick.match(locator('team_room', '体力')) and click(tick, 'courtyard', '副本组队_庭院加成'):
        return
    click(tick, 'team_selection', '组队入口')


def select_dungeon(tick, config):
    authorized(config)
    if config.dungeon in TEAM_EXTRA_DUNGEONS:
        return select_target(tick, config.dungeon)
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
    if config.dungeon in TEAM_EXTRA_DUNGEONS:
        verified = target_confirmed(tick, config.dungeon)
    else:
        difficulty = locator('team_create_dialog', TEAM_SOUL_DUNGEONS[config.dungeon])
        verified = tick.match(TeamCreateLiveUI.御魂副本) and tick.match(difficulty)
    if not verified:
        tick.state.pop('team_extra_selection', None)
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
    def __init__(self, group, keys, *, scope=None, skin_label=None):
        self.group = group
        self.keys = keys
        self.skin_label = skin_label
        self.state_key = ('route', group, keys, scope)

    def __call__(self, tick):
        state = tick.state.setdefault(self.state_key, {})
        if now(tick) - state.get('last', now(tick)) > STALE_OBSERVATION_MS:
            state.clear()
        state['last'] = now(tick)
        if now(tick) < state.get('next', 0):
            return
        calibrated = calibrated_label_box(tick, self.skin_label) if self.skin_label else None
        key = None
        if calibrated:
            current = (calibrated,)
        else:
            key = next((key for key in self.keys if tick.match(locator(self.group, key))), None)
            current = boxes(tick.match(locator(self.group, key))) if key else ()
        target = steady_box(state.get('boxes', ()), current)
        state['boxes'] = current
        if target:
            if state.get('attempts', 0) >= 6:
                raise RuntimeError(f'Navigation unchanged: {self.group}/{key or self.skin_label}')
            if calibrated:
                if not tick.click_area(target):
                    raise RuntimeError(f'点击失败: {self.group}/{self.skin_label}')
            else:
                click(tick, self.group, key)
            state['attempts'] = state.get('attempts', 0) + 1
            # Live 2026-11-13: 1.2 s after the 契灵之境 click the explore page was still shown,
            # and a second click landed on the loaded page and opened 术印联结. Wait longer and
            # require two fresh observations before clicking again.
            state['next'] = now(tick) + RECLICK_DELAY_MS
            state['boxes'] = ()


class LeaveContractRegions(StableLink):
    def __call__(self, tick):
        switch = tick.state.get('contract_entry', {}).get('region')
        if switch and switch.current != '逢魔之原':
            switch.select(tick, '逢魔之原', map_visible=False)
        else:
            super().__call__(tick)


def battle_preset_open(tick):
    if tick.match(locator('preset', '阴界预设边框')):
        return True
    slider = tick.match(locator('preset', '预设滑块'))
    if slider and (edge := tick.match(locator('preset', '预设轨道底角'))):
        return abs(slider.box[0] + 2 - edge.box[0]) <= 4
    return False


def close_battle_preset(tick):
    gate = tick.state.setdefault('close_battle_preset', InputGate())
    for key in ('预设轨道底角', '阴界预设边框', '预设滑块'):
        if hit := tick.match(locator('preset', key)):
            if gate.target(tick, key, hit.box, (208, 668, 230, 48)):
                tick.state['await_preset_close'] = True
            return


def six_paths_back_link(source):
    def back(tick):
        if source is Scene.SIX_PATHS and (picker := tick.match(SixPathsPickerUI.更替标题)):
            gate = tick.state.setdefault('close_six_paths_picker', InputGate())
            if not tick.match(locator('liudao_map', '场景加载')):
                gate.target(tick, '更替标题', picker.box, (942, 617, 30, 22))
            return False
        tick.state.pop('close_six_paths_picker', None)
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


def dismiss_secret_opening(tick):
    marker = SecretSelectionUI.每周挑战开启
    gate = tick.state.setdefault('secret_opening_close', InputGate())
    if (hit := tick.match(marker)) and hit.box:
        # The banner can intercept a click anywhere. Use the non-interactive
        # lower margin so a late dismissal leaves the underlying list alone.
        return gate.target(tick, '秘闻挑战开启', hit.box, (599, 673, 64, 24))
    gate.previous = None


def close_secret_selection(tick):
    if not tick.match(SecretSelectionUI.每周挑战开启):
        if tick.match(SecretSelectionUI.返回):
            return StableLink('secret_selection', ('返回',), scope=Scene.SECRET_SELECT)(tick)
        return StableLink('秘闻副本', ('一键返回', '返回二'), scope=Scene.SECRET_SELECT)(tick)


def secret_entry(tick):
    if tick.match(SecretSelectionUI.每周挑战开启):
        return
    tick.state.pop('secret_opening_close', None)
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


def digui_map_exit():
    close_drawer = StableLink('digui_filter', ('地图返回',), scope='地鬼热门抽屉')
    leave_map = StableLink('digui_filter', ('地图返回',), scope=Scene.DIGUI)
    legacy_back = StableLink('地域鬼王', ('返回庭院',), scope=Scene.DIGUI)

    def close(tick):
        if tick.match(DiguiFilterUI.热门抽屉标题) or tick.match(DiguiFilterUI.热门):
            tick.state.pop(leave_map.state_key, None)
            return close_drawer(tick) if tick.match(DiguiFilterUI.地图返回) else legacy_back(tick)
        tick.state.pop(close_drawer.state_key, None)
        if tick.match(DiguiFilterUI.地图返回):
            return leave_map(tick)
        return legacy_back(tick)

    return close


def hero_trial_entry(group, entrance):
    start_trial = StableLink(group, (entrance,), scope=Scene.HERO_TRIAL)
    open_picker = StableLink('hero_selection', ('切换英杰',), scope=Scene.HERO_TRIAL)

    def enter(tick):
        target = tick.state.get('hero_target')
        if target:
            if target != '源赖光' or not tick.match(HeroSelectionUI.源赖光头像):
                tick.state.pop(start_trial.state_key, None)
                return open_picker(tick)
            tick.state['hero_verified'] = target
        return start_trial(tick)

    return enter


def pick_hero(tick):
    target = tick.state.get('hero_target')
    if not target:
        return StableLink('hero_selection', ('英杰技能本_退出',), scope=Scene.HERO_PICKER)(tick)
    if target == '藤原道长':
        if tick.match(HeroSelectionUI.藤原道长灰卡):
            raise RuntimeError('当前账号的藤原道长未解锁')
        raise RuntimeError('当前界面未能核对藤原道长的可用状态')
    if target == '源赖光' and tick.match(HeroSelectionUI.源赖光卡):
        return StableLink('hero_selection', ('源赖光卡',), scope=Scene.HERO_PICKER)(tick)


def contract_entry(tick, target):
    """New 契灵之境 map: open the target's 结契 page only when it has been found (×N).

    Searching (探查) spends 体力 and belongs to the qiling flow, never to navigation.
    """
    from .handlers.qiling import TARGET_REGIONS
    in_heian, index = qiling_map(target)
    state = tick.state.setdefault('contract_entry', {})
    if now(tick) < state.get('next', 0):
        return
    if not in_heian and not state.setdefault('region', ContractRegion()).select(tick, '逢魔之原', map_visible=True):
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


def agency_scene(tick):
    if any_hit(tick, 'agency', ('事务清单标题', '领取清单标题')):
        return True
    if not any_hit(tick, '庭院事务', ('日常未点击', '日常已点击', '领取成功界面')):
        return False
    # Brightening the guild hall can make its right column match the legacy daily tab.
    return not (tick.match(locator('guild', '进入结界')) and tick.match(locator('guild', '寮信息')))


def soul_cleanup_scene(tick):
    if tick.match(locator('soul_inventory', '奉纳神赐')):
        return True
    if tick.match(locator('soul_inventory', '御魂标题')) and tick.match(locator('soul_inventory', '库容图标')):
        return bool(tick.match(locator('soul_inventory', '整理已选'))) and not any_hit(
            tick, 'soul_inventory', ('装配已选', '奉纳已选'))
    # The older client has different chrome. Its template also resembles the
    # modern inactive offering lantern and cannot identify a modern scene.
    return any_hit(tick, 'soul_inventory', ('进入奉纳', '已弃置界面'))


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


def gallery_boss(tick):
    """图鉴 hall -> 首领: legacy markers first, else the icon just above the live 首领 label."""
    if click(tick, 'gallery', '分享蓝票_图鉴首领'):
        return True
    label = tick.match(GalleryUI.gallery_boss_label)
    if not label:
        return False
    x, y, width, height = label.box
    return bool(tick.click_area((x, y - 45, width, 40)))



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
    if not (click_courtyard_label(tick, '阴阳寮') or scroll_entry(tick, '寄养', '阴阳寮')):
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


def gallery_entry(tick):
    if tick.match(locator('courtyard', '一键每日_加号按钮')):
        return tick.click_area((74, 608, 75, 81))
    return area(tick, '一键每日', '打开卷轴区域')
