"""Dungeon, raid and exploration settings."""
from __future__ import annotations

from ..dungeon_choices import (
    AWAKENING_CURRENT_FLOOR, AWAKENING_MAX_FLOOR, DARK_BATTLE_SECONDS, DARK_DOMAINS,
    DARK_ORDERS, DIGUI_HOT_RANKS, DIGUI_MAX_LEVEL, EXPLORATION_CHAPTERS,
    EXPLORATION_DIFFICULTIES, EXPLORATION_FODDER_LIMIT, EXPLORATION_FODDER_MODES,
    EXPLORATION_GAME_DIFFICULTY, HERO_EXPERIENCE_MODES, HERO_SKILL_STAGE_LIMITS,
    INVESTIGATION_MODES, QILING_MAX_SEARCH_ATTACKS, QILING_TARGETS, QILING_TARGET_POLICIES,
    SECRET_AUTO_DUNGEON, SECRET_CHOICES, SIX_PATHS_DEFAULT_LOW_RATING_LIMIT,
    SIX_PATHS_LOW_RATING_LIMITS, SOLO_CURRENT_PAGE, SOLO_SOUL_STAGES, SPIRIT_BOSSES,
    SPIRIT_CURRENT_FLOOR, TEAM_DUNGEONS, TEAM_WAIT_SECONDS
)
from .base import (
    BattleSettings, PresetSettings, _validate_start_wait_seconds, booleans, text_choices,
    valid_preset_reference, validate_six_paths_presets
)
from dataclasses import dataclass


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
            raise ValueError('solo.soul_stage 请选择当前挑战页、八岐大蛇关卡、永生之海1–4层或日轮之陨1–3层')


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
        booleans(self, 'mark')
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
    ticket_trigger_threshold: int = 30
    difficulty_mode: str = EXPLORATION_GAME_DIFFICULTY
    monster_filter: str = 'all'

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
        booleans(self, 'stop_when_tickets_full')
        if type(self.ticket_trigger_threshold) is not int or not 24 <= self.ticket_trigger_threshold <= 30:
            raise ValueError('探索清票阈值须为 24 至 30 张')
        if self.monster_filter not in ('all', 'exp_only', 'exp_then_all'):
            raise ValueError('探索目标必须为 all、exp_only 或 exp_then_all')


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
        booleans(self, 'preset_enabled')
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
        booleans(self, 'mark', 'share_reward')
        if type(self.mark_position) is not int or not 0 <= self.mark_position <= 5:
            raise ValueError('mark_position must be 0..5')


def validate_team_invites(config):
    policy = config.accept_invites
    if type(policy) is bool:  # Both legacy boolean values left invitations to the player.
        object.__setattr__(config, 'accept_invites', 'manual')
    elif policy not in ('manual', 'auto_trusted'):
        raise ValueError('接邀策略必须为 manual 或 auto_trusted')
    names = config.trusted_friends
    if (not isinstance(names, (tuple, list)) or
            any(not isinstance(n, str) or not n or n != n.strip() or len(n) > 32 or not n.isprintable() for n in names)
            or len(set(names)) != len(names)):
        raise ValueError('可信好友必须是唯一的完整昵称')
    if config.accept_invites == 'auto_trusted' and not names:
        raise ValueError('自动接邀需要至少一个可信好友昵称')
    object.__setattr__(config, 'trusted_friends', tuple(names))


@dataclass(frozen=True)
class TeamSettings(DungeonSettings):
    times: int = 520
    role: str = 'member'
    size: int = 2
    dungeon: str = '魂十'
    teammate_wait_seconds: int = 90
    create_room: bool = False
    invite_friends: bool = False
    auto_invite: bool = False
    accept_invites: str = 'manual'
    trusted_friends: tuple[str, ...] = ()

    def __post_init__(self):
        super().__post_init__()
        if self.role not in ('leader', 'member') or type(self.size) is not int or self.size not in (2, 3):
            raise ValueError('team role=leader/member, size=2/3')
        if not isinstance(self.dungeon, str) or self.dungeon not in TEAM_DUNGEONS:
            raise ValueError('Unknown team dungeon')
        if type(self.teammate_wait_seconds) is not int or self.teammate_wait_seconds not in TEAM_WAIT_SECONDS:
            raise ValueError('组队等候队友时间可选 15、30、60、90 或 120 秒')
        booleans(self, 'create_room', 'invite_friends', 'auto_invite')
        validate_team_invites(self)
        if self.role == 'member' and self.create_room:
            raise ValueError('Only leader may create rooms')
        if self.share_reward:
            raise ValueError('组队战斗不支持分享奖励')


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
    avoid_modifiers: tuple[str, ...] = ()
    favorite_fast: bool = False

    def __post_init__(self):
        super().__post_init__()
        if type(self.extreme) is not bool or type(self.failure_retries) is not int or self.failure_retries < 0:
            raise ValueError('Invalid digui extreme/failure_retries')
        if type(self.normal_level) is not int or not 1 <= self.normal_level <= DIGUI_MAX_LEVEL:
            raise ValueError(f'地域鬼王普通等级必须为 1～{DIGUI_MAX_LEVEL} 的整数')
        if type(self.hot_rank) is not int or self.hot_rank not in DIGUI_HOT_RANKS:
            raise ValueError('地域鬼王热门榜名次必须为 0～5 的整数')
        if self.buffs:
            raise ValueError('地域鬼王不支持副本加成')
        booleans(self, 'favorite_fast')
        object.__setattr__(self, 'avoid_modifiers', text_choices(self.avoid_modifiers, '排除地鬼词条'))


