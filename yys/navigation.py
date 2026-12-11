"""Only evidenced stable scenes are routable. Battle/settlement remain handler-private."""
from yys.ui.screens.courtyard.skin_promotion import SkinPromotionUI
from yys.ui.screens.spirit.spirit_challenge import SPIRIT_CHALLENGE_BUTTONS, SpiritChallengeUI
from enum import Enum
from maaplus import App, GraphNavigator, NavigationError, NavigationState, Tick, routed, timing
from .logic import scene_observed
from .steps import clear_navigation_overlays
from .task_runtime import TaskRuntime
from time import perf_counter
from maa.pipeline import JOCR, JTemplateMatch
from .ui import any_hit, click, click_any, locator
from .ui.screens.common.chat_panel import chat_panel_visible
from .ui.screens.common.reward_dialog import agency_reward_visible
from .ui.screens.courtyard.skin_promotion import close_skin_promotion
from .ui.screens.daily.blessing_dialog import blessing_dialog_visible
from .ui.screens.daily.signin import signin_card_visible
from .ui.screens.demon_encounter.otherworld_demon import otherworld_visible
from .ui.screens.dungeons.dojo_overview import _COURTYARD_ICON as DOJO_COURTYARD_ICON, is_overview as dojo_overview
from .ui.screens.liudao.liudao_entry import ObservedLiudaoEntryUI
from .ui.screens.liudao.six_paths_picker import SixPathsPickerUI
from .ui.screens.liudao.six_paths_selection import ObservedSixPathsSelectionUI
from .ui.screens.liudao_jue.jue_entry import ObservedJueEntryUI
from .ui.screens.mail.chat_ornament_reward import CLOSE_ENTRY as CHAT_ORNAMENT_CLOSE, chat_ornament_visible
from .ui.screens.soul.soul_selection import SoulSelectionUI
from .ui.screens.spirit.spirit_selection import SPIRIT_BOSS_PANELS


