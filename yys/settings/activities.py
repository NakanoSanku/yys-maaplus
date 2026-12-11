"""Manual battles, seasonal activities and declarative events."""
from __future__ import annotations

from ..dungeon_choices import (
    HYAKKI_BEAN_COUNTS, HYAKKI_GHOST_POSITIONS, HYAKKI_MAX_TICKET_RESERVE,
    HYAKKI_THROW_INTERVALS_MS, INVESTIGATION_MODES, INVESTIGATION_NO_TARGET,
    INVESTIGATION_STOP_TARGETS, SIX_PATHS_DEFAULT_LOW_RATING_LIMIT, SIX_PATHS_LOW_RATING_LIMITS
)
from .base import (
    BattleSettings, _validate_start_wait_seconds, booleans, text_choices,
    valid_preset_reference, validate_page_title, validate_six_paths_presets
)
from .battle import DungeonSettings, RAID_MAX_ATTACKS
from dataclasses import dataclass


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
    target_score: int = 0
    stop_on_honor_full: bool = False
    max_loss_streak: int = 0
    mode: str = 'auto_battle'
    low_rank_preset: str = ''
    low_rank_max_score: int = 1599
    score_tiers: tuple[str, ...] = ()

    def __post_init__(self):
        super().__post_init__()
        _validate_start_wait_seconds(self.start_wait_seconds)
        booleans(self, 'stop_on_honor_full')
        for key, maximum in (('target_score', 9999), ('low_rank_max_score', 9999), ('max_loss_streak', 100)):
            if type(getattr(self, key)) is not int or not 0 <= getattr(self, key) <= maximum:
                raise ValueError(f'{key} 必须为 0～{maximum} 的整数')
        if self.mode not in ('auto_battle', 'quick_retreat'):
            raise ValueError('斗技模式请选择正常自动战斗或速退')
        if self.low_rank_preset != '' and not valid_preset_reference(self.low_rank_preset):
            raise ValueError('低段位预设请选择 1-1 至 8-4，或填写分组名/队伍名')
        from ..duel_bp import score_ladder
        score_ladder(self.score_tiers)
        object.__setattr__(self, 'score_tiers', tuple(self.score_tiers))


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
    flying_buffs: bool = False
    dynamic_beans: bool = False
    invite_friend: str = ''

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
        booleans(self, 'flying_buffs', 'dynamic_beans')
        if not isinstance(self.invite_friend, str) or self.invite_friend != self.invite_friend.strip():
            raise ValueError('百鬼同行好友请填写完整昵称')


@dataclass(frozen=True)
class ToggleableActivitySettings(ManualSettings):
    enabled: bool = True

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'enabled')


@dataclass(frozen=True)
class UltraSettings(ToggleableActivitySettings):
    auto_summon: bool = True
    page_title: str = '超鬼王'

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'auto_summon')


@dataclass(frozen=True)
class DojoSettings(ToggleableActivitySettings):
    attack_limit: int = 0
    enter_from_shrine: bool = False
    challenge_master: bool = False
    master_dry_run: bool = True
    master_preset: str = ''

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'enter_from_shrine', 'challenge_master', 'master_dry_run')
        if type(self.attack_limit) is not int or not 0 <= self.attack_limit <= RAID_MAX_ATTACKS:
            raise ValueError(f'道馆进攻上限必须为 0～{RAID_MAX_ATTACKS} 的整数')
        if self.master_preset != '' and not valid_preset_reference(self.master_preset):
            raise ValueError('馆主预设请选择有效的队伍预设')


@dataclass(frozen=True)
class LBSSettings(ToggleableActivitySettings):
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
class EventTowerSettings(EventSettings):
    enabled: bool = False
    ticket_budget: int = 10
    stamina_budget: int = 0
    boss_budget: int = 0
    climb_preset: str = ''
    ticket_preset: str = ''
    stamina_preset: str = ''
    boss_preset: str = ''

    def __post_init__(self):
        super().__post_init__()
        for name in ('ticket_budget', 'stamina_budget', 'boss_budget'):
            amount = getattr(self, name)
            if type(amount) is not int or not 0 <= amount <= 10000:
                raise ValueError(f'event_tower.{name} 须为 0～10000 次')
        for name in ('climb_preset', 'ticket_preset', 'stamina_preset', 'boss_preset'):
            ref = getattr(self, name)
            if not isinstance(ref, str) or ref and not valid_preset_reference(ref):
                raise ValueError(f'event_tower.{name} 的预设引用无效')


