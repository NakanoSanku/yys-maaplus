"""Strict TOML settings; no Android storage or implicit string/bool coercion."""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path
import re

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

BUFFS = ('觉醒加成', '御魂加成', '经验加成', '金币加成', '金币经验加成', '封魔加成')


@dataclass(frozen=True)
class BattleSettings:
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
        for name in ('times', 'timeout_ms', 'wait_timeout_ms', 'battle_timeout_ms', 'prepare_stable_ms', 'difficulty'):
            value = getattr(self, name)
            minimum = 0 if name == 'prepare_stable_ms' else 1
            if type(value) is not int or value < minimum:
                raise ValueError(f'{name} 必须为 >= {minimum} 的整数')
        if type(self.lock_team) is not bool:
            raise ValueError('lock_team 必须为布尔值')
        if not isinstance(self.buffs, (list, tuple)) or any(b not in BUFFS for b in self.buffs):
            raise ValueError(f'buffs 只能包含 {BUFFS}')
        if len(set(self.buffs)) != len(self.buffs):
            raise ValueError('buffs 不能重复')
        object.__setattr__(self, 'buffs', tuple(self.buffs))
        if self.formation not in ('贪之阵', '嗔之阵', '痴之阵'):
            raise ValueError('formation 必须为 贪之阵/嗔之阵/痴之阵')
        if self.kirin not in ('火麒麟', '风麒麟', '水麒麟', '雷麒麟'):
            raise ValueError('kirin 必须为 火/风/水/雷麒麟')


@dataclass(frozen=True)
class PresetSettings(BattleSettings):
    preset_enabled: bool = False
    preset: str = '1-1'

    def __post_init__(self):
        super().__post_init__()
        if type(self.preset_enabled) is not bool:
            raise ValueError('preset_enabled must be boolean')
        # Only the first slash separates the group. Some saved teams contain
        # their own slash, e.g. 【地鬼】/【悬赏】.
        if not isinstance(self.preset, str) or not re.fullmatch(r'[1-8]-[1-4]|[^/\s][^/\r\n]*/[^/\s][^\r\n]*', self.preset):
            raise ValueError('preset must be 1-1 .. 8-4 or 分组名/队伍名')


@dataclass(frozen=True)
class RaidSettings(PresetSettings):
    times: int = 1
    strategy: str = 'off'
    mark: bool = False
    mark_position: int = 0

    def __post_init__(self):
        super().__post_init__()
        if self.strategy not in ('auto', 'off', 'keep', 'drop'):
            raise ValueError('strategy must be auto/off/keep/drop')
        if self.buffs:
            raise ValueError('Round 2 does not enable buffs')
        if type(self.mark) is not bool:
            raise ValueError('mark must be boolean')
        if type(self.mark_position) is not int or not 0 <= self.mark_position <= 5:
            raise ValueError('mark_position must be 0..5')


@dataclass(frozen=True)
class ExplorationSettings(PresetSettings):
    times: int = 1
    chapter: int = 28
    fodder: str = 'off'
    stop_when_tickets_full: bool = False

    def __post_init__(self):
        super().__post_init__()
        if type(self.chapter) is not int or self.chapter not in (1, 28):
            raise ValueError('chapter must be 1 or 28 (legacy supported chapters)')
        if self.fodder not in ('off', 'n', 'material'):
            raise ValueError('fodder must be off/n/material')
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


DAILY_TASK_KEYS = ('signin', 'agency', 'share', 'bounty', 'exploration', 'digui', 'bond',
                   'flower', 'shop', 'weekly_shop', 'mail', 'illustration', 'courtyard_bonus')


@dataclass(frozen=True)
class TaskTimingSettings:
    timeout_ms: int = 180_000
    wait_timeout_ms: int = 30_000

    def __post_init__(self):
        for name in ('timeout_ms', 'wait_timeout_ms'):
            if type(getattr(self, name)) is not int or getattr(self, name) <= 0:
                raise ValueError(f'{name} must be a positive integer')


@dataclass(frozen=True)
class AgencySettings(TaskTimingSettings):
    # Auto.js 庭院事务.js: 日常页签见到「完成」标记就点「一键完成」。一键完成会一起做
    # 每日首抽免费（召唤）、宠物喂养（金币/寿司）、寮集体任务（交材料）；确认框点取消（最多 2 次）。
    one_click: bool = False

    def __post_init__(self):
        super().__post_init__()
        if type(self.one_click) is not bool:
            raise ValueError('agency.one_click must be a boolean')