@dataclass(frozen=True)
class SecretSettings(SoloDungeonSettings):
    dungeon: str = SECRET_AUTO_DUNGEON
    floor: int = 0
    stop_after_floor_10: bool = True
    boss_floor_preset: str = ''
    boss_floor_from: int = 10

    def __post_init__(self):
        super().__post_init__()
        if self.dungeon == '溯间鲤踪':
            object.__setattr__(self, 'dungeon', '溯问鲤踪')
        if self.dungeon not in SECRET_CHOICES:
            raise ValueError('秘闻副本名称超出可选范围')
        if type(self.floor) is not int or not 0 <= self.floor <= 11:
            raise ValueError('秘闻层数必须为 0～11 的整数')
        booleans(self, 'stop_after_floor_10')
        if type(self.boss_floor_from) is not int or self.boss_floor_from not in (9, 10):
            raise ValueError('秘闻机制队起始层必须为 9 或 10')
        if not isinstance(self.boss_floor_preset, str) or (self.boss_floor_preset and not valid_preset_reference(self.boss_floor_preset)):
            raise ValueError('秘闻机制队预设必须为 1-1..8-4 或完整分组名/队伍名')


@dataclass(frozen=True)
class HeroSettings(SoloDungeonSettings):
    times: int = 520
    stop_at_max_level: bool = True
    upgrade_skill: bool = True
    suppress_boost_reminder: bool = True
    target_hero: str = ''

    def __post_init__(self):
        super().__post_init__()
        booleans(self, 'stop_at_max_level', 'upgrade_skill', 'suppress_boost_reminder')
        if self.target_hero not in ('', '源赖光', '藤原道长'):
            raise ValueError('目标英杰请选择源赖光、藤原道长，或留空沿用当前英杰')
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
    skill_priority: tuple[str, ...] = ()

    def __post_init__(self):
        super().__post_init__()
        if type(self.stage_limit) is not int or self.stage_limit not in HERO_SKILL_STAGE_LIMITS:
            raise ValueError('英杰技能本最高挑战关卡必须为 0～99 的整数')
        object.__setattr__(self, 'skill_priority', text_choices(self.skill_priority, '技能优先顺序'))


@dataclass(frozen=True)
class QilingSettings(DungeonSettings):
    times: int = 520
    target: str = '镇墓兽'
    targets: tuple[str, ...] = ()
    stop_on_capture_fail: bool = False
    search_mode: str = 'current'
    target_policy: str = 'search'
    search_attack_limit: int = 0
    mode: str = 'single'
    auto_summon: bool = True
    # User decision 2026-11-13: 式盘 choice follows the in-game 结契设置; never click a compass.
    intermediate_compass: bool = False
    create_room: bool = True
    teammate_wait_seconds: int = 15
    invite_friends: bool = False
    auto_invite: bool = False
    accept_invites: str = 'manual'
    trusted_friends: tuple[str, ...] = ()
    # New 契灵之境 (2026-11-13): 探查 costs 6 体力 per battle and may reveal a 契灵.

    def __post_init__(self):
        super().__post_init__()
        if self.target not in QILING_TARGETS:
            raise ValueError('Unknown qiling target')
        if (not isinstance(self.targets, (tuple, list)) or any(t not in QILING_TARGETS for t in self.targets)
                or len(set(self.targets)) != len(self.targets)):
            raise ValueError('契灵优先目标必须由不重复的已知契灵名称组成')
        object.__setattr__(self, 'targets', tuple(self.targets))
        if self.search_mode not in INVESTIGATION_MODES:
            raise ValueError('契灵探查倍率必须为 current、normal 或 fivefold')
        booleans(self, 'stop_on_capture_fail')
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
        booleans(self, 'auto_summon', 'intermediate_compass', 'create_room', 'invite_friends', 'auto_invite')
        validate_team_invites(self)
        if self.buffs:
            raise ValueError('Legacy qiling has no buff management')
        if self.mark and self.mode == 'single':
            raise ValueError('契灵绿标需要司机或打手模式')
        if self.share_reward:
            raise ValueError('契灵不支持分享结算')

    @property
    def summon_enabled(self):
        return self.auto_summon and self.target_policy == 'search'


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