class Scene(Enum):
    COURTYARD = '庭院'
    EXPLORE = '探索主界面'
    VEHICLE_EXPLORE = '胧车探索'
    VEHICLE_LIBRARY = '载具库'
    VEHICLE_WORKSHOP = '呱太工坊'
    SOUL_SELECTION = '御魂选择界面'
    SOUGENBI = '业原火挑战'
    SPIRIT_SELECTION = '御灵选择界面'
    SPIRIT = '御灵挑战'
    AWAKENING_TOWER = '觉醒之塔'
    AWAKENING = '觉醒挑战'
    SOLO = '用户选定的单人挑战页'
    SKIN_PROMOTION = '狮歌粤韵皮肤推广'
    PERSONAL_BREAKTHROUGH = '个人突破'
    GUILD_BREAKTHROUGH = '寮突'
    EXPLORE_MAP = '探索章节'
    EXPLORE_CHAPTER = '探索章节挑战页'
    EXPLORE_EXIT_CONFIRM = '确认退出探索'
    # TODO: remaining names are not registered without reviewed live markers.
    MAIL = '邮箱'
    CHAT_ORNAMENT_REWARD = '聊天挂件获得回执'
    TOWN = '町中'
    TOWN_MODE = '町中模式设置'
    TOWN_GUIDE = '町中设置提示'
    MARTIAL_HALL = '町中武馆'
    DUEL = '斗技匹配页'
    HYAKKI = '百鬼夜行入口'
    SHOP = '商店'
    WEEKLY_SHOP = '每周商店'
    HONOR_SHOP = '荣誉商店'
    CHARM_SHOP = '魅力商店'
    SOUL_SHOP = '秘魂屋'
    MYSTERY_SHOP = '神秘商店'
    COURTYARD_AGENCY = '庭院事务'
    PET_HOUSE = '宠物小屋'
    PET_BACKYARD = '宠物后院'
    BOUNTY = '悬赏封印'
    GUILD = '阴阳寮'
    MOYU_PANEL = '惠比寿的摸鱼行动'
    YINJIE_MAP = '狩猎战·阴界之门'
    YINJIE_CHALLENGE = '阴界之门挑战'
    BARRIER = '结界'
    BARRIER_CARDS = '结界卡配置'
    BARRIER_INVITES = '结界卡自动邀请名单'
    FOSTER = '好友寄养'
    FOSTER_TIME = '寄养剩余时间'
    FOSTER_LIST = '寄养好友列表'
    FOSTER_FRIEND = '好友结界'
    FRIEND_BARRIER = '好友结界主页'  # friend's barrier main page, left after a foster attempt
    SHOP_GIFT = '礼包日常'
    SHOP_GIFT_DIALOG = '每日礼包弹窗'
    SHOP_DIALOG = '购买弹窗'
    GUILD_INFO = '寮信息'
    SHRINE = '神社'
    SUMMON_ROOM = '式神召唤'
    SHIKIGAMI_SHRINE = '神龛换取'
    SHIKIGAMI_RETURN = '神龛返魂'
    MERIT_SHOP = '功勋商店'
    MERIT_SHOP_DIALOG = '功勋商品详情'
    BOUNTY_LOCATION = '悬赏发现地点'
    BOUNTY_FRAGMENT = '悬赏式神碎片挑战'
    GALLERY = '图鉴'
    GALLERY_DETAIL = '首领图鉴详情'
    PAINTING = '首领绘卷'
    SHARE = '绘卷分享'
    FRIENDS = '好友'
    JIWEN = '吉闻'
    JIWEN_BLESSING_DIALOG = '吉闻赠言弹窗'
    FLOWER = '花合战'
    SIGNIN = '每日一签'
    PRESET = '预设阵容'
    ROSTER = '式神录'
    ROSTER_PRESETS = '式神录队伍预设'
    SOUL_INVENTORY = '御魂装配'
    SOUL_CLEANUP = '清理御魂'
    SOUL_OFFER = '御魂奉纳'
    DELEGATION = '式神委派'
    KIRIN = '鬼王麒麟挑战'
    GUILD_BOSS = '首领退治'
    GUILD_FEAST = '阴阳寮宴会'
    GUILD_WISH = '碎片祈愿'
    GUILD_DONATION = '阴阳寮捐献'
    DEMON_PROLOGUE = '逢魔之时过场'
    DEMON_HUB = '逢魔之时双入口'
    DEMON_UNLOCK_OVERLAY = '逢魔·极开启提示'
    DEMON_ENCOUNTER = '逢魔之时'
    DEMON_BOSS_ROOM = '逢魔首领集结房间'
    OTHERWORLD_DEMON = '彼世逢魔'
    SECRET = '秘闻副本'
    LIUDAO = '月之海'
    LIUDAO_JUE = '孔雀国'
    SIX_PATHS = '六道之门'
    CONTRACT = '契灵'
    DARK_REALM = '狭间暗域'
    ACTIVITY = '活动'
    ACTIVITY_OVERVIEW = '活动总览'
    DOJO_OVERVIEW = '道馆突破总览'
    ULTRA_CAMPAIGN = '祸至无日'
    MONTHLY_GENJI = '源氏秘造挑战'
    DIGUI = '地域鬼王首页'
    DIGUI_CHALLENGE = '地域鬼王挑战'
    SECRET_WEEKLY_OPENING = '秘闻挑战开启'
    SECRET_SELECT = '秘闻选择'
    SECRET_STORY = '秘闻剧情'
    HERO_TRIAL = '英杰试炼'
    HERO_PICKER = '选择英杰'
    HERO_EXPERIENCE = '英杰经验挑战'
    HERO_EXPERIENCE_COST = '英杰五倍勾玉确认'
    HERO_SKILL = '英杰技能挑战'
    CONTRACT_SELECT = '契灵选择'
    CONTRACT_REGIONS = '契灵地域'
    CONTRACT_SEARCH_SETTINGS = '契灵搜索设置'
    CONTRACT_MAP_OVERLAY = '契灵地图弹窗'
    CONTRACT_SUMMON = '契灵召唤'
    CONTRACT_TEAM = '契灵队伍'
    YOKAI_SEAL = '妖气探索'
    TEAM_SELECT = '组队副本选择'
    TEAM_CREATE = '创建队伍确认'
    TEAM_ROOM = '组队房间'
    TEAM_EXIT = '退出组队确认'


