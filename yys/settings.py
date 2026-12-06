"""Strict TOML settings; no Android storage or implicit string/bool coercion."""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path
import re
from typing import ClassVar
from unicodedata import normalize

from .dungeon_choices import (
    AWAKENING_CURRENT_FLOOR, AWAKENING_KIRINS, AWAKENING_MAX_FLOOR, BOUNTY_MODES, BOUNTY_ROUTES,
    DARK_BATTLE_SECONDS, DARK_DOMAINS, DARK_ORDERS,
    DIGUI_HOT_RANKS, DIGUI_MAX_LEVEL,
    EXPLORATION_CHAPTERS, EXPLORATION_DIFFICULTIES, EXPLORATION_FODDER_LIMIT, EXPLORATION_FODDER_MODES,
    EXPLORATION_GAME_DIFFICULTY, HERO_EXPERIENCE_MODES, HERO_SKILL_STAGE_LIMITS, HYAKKI_BEAN_COUNTS,
    HYAKKI_GHOST_POSITIONS, HYAKKI_MAX_TICKET_RESERVE, HYAKKI_THROW_INTERVALS_MS,
    INVESTIGATION_MODES,
    INVESTIGATION_NO_TARGET, INVESTIGATION_STOP_TARGETS, QILING_MAX_SEARCH_ATTACKS, QILING_TARGET_POLICIES, QILING_TARGETS,
    SECRET_AUTO_DUNGEON, SECRET_CHOICES, SECRET_FLOOR_PREFIXES, SIX_PATHS_DEFAULT_LOW_RATING_LIMIT,
    SIX_PATHS_LOW_RATING_LIMITS, SOLO_CURRENT_PAGE, SOLO_SOUL_STAGES,
    SOUGENBI_FORMATIONS, SPIRIT_BOSSES, SPIRIT_CURRENT_FLOOR, SPIRIT_MAX_FLOOR,
    TEAM_SOUL_DUNGEONS,
    TEAM_WAIT_SECONDS,
)
from .shop_choices import ALL_SHOP_PRODUCTS, WEEKLY_SHOP_PRODUCTS, validate_shop_products

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

BUFFS = ('觉醒加成', '御魂加成', '经验加成', '金币加成', '金币经验加成', '封魔加成')
MAX_PAGE_TITLE_LENGTH = 80
MAX_ROSTER_GROUP_LENGTH = 80
ROSTER_READ_MODES = {'all': '全部分组', 'group': '指定分组'}


def valid_preset_reference(value):
    # Only the first slash separates the group. A team name may have its own slash.
    return isinstance(value, str) and bool(re.fullmatch(r'[1-8]-[1-4]|[^/\s][^/\r\n]*/[^/\s][^\r\n]*', value))