@dataclass(frozen=True)
class PluginSettings:
    enabled: bool = False
    event_id: str = ''

    def __post_init__(self):
        booleans(self, 'enabled')
        if self.event_id != '':
            from ..plugins import event_id
            event_id(self.event_id)


@dataclass(frozen=True)
class AdvancedBattleSettings(BattleSettings):
    enabled: bool = False
    times: int = 1

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'enabled')


@dataclass(frozen=True)
class TrueOrochiSettings(AdvancedBattleSettings):
    mode: str = 'solo'
    solo_roster: tuple[str, ...] = ()
    duo_roster: tuple[str, ...] = ()
    mark_boss: bool = True

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'mark_boss')
        if self.mode not in ('solo', 'duo'):
            raise ValueError('true_orochi.mode 须为 solo 或 duo')
        for field_name in ('solo_roster', 'duo_roster'):
            names = text_choices(getattr(self, field_name), field_name)
            if len(names) > 15 or any(len(name) > 32 for name in names):
                raise ValueError('真蛇式神配置无效')
            if self.enabled and field_name == self.mode + '_roster' and len(names) > 10:
                raise ValueError('真蛇连战大名单最多支持 10 位式神，请选择本轮出战名单')
            object.__setattr__(self, field_name, names)


YOKAI_TARGETS = ('经验妖怪', '金币妖怪', '石距副本', '愤怒的石距', '式神碎片', '妖气封印', '年兽', '石距')
EXTRA_SIX_REALMS = ('香行域', '净佛刹', '错季森')
REALM_TRIAL_SHIKIGAMI = {'香行域': ('大天狗', '白狼', '萤草'), '净佛刹': ('茨木童子', '雪女', '河童'),
                       '错季森': ('青行灯', '姑获鸟', '三尾狐')}


@dataclass(frozen=True)
class YokaiSealSettings(AdvancedBattleSettings):
    target: str = '妖气封印'
    shikigami: str = ''
    match_mode: str = 'match'

    def __post_init__(self):
        super().__post_init__()
        if self.target not in YOKAI_TARGETS or self.match_mode not in ('match', 'join'):
            raise ValueError('妖气目标或匹配模式无效')
        if not isinstance(self.shikigami, str) or self.shikigami and (
                self.target not in ('妖气封印', '式神碎片') or not self.shikigami.isprintable()
                or self.shikigami.strip() != self.shikigami or len(self.shikigami) > 32):
            raise ValueError('仅式神碎片可指定完整式神名称')


@dataclass(frozen=True)
class SixRealmSettings(AdvancedBattleSettings):
    realm: str = '香行域'
    trial_shikigami: str = ''
    skills: tuple[str, ...] = ()
    double_chest: bool = False
    boss_timeout_ms: int = 65_000
    low_rating_limit: int = SIX_PATHS_DEFAULT_LOW_RATING_LIMIT
    preset_enabled: bool = False
    preset: tuple[str, str] = ('1-1', '1-2')

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'double_chest', 'preset_enabled')
        object.__setattr__(self, 'preset', validate_six_paths_presets(self.preset))
        if self.low_rating_limit not in SIX_PATHS_LOW_RATING_LIMITS or type(self.boss_timeout_ms) is not int or self.boss_timeout_ms < 1000:
            raise ValueError('六道首领时限或连续低评分上限无效')
        if self.realm not in EXTRA_SIX_REALMS:
            raise ValueError('请选择香行域、净佛刹或错季森')
        if self.trial_shikigami and self.trial_shikigami not in REALM_TRIAL_SHIKIGAMI[self.realm]:
            raise ValueError('试炼式神须属于所选六道副本')
        skills = text_choices(self.skills, '技能优先顺序')
        if len(skills) > 12 or any(len(name) > 32 for name in skills):
            raise ValueError('最多指定 12 个技能名称')
        object.__setattr__(self, 'skills', skills)