SOLO_CHALLENGES = ('单人御魂觉醒', '灵染试炼', '幻境挑战', '挑战_彼世', '式神挑战')
LANTERNS = ('初语谧景', '笔墨山河图色', '庭院灯笼', '狐栖归处', '笔墨山河', '龙庭庭院',
            '暖春翠庭', '望月幽庭', '雪夜华庭', '枫色秋庭', '远洋航海', '织梦莲庭',
            '缘结之庭', '琼夜淬光', '云景庭院', '治武兵道', '茨球灯笼', '茨球氪金')

SIX_PATHS_LOBBIES = {
    Scene.LIUDAO: ObservedLiudaoEntryUI.月之海标题,
    Scene.LIUDAO_JUE: ObservedJueEntryUI.孔雀国标题,
}


def six_paths_hub(tick):
    return bool(tick.match(ObservedSixPathsSelectionUI.六道标题) or tick.match(SixPathsPickerUI.更替标题))


def six_paths_lobby(tick, title):
    # The same realm title also appears on the active island map.
    return bool(tick.match(title) and tick.match(ObservedLiudaoEntryUI.六道玩法详情))


def other_six_paths_lobby(tick, target):
    return six_paths_hub(tick) or any(
        six_paths_lobby(tick, marker) for scene, marker in SIX_PATHS_LOBBIES.items() if scene is not target
    )


def navigate_six_paths(tick, navigator, target):
    """Route only from known public pages, allowing private encounters to resume in place."""
    if navigator is None:
        return False
    scene = navigator.detect(tick)
    return (scene is not None and scene is not target
            and navigator.ensure(target, tick) is NavigationState.WAITING)


def navigation_overlays(tick):
    """Name possible route blockers on the current screenshot."""
    if chat_panel_visible(tick):
        yield '聊天面板'
    if signin_card_visible(tick):
        yield '签文弹窗'
    if blessing_dialog_visible(tick):
        yield Scene.JIWEN_BLESSING_DIALOG.value
    if agency_reward_visible(tick):
        yield '庭院事务领取成功回执'
    for group, key in (('一键每日', '获得奖励'), ('监听游戏异常', '正在连接'), ('监听游戏异常', '过场插画')):
        if tick.match(locator(group, key)):
            yield key


def navigation_overlay_suffix(tick):
    overlays = '、'.join(f'「{name}」' for name in navigation_overlays(tick))
    return f'（疑似有{overlays}遮挡）' if overlays else ''


class NavigationApp(App[Scene]):
    """Keep MaaPlus routing limits and add current-frame evidence to route failures."""

    def task(self, name, handler=None, *, context=None, navigation_max_steps=100,
             navigation_timeout=30_000, yield_on_wait=False, before_route=None, **options):
        if handler is None or context is None:
            return super().task(name, handler, context=context, navigation_max_steps=navigation_max_steps,
                                navigation_timeout=navigation_timeout, yield_on_wait=yield_on_wait, **options)

        if self.navigator is None:
            raise ValueError('context requires App(navigator=...)')
        timeout = (None if navigation_timeout is None else
                   timing.milliseconds(navigation_timeout, name='navigation_timeout', positive=True))
        route = routed(handler, target=context, navigator=self.navigator,
                       max_steps=navigation_max_steps, timeout=timeout, yield_on_wait=yield_on_wait)

        def with_overlay_evidence(tick):
            if before_route is not None:
                before_route(tick)
            try:
                return route(tick)
            except NavigationError as error:
                if suffix := navigation_overlay_suffix(tick):
                    raise NavigationError(f'{error}{suffix}') from error
                raise

        return super().task(name, with_overlay_evidence, **options)


class _UnreadableText:
    hit = False
    box = None
    boxes = ()
    text = ''
    texts = ()

    def __bool__(self):
        return False


class _SceneObservation:
    """Only run scene OCR when the region contains possible text strokes."""
    unreadable = _UnreadableText()

    def __init__(self, tick):
        self.tick = tick
        self.runtime = tick.runtime
        self.image = tick.image

    def __getattr__(self, name):
        return getattr(self.tick, name)

    def match(self, marker, **options):
        if type(marker) is JOCR and not self.runtime.scene_text_possible(self.image, marker):
            return self.unreadable
        return self.tick.match(marker, **options)


def screen_markers(group, *keys):
    return tuple(locator(group, key) for key in keys)