def validate_six_paths_presets(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError('六道需要两套御魂方案，可使用编号或分组名/队伍名')
    references = tuple(item.strip() if isinstance(item, str) else item for item in value)
    if not all(valid_preset_reference(item) for item in references):
        raise ValueError('六道需要两套御魂方案，可使用编号或分组名/队伍名')
    keys = [tuple(map(preset_name, item.split('/', 1))) if '/' in item else item for item in references]
    if keys[0] == keys[1]:
        raise ValueError('六道的两套御魂方案必须引用不同的预设，同名时可按编号选择')
    return references


def preset_name(text):
    text = normalize('NFKC', text)
    # OCR can put the row number in the same result as the name.
    if '【' in text and text.split('【', 1)[0].strip().isdigit():
        text = text[text.index('【'):]
    return ''.join(char for char in text.casefold() if char.isalnum())


def validate_page_title(value, *, label='挑战页标题'):
    if not isinstance(value, str) or len(value) > MAX_PAGE_TITLE_LENGTH:
        raise ValueError(f'{label}最多 {MAX_PAGE_TITLE_LENGTH} 个字符')
    if value and (len(value.strip()) < 2 or value.strip() in ('活动', '挑战', '确定', '准备')):
        raise ValueError(f'请填写具体的{label}')


def validate_roster_group(value):
    if not isinstance(value, str) or len(value.strip()) > MAX_ROSTER_GROUP_LENGTH or any(char in value for char in '/\r\n'):
        raise ValueError(f'请填写单行分组名，最多 {MAX_ROSTER_GROUP_LENGTH} 个字符')
    name = value.strip()
    if name and not preset_name(name):
        raise ValueError('请填写有效的预设分组名')
    return name


@dataclass(frozen=True)
class BattleSettings:
    _min_difficulty: ClassVar[int] = 1
    times: int = 10
    timeout_ms: int = 3_600_000
    wait_timeout_ms: int = 30_000
    battle_timeout_ms: int = 300_000
    prepare_stable_ms: int = 1200
    lock_team: bool = True
    buffs: tuple[str, ...] = ()
    difficulty: int = 3
    formation: str = '痴之阵'
    kirin: str = '火麒麟'

    def __post_init__(self):
        for name in ('times', 'timeout_ms', 'wait_timeout_ms', 'battle_timeout_ms', 'prepare_stable_ms'):
            value = getattr(self, name)
            minimum = 0 if name == 'prepare_stable_ms' else 1
            if type(value) is not int or value < minimum:
                raise ValueError(f'{name} 必须为 >= {minimum} 的整数')
        if type(self.difficulty) is not int or self.difficulty < self._min_difficulty:
            raise ValueError(f'difficulty 必须为 >= {self._min_difficulty} 的整数')
        if type(self.lock_team) is not bool:
            raise ValueError('lock_team 必须为布尔值')
        if not isinstance(self.buffs, (list, tuple)) or any(b not in BUFFS for b in self.buffs):
            raise ValueError(f'buffs 只能包含 {BUFFS}')
        if len(set(self.buffs)) != len(self.buffs):
            raise ValueError('buffs 不能重复')
        object.__setattr__(self, 'buffs', tuple(self.buffs))
        if self.formation not in SOUGENBI_FORMATIONS:
            raise ValueError('formation 必须为 贪之阵/嗔之阵/痴之阵')
        if self.kirin not in AWAKENING_KIRINS:
            raise ValueError('kirin 必须为 火/风/水/雷麒麟')


@dataclass(frozen=True)
class PresetSettings(BattleSettings):
    preset_enabled: bool = False
    preset: str = '1-1'

    def __post_init__(self):
        super().__post_init__()
        if type(self.preset_enabled) is not bool:
            raise ValueError('preset_enabled must be boolean')
        if not valid_preset_reference(self.preset):
            raise ValueError('preset must be 1-1 .. 8-4 or 分组名/队伍名')


SOLO_START_WAIT_SECONDS = (0, 5, 10, 15, 30, 60)


def _validate_start_wait_seconds(value: int):
    if type(value) is not int or value not in SOLO_START_WAIT_SECONDS:
        raise ValueError('入战等待请选择默认值，或 5、10、15、30、60 秒')


@dataclass(frozen=True)
class SoloBattleSettings(PresetSettings):
    start_wait_seconds: int = 0

    def __post_init__(self):
        super().__post_init__()
        _validate_start_wait_seconds(self.start_wait_seconds)


@dataclass(frozen=True)
class SougenbiSettings(SoloBattleSettings):
    pass


@dataclass(frozen=True)
class SoloSettings(SoloBattleSettings):
    soul_stage: str = SOLO_CURRENT_PAGE

    def __post_init__(self):
        super().__post_init__()
        if self.soul_stage not in SOLO_SOUL_STAGES:
            raise ValueError('solo.soul_stage 必须为当前挑战页、第1～10层、悲鸣或神罚')


@dataclass(frozen=True)
class SpiritSettings(SoloBattleSettings):
    _min_difficulty = SPIRIT_CURRENT_FLOOR
    boss: str = '暗白藏主'

    def __post_init__(self):
        super().__post_init__()
        if self.boss not in SPIRIT_BOSSES:
            raise ValueError(f'spirit.boss 必须为 {"/".join(SPIRIT_BOSSES)}')


@dataclass(frozen=True)
class AwakeningSettings(SoloBattleSettings):
    _min_difficulty = AWAKENING_CURRENT_FLOOR
    difficulty: int = AWAKENING_MAX_FLOOR


RAID_MAX_ATTACKS = 30
GUILD_MAX_SCROLLS = 4
PERSONAL_STRATEGIES = {'auto': '按对手等级自动', 'off': '正常进攻', 'keep': '保级', 'drop': '降级'}


@dataclass(frozen=True)
class RaidSettings(PresetSettings):
    times: int = 1
    attack_limit: int = 0
    strategy: str = 'off'
    mark: bool = False
    mark_position: int = 0

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.strategy, str) or self.strategy not in PERSONAL_STRATEGIES:
            raise ValueError('strategy must be auto/off/keep/drop')
        if type(self.attack_limit) is not int or not 0 <= self.attack_limit <= RAID_MAX_ATTACKS:
            raise ValueError(f'突破进攻上限必须为 0..{RAID_MAX_ATTACKS}，0 表示不限')
        if self.buffs:
            raise ValueError('Round 2 does not enable buffs')
        if type(self.mark) is not bool:
            raise ValueError('mark must be boolean')
        if type(self.mark_position) is not int or not 0 <= self.mark_position <= 5:
            raise ValueError('mark_position must be 0..5')


@dataclass(frozen=True)
class PersonalSettings(RaidSettings):
    strategy: str = 'auto'


@dataclass(frozen=True)
class GuildSettings(RaidSettings):
    max_scrolls: int = GUILD_MAX_SCROLLS

    def __post_init__(self):
        super().__post_init__()
        if type(self.max_scrolls) is not int or not 0 <= self.max_scrolls <= GUILD_MAX_SCROLLS:
            raise ValueError(f'寮突破最多向下翻页必须为 0..{GUILD_MAX_SCROLLS}')