@dataclass(frozen=True)
class BondSettings(TaskTimingSettings):
    # Auto.js 一键每日.js 吉闻祝福：好友 → 吉闻 → 一键祝福，填入祝福语并提交（会向好友发送文字）。
    blessing: bool = False
    blessing_text: str = '春风有信，花开有期'

    def __post_init__(self):
        super().__post_init__()
        if type(self.blessing) is not bool:
            raise ValueError('bond.blessing must be a boolean')
        if not isinstance(self.blessing_text, str) or not 1 <= len(self.blessing_text.strip()) <= 30:
            raise ValueError('bond.blessing_text must be 1-30 characters')


@dataclass(frozen=True)
class IllustrationSettings(TaskTimingSettings):
    # Auto.js 领取邮箱.js: 出现「确定启用」（启用新插画）时点确认，再关掉分享/奖励界面。
    confirm_enable: bool = False

    def __post_init__(self):
        super().__post_init__()
        if type(self.confirm_enable) is not bool:
            raise ValueError('illustration.confirm_enable must be a boolean')


@dataclass(frozen=True)
class DailySettings:
    order: tuple[str, ...] = DAILY_TASK_KEYS
    signin: bool = True
    agency: bool = True
    share: bool = False
    bounty: bool = False
    exploration: bool = False
    digui: bool = True
    bond: bool = False
    flower: bool = False
    shop: bool = False
    weekly_shop: bool = False
    mail: bool = True
    illustration: bool = False
    courtyard_bonus: bool = False

    def __post_init__(self):
        if not isinstance(self.order, (tuple, list)) or any(key not in DAILY_TASK_KEYS for key in self.order):
            raise ValueError('daily.order contains an unknown task')
        if len(set(self.order)) != len(self.order):
            raise ValueError('daily.order must not contain duplicates')
        object.__setattr__(self, 'order', tuple(self.order))
        for key in DAILY_TASK_KEYS:
            if type(getattr(self, key)) is not bool:
                raise ValueError(f'daily.{key} must be a boolean')


@dataclass(frozen=True)
class ShopSettings(TaskTimingSettings):
    pages: tuple[str, ...] = ('特殊', '勋章', '友情页', '功勋商店')

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.pages, (tuple, list)) or any(p not in ('特殊', '勋章', '友情页', '功勋商店') for p in self.pages):
            raise ValueError('Unknown weekly shop page')
        if len(set(self.pages)) != len(self.pages):
            raise ValueError('Duplicate weekly shop pages')
        object.__setattr__(self, 'pages', tuple(self.pages))


