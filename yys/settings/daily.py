"""Daily errands, account selection and weekly guild settings."""
from __future__ import annotations

import re

from ..dungeon_choices import BOUNTY_MODES, BOUNTY_ROUTES
from ..shop_choices import (
    ALL_SHOP_PRODUCTS, DEFAULT_SHOP_PAGES, WEEKLY_SHOP_PRODUCTS, validate_shop_products
)
from .base import (
    BUFFS, BattleSettings, ROSTER_READ_MODES, TaskTimingSettings, _validate_preset,
    _validate_start_wait_seconds, booleans, text_choices, valid_preset_reference,
    validate_roster_group
)
from dataclasses import dataclass


@dataclass(frozen=True)
class BetSettings(TaskTimingSettings):
    enabled: bool = False
    side: str = 'left'
    stake: int = 10000

    def __post_init__(self):
        super().__post_init__()
        if type(self.enabled) is not bool or self.side not in ('left', 'right'):
            raise ValueError('竞猜需指定左方或右方')
        if type(self.stake) is not int or not 1 <= self.stake <= 300_000:
            raise ValueError('单局竞猜金币须为 1 到 300000 的整数')


@dataclass(frozen=True)
class BarrierSynthSettings(TaskTimingSettings):
    enabled: bool = False
    strategy: str = 'high_taiyin'
    max_batches: int = 1

    def __post_init__(self):
        super().__post_init__()
        if type(self.enabled) is not bool or self.strategy not in ('high_taiyin', 'three_low_mutants'):
            raise ValueError('结界卡合成策略无效')
        if type(self.max_batches) is not int or not 1 <= self.max_batches <= 100:
            raise ValueError('每日合成批次数须为 1 到 100')


@dataclass(frozen=True)
class AccountSwitchSettings(TaskTimingSettings):
    login_id: str = ''
    server: str = ''
    role: str = ''
    channel: str = ''

    def __post_init__(self):
        super().__post_init__()
        for name in ('login_id', 'server', 'role', 'channel'):
            value = getattr(self, name)
            if not isinstance(value, str) or len(value) > 150 or any(ord(c) < 32 for c in value):
                raise ValueError(f'账号资料 {name} 无效')


@dataclass(frozen=True)
class YinjieSettings(TaskTimingSettings):
    preset_enabled: bool = False
    preset: str = '1-1'
    battle_timeout_ms: int = 1_200_000

    def __post_init__(self):
        super().__post_init__()
        if type(self.battle_timeout_ms) is not int or self.battle_timeout_ms <= 0:
            raise ValueError('battle_timeout_ms must be a positive integer')
        _validate_preset(self)


OTHERWORLD_DAILY_MAX = 99
OTHERWORLD_RESERVE_MAX = 10_000_000


@dataclass(frozen=True)
class OtherworldDemonSettings(TaskTimingSettings):
    enabled: bool = False
    times: int = 1
    max_daily_challenges: int = 1
    stamina_reserve: int = 0
    ticket_reserve: int = 0
    lock_team: bool = True
    preset_enabled: bool = False
    preset: str = '1-1'
    timeout_ms: int = 900_000
    battle_timeout_ms: int = 300_000
    prepare_stable_ms: int = 1200

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'enabled', 'lock_team')
        _validate_preset(self)
        limits = {
            'times': (1, OTHERWORLD_DAILY_MAX),
            'max_daily_challenges': (1, OTHERWORLD_DAILY_MAX),
            'stamina_reserve': (0, OTHERWORLD_RESERVE_MAX),
            'ticket_reserve': (0, OTHERWORLD_RESERVE_MAX),
        }
        for name, (low, high) in limits.items():
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f'{name} 须为 {low}–{high} 的整数')
        if type(self.battle_timeout_ms) is not int or self.battle_timeout_ms <= 0:
            raise ValueError('彼世逢魔战斗时限须为正整数')
        if type(self.prepare_stable_ms) is not int or self.prepare_stable_ms < 0:
            raise ValueError('彼世逢魔备战稳定时间须为非负整数')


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
class DelegationSettings(TaskTimingSettings):
    priorities: tuple[str, ...] = ('鸟之羽', '虫之印', '弥助的画', '体力', '经验', '金币')
    dispatch_missions: bool = False
    shikigami: str = 'recommended_or_max_star'
    max_missions: int = 3
    max_stamina_per_mission: int = 100

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'dispatch_missions')
        object.__setattr__(self, 'priorities', text_choices(self.priorities, '委派优先表'))
        if self.dispatch_missions and not self.priorities:
            raise ValueError('派发委派需要至少一个任务或奖励名称')
        if self.shikigami not in ('recommended', 'max_star', 'recommended_or_max_star'):
            raise ValueError('请指定推荐式神、满星式神或两者')
        if type(self.max_missions) is not int or not 1 <= self.max_missions <= 12:
            raise ValueError('每次最多派发 1 到 12 个委派')
        if type(self.max_stamina_per_mission) is not int or not 0 <= self.max_stamina_per_mission <= 300:
            raise ValueError('单次委派的体力上限应在 0 到 300 之间')