@dataclass(frozen=True)
class ExplorationSettings(SoloBattleSettings):
    times: int = 1
    chapter: int = 28
    fodder: str = 'off'
    fodder_limit: int = EXPLORATION_FODDER_LIMIT
    stop_when_tickets_full: bool = False
    difficulty_mode: str = EXPLORATION_GAME_DIFFICULTY

    def __post_init__(self):
        super().__post_init__()
        if type(self.chapter) is not int or self.chapter not in EXPLORATION_CHAPTERS:
            raise ValueError(f'chapter must be 1..{EXPLORATION_CHAPTERS[-1]}')
        if not isinstance(self.difficulty_mode, str) or self.difficulty_mode not in EXPLORATION_DIFFICULTIES:
            raise ValueError('探索难度必须是按游戏选择、普通或困难')
        if not isinstance(self.fodder, str) or self.fodder not in EXPLORATION_FODDER_MODES:
            raise ValueError('探索阵容模式超出可选范围')
        if type(self.fodder_limit) is not int or not 1 <= self.fodder_limit <= EXPLORATION_FODDER_LIMIT:
            raise ValueError(f'探索候补人数必须为 1～{EXPLORATION_FODDER_LIMIT}')
        if type(self.stop_when_tickets_full) is not bool:
            raise ValueError('stop_when_tickets_full must be boolean')
        if self.buffs:
            raise ValueError('Round 2 does not enable buffs')


@dataclass(frozen=True)
class GuardSettings:
    invitations: str = 'refuse'
    auto_login: bool = True
    auto_confirm_kicked: bool = False
    kick_delay_ms: int = 300_000
    restart_on_disconnect: bool = True
    network_timeout_ms: int = 180_000
    recovery_timeout_ms: int = 180_000
    maintenance_check: bool = True

    def __post_init__(self):
        if self.invitations not in ('accept', 'refuse', 'jade_only'):
            raise ValueError('invitations 必须为 accept/refuse/jade_only')
        for name in ('auto_login', 'auto_confirm_kicked', 'restart_on_disconnect', 'maintenance_check'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} 必须为布尔值')
        for name in ('kick_delay_ms', 'network_timeout_ms', 'recovery_timeout_ms'):
            value = getattr(self, name)
            if type(value) is not int or value < (0 if name == 'kick_delay_ms' else 1):
                raise ValueError(f'{name} 必须为有效毫秒整数')


@dataclass(frozen=True)
class DeviceSettings:
    serial: str = ''
    adb_path: str = 'adb'
    package: str = ''
    interval_ms: int = 300

    def __post_init__(self):
        if any(not isinstance(value, str) for value in (self.serial, self.package, self.adb_path)):
            raise ValueError('serial/package/adb_path 必须为字符串')
        if not self.adb_path.strip():
            raise ValueError('adb_path 不得为空')
        if type(self.interval_ms) is not int or self.interval_ms < 0:
            raise ValueError('interval_ms 必须为非负整数')


@dataclass(frozen=True)
class TaskTimingSettings:
    timeout_ms: int = 180_000
    wait_timeout_ms: int = 30_000

    def __post_init__(self):
        for name in ('timeout_ms', 'wait_timeout_ms'):
            if type(getattr(self, name)) is not int or getattr(self, name) <= 0:
                raise ValueError(f'{name} must be a positive integer')


@dataclass(frozen=True)
class YinjieSettings(TaskTimingSettings):
    preset_enabled: bool = False
    preset: str = '1-1'

    def __post_init__(self):
        super().__post_init__()
        if type(self.preset_enabled) is not bool:
            raise ValueError('preset_enabled must be boolean')
        if not valid_preset_reference(self.preset):
            raise ValueError('preset must be 1-1 .. 8-4 or 分组名/队伍名')


SHARE_FEEDBACK_WAIT_SECONDS = (3, 5, 10, 15, 30)


@dataclass(frozen=True)
class ShareSettings(TaskTimingSettings):
    feedback_wait_seconds: int = 3

    def __post_init__(self):
        super().__post_init__()
        if type(self.feedback_wait_seconds) is not int or self.feedback_wait_seconds not in SHARE_FEEDBACK_WAIT_SECONDS:
            raise ValueError('分享反馈等待时限可选 3、5、10、15 或 30 秒')


MAIL_CONFIRM_WAIT_SECONDS = (0, 5, 10, 15, 30, 60)


@dataclass(frozen=True)
class MailSettings(TaskTimingSettings):
    confirm_wait_seconds: int = 0

    def __post_init__(self):
        super().__post_init__()
        if type(self.confirm_wait_seconds) is not int or self.confirm_wait_seconds not in MAIL_CONFIRM_WAIT_SECONDS:
            raise ValueError('邮箱确认框等待请选择默认值，或 5、10、15、30、60 秒')


@dataclass(frozen=True)
class RosterCatalogSettings(TaskTimingSettings):
    timeout_ms: int = 300_000
    mode: str = 'all'
    group: str = ''

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.mode, str) or self.mode not in ROSTER_READ_MODES:
            raise ValueError('预设读取范围请选择全部分组或指定分组')
        group = validate_roster_group(self.group)
        if self.mode == 'group' and not group:
            raise ValueError('请选择或填写要读取的分组名')
        object.__setattr__(self, 'group', group)




@dataclass(frozen=True)
class BondSettings(TaskTimingSettings):
    blessing_text: str = '春风有信，花开有期'

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.blessing_text, str) or not 1 <= len(self.blessing_text.strip()) <= 30:
            raise ValueError('bond.blessing_text must be 1-30 characters')




WEEKLY_SHOP_PAGES = tuple(WEEKLY_SHOP_PRODUCTS)
WEEKLY_SHOP_SHELVES = {'profile_pages': '使用配置中的货架', **{page: page for page in WEEKLY_SHOP_PAGES}}