class SceneNavigator(GraphNavigator[Scene]):
    def any_scene(self, scene, group, keys):
        def marker(tick):
            return any_hit(tick, group, keys)
        markers = tuple(locator(group, key) for key in keys)
        if all(type(item) is JTemplateMatch for item in markers):
            marker.templates = markers
        return self.scene(scene, marker, anchors=markers)

    _last_scan: tuple[Tick, Scene | None, tuple | None] | None = None
    _pixel_only_scenes = False

    def scene(self, scene, marker, *, anchors=()):
        self._last_scan = None
        self._pixel_only_scenes = False
        if not hasattr(self, '_scene_anchors'):
            self._scene_anchors = {}
        self._scene_anchors[scene] = tuple(anchors)
        return super().scene(scene, marker)

    def _observed_key(self, tick):
        if self._pixel_only_scenes and isinstance(tick.runtime, TaskRuntime):
            return tick.runtime.observed_frame_key(tick.image)
        return None

    def _cached_scan(self, tick):
        scan = self._last_scan
        if scan is None:
            return None
        observed, scene, key = scan
        if observed is tick:
            return scan
        if (key is not None and observed.runtime is tick.runtime and observed.context is tick.context
                and (scene is None or tick.state.get('last_observed_scene') is scene)
                and key == self._observed_key(tick)):
            return scan
        return None

    def _has_scene_marker(self, scene, tick, template_hits=None):
        marker = self._scenes.get(scene)
        if marker is None:
            return False
        if isinstance(getattr(tick, 'runtime', None), TaskRuntime):
            if not isinstance(tick, _SceneObservation):
                tick = _SceneObservation(tick)
            anchors = self._scene_anchors[scene]
            if anchors:
                template_hits = template_hits or {}
                def possible(anchor):
                    if id(anchor) in template_hits:
                        return template_hits[id(anchor)]
                    if type(anchor) is JOCR:
                        return tick.runtime.scene_text_possible(tick.image, anchor)
                    return bool(tick.match(anchor))
                if not any(possible(anchor) for anchor in anchors):
                    return False
        return bool(marker(tick) if callable(marker) else tick.match(marker))

    def is_scene(self, scene, tick):
        """Rule out a scene by its own marker, then honor the full detection order."""
        if (last_scan := self._cached_scan(tick)) is not None:
            return last_scan[1] is scene
        return self._has_scene_marker(scene, tick) and self.detect(tick) is scene

    def detect_among(self, tick, scenes):
        """Check for a requested scene without scanning unrelated pages on a miss."""
        if (last_scan := self._cached_scan(tick)) is not None:
            current = last_scan[1]
        elif self._pixel_only_scenes and not any(self._has_scene_marker(scene, tick) for scene in scenes):
            # This observation may still contain a different scene. Do not cache a partial scan.
            return None
        else:
            current = self.detect(tick)
        return current if current in scenes else None

    def detect(self, tick):
        profiler = getattr(getattr(tick.runtime, 'trace', None), 'profiler', None)
        start = perf_counter() if profiler is not None else None
        # The guards, router and handler can all ask about the same observation.
        if (last_scan := self._cached_scan(tick)) is not None:
            if profiler is not None:
                profiler.event('profile.scene', {'scene': getattr(last_scan[1], 'name', None), 'elapsed_ms': (perf_counter()-start)*1000})
            return last_scan[1]
        batch = getattr(tick.runtime, 'match_template_groups', None)
        if batch is None:
            scene = super().detect(tick)
        else:
            previous = tick.state.get('last_observed_scene')
            candidates = [previous, *(neighbor for neighbor, _ in self._links.get(previous, ()))]
            contender = next((item for item in candidates if self._has_scene_marker(item, tick)), None)
            # Every higher-priority predicate still gets a vote, including overlays on an unchanged page.
            ordered = list(self._scenes)
            if contender is not None:
                ordered = ordered[:ordered.index(contender)]
            templates = {}
            unique = {}
            for item in ordered:
                marker = self._scenes[item]
                group = (marker,) if type(marker) is JTemplateMatch else getattr(marker, 'templates', ())
                if group:
                    templates[item] = group
                for anchor in group or self._scene_anchors.get(item, ()):
                    if type(anchor) is JTemplateMatch:
                        unique[id(anchor)] = anchor
            singles = tuple((anchor,) for anchor in unique.values())
            hits = batch(tick.image, singles, label='场景标记') if singles else NotImplemented
            template_hits = {} if hits is NotImplemented else {
                key: hit.index is not None for key, hit in zip(unique, hits)
            }
            observation = _SceneObservation(tick) if isinstance(tick.runtime, TaskRuntime) else tick
            scene = next((item for item in ordered if (
                any(template_hits[id(marker)] for marker in templates[item]) if item in templates and template_hits
                else self._has_scene_marker(item, observation, template_hits)
            )), contender)
        if profiler is not None:
            profiler.event('profile.scene', {'scene': getattr(scene, 'name', None), 'elapsed_ms': (perf_counter()-start)*1000})
        self._last_scan = (tick, scene, self._observed_key(tick))
        if scene is not None and scene is not tick.state.get('last_observed_scene'):
            tick.state['last_observed_scene'] = scene
            scene_observed(tick, scene.value)
        return scene

    def ensure(self, target, tick):
        if target not in self._scenes:
            return super().ensure(target, tick)
        # The global popup guard shares this cleanup. Direct navigation also waits
        # for a fresh screenshot before looking behind an overlay.
        if clear_navigation_overlays(tick):
            return NavigationState.WAITING
        if tick.state.get('await_preset_close'):
            if self.detect(tick) is Scene.PRESET:
                tick.state.pop('preset_close_seen', None)
            elif not tick.state.pop('preset_close_seen', False):
                tick.state['preset_close_seen'] = True
                return NavigationState.WAITING
            else:
                tick.state.pop('await_preset_close')
                tick.state.pop('close_battle_preset', None)
        # Entering a friend's barrier requires a selected card. An empty tab
        # still shows the entry control, so that branch cannot be a shortcut home.
        if (Scene.FOSTER in self._scenes
                and target not in (Scene.FOSTER_LIST, Scene.FOSTER_FRIEND, Scene.FRIEND_BARRIER)
                and self.detect(tick) is Scene.FOSTER_LIST):
            return super().ensure(Scene.FOSTER, tick)
        return super().ensure(target, tick)