@dataclass(frozen=True)
class FlowerSettings(TaskTimingSettings):
    gift_choice: str = '御魂养成'

    def __post_init__(self):
        super().__post_init__()
        if self.gift_choice not in ('御魂养成', '货币', '玩法体力'):
            raise ValueError('花札礼盒请选择御魂养成、货币或玩法体力')


SOUL_FILTER_STARS = tuple(f'{stars}星' for stars in range(1, 7))
SOUL_FILTER_LEVELS = ('0-2', '3-5', '6-8', '9-11', '12-14', '15')
SOUL_FILTER_POSITIONS = tuple('壹贰叁肆伍陆')
SOUL_NATIVE_FILTERS = SOUL_FILTER_STARS + SOUL_FILTER_LEVELS + SOUL_FILTER_POSITIONS


@dataclass(frozen=True)
class SoulCleanupSettings(TaskTimingSettings):
    mode: str = 'feed'
    dry_run: bool = True
    max_stars: int = 5
    main_stats: tuple[str, ...] = ()
    sub_stats: tuple[str, ...] = ()
    max_items: int = 30
    batch_mode: str = 'legacy'
    native_filters: tuple[str, ...] = ()
    native_scheme: str = ''

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'dry_run')
        if self.mode not in ('feed', 'offer', 'discard'):
            raise ValueError('御魂整理请选择喂食、奉纳或按规则弃置')
        if type(self.max_stars) is not int or not 1 <= self.max_stars <= 5:
            raise ValueError('御魂整理星级上限为 1～5 星')
        if type(self.max_items) is not int or not 1 <= self.max_items <= 300:
            raise ValueError('御魂整理每次最多 1～300 件')
        for key in ('main_stats', 'sub_stats'):
            object.__setattr__(self, key, text_choices(getattr(self, key), '御魂属性'))
        object.__setattr__(self, 'native_filters', text_choices(self.native_filters, '御魂原生筛选'))
        if self.batch_mode not in ('legacy', 'native'):
            raise ValueError('御魂整理方式必须为 legacy 或 native')
        if (not isinstance(self.native_scheme, str) or len(self.native_scheme) > 40
                or self.native_scheme != self.native_scheme.strip() or any(c in self.native_scheme for c in '\r\n')):
            raise ValueError('御魂整理方案必须为完整游戏方案名，最多 40 个字符')
        if self.batch_mode == 'native':
            if bool(self.native_filters) == bool(self.native_scheme):
                raise ValueError('原生整理须明确填写一组筛选条件或一个游戏内方案名')
            if set(self.native_filters) - set(SOUL_NATIVE_FILTERS):
                raise ValueError('原生筛选支持 1星～6星、等级区间与壹～陆位')
            if any(chip in self.native_filters for chip in SOUL_FILTER_STARS[self.max_stars:]):
                raise ValueError('原生筛选星级不能超过御魂整理星级上限')
        elif self.native_filters or self.native_scheme:
            raise ValueError('请启用原生整理后填写筛选或方案')
        if self.batch_mode == 'legacy' and self.mode == 'discard' and not (self.main_stats or self.sub_stats):
            raise ValueError('弃置御魂需要明确主属性或副属性规则')