@dataclass(frozen=True)
class ShopSettings(TaskTimingSettings):
    pages: tuple[str, ...] = WEEKLY_SHOP_PAGES

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.pages, (tuple, list)) or any(p not in WEEKLY_SHOP_PAGES for p in self.pages):
            raise ValueError('Unknown weekly shop page')
        if len(set(self.pages)) != len(self.pages):
            raise ValueError('Duplicate weekly shop pages')
        object.__setattr__(self, 'pages', tuple(self.pages))


@dataclass(frozen=True)
class WeeklyShopSettings(ShopSettings):
    shelf: str = 'profile_pages'
    products: tuple[str, ...] = (ALL_SHOP_PRODUCTS,)

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.shelf, str) or self.shelf not in WEEKLY_SHOP_SHELVES:
            raise ValueError('请选择每周商店货架')
        object.__setattr__(self, 'products', validate_shop_products(self.products))

    @property
    def selected_pages(self):
        pages = self.pages if self.shelf == 'profile_pages' else (self.shelf,)
        return tuple(page for page in pages if self.products_for(page))

    @property
    def selected_products(self):
        pages = self.selected_pages
        if self.products == (ALL_SHOP_PRODUCTS,) and set(pages) == set(WEEKLY_SHOP_PAGES):
            return self.products
        return tuple(f'{page}/{product}' for page in pages for product in self.products_for(page))

    def products_for(self, page):
        products = WEEKLY_SHOP_PRODUCTS[page]
        if self.products == (ALL_SHOP_PRODUCTS,):
            return products
        return tuple(product for product in products if f'{page}/{product}' in self.products)


FOSTER_SEARCH_SCOPES = {'all': '好友和跨区好友', 'friends': '仅好友', 'cross_region': '仅跨区好友'}
FOSTER_STRATEGIES = {
    'all_cards': '按综合收益排序',
    'taiko_only': '优先太鼓',
    'douyu_only': '优先斗鱼',
    'taiko_required': '仅太鼓',
    'douyu_required': '仅斗鱼',
}
FOSTER_MAX_PAGES = 10


@dataclass(frozen=True)
class FosterSettings(TaskTimingSettings):
    strategy: str = 'all_cards'
    max_pages: int = FOSTER_MAX_PAGES
    retry_seconds: int = 1800
    search_scope: str = 'all'

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.search_scope, str) or self.search_scope not in FOSTER_SEARCH_SCOPES:
            raise ValueError('寄养扫描范围请选择好友和跨区好友、仅好友或仅跨区好友')
        if not isinstance(self.strategy, str) or self.strategy not in FOSTER_STRATEGIES:
            raise ValueError('Unknown foster strategy')
        for key in ('max_pages', 'retry_seconds'):
            if type(getattr(self, key)) is not int or getattr(self, key) <= 0:
                raise ValueError(f'foster.{key} must be positive')
        if self.max_pages > FOSTER_MAX_PAGES:
            raise ValueError(f'foster.max_pages cannot exceed the source limit {FOSTER_MAX_PAGES}')


BARRIER_CARD_TYPES = ('太鼓', '斗鱼', '伞室内', '太阴符咒', '特殊变异')


@dataclass(frozen=True)
class BarrierCardSettings(TaskTimingSettings):
    card_types: tuple[str, ...] = ('太鼓',)

    def __post_init__(self):
        super().__post_init__()
        values = self.card_types
        if not isinstance(values, (list, tuple)) or not values or any(key not in BARRIER_CARD_TYPES for key in values):
            raise ValueError(f'结界卡优先级至少选择一种卡，可选 {"、".join(BARRIER_CARD_TYPES)}')
        if len(set(values)) != len(values):
            raise ValueError('结界卡优先级不能包含重复卡种')
        object.__setattr__(self, 'card_types', tuple(values))


@dataclass(frozen=True)
class BountySettings(BattleSettings):
    times: int = 2
    max_scrolls: int = 5
    owned_only: bool = True
    mode: str = 'fight'
    route: str = 'auto'
    start_wait_seconds: int = 0

    def __post_init__(self):
        super().__post_init__()
        _validate_start_wait_seconds(self.start_wait_seconds)
        if self.owned_only is not True:
            raise ValueError('Only already-owned bounties are supported; new acceptance is not ported')
        if self.buffs:
            raise ValueError('Bounty buffs are not supported')
        if not isinstance(self.mode, str) or self.mode not in BOUNTY_MODES:
            raise ValueError('悬赏封印执行方式超出可选范围')
        if not isinstance(self.route, str) or self.route not in BOUNTY_ROUTES:
            raise ValueError('悬赏路线请选择自动选择、仅式神碎片或仅秘闻挑战')
        for key in ('max_scrolls',):
            if type(getattr(self, key)) is not int or getattr(self, key) < 1:
                raise ValueError(f'bounty.{key} must be positive')