def scene_is(navigator, scene, tick):
    if isinstance(navigator, SceneNavigator):
        return navigator.is_scene(scene, tick)
    return navigator.detect(tick) is scene


def detect_scene_among(navigator, tick, scenes):
    if isinstance(navigator, SceneNavigator):
        return navigator.detect_among(tick, scenes)
    current = navigator.detect(tick)
    return current if current in scenes else None


def enter_soul_selection(tick):
    if tick.match(SoulSelectionUI.虚无大蛇开启):
        return tick.click((639, 521))
    return click(tick, '业原火', '御魂入口')


def switch_to_sougenbi(tick):
    if tick.match(SoulSelectionUI.御魂页标题) and click(tick, 'soul_selection', '业原火页签'):
        return True
    return click(tick, '业原火', '御魂选择界面')


def enter_spirit_selection(tick):
    sign = tick.match(locator('explore', '御灵地图招牌'))
    if sign:
        position = tuple(sign.box)
        if position != tick.state.get('spirit_map_attempt'):
            if click(tick, 'explore', '御灵地图招牌'):
                tick.state['spirit_map_attempt'] = position
                return True
    else:
        tick.state.pop('spirit_map_attempt', None)
    return click(tick, '御灵', '御灵入口')


def spirit_challenge_page(tick):
    return bool(tick.match(SpiritChallengeUI.spirit_title) and any_hit(tick, 'spirit_challenge', SPIRIT_CHALLENGE_BUTTONS))


def explore_hub(tick):
    badge = tick.match(locator('加成管理', '探索主界面加成'))
    if not badge:
        return False
    # On the world map the badge follows the avatar. Dungeon pages repeat the
    # same art after their page title. Check a map entrance for shifted layouts.
    box = getattr(badge, 'box', None)
    return not box or box[0] < 375 or any_hit(tick, 'explore', ('御魂入口', '御灵入口', '地鬼入口'))


def solo_challenge_page(tick):
    if not any_hit(tick, '单人挑战', SOLO_CHALLENGES):
        return False
    # The soul tabs and dedicated challenge pages share the generic challenge button.
    return not (tick.match(SoulSelectionUI.御魂页标题) or otherworld_visible(tick)
                or tick.match(locator('觉醒副本', '觉醒挑战界面'))
                or tick.match(locator('业原火', '业原火式神录')) or spirit_challenge_page(tick))