def weekday_presets(value, count):
    if not isinstance(value, (tuple, list)) or len(value) != count or any(
            item != '' and not valid_preset_reference(item) for item in value):
        raise ValueError(f'请按周一开始提供 {count} 个队伍预设，空字符串沿用当前队伍')
    return tuple(value)


@dataclass(frozen=True)
class WeeklyBattleSettings(TaskTimingSettings):
    buffs: tuple[str, ...] = ()
    prepare_stable_ms: int = 1200
    mark_position: int = 2
    preset_enabled: bool = False
    preset: str = '1-1'

    def __post_init__(self):
        super().__post_init__()
        _validate_preset(self)
        if (type(self.prepare_stable_ms) is not int or self.prepare_stable_ms < 0
                or type(self.mark_position) is not int or not 0 <= self.mark_position <= 5
                or not isinstance(self.buffs, (list, tuple)) or any(b not in BUFFS for b in self.buffs)):
            raise ValueError('首领战的准备时限、阵位或加成无效')
        object.__setattr__(self, 'buffs', tuple(dict.fromkeys(self.buffs)))


@dataclass(frozen=True)
class KirinSettings(WeeklyBattleSettings):
    weekday_presets: tuple[str, ...] = ('',) * 4
    ally_name: str = ''
    battle_timeout_ms: int = 600000
    mark_boss: bool = True

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, 'weekday_presets', weekday_presets(self.weekday_presets, 4))
        booleans(self, 'mark_boss')
        if not isinstance(self.ally_name, str) or type(self.battle_timeout_ms) is not int or self.battle_timeout_ms < 1:
            raise ValueError('请填写麒麟友方式神名和有效的战斗时限')


@dataclass(frozen=True)
class DemonEncounterSettings(WeeklyBattleSettings):
    timeout_ms: int = 1_200_000
    weekday_presets: tuple[str, ...] = ('',) * 7
    extreme_weekday_presets: tuple[str, ...] = ()
    normal_weekday_presets: tuple[str, ...] = ()
    mode: str = 'normal'
    min_participants: int = 6
    join_boss: bool = False
    challenge_discovered: bool = False
    on_unknown_quiz: str = 'skip'
    assembly_wait_ms: int = 240_000
    boss_join_until: str = '21:00'
    ally_name: str = ''
    mark_boss: bool = True
    battle_timeout_ms: int = 600000

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, 'weekday_presets', weekday_presets(self.weekday_presets, 7))
        for key in ('extreme_weekday_presets', 'normal_weekday_presets'):
            value = getattr(self, key)
            object.__setattr__(self, key, () if value in ([], ()) else weekday_presets(value, 7))
        booleans(self, 'join_boss', 'challenge_discovered', 'mark_boss')
        if self.on_unknown_quiz not in ('skip', 'manual_hold') or type(self.assembly_wait_ms) is not int or self.assembly_wait_ms <= 0:
            raise ValueError('未知密信处理方式或集结等待时限无效')
        if (not isinstance(self.boss_join_until, str)
                or not re.fullmatch(r'(?:1[7-9]|2[0-2]):[0-5][0-9]|23:00', self.boss_join_until)):
            raise ValueError('逢魔首领集结截止时间须在 17:00 至 23:00 之间')
        if (self.mode not in ('normal', 'extreme', 'both') or type(self.min_participants) is not int
                or not 1 <= self.min_participants <= 300):
            raise ValueError('请选择普通逢魔、极逢魔或两者，并设置有效的集结人数')
        if not isinstance(self.ally_name, str) or type(self.battle_timeout_ms) is not int or self.battle_timeout_ms < 1:
            raise ValueError('请填写逢魔友方式神名和有效的战斗时限')


def ordered_labels(values, *, allowed=None, field_name):
    if (not isinstance(values, (list, tuple)) or any(not isinstance(v, str) or not v.strip()
            or v != v.strip() or len(v) > 40 or (allowed is not None and v not in allowed) for v in values)
            or len(set(values)) != len(values)):
        raise ValueError(f'{field_name} 须为不重复的名称列表')
    return tuple(values)