@dataclass(frozen=True)
class LiudaoSettings(BattleSettings):
    """六道之门·月之海 (Auto.js 六道椒图). times counts rounds rated 极."""
    times: int = 520                  # legacy task-card default
    timeout_ms: int = 86_400_000      # one round takes minutes; bound the whole run by a day
    boss_timeout: bool = True         # 六道椒图启用首领战斗超时
    boss_timeout_ms: int = 65_000     # 六道椒图首领战斗超时秒数 = 65
    double_chest: bool = True         # normal clears use the 双倍宝箱 (legacy behaviour)
    stuck_timeout_ms: int = 300_000   # no recognisable screen/action for this long -> stop
    low_rating_limit: int = SIX_PATHS_DEFAULT_LOW_RATING_LIMIT
    preset_enabled: bool = False
    preset: tuple[str, str] = ('1-1', '1-2')

    def __post_init__(self):
        super().__post_init__()
        if type(self.preset_enabled) is not bool:
            raise ValueError('preset_enabled must be boolean')
        object.__setattr__(self, 'preset', validate_six_paths_presets(self.preset))
        for name in ('boss_timeout_ms', 'stuck_timeout_ms'):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1000:
                raise ValueError(f'liudao.{name} must be >= 1000 ms')
        for name in ('boss_timeout', 'double_chest'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'liudao.{name} must be boolean')
        if type(self.low_rating_limit) is not int or self.low_rating_limit not in SIX_PATHS_LOW_RATING_LIMITS:
            raise ValueError(f'连续低评分上限必须为 1～{SIX_PATHS_LOW_RATING_LIMITS[-1]} 局')
        if self.buffs:
            raise ValueError('Legacy 六道椒图 has no buff management')