def create_navigator(settings):
    from .routes import StableLink, close_agency_reward, courtyard_home, register_scenes, register_links
    # The receipt may hide all the agency markers. Its own title and footer can
    # still confirm it, so dismiss it before trying to identify the underlying page.
    navigator = SceneNavigator(on_unknown=close_agency_reward)
    register_scenes(navigator, settings)
    from .routes import register_dungeon_scenes as dungeon_scenes, register_dungeon_links as dungeon_links
    navigator.scene(Scene.SKIN_PROMOTION, SkinPromotionUI.skin_promotion)
    navigator.scene(Scene.EXPLORE_EXIT_CONFIRM, lambda tick: bool(
        tick.match(locator('explore_exit_dialog', '探索退出战斗')) and tick.match(locator('explore_exit_dialog', '探索_退出确认'))
    ), anchors=screen_markers('explore_exit_dialog', '探索退出战斗'))
    navigator.scene(Scene.EXPLORE_CHAPTER, locator('explore_chapter', '探索按钮'))
    navigator.scene(Scene.EXPLORE_MAP, lambda tick: bool(
        tick.match(locator('explore_map', '探索界面')) and tick.match(locator('explore_map', '式神录'))
    ), anchors=screen_markers('explore_map', '探索界面'))
    navigator.scene(Scene.PERSONAL_BREAKTHROUGH, lambda tick: bool(
        tick.match(locator('personal_board', '达摩')) and tick.match(locator('personal_board', '进入突破界面_个人突破'))
    ), anchors=screen_markers('personal_board', '达摩'))
    navigator.scene(Scene.GUILD_BREAKTHROUGH, locator('personal_board', '进入突破界面_寮突一'))
    navigator.scene(Scene.SPIRIT, spirit_challenge_page, anchors=(SpiritChallengeUI.spirit_title,))
    # Reviewed exploration exit markers outrank the shared legacy team-exit title.
    dungeon_scenes(navigator)
    # Specific markers before generic challenge templates (which can overlap).
    definitions = (
        (Scene.SOUGENBI, '业原火', '业原火式神录'),
        (Scene.SPIRIT_SELECTION, '御灵', '御灵选择界面'),
        (Scene.AWAKENING_TOWER, '觉醒副本', '觉醒之塔'),
        (Scene.AWAKENING, '觉醒副本', '觉醒挑战界面'),
    )
    for scene, group, key in definitions:
        navigator.scene(scene, locator(group, key))
    # The 御魂 tabs also display the same 加成 badge as the exploration map.
    legacy_soul_picker = locator('业原火', '御魂选择界面')
    navigator.scene(Scene.SOUL_SELECTION, lambda tick: bool(
        (tick.match(SoulSelectionUI.御魂页标题) or tick.match(legacy_soul_picker))
        and not tick.match(locator('业原火', '业原火式神录'))
    ), anchors=(SoulSelectionUI.御魂页标题, legacy_soul_picker))
    navigator.scene(Scene.VEHICLE_WORKSHOP, locator('vehicle_workshop', '标题'))
    navigator.scene(Scene.VEHICLE_LIBRARY, locator('vehicle_library', '标题'))
    navigator.scene(Scene.VEHICLE_EXPLORE, locator('vehicle_explore', '标题'))
    navigator.scene(Scene.DOJO_OVERVIEW, dojo_overview, anchors=(DOJO_COURTYARD_ICON,))
    navigator.scene(Scene.EXPLORE, explore_hub, anchors=screen_markers('加成管理', '探索主界面加成'))
    navigator.scene(Scene.COURTYARD, courtyard_home, anchors=screen_markers('庭院灯笼', '加成'))
    navigator.scene(Scene.SOLO, solo_challenge_page, anchors=screen_markers('单人挑战', *SOLO_CHALLENGES))
    navigator.scene(Scene.CHAT_ORNAMENT_REWARD, chat_ornament_visible, anchors=(locator(*CHAT_ORNAMENT_CLOSE),))
    navigator.link(Scene.SKIN_PROMOTION, Scene.COURTYARD, close_skin_promotion)

    def link(source, target, group, key):
        navigator.link(source, target, lambda tick: click(tick, group, key))

    link(Scene.CHAT_ORNAMENT_REWARD, Scene.COURTYARD, *CHAT_ORNAMENT_CLOSE)
    from .ui.skin_calibration import click_courtyard_label
    navigator.link(Scene.COURTYARD, Scene.EXPLORE, lambda tick:
                   click_any(tick, '庭院灯笼', LANTERNS) or click_courtyard_label(tick))
    for source, target in ((Scene.VEHICLE_WORKSHOP, Scene.VEHICLE_LIBRARY),
                           (Scene.VEHICLE_LIBRARY, Scene.VEHICLE_EXPLORE),
                           (Scene.VEHICLE_EXPLORE, Scene.EXPLORE)):
        navigator.link(source, target, StableLink('explore', ('explore_back',), scope=source))
    link(Scene.EXPLORE, Scene.COURTYARD, '进入突破界面', '返回庭院')
    link(Scene.EXPLORE, Scene.PERSONAL_BREAKTHROUGH, '进入突破界面', '结界突破')
    link(Scene.PERSONAL_BREAKTHROUGH, Scene.GUILD_BREAKTHROUGH, '进入突破界面', '寮突')
    link(Scene.GUILD_BREAKTHROUGH, Scene.PERSONAL_BREAKTHROUGH, '进入突破界面', '个人突破一')
    link(Scene.PERSONAL_BREAKTHROUGH, Scene.EXPLORE, '退出突破界面', '退出')
    link(Scene.GUILD_BREAKTHROUGH, Scene.EXPLORE, '退出突破界面', '退出')
    from yys.handlers.exploration import ChapterEntry, start_exploration_chapter
    navigator.link(Scene.EXPLORE, Scene.EXPLORE_CHAPTER, ChapterEntry(settings.exploration.chapter))
    navigator.link(Scene.EXPLORE_CHAPTER, Scene.EXPLORE_MAP, start_exploration_chapter)
    link(Scene.EXPLORE_MAP, Scene.EXPLORE_EXIT_CONFIRM, '探索', '探索退出按钮')
    link(Scene.EXPLORE_EXIT_CONFIRM, Scene.EXPLORE_CHAPTER, '探索', '探索_退出确认')
    link(Scene.EXPLORE_CHAPTER, Scene.EXPLORE, '探索', '探索退出按钮')
    navigator.link(Scene.EXPLORE, Scene.SOUL_SELECTION, enter_soul_selection)
    navigator.link(Scene.SOUL_SELECTION, Scene.SOUGENBI, switch_to_sougenbi)
    link(Scene.SOUGENBI, Scene.EXPLORE, '业原火', '业原火返回')
    link(Scene.SOUL_SELECTION, Scene.EXPLORE, '业原火', '业原火返回')
    navigator.link(Scene.EXPLORE, Scene.SPIRIT_SELECTION, enter_spirit_selection)
    navigator.link(Scene.SPIRIT_SELECTION, Scene.SPIRIT,
                   lambda tick: tick.click_area(SPIRIT_BOSS_PANELS[tick.state.get('spirit_boss', settings.spirit.boss)]))
    link(Scene.SPIRIT, Scene.EXPLORE, '御灵', '御灵界面返回')
    link(Scene.SPIRIT_SELECTION, Scene.EXPLORE, '御灵', '御灵界面返回')
    link(Scene.EXPLORE, Scene.AWAKENING_TOWER, '觉醒副本', '觉醒入口')
    navigator.link(Scene.AWAKENING_TOWER, Scene.AWAKENING,
                   lambda tick: click(tick, '觉醒副本', '选择' + tick.state.get('awakening_kirin', settings.awakening.kirin)))
    link(Scene.AWAKENING, Scene.EXPLORE, '觉醒副本', '觉醒界面返回')
    link(Scene.AWAKENING_TOWER, Scene.EXPLORE, '觉醒副本', '觉醒界面返回')
    # Other manual solo stages have no shared exit. SOLO is not a preemption safe point.
    register_links(navigator)
    dungeon_links(navigator, settings)
    # The built-in scene predicates read pixels only. Registering a new predicate
    # disables reuse across observations because it can depend on execution state.
    navigator._pixel_only_scenes = True
    return navigator