@dataclass(frozen=True)
class GuildBossSettings(WeeklyBattleSettings):
    timeout_ms: int = 1_500_000
    targets: tuple[str, ...] = ('铁鼠', '年兽')
    claim_rewards: bool = True
    battle_timeout_ms: int = 600_000
    ally_name: str = ''
    mark_boss: bool = False

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, 'targets', ordered_labels(self.targets, allowed=('铁鼠', '年兽'), field_name='首领'))
        booleans(self, 'claim_rewards', 'mark_boss')
        if not isinstance(self.ally_name, str) or type(self.battle_timeout_ms) is not int or self.battle_timeout_ms < 1:
            raise ValueError('首领退治的友方名称或战斗时限无效')


@dataclass(frozen=True)
class GuildFeastSettings(TaskTimingSettings):
    timeout_ms: int = 2_160_000
    priority: tuple[str, ...] = ('黑蛋', '蓝蛋', '体力', '经验')
    stay_until_end: bool = True
    max_stay_ms: int = 1_800_000

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, 'priority', ordered_labels(self.priority, allowed=('黑蛋', '蓝蛋', '体力', '经验'), field_name='料理优先级'))
        booleans(self, 'stay_until_end')
        if type(self.max_stay_ms) is not int or self.max_stay_ms < 1:
            raise ValueError('宴会停留时限必须为正整数')


@dataclass(frozen=True)
class GuildDailySettings(TaskTimingSettings):
    wish_name: str = ''
    wish_rarity: str = 'SSR'
    gift_scope: str = 'off'
    gift_names: tuple[str, ...] = ()
    reserve_shards: int = 5
    donate_materials: int = 0
    donate_medals: int = 0
    donate_jade: int = 0
    inspect_slacking_rewards: bool = False

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'inspect_slacking_rewards')
        if not isinstance(self.wish_name, str) or self.wish_name.strip() != self.wish_name or len(self.wish_name) > 40:
            raise ValueError('祈愿式神名无效')
        if self.wish_rarity not in ('SSR', 'SP') or self.gift_scope not in ('off', 'friends', 'guild'):
            raise ValueError('祈愿稀有度或碎片赠予范围无效')
        object.__setattr__(self, 'gift_names', ordered_labels(self.gift_names, field_name='可赠予碎片'))
        for key in ('reserve_shards', 'donate_materials', 'donate_medals', 'donate_jade'):
            value = getattr(self, key)
            if type(value) is not int or value < 0 or (key == 'reserve_shards' and value == 0):
                raise ValueError(f'{key} 数量无效，碎片须保留至少一片')


@dataclass(frozen=True)
class GuildOfficerSettings:
    allow_open_activities: bool = False
    allow_merit_rewards: bool = False

    def __post_init__(self):
        booleans(self, 'allow_open_activities', 'allow_merit_rewards')


@dataclass(frozen=True)
class CourtyardSweepSettings(TaskTimingSettings):
    collect_permanent_jade: bool = False
    inspect_pet_house: bool = False
    inspect_pet_backyard: bool = False
    dry_run: bool = False

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'collect_permanent_jade', 'inspect_pet_house', 'inspect_pet_backyard', 'dry_run')


@dataclass(frozen=True)
class ShopSettings(TaskTimingSettings):
    pages: tuple[str, ...] = DEFAULT_SHOP_PAGES

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.pages, (tuple, list)) or any(p not in WEEKLY_SHOP_PAGES for p in self.pages):
            raise ValueError('Unknown weekly shop page')
        if len(set(self.pages)) != len(self.pages):
            raise ValueError('Duplicate weekly shop pages')
        object.__setattr__(self, 'pages', tuple(self.pages))


@dataclass(frozen=True)
class DailyGiftSettings(ShopSettings):
    gift_tabs: tuple[str, ...] = ()

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, 'gift_tabs', ordered_labels(self.gift_tabs, field_name='礼包屋页签'))