@dataclass(frozen=True)
class FosterSettings(TaskTimingSettings):
    strategy: str = 'all_cards'
    max_pages: int = 10
    retry_seconds: int = 1800

    def __post_init__(self):
        super().__post_init__()
        if self.strategy not in ('all_cards', 'taiko_only', 'douyu_only'):
            raise ValueError('Unknown foster strategy')
        for key in ('max_pages', 'retry_seconds'):
            if type(getattr(self, key)) is not int or getattr(self, key) <= 0:
                raise ValueError(f'foster.{key} must be positive')
        if self.max_pages > 10:
            raise ValueError('foster.max_pages cannot exceed the source limit 10')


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

    def __post_init__(self):
        super().__post_init__()
        if self.owned_only is not True:
            raise ValueError('Only already-owned bounties are supported; new acceptance is not ported')
        if self.buffs:
            raise ValueError('Bounty buffs are not supported')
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

    def __post_init__(self):
        super().__post_init__()
        for name in ('boss_timeout_ms', 'stuck_timeout_ms'):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1000:
                raise ValueError(f'liudao.{name} must be >= 1000 ms')
        for name in ('boss_timeout', 'double_chest'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'liudao.{name} must be boolean')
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
    create_room: bool = False
    invite_friends: bool = False
    auto_invite: bool = True
    accept_invites: bool = True

    def __post_init__(self):
        super().__post_init__()
        if self.role not in ('leader', 'member') or type(self.size) is not int or self.size not in (2, 3):
            raise ValueError('team role=leader/member, size=2/3')
        if self.dungeon not in ('魂十', '魂土', '魂王', '虚无'):
            raise ValueError('Unknown team dungeon')
        for name in ('create_room', 'invite_friends', 'auto_invite', 'accept_invites'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be boolean')
        if self.role == 'member' and (self.create_room or self.invite_friends):
            raise ValueError('Only leader may create rooms or invite friends')
        if self.preset_enabled or self.mark or self.share_reward:
            raise ValueError('Legacy team battles do not expose preset/mark/share options')


@dataclass(frozen=True)
class DiguiSettings(DungeonSettings):
    times: int = 3
    extreme: bool = False
    failure_retries: int = 1

    def __post_init__(self):
        super().__post_init__()
        if type(self.extreme) is not bool or type(self.failure_retries) is not int or self.failure_retries < 0:
            raise ValueError('Invalid digui extreme/failure_retries')
        if self.mark or self.buffs:
            raise ValueError('Legacy digui does not expose marking or buffs')


@dataclass(frozen=True)
class HeroSettings(DungeonSettings):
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
class QilingSettings(DungeonSettings):
    times: int = 520
    target: str = '镇墓兽'
    mode: str = 'single'
    auto_summon: bool = True
    # User decision 2026-11-13: 式盘 choice follows the in-game 结契设置; never click a compass.
    intermediate_compass: bool = False
    create_room: bool = True
    invite_friends: bool = True
    auto_invite: bool = True
    accept_invites: bool = True
    # New 契灵之境 (2026-11-13): 探查 costs 6 体力 per battle and may reveal a 契灵.

    def __post_init__(self):
        super().__post_init__()
        if self.target not in ('镇墓兽', '火灵', '茨球', '小黑', '针女', '薙魂', '月魔兔', '狐火'):
            raise ValueError('Unknown qiling target')
        if self.mode not in ('single', 'leader', 'member'):
            raise ValueError('qiling mode must be single/leader/member')
        for name in ('auto_summon', 'intermediate_compass', 'create_room', 'invite_friends', 'auto_invite', 'accept_invites'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be boolean')
        if self.buffs:
            raise ValueError('Legacy qiling has no buff management')
        if self.mark or self.share_reward:
            raise ValueError('Legacy qiling has no marking/share option')


@dataclass(frozen=True)
class ScrollSettings:
    times: int = 520
    exploration_times: int = 20
    personal_times: int = 30
    guild: bool = False
    random_rest: bool = True

    def __post_init__(self):
        for name in ('times', 'exploration_times', 'personal_times'):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1:
                raise ValueError(f'scroll.{name} must be positive')
        for name in ('guild', 'random_rest'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'scroll.{name} must be boolean')


from yys.handlers.dark_domain import DOMAINS, MODES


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

    def __post_init__(self):
        super().__post_init__()
        if self.order not in MODES or self.first_domain not in DOMAINS or self.second_domain not in DOMAINS:
            raise ValueError('Invalid dark-domain order/domain')
        for name in ('elite_seconds', 'deputy_seconds', 'leader_seconds'):
            if type(getattr(self, name)) is not int or not 1 <= getattr(self, name) <= 180:
                raise ValueError(f'{name} must be 1..180')
        booleans(self, 'timed_battle', 'enable_snake', 'only_snake')
        if self.buffs:
            raise ValueError('dark_domain has no buff management')


@dataclass(frozen=True)
class ManualSettings(DungeonSettings):
    times: int = 520
    page_title: str = ''

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.page_title, str) or len(self.page_title) > 80:
            raise ValueError('page_title must be a literal title of at most 80 characters')
        if self.page_title and (len(self.page_title.strip()) < 2 or self.page_title.strip() in ('活动', '挑战', '确定', '准备')):
            raise ValueError('page_title must identify a specific page, not a generic button or single glyph')
        if self.buffs or self.share_reward:
            raise ValueError('These legacy tasks have no buff/share management')


@dataclass(frozen=True)
class UltraSettings(ManualSettings):
    auto_summon: bool = True
    page_title: str = '超鬼王'

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'auto_summon')