@dataclass(frozen=True)
class DungeonSettings(PresetSettings):
    mark: bool = False
    mark_position: int = 0
    share_reward: bool = False

    def __post_init__(self):
        super().__post_init__()
        for name in ('mark', 'share_reward'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be boolean')
        if type(self.mark_position) is not int or not 0 <= self.mark_position <= 5:
            raise ValueError('mark_position must be 0..5')


@dataclass(frozen=True)
class TeamSettings(DungeonSettings):
    times: int = 520
    role: str = 'member'
    size: int = 2
    dungeon: str = '魂十'
    teammate_wait_seconds: int = 90
    create_room: bool = False
    # Kept for existing TOML profiles. Invitations are handled manually in the game.
    invite_friends: bool = False
    auto_invite: bool = False
    accept_invites: bool = False

    def __post_init__(self):
        super().__post_init__()
        if self.role not in ('leader', 'member') or type(self.size) is not int or self.size not in (2, 3):
            raise ValueError('team role=leader/member, size=2/3')
        if not isinstance(self.dungeon, str) or self.dungeon not in TEAM_SOUL_DUNGEONS:
            raise ValueError('Unknown team dungeon')
        if type(self.teammate_wait_seconds) is not int or self.teammate_wait_seconds not in TEAM_WAIT_SECONDS:
            raise ValueError('组队等候队友时间可选 15、30、60、90 或 120 秒')
        for name in ('create_room', 'invite_friends', 'auto_invite', 'accept_invites'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be boolean')
        if self.role == 'member' and self.create_room:
            raise ValueError('Only leader may create rooms')
        if self.preset_enabled or self.mark or self.share_reward:
            raise ValueError('Legacy team battles do not expose preset/mark/share options')


@dataclass(frozen=True)
class SoloDungeonSettings(DungeonSettings):
    start_wait_seconds: int = 0

    def __post_init__(self):
        super().__post_init__()
        _validate_start_wait_seconds(self.start_wait_seconds)


@dataclass(frozen=True)
class DiguiSettings(SoloDungeonSettings):
    times: int = 3
    extreme: bool = False
    normal_level: int = 1
    failure_retries: int = 1
    hot_rank: int = 0

    def __post_init__(self):
        super().__post_init__()
        if type(self.extreme) is not bool or type(self.failure_retries) is not int or self.failure_retries < 0:
            raise ValueError('Invalid digui extreme/failure_retries')
        if type(self.normal_level) is not int or not 1 <= self.normal_level <= DIGUI_MAX_LEVEL:
            raise ValueError(f'地域鬼王普通等级必须为 1～{DIGUI_MAX_LEVEL} 的整数')
        if type(self.hot_rank) is not int or self.hot_rank not in DIGUI_HOT_RANKS:
            raise ValueError('地域鬼王热门榜名次必须为 0～5 的整数')
        if self.mark or self.buffs:
            raise ValueError('Legacy digui does not expose marking or buffs')


@dataclass(frozen=True)
class SecretSettings(SoloDungeonSettings):
    dungeon: str = SECRET_AUTO_DUNGEON
    floor: int = 0

    def __post_init__(self):
        super().__post_init__()
        if self.dungeon not in SECRET_CHOICES:
            raise ValueError('秘闻副本名称超出可选范围')
        if type(self.floor) is not int or not 0 <= self.floor <= len(SECRET_FLOOR_PREFIXES):
            raise ValueError(f'秘闻层数必须为 0～{len(SECRET_FLOOR_PREFIXES)} 的整数')


@dataclass(frozen=True)
class HeroSettings(SoloDungeonSettings):
    times: int = 520
    stop_at_max_level: bool = True
    upgrade_skill: bool = True
    suppress_boost_reminder: bool = True

    def __post_init__(self):
        super().__post_init__()
        for name in ('stop_at_max_level', 'upgrade_skill', 'suppress_boost_reminder'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be boolean')
        if self.mark or self.share_reward:
            raise ValueError('Hero dungeons do not expose marking or sharing')


@dataclass(frozen=True)
class HeroExperienceSettings(HeroSettings):
    experience_mode: str = 'normal'

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.experience_mode, str) or self.experience_mode not in HERO_EXPERIENCE_MODES:
            raise ValueError('英杰经验倍率超出可选范围')


@dataclass(frozen=True)
class HeroSkillSettings(HeroSettings):
    stage_limit: int = 0

    def __post_init__(self):
        super().__post_init__()
        if type(self.stage_limit) is not int or self.stage_limit not in HERO_SKILL_STAGE_LIMITS:
            raise ValueError('英杰技能本最高挑战关卡必须为 0～99 的整数')


@dataclass(frozen=True)
class QilingSettings(DungeonSettings):
    times: int = 520
    target: str = '镇墓兽'
    target_policy: str = 'search'
    search_attack_limit: int = 0
    mode: str = 'single'
    auto_summon: bool = True
    # User decision 2026-11-13: 式盘 choice follows the in-game 结契设置; never click a compass.
    intermediate_compass: bool = False
    create_room: bool = True
    teammate_wait_seconds: int = 15
    # Kept for existing TOML profiles. Invitations are handled manually in the game.
    invite_friends: bool = False
    auto_invite: bool = False
    accept_invites: bool = False
    # New 契灵之境 (2026-11-13): 探查 costs 6 体力 per battle and may reveal a 契灵.

    def __post_init__(self):
        super().__post_init__()
        if self.target not in QILING_TARGETS:
            raise ValueError('Unknown qiling target')
        if self.mode not in ('single', 'leader', 'member'):
            raise ValueError('qiling mode must be single/leader/member')
        if not isinstance(self.target_policy, str) or self.target_policy not in QILING_TARGET_POLICIES:
            raise ValueError('请选择契灵目标处理方式')
        if self.target_policy != 'search' and self.mode != 'single':
            raise ValueError('仅结契已有目标和仅核对数量适用于单人契灵')
        if type(self.search_attack_limit) is not int or not 0 <= self.search_attack_limit <= QILING_MAX_SEARCH_ATTACKS:
            raise ValueError(f'契灵探查上限必须为 0～{QILING_MAX_SEARCH_ATTACKS} 的整数')
        if type(self.teammate_wait_seconds) is not int or self.teammate_wait_seconds not in TEAM_WAIT_SECONDS:
            raise ValueError('契灵组队等候时间可选 15、30、60、90 或 120 秒')
        for name in ('auto_summon', 'intermediate_compass', 'create_room', 'invite_friends', 'auto_invite', 'accept_invites'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be boolean')
        if self.buffs:
            raise ValueError('Legacy qiling has no buff management')
        if self.mark or self.share_reward:
            raise ValueError('Legacy qiling has no marking/share option')

    @property
    def summon_enabled(self):
        return self.auto_summon and self.target_policy == 'search'




def booleans(obj, *names):
    for name in names:
        if type(getattr(obj, name)) is not bool:
            raise ValueError(f'{name} must be boolean')


@dataclass(frozen=True)
class JueSettings(LiudaoSettings):
    shop_buy: bool = True
    summon_shop: bool = True  # in-dungeon 300-coin island, not shikigami summoning

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'shop_buy', 'summon_shop')


@dataclass(frozen=True)
class DarkSettings(BattleSettings):
    times: int = 12
    order: str = 'per_domain_forward'
    first_domain: str = '孔雀'
    second_domain: str = '白藏主'
    timed_battle: bool = True
    elite_seconds: int = 10
    deputy_seconds: int = 10
    leader_seconds: int = 10
    enable_snake: bool = False
    only_snake: bool = False
    fallback_domains: bool = True

    def __post_init__(self):
        super().__post_init__()
        if (not isinstance(self.order, str) or self.order not in DARK_ORDERS
                or self.first_domain not in DARK_DOMAINS or self.second_domain not in DARK_DOMAINS):
            raise ValueError('狭间暗域的进攻顺序或区域无效')
        minimum, maximum = DARK_BATTLE_SECONDS
        for name in ('elite_seconds', 'deputy_seconds', 'leader_seconds'):
            if type(getattr(self, name)) is not int or not minimum <= getattr(self, name) <= maximum:
                raise ValueError(f'{name} 必须为 {minimum}～{maximum} 秒')
        booleans(self, 'fallback_domains', 'timed_battle', 'enable_snake', 'only_snake')
        if self.buffs:
            raise ValueError('dark_domain has no buff management')


@dataclass(frozen=True)
class ManualSettings(DungeonSettings):
    times: int = 520
    page_title: str = ''

    def __post_init__(self):
        super().__post_init__()
        validate_page_title(self.page_title)
        if self.buffs or self.share_reward:
            raise ValueError('These legacy tasks have no buff/share management')


@dataclass(frozen=True)
class DuelSettings(ManualSettings):
    start_wait_seconds: int = 0

    def __post_init__(self):
        super().__post_init__()
        _validate_start_wait_seconds(self.start_wait_seconds)


@dataclass(frozen=True)
class InvestigationSettings(ManualSettings):
    search_mode: str = 'current'
    stop_target: str = INVESTIGATION_NO_TARGET
    start_wait_seconds: int = 0

    def __post_init__(self):
        super().__post_init__()
        _validate_start_wait_seconds(self.start_wait_seconds)
        if not isinstance(self.search_mode, str) or self.search_mode not in INVESTIGATION_MODES:
            raise ValueError('探查倍率必须为 current、normal 或 fivefold')
        if self.stop_target not in INVESTIGATION_STOP_TARGETS:
            raise ValueError('探查停止条件请选择按胜场，或指定一只平安京契灵')


@dataclass(frozen=True)
class HyakkiSettings(ManualSettings):
    ghost_position: str = 'random'
    beans_per_throw: int = 0
    ticket_reserve: int = 0
    throw_interval_ms: int = 0

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.ghost_position, str) or self.ghost_position not in HYAKKI_GHOST_POSITIONS:
            raise ValueError('鬼王位置请选择随机、左侧、中间或右侧')
        if type(self.beans_per_throw) is not int or self.beans_per_throw not in HYAKKI_BEAN_COUNTS:
            raise ValueError('每次投豆数量请选择 1 至 10 颗，或填 0 沿用游戏')
        if type(self.ticket_reserve) is not int or not 0 <= self.ticket_reserve <= HYAKKI_MAX_TICKET_RESERVE:
            raise ValueError(f'保留门票数量必须为 0～{HYAKKI_MAX_TICKET_RESERVE} 的整数')
        if type(self.throw_interval_ms) is not int or self.throw_interval_ms not in HYAKKI_THROW_INTERVALS_MS:
            raise ValueError('投豆间隔请选择随机、1 秒、1.5 秒或 2.5 秒')


@dataclass(frozen=True)
class UltraSettings(ManualSettings):
    auto_summon: bool = True
    page_title: str = '超鬼王'

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'auto_summon')