@dataclass(frozen=True)
class WeeklyShopSettings(ShopSettings):
    shelf: str = 'profile_pages'
    products: tuple[str, ...] = (ALL_SHOP_PRODUCTS,)
    free_refresh: bool = False
    mystery_allow_jade: bool = False
    max_discount_percent: int = 80

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.shelf, str) or self.shelf not in WEEKLY_SHOP_SHELVES:
            raise ValueError('请选择每周商店货架')
        object.__setattr__(self, 'products', validate_shop_products(self.products))
        booleans(self, 'free_refresh', 'mystery_allow_jade')
        if type(self.max_discount_percent) is not int or not 1 <= self.max_discount_percent <= 100:
            raise ValueError('神秘商店与秘魂屋折扣须为原价的 1 至 100%')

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
    candidate_limit: int = 5
    min_reward: int = 0
    relax_before_hour_seconds: int = 0
    relaxed_min_reward: int = 0
    trusted_friends: tuple[str, ...] = ()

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
        for key, lower, upper in (('candidate_limit', 1, 50), ('min_reward', 0, 999), ('relaxed_min_reward', 0, 999),
                                  ('relax_before_hour_seconds', 0, 3599)):
            value = getattr(self, key)
            if type(value) is not int or not lower <= value <= upper:
                raise ValueError(f'foster.{key} 必须为 {lower}～{upper} 的整数')
        if self.relaxed_min_reward > self.min_reward:
            raise ValueError('放宽后的最低收益不能高于常规阈值')
        names = self.trusted_friends
        if not isinstance(names, (tuple, list)) or any(not isinstance(n, str) or not n.strip() or n.strip() != n for n in names):
            raise ValueError('寄养优先好友必须是完整昵称列表')
        object.__setattr__(self, 'trusted_friends', tuple(dict.fromkeys(names)))


BARRIER_CARD_TYPES = ('太鼓', '斗鱼', '伞室内', '太阴符咒', '特殊变异')


@dataclass(frozen=True)
class BarrierCardSettings(TaskTimingSettings):
    card_types: tuple[str, ...] = ('太鼓',)
    visibility: str = 'public'
    invite_friends: tuple[str, ...] = ()
    collect_stamina: bool = False
    collect_experience: bool = False

    def __post_init__(self):
        super().__post_init__()
        values = self.card_types
        if not isinstance(values, (list, tuple)) or not values or any(key not in BARRIER_CARD_TYPES for key in values):
            raise ValueError(f'结界卡优先级至少选择一种卡，可选 {"、".join(BARRIER_CARD_TYPES)}')
        if len(set(values)) != len(values):
            raise ValueError('结界卡优先级不能包含重复卡种')
        object.__setattr__(self, 'card_types', tuple(values))
        if self.visibility not in ('public', 'friends', 'invite_only'):
            raise ValueError('结界卡寄养权限必须为 public、friends 或 invite_only')
        friends = self.invite_friends
        if (not isinstance(friends, (tuple, list)) or len(friends) > 30
                or any(not isinstance(n, str) or not n or n.strip() != n for n in friends)
                or len(friends) != len(set(friends))):
            raise ValueError('结界卡定向邀请名单最多包含 30 个唯一的完整昵称')
        if (self.visibility == 'invite_only') != bool(friends):
            raise ValueError('仅邀请模式需要指定定向邀请名单')
        object.__setattr__(self, 'invite_friends', tuple(friends))
        booleans(self, 'collect_stamina', 'collect_experience')


@dataclass(frozen=True)
class BountySettings(BattleSettings):
    collaborators: tuple[str, ...] = ()
    times: int = 2
    max_scrolls: int = 5
    owned_only: bool = True
    mode: str = 'fight'
    route: str = 'auto'
    start_wait_seconds: int = 0

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, 'collaborators', text_choices(self.collaborators, '己方悬赏协作好友'))
        _validate_start_wait_seconds(self.start_wait_seconds)
        if self.owned_only is not True:
            raise ValueError('Only already-owned bounties are supported; new acceptance is not ported')
        if self.buffs:
            raise ValueError('Bounty buffs are not supported')
        if not isinstance(self.mode, str) or self.mode not in BOUNTY_MODES:
            raise ValueError('悬赏封印执行方式超出可选范围')
        if not isinstance(self.route, str) or self.route not in BOUNTY_ROUTES:
            raise ValueError('请选择支持的悬赏路线')
        for key in ('max_scrolls',):
            if type(getattr(self, key)) is not int or getattr(self, key) < 1:
                raise ValueError(f'bounty.{key} must be positive')