@dataclass(frozen=True)
class LBSSettings(ManualSettings):
    times: int = 40
    create_room: bool = True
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
class Settings:
    device: DeviceSettings = field(default_factory=DeviceSettings)
    guards: GuardSettings = field(default_factory=GuardSettings)
    solo: PresetSettings = field(default_factory=PresetSettings)
    sougenbi: PresetSettings = field(default_factory=PresetSettings)
    spirit: PresetSettings = field(default_factory=PresetSettings)
    awakening: PresetSettings = field(default_factory=lambda: PresetSettings(difficulty=10))
    # Auto.js 默认开启「是否保级」：按对手等级自动选择保级/降级/普通进攻。
    personal: RaidSettings = field(default_factory=lambda: RaidSettings(strategy='auto'))
    guild: RaidSettings = field(default_factory=RaidSettings)
    exploration: ExplorationSettings = field(default_factory=ExplorationSettings)
    daily: DailySettings = field(default_factory=DailySettings)
    signin: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    agency: AgencySettings = field(default_factory=AgencySettings)
    mail: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    share: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    bond: BondSettings = field(default_factory=BondSettings)
    flower: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    illustration: IllustrationSettings = field(default_factory=IllustrationSettings)
    courtyard_bonus: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    digui: DiguiSettings = field(default_factory=DiguiSettings)
    team: TeamSettings = field(default_factory=TeamSettings)
    secret: DungeonSettings = field(default_factory=DungeonSettings)
    qiling: QilingSettings = field(default_factory=QilingSettings)
    hero_experience: HeroSettings = field(default_factory=HeroSettings)
    hero_skill: HeroSettings = field(default_factory=HeroSettings)
    scroll: ScrollSettings = field(default_factory=ScrollSettings)
    liudao: LiudaoSettings = field(default_factory=LiudaoSettings)
    liudao_jue: JueSettings = field(default_factory=JueSettings)
    dark_domain: DarkSettings = field(default_factory=DarkSettings)
    investigation: ManualSettings = field(default_factory=ManualSettings)
    duel: ManualSettings = field(default_factory=ManualSettings)
    hyakki: ManualSettings = field(default_factory=ManualSettings)
    ultra: UltraSettings = field(default_factory=UltraSettings)
    dojo: ManualSettings = field(default_factory=ManualSettings)
    lbs: LBSSettings = field(default_factory=LBSSettings)
    monthly: EventSettings = field(default_factory=EventSettings)
    golden: EventSettings = field(default_factory=lambda: EventSettings(enabled=False, page_title='黄金之河'))
    event_phase2: EventSettings = field(default_factory=lambda: EventSettings(enabled=False))
    explicit_keys: frozenset[str] = field(default_factory=frozenset, init=False, compare=False)
    shop: ShopSettings = field(default_factory=ShopSettings)
    weekly_shop: ShopSettings = field(default_factory=ShopSettings)
    foster: FosterSettings = field(default_factory=FosterSettings)
    barrier_card: BarrierCardSettings = field(default_factory=BarrierCardSettings)
    bounty: BountySettings = field(default_factory=BountySettings)

    def __post_init__(self):
        if self.guild.strategy != 'off':
            raise ValueError('guild has no deliberate-loss strategy')
        for key in ('duel', 'hyakki', 'ultra', 'dojo', 'lbs'):
            if getattr(self, key).preset_enabled:
                raise ValueError(f'{key}: legacy task has no preset option')
        for key in ('investigation', 'hyakki', 'ultra', 'monthly', 'golden', 'event_phase2'):
            if getattr(self, key).mark:
                raise ValueError(f'{key}: legacy task has no marking option')
        if self.golden.timed_exit or self.event_phase2.timed_exit:
            raise ValueError('Legacy golden/event_phase2 have no timed-exit option')
        if not 1 <= self.spirit.difficulty <= 3:
            raise ValueError('spirit.difficulty 必须为 1..3')
        if not 1 <= self.awakening.difficulty <= 10:
            raise ValueError('awakening.difficulty 必须为 1..10')


def load(path: Path | str | None = None) -> Settings:
    path = Path(path) if path is not None else Path('config.toml')
    if not path.exists():
        raise ValueError(f'配置文件不存在: {path}；请复制 config.example.toml')
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeError as exc:
        raise ValueError(f'{path}: {exc}') from exc
    return parse_toml(text, source=path)


def parse_toml(text: str, *, source: Path | str) -> Settings:
    """Validate TOML text and attach its source to any error."""
    try:
        data = tomllib.loads(text.removeprefix('\ufeff'))
        defaults = Settings()
        unknown = set(data) - {f.name for f in fields(Settings) if f.init}
        if unknown:
            raise ValueError(f'未知配置节: {sorted(unknown)}')
        result = {}
        for section, values in data.items():
            default = getattr(defaults, section)
            if not isinstance(values, dict):
                raise ValueError(f'{section} 必须为 TOML 表')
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