@dataclass(frozen=True)
class DojoSettings(ManualSettings):
    attack_limit: int = 0

    def __post_init__(self):
        super().__post_init__()
        if type(self.attack_limit) is not int or not 0 <= self.attack_limit <= RAID_MAX_ATTACKS:
            raise ValueError(f'道馆进攻上限必须为 0～{RAID_MAX_ATTACKS} 的整数')


@dataclass(frozen=True)
class LBSSettings(ManualSettings):
    times: int = 40
    create_room: bool = False  # Retained so existing profiles still load.
    mark: bool = True
    mark_region: tuple = (603, 564, 642, 623)
    page_title: str = '现世'

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'create_room')
        value = self.mark_region
        if not isinstance(value, (tuple, list)) or len(value) != 4 or any(type(i) is not int for i in value):
            raise ValueError('mark_region must be [x1,y1,x2,y2]')
        if not (0 <= value[0] < value[2] <= 1280 and 0 <= value[1] < value[3] <= 720):
            raise ValueError('mark_region out of bounds')
        object.__setattr__(self, 'mark_region', tuple(value))


@dataclass(frozen=True)
class EventSettings(ManualSettings):
    enabled: bool = True
    timed_exit: bool = False
    timed_exit_ms: int = 120000

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'enabled', 'timed_exit')
        if type(self.timed_exit_ms) is not int or not 1000 <= self.timed_exit_ms <= 3600000:
            raise ValueError('timed_exit_ms must be 1000..3600000')




@dataclass(frozen=True)
class MonthlySettings(EventSettings):
    pass


@dataclass(frozen=True)
class Settings:
    device: DeviceSettings = field(default_factory=DeviceSettings)
    guards: GuardSettings = field(default_factory=GuardSettings)
    solo: SoloSettings = field(default_factory=SoloSettings)
    sougenbi: SougenbiSettings = field(default_factory=SougenbiSettings)
    spirit: SpiritSettings = field(default_factory=SpiritSettings)
    awakening: AwakeningSettings = field(default_factory=AwakeningSettings)
    # Auto.js 默认开启「是否保级」：按对手等级自动选择保级/降级/普通进攻。
    personal: PersonalSettings = field(default_factory=PersonalSettings)
    guild: GuildSettings = field(default_factory=GuildSettings)
    yinjie: YinjieSettings = field(default_factory=YinjieSettings)
    exploration: ExplorationSettings = field(default_factory=ExplorationSettings)
    agency: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    mail: MailSettings = field(default_factory=MailSettings)
    share: ShareSettings = field(default_factory=ShareSettings)
    bond: BondSettings = field(default_factory=BondSettings)
    roster_catalog: RosterCatalogSettings = field(default_factory=RosterCatalogSettings)
    digui: DiguiSettings = field(default_factory=DiguiSettings)
    team: TeamSettings = field(default_factory=TeamSettings)
    secret: SecretSettings = field(default_factory=SecretSettings)
    qiling: QilingSettings = field(default_factory=QilingSettings)
    hero_experience: HeroExperienceSettings = field(default_factory=HeroExperienceSettings)
    hero_skill: HeroSkillSettings = field(default_factory=HeroSkillSettings)
    liudao: LiudaoSettings = field(default_factory=LiudaoSettings)
    liudao_jue: JueSettings = field(default_factory=JueSettings)
    dark_domain: DarkSettings = field(default_factory=DarkSettings)
    investigation: InvestigationSettings = field(default_factory=InvestigationSettings)
    duel: DuelSettings = field(default_factory=DuelSettings)
    hyakki: HyakkiSettings = field(default_factory=HyakkiSettings)
    ultra: UltraSettings = field(default_factory=UltraSettings)
    dojo: DojoSettings = field(default_factory=DojoSettings)
    lbs: LBSSettings = field(default_factory=LBSSettings)
    monthly: MonthlySettings = field(default_factory=MonthlySettings)
    # `section.key` names the profile file set itself. Deliberately not an init field:
    # dataclasses.replace() clears it, so a value changed in code is never taken as the
    # user's explicit choice (the --live-check gate relies on this). Code that changes an
    # unrelated field and must keep the consent restores it, as task_run_settings does.
    explicit_keys: frozenset[str] = field(default_factory=frozenset, init=False, compare=False)
    shop: ShopSettings = field(default_factory=ShopSettings)
    weekly_shop: WeeklyShopSettings = field(default_factory=WeeklyShopSettings)
    foster: FosterSettings = field(default_factory=FosterSettings)
    barrier_card: BarrierCardSettings = field(default_factory=BarrierCardSettings)
    bounty: BountySettings = field(default_factory=BountySettings)

    def __post_init__(self):
        if self.guild.strategy != 'off':
            raise ValueError('guild has no deliberate-loss strategy')
        for key in ('duel', 'hyakki', 'ultra', 'dojo', 'lbs'):
            if getattr(self, key).preset_enabled:
                raise ValueError(f'{key}: legacy task has no preset option')
        for key in ('investigation', 'hyakki', 'ultra', 'monthly'):
            if getattr(self, key).mark:
                raise ValueError(f'{key}: legacy task has no marking option')
        if not SPIRIT_CURRENT_FLOOR <= self.spirit.difficulty <= SPIRIT_MAX_FLOOR:
            raise ValueError(f'spirit.difficulty 必须为 0..{SPIRIT_MAX_FLOOR}')
        if not AWAKENING_CURRENT_FLOOR <= self.awakening.difficulty <= AWAKENING_MAX_FLOOR:
            raise ValueError(f'awakening.difficulty 必须为 0..{AWAKENING_MAX_FLOOR}')


