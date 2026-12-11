"""Assemble settings and validate their TOML representation."""
from __future__ import annotations

from ..dungeon_choices import (
    AWAKENING_CURRENT_FLOOR, AWAKENING_MAX_FLOOR, SPIRIT_CURRENT_FLOOR, SPIRIT_MAX_FLOOR
)
from .activities import (
    DojoSettings, DuelSettings, EventTowerSettings, HyakkiSettings, InvestigationSettings,
    LBSSettings, MonthlySettings, PluginSettings, SixRealmSettings, TrueOrochiSettings,
    UltraSettings, YokaiSealSettings
)
from .base import DeviceSettings, EngineSettings, GuardSettings, HumanizationSettings, TaskTimingSettings
from .battle import (
    AwakeningSettings, DarkSettings, DiguiSettings, ExplorationSettings, GuildSettings,
    HeroExperienceSettings, HeroSkillSettings, JueSettings, LiudaoSettings, PersonalSettings,
    QilingSettings, SecretSettings, SoloSettings, SougenbiSettings, SpiritSettings, TeamSettings
)
from .daily import (
    AccountSwitchSettings, BarrierCardSettings, BarrierSynthSettings, BetSettings, BondSettings,
    BountySettings, CourtyardSweepSettings, DailyGiftSettings, DelegationSettings, DemonEncounterSettings,
    FlowerSettings, FosterSettings, GuildBossSettings, GuildDailySettings, GuildFeastSettings, GuildOfficerSettings,
    KirinSettings, MailSettings, OtherworldDemonSettings, RosterCatalogSettings, ShareSettings, SoulCleanupSettings,
    WeeklyShopSettings, YinjieSettings
)
from dataclasses import dataclass, field, fields
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


@dataclass(frozen=True)
class Settings:
    event_tower: EventTowerSettings = field(default_factory=EventTowerSettings)
    true_orochi: TrueOrochiSettings = field(default_factory=TrueOrochiSettings)
    yokai_seal: YokaiSealSettings = field(default_factory=YokaiSealSettings)
    six_paths_realms: SixRealmSettings = field(default_factory=SixRealmSettings)
    plugins: PluginSettings = field(default_factory=PluginSettings)
    engine: EngineSettings = field(default_factory=EngineSettings)
    device: DeviceSettings = field(default_factory=DeviceSettings)
    guards: GuardSettings = field(default_factory=GuardSettings)
    humanization: HumanizationSettings = field(default_factory=HumanizationSettings)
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
    courtyard_sweep: CourtyardSweepSettings = field(default_factory=CourtyardSweepSettings)
    stamina_box: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    experience_box: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    delegation: DelegationSettings = field(default_factory=DelegationSettings)
    account_switch: AccountSwitchSettings = field(default_factory=AccountSwitchSettings)
    bet: BetSettings = field(default_factory=BetSettings)
    barrier_synth: BarrierSynthSettings = field(default_factory=BarrierSynthSettings)
    flower: FlowerSettings = field(default_factory=FlowerSettings)
    soul_cleanup: SoulCleanupSettings = field(default_factory=SoulCleanupSettings)
    shrine_return: TaskTimingSettings = field(default_factory=TaskTimingSettings)
    kirin: KirinSettings = field(default_factory=KirinSettings)
    guild_boss: GuildBossSettings = field(default_factory=GuildBossSettings)
    guild_feast: GuildFeastSettings = field(default_factory=GuildFeastSettings)
    guild_daily: GuildDailySettings = field(default_factory=GuildDailySettings)
    guild_officer: GuildOfficerSettings = field(default_factory=GuildOfficerSettings)
    demon_encounter: DemonEncounterSettings = field(default_factory=DemonEncounterSettings)
    otherworld_demon: OtherworldDemonSettings = field(default_factory=OtherworldDemonSettings)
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
    shop: DailyGiftSettings = field(default_factory=DailyGiftSettings)
    weekly_shop: WeeklyShopSettings = field(default_factory=WeeklyShopSettings)
    foster: FosterSettings = field(default_factory=FosterSettings)
    barrier_card: BarrierCardSettings = field(default_factory=BarrierCardSettings)
    bounty: BountySettings = field(default_factory=BountySettings)

    def __post_init__(self):
        if self.guild.strategy != 'off':
            raise ValueError('guild has no deliberate-loss strategy')
        if self.guards.auto_cleanup_on_soul_full and (self.soul_cleanup.dry_run or self.soul_cleanup.mode == 'discard'):
            raise ValueError('御魂满续行需要启用可腾出容量的喂食/奉纳模式，并关闭 dry_run')
        if self.guards.auto_preemptive_soul_cleanup and (
                self.soul_cleanup.batch_mode != 'native' or self.soul_cleanup.dry_run
                or self.soul_cleanup.mode != 'offer' or self.soul_cleanup.native_scheme):
            raise ValueError('库容预防性整理需要授权带明确筛选条件的原生奉纳，并关闭 dry_run')
        for key in ('hyakki', 'ultra', 'lbs'):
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


_DEFAULT_SETTINGS = Settings()
_INIT_SECTIONS = frozenset(f.name for f in fields(Settings) if f.init)
_SECTION_DEFAULTS = {
    name: (type(getattr(_DEFAULT_SETTINGS, name)),
           {f.name: getattr(getattr(_DEFAULT_SETTINGS, name), f.name) for f in fields(getattr(_DEFAULT_SETTINGS, name))})
    for name in _INIT_SECTIONS
}


def parse_toml(text: str, *, source: Path | str) -> Settings:
    """Validate TOML text and attach its source to any error."""
    try:
        from ..config_migrations import migrate_config_dict
        data, _ = migrate_config_dict(tomllib.loads(text.removeprefix('\ufeff')))
        data.pop('schema_version')
        unknown = set(data) - _INIT_SECTIONS
        if unknown:
            raise ValueError(f'未知配置节: {sorted(unknown)}')
        result = {}
        for section, values in data.items():
            section_cls, default_values = _SECTION_DEFAULTS[section]
            if not isinstance(values, dict):
                raise ValueError(f'{section} 必须为 TOML 表')
            extra = values.keys() - default_values.keys()
            if extra:
                raise ValueError(f'{section} 未知字段: {sorted(extra)}')
            result[section] = section_cls(**{**default_values, **values})
        settings = Settings(**result)
        object.__setattr__(settings, 'explicit_keys', frozenset(
            f'{section}.{key}' for section, values in data.items() for key in values))
        return settings
    except (ValueError, TypeError) as exc:
        raise ValueError(f'{source}: {exc}') from exc
