"""Public configuration types and the strict TOML loader."""

from ..dungeon_choices import (
    AWAKENING_CURRENT_FLOOR as AWAKENING_CURRENT_FLOOR, AWAKENING_KIRINS as AWAKENING_KIRINS,
    AWAKENING_MAX_FLOOR as AWAKENING_MAX_FLOOR, BOUNTY_MODES as BOUNTY_MODES, BOUNTY_ROUTES as
    BOUNTY_ROUTES, DARK_BATTLE_SECONDS as DARK_BATTLE_SECONDS, DARK_DOMAINS as DARK_DOMAINS,
    DARK_ORDERS as DARK_ORDERS, DIGUI_HOT_RANKS as DIGUI_HOT_RANKS, DIGUI_MAX_LEVEL as
    DIGUI_MAX_LEVEL, EXPLORATION_CHAPTERS as EXPLORATION_CHAPTERS, EXPLORATION_DIFFICULTIES as
    EXPLORATION_DIFFICULTIES, EXPLORATION_FODDER_LIMIT as EXPLORATION_FODDER_LIMIT,
    EXPLORATION_FODDER_MODES as EXPLORATION_FODDER_MODES, EXPLORATION_GAME_DIFFICULTY as
    EXPLORATION_GAME_DIFFICULTY, HERO_EXPERIENCE_MODES as HERO_EXPERIENCE_MODES,
    HERO_SKILL_STAGE_LIMITS as HERO_SKILL_STAGE_LIMITS, HYAKKI_BEAN_COUNTS as
    HYAKKI_BEAN_COUNTS, HYAKKI_GHOST_POSITIONS as HYAKKI_GHOST_POSITIONS,
    HYAKKI_MAX_TICKET_RESERVE as HYAKKI_MAX_TICKET_RESERVE, HYAKKI_THROW_INTERVALS_MS as
    HYAKKI_THROW_INTERVALS_MS, INVESTIGATION_MODES as INVESTIGATION_MODES,
    INVESTIGATION_NO_TARGET as INVESTIGATION_NO_TARGET, INVESTIGATION_STOP_TARGETS as
    INVESTIGATION_STOP_TARGETS, QILING_MAX_SEARCH_ATTACKS as QILING_MAX_SEARCH_ATTACKS,
    QILING_TARGETS as QILING_TARGETS, QILING_TARGET_POLICIES as QILING_TARGET_POLICIES,
    SECRET_AUTO_DUNGEON as SECRET_AUTO_DUNGEON, SECRET_CHOICES as SECRET_CHOICES,
    SECRET_FLOOR_PREFIXES as SECRET_FLOOR_PREFIXES, SIX_PATHS_DEFAULT_LOW_RATING_LIMIT as
    SIX_PATHS_DEFAULT_LOW_RATING_LIMIT, SIX_PATHS_LOW_RATING_LIMITS as
    SIX_PATHS_LOW_RATING_LIMITS, SOLO_CURRENT_PAGE as SOLO_CURRENT_PAGE, SOLO_SOUL_STAGES as
    SOLO_SOUL_STAGES, SOUGENBI_FORMATIONS as SOUGENBI_FORMATIONS, SPIRIT_BOSSES as
    SPIRIT_BOSSES, SPIRIT_CURRENT_FLOOR as SPIRIT_CURRENT_FLOOR, SPIRIT_MAX_FLOOR as
    SPIRIT_MAX_FLOOR, TEAM_DUNGEONS as TEAM_DUNGEONS, TEAM_WAIT_SECONDS as TEAM_WAIT_SECONDS
)
from ..shop_choices import (
    ALL_SHOP_PRODUCTS as ALL_SHOP_PRODUCTS, DEFAULT_SHOP_PAGES as DEFAULT_SHOP_PAGES,
    WEEKLY_SHOP_PRODUCTS as WEEKLY_SHOP_PRODUCTS, validate_shop_products as
    validate_shop_products
)
from .activities import (
    AdvancedBattleSettings as AdvancedBattleSettings, DojoSettings as DojoSettings, DuelSettings
    as DuelSettings, EXTRA_SIX_REALMS as EXTRA_SIX_REALMS, EventSettings as EventSettings,
    EventTowerSettings as EventTowerSettings, HyakkiSettings as HyakkiSettings,
    InvestigationSettings as InvestigationSettings, LBSSettings as LBSSettings, ManualSettings
    as ManualSettings, MonthlySettings as MonthlySettings, PluginSettings as PluginSettings,
    REALM_TRIAL_SHIKIGAMI as REALM_TRIAL_SHIKIGAMI, SixRealmSettings as SixRealmSettings,
    ToggleableActivitySettings as ToggleableActivitySettings, TrueOrochiSettings as
    TrueOrochiSettings, UltraSettings as UltraSettings, YOKAI_TARGETS as YOKAI_TARGETS,
    YokaiSealSettings as YokaiSealSettings
)
from .base import (
    BUFFS as BUFFS, BattleSettings as BattleSettings, DeviceSettings as DeviceSettings,
    EngineSettings as EngineSettings, GuardSettings as GuardSettings, HumanizationSettings as HumanizationSettings, MAX_PAGE_TITLE_LENGTH as
    MAX_PAGE_TITLE_LENGTH, MAX_ROSTER_GROUP_LENGTH as MAX_ROSTER_GROUP_LENGTH, PresetSettings as
    PresetSettings, ROSTER_READ_MODES as ROSTER_READ_MODES, SOLO_START_WAIT_SECONDS as
    SOLO_START_WAIT_SECONDS, TaskTimingSettings as TaskTimingSettings, booleans as booleans,
    preset_name as preset_name, text_choices as text_choices, valid_preset_reference as
    valid_preset_reference, validate_page_title as validate_page_title, validate_roster_group as
    validate_roster_group, validate_six_paths_presets as validate_six_paths_presets
)
from .battle import (
    AwakeningSettings as AwakeningSettings, DarkSettings as DarkSettings, DiguiSettings as
    DiguiSettings, DungeonSettings as DungeonSettings, ExplorationSettings as
    ExplorationSettings, GUILD_MAX_SCROLLS as GUILD_MAX_SCROLLS, GuildSettings as GuildSettings,
    HeroExperienceSettings as HeroExperienceSettings, HeroSettings as HeroSettings,
    HeroSkillSettings as HeroSkillSettings, JueSettings as JueSettings, LiudaoSettings as
    LiudaoSettings, PERSONAL_STRATEGIES as PERSONAL_STRATEGIES, PersonalSettings as
    PersonalSettings, QilingSettings as QilingSettings, RAID_MAX_ATTACKS as RAID_MAX_ATTACKS,
    RaidSettings as RaidSettings, SecretSettings as SecretSettings, SoloBattleSettings as
    SoloBattleSettings, SoloDungeonSettings as SoloDungeonSettings, SoloSettings as
    SoloSettings, SougenbiSettings as SougenbiSettings, SpiritSettings as SpiritSettings,
    TeamSettings as TeamSettings, validate_team_invites as validate_team_invites
)
from .daily import (
    AccountSwitchSettings as AccountSwitchSettings, BARRIER_CARD_TYPES as BARRIER_CARD_TYPES,
    BarrierCardSettings as BarrierCardSettings, BarrierSynthSettings as BarrierSynthSettings,
    BetSettings as BetSettings, BondSettings as BondSettings, BountySettings as BountySettings,
    DailyGiftSettings as DailyGiftSettings, DelegationSettings as DelegationSettings,
    DemonEncounterSettings as DemonEncounterSettings, FOSTER_MAX_PAGES as FOSTER_MAX_PAGES,
    FOSTER_SEARCH_SCOPES as FOSTER_SEARCH_SCOPES, FOSTER_STRATEGIES as FOSTER_STRATEGIES,
    FlowerSettings as FlowerSettings, FosterSettings as FosterSettings, GuildBossSettings as
    GuildBossSettings, GuildDailySettings as GuildDailySettings, GuildFeastSettings as
    GuildFeastSettings, GuildOfficerSettings as GuildOfficerSettings, KirinSettings as KirinSettings,
    MAIL_CONFIRM_WAIT_SECONDS as
    MAIL_CONFIRM_WAIT_SECONDS, MailSettings as MailSettings, RosterCatalogSettings as
    RosterCatalogSettings, SHARE_FEEDBACK_WAIT_SECONDS as SHARE_FEEDBACK_WAIT_SECONDS,
    ShareSettings as ShareSettings, ShopSettings as ShopSettings, SoulCleanupSettings as
    SoulCleanupSettings, WEEKLY_SHOP_PAGES as WEEKLY_SHOP_PAGES, WEEKLY_SHOP_SHELVES as
    WEEKLY_SHOP_SHELVES, WeeklyBattleSettings as WeeklyBattleSettings, WeeklyShopSettings as
    WeeklyShopSettings, YinjieSettings as YinjieSettings, ordered_labels as ordered_labels,
    weekday_presets as weekday_presets
)
from .loader import (
    Settings as Settings, load as load, parse_toml as parse_toml, tomllib as tomllib
)
from dataclasses import dataclass as dataclass, field as field, fields as fields
from pathlib import Path as Path
from typing import ClassVar as ClassVar
from unicodedata import normalize as normalize
import re as re