def load(path: Path | str | None = None) -> Settings:
    path = Path(path) if path is not None else Path('config.toml')
    if not path.exists():
        raise ValueError(f'配置文件不存在: {path}；请复制 config.example.toml')
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeError as exc:
        raise ValueError(f'{path}: {exc}') from exc
    return parse_toml(text, source=path)


# Sections of tasks that were removed. Older profiles may still contain them; they are ignored
# so an existing config keeps loading.
REMOVED_SECTIONS = frozenset({
    'daily', 'scroll', 'signin', 'flower', 'courtyard_bonus', 'golden', 'event_phase2', 'illustration',
})
# Older profiles may still select removed run modes or switches. Drop those fields on load.
RETIRED_FIELDS = {
    **{section: frozenset({'mode'}) for section in (
        'sougenbi', 'personal', 'guild', 'share', 'mail', 'weekly_shop',
        'foster', 'barrier_card', 'team', 'hyakki', 'lbs')},
    'agency': frozenset({'mode', 'one_click'}),
    'bond': frozenset({'mode', 'inspection_exit', 'blessing'}),
    'shop': frozenset({'mode', 'end_location'}),
    'dojo': frozenset({'mode', 'inspection_exit'}),
    'monthly': frozenset({'mode', 'genji_boss'}),
}
RETIRED_VALUES = {('qiling', 'target_policy'): frozenset({'inspect'})}


def parse_toml(text: str, *, source: Path | str) -> Settings:
    """Validate TOML text and attach its source to any error."""
    try:
        data = tomllib.loads(text.removeprefix('\ufeff'))
        for section in REMOVED_SECTIONS:
            data.pop(section, None)
        defaults = Settings()
        unknown = set(data) - {f.name for f in fields(Settings) if f.init}
        if unknown:
            raise ValueError(f'未知配置节: {sorted(unknown)}')
        result = {}
        for section, values in data.items():
            default = getattr(defaults, section)
            if not isinstance(values, dict):
                raise ValueError(f'{section} 必须为 TOML 表')
            for key in RETIRED_FIELDS.get(section, ()):
                values.pop(key, None)
            for (owner, key), retired in RETIRED_VALUES.items():
                if section == owner and values.get(key) in retired:
                    values.pop(key)
            if section == 'exploration':
                # Retired: older profiles must not restore the removed battle cap.
                values.pop('max_battles', None)
                values.pop('max_entries', None)
            # Ignore retired keys in older profiles; they cannot re-enable caps or dry runs.
            if isinstance(default, (RaidSettings, DungeonSettings)):
                values.pop('max_attacks', None)
            if isinstance(default, QilingSettings):
                values.pop('max_searches', None)
            if isinstance(default, BountySettings):
                values.pop('max_battles', None)
            if isinstance(default, (ShopSettings, FosterSettings)):
                values.pop('read_only', None)
            allowed = {f.name for f in fields(default)}
            if set(values) - allowed:
                raise ValueError(f'{section} 未知字段: {sorted(set(values) - allowed)}')
            result[section] = type(default)(**{**{f.name: getattr(default, f.name) for f in fields(default)}, **values})
        settings = Settings(**result)
        object.__setattr__(settings, 'explicit_keys', frozenset(
            f'{section}.{key}' for section, values in data.items() for key in values))
        return settings
    except (ValueError, TypeError) as exc:
        raise ValueError(f'{source}: {exc}') from exc
