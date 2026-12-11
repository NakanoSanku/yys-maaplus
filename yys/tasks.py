"""Shared CLI/scheduler registry, with independent handlers for each gameplay family."""
from __future__ import annotations
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from maaplus import Tick
from .logic import traced_handler
from .navigation import NavigationApp, Scene, SOLO_CHALLENGES, spirit_challenge_page
from .dungeon_choices import GENJI_EVENT_TITLE, SECRET_AUTO_DUNGEON
from .settings import (
    BarrierCardSettings, DiguiSettings, WEEKLY_SHOP_PAGES, WEEKLY_SHOP_SHELVES, valid_preset_reference,
    validate_page_title, validate_roster_group, validate_six_paths_presets,
)
from .settings.daily import OTHERWORLD_DAILY_MAX
from .shop_choices import ALL_SHOP_PRODUCTS, DEFAULT_SHOP_PAGES, validate_shop_products
from .task_options import (
    ACTIVITY_TITLE_OPTIONS as ACTIVITY_TITLE_OPTIONS, BOUNTY_FIGHT_MODES as BOUNTY_FIGHT_MODES,
    DARK_DOMAIN_OPTIONS as DARK_DOMAIN_OPTIONS, DUNGEON_START_WAIT_OPTION as DUNGEON_START_WAIT_OPTION,
    RAID_OPTIONS as RAID_OPTIONS, SIX_PATHS_OPTIONS as SIX_PATHS_OPTIONS,
    SOLO_START_WAIT_OPTION as SOLO_START_WAIT_OPTION, TASK_CHALLENGE_OPTIONS as TASK_CHALLENGE_OPTIONS,
    TASK_DEVICE_OPTIONS as TASK_DEVICE_OPTIONS, TEAM_ROOM_OPTION as TEAM_ROOM_OPTION,
    TEAM_WAIT_OPTION as TEAM_WAIT_OPTION,
)
from .ui import any_hit
from .ui.screens.demon_encounter.otherworld_demon import otherworld_visible
from .ui.screens.spirit.spirit_challenge import SPIRIT_CHALLENGE_BUTTONS


# Each enabled key has reviewed game captures in tests/fixtures/live. New tasks start unverified.
LIVE_VERIFIED_TASKS = frozenset({
    'solo', 'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration', 'agency',
    'mail', 'shop', 'weekly_shop', 'foster', 'barrier_card', 'bounty', 'roster_catalog',
    'secret', 'hero_experience', 'hero_skill', 'digui', 'qiling', 'investigation', 'liudao', 'hyakki', 'duel',
})


@dataclass(frozen=True)
class BattleSpec:
    name: str
    key: str
    scene: Scene
    group: str
    challenges: tuple[str, ...]
    unlocked: tuple[str, ...]
    locked: tuple[str, ...]
    success: tuple[str, ...]
    failure: tuple[str, ...] = ('失败结算通用',)
    priority: int = 10
    preemptible: bool = True
    enabled_by_default: bool = True
    challenge_page: Callable[[Tick], bool] | None = None
    live_verified: bool = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, 'live_verified', self.key in LIVE_VERIFIED_TASKS)

    def on_page(self, tick):
        if self.key == 'solo' and otherworld_visible(tick):
            return False
        if self.challenge_page is not None:
            return self.challenge_page(tick)
        return any_hit(tick, self.group, self.challenges)


REGISTRY = (
    BattleSpec('单人副本', 'solo', Scene.SOLO, '单人挑战', SOLO_CHALLENGES,
               ('单人副本解锁', '大蛇阵容解锁', '解锁_彼世逢魔', '式神挑战解锁', '幻境解锁'),
               ('单人副本上锁', '大蛇阵容上锁', '上锁_彼世逢魔', '式神挑战上锁', '幻境上锁'),
               ('通关时间结算', '单人副本结算', '通用达摩奖励'), preemptible=False),
    BattleSpec('业原火', 'sougenbi', Scene.SOUGENBI, '业原火', ('业原火挑战',),
               ('业原火解锁',), ('业原火上锁',), ('业原火胜利结算',), ('业原火失败结算', '失败结算通用')),
    BattleSpec('御灵', 'spirit', Scene.SPIRIT, 'spirit_challenge', SPIRIT_CHALLENGE_BUTTONS,
               ('御灵阵容解锁',), ('御灵阵容上锁',), ('御灵胜利结算',), ('御灵失败结算', '失败结算通用'),
               challenge_page=spirit_challenge_page),
    BattleSpec('单人觉醒', 'awakening', Scene.AWAKENING, '觉醒副本', ('觉醒挑战按钮',),
               ('觉醒阵容解锁',), ('觉醒阵容上锁',), ('觉醒副本结算',)),
)


ROUND2_REGISTRY = (
    BattleSpec('个人突破', 'personal', Scene.PERSONAL_BREAKTHROUGH, '个人突破', ('达摩',),
               ('阵容解锁',), ('阵容上锁',), ('个突加成结算', '个突达摩结算')),
    BattleSpec('寮突', 'guild', Scene.GUILD_BREAKTHROUGH, '寮突', ('寮突一',),
               ('寮突解锁',), ('寮突上锁',), ('寮突加成结算', '寮突达摩结算')),
    BattleSpec('探索', 'exploration', Scene.EXPLORE_MAP, '探索', ('探索界面',),
               ('阵容未上锁',), ('探索阵容上锁',), ('探索结算_图色', '探索结算')),
)
# 寄养 is time-critical (the slot is lost if nobody refosters), so it outranks everything else:
# once due it takes the screen at the running task's next round boundary, then gives it back.
INTERRUPT_PRIORITY = 50
# Tasks that may run as a cut-in: they enter from anywhere through the navigation graph and end
# on a page the graph can leave. Other scheduled tasks keep their place at the front of the queue.
CUT_IN_CANDIDATES = frozenset({'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration',
                         'agency', 'mail', 'share', 'bond', 'shop', 'weekly_shop', 'flower',
                         'foster', 'barrier_card', 'bounty', 'yinjie', 'kirin', 'demon_encounter',
                         'guild_boss', 'guild_daily', 'guild_feast', 'delegation'})
CUT_IN_KEYS = CUT_IN_CANDIDATES & LIVE_VERIFIED_TASKS
DEFAULT_CUT_IN_KEYS = frozenset({'foster', 'barrier_card'})
ROUND3_REGISTRY = tuple(
    BattleSpec(name, key, scene, group, (), (), (), (), (), preemptible=False,
               priority=INTERRUPT_PRIORITY if key == 'foster' else 10)
    for name, key, scene, group in (
        ('一键完成庭院事务', 'agency', Scene.COURTYARD_AGENCY, '庭院事务'),
        ('庭院免费奖励', 'courtyard_sweep', Scene.COURTYARD_AGENCY, 'agency'),
        ('一键领取邮箱奖励', 'mail', Scene.MAIL, '领取邮箱'),
        ('分享首领绘卷领取每日蓝票', 'share', Scene.SHARE, '一键每日'),
        ('一键祝福吉闻', 'bond', Scene.JIWEN, '一键每日'),
        ('花合战领奖', 'flower', Scene.FLOWER, 'flower'),
        ('逢魔之时', 'demon_encounter', Scene.DEMON_ENCOUNTER, 'demon_encounter'),
        ('鬼王麒麟', 'kirin', Scene.KIRIN, 'kirin_challenge'),
        ('首领退治', 'guild_boss', Scene.GUILD_BOSS, 'guild_activities'),
        ('阴阳寮宴会', 'guild_feast', Scene.GUILD_FEAST, 'guild_activities'),
        ('寮祈愿与捐献', 'guild_daily', Scene.GUILD_WISH, 'guild_activities'),
        ('御魂整理', 'soul_cleanup', Scene.SOUL_CLEANUP, 'soul_inventory'),
        ('神龛返魂预览', 'shrine_return', Scene.SHIKIGAMI_RETURN, 'shikigami_return'),
        ('领取每日免费礼包', 'shop', Scene.SHOP_GIFT, '商店购买'),
        ('每周商店购买', 'weekly_shop', Scene.WEEKLY_SHOP, '每周商店'),
        ('寄养', 'foster', Scene.FOSTER, '寄养'),
        ('放置结界卡', 'barrier_card', Scene.BARRIER_CARDS, 'barrier_cards'),
        ('领取体力食盒', 'stamina_box', Scene.BARRIER, 'barrier'),
        ('领取经验酒壶', 'experience_box', Scene.BARRIER, 'barrier'),
        ('式神委派', 'delegation', Scene.DELEGATION, 'delegation'),
        ('切换账号', 'account_switch', Scene.COURTYARD, 'login'),
        ('结界卡合成', 'barrier_synth', Scene.BARRIER_CARDS, 'barrier_cards'),
        ('对弈竞猜', 'bet', Scene.COURTYARD, '对弈竞猜'),
        ('悬赏封印', 'bounty', Scene.BOUNTY, '悬赏封印'),
        ('读取队伍预设', 'roster_catalog', Scene.ROSTER_PRESETS, 'preset'),
        ('阴界之门', 'yinjie', Scene.YINJIE_CHALLENGE, 'yinjie_challenge'),
    )
)
DUNGEON_REGISTRY = (
    BattleSpec('组队战斗', 'team', Scene.TEAM_ROOM, '副本组队',
               ('组队挑战', '组队挑战新版', '永生之海组队挑战'), ('组队解锁',), ('组队上锁',), ('组队专用结算',)),
    BattleSpec('地域鬼王', 'digui', Scene.DIGUI, '地域鬼王', ('地鬼挑战按钮',), ('地鬼解锁',), ('地鬼上锁',), ('通用达摩奖励',)),
    BattleSpec('秘闻副本', 'secret', Scene.SECRET, '秘闻副本', ('秘闻挑战', '挑战'),
               ('秘闻解锁',), ('秘闻上锁',), ('竞速结算', '通用达摩奖励')),
    BattleSpec('契灵', 'qiling', Scene.CONTRACT_SELECT, '契灵', ('挑战',), ('契灵解锁',), ('契灵上锁',), ('契灵达摩结算',)),
    BattleSpec('英杰经验本', 'hero_experience', Scene.HERO_EXPERIENCE, '英杰经验本', ('挑战',),
               ('经验本未上锁',), ('经验本已上锁',), ('经验本结算', '经验本达摩奖励')),
    BattleSpec('英杰技能本', 'hero_skill', Scene.HERO_SKILL, '英杰技能本', ('挑战',),
               ('秘境解锁', '梦墟解锁'), ('秘境上锁', '梦墟上锁'), ('梦虚秘境结算',)),
)
LIUDAO = BattleSpec('六道椒图', 'liudao', Scene.LIUDAO, '六道椒图', (), (), (), ('六道通关结算',), ())
ACTIVITY_REGISTRY = (
    BattleSpec('六道觉', 'liudao_jue', Scene.LIUDAO_JUE, '六道觉', (), (), (), (), ()),
    BattleSpec('狭间暗域', 'dark_domain', Scene.DARK_REALM, '狭间暗域', (), (), (), (), (), preemptible=False),
    BattleSpec('探查', 'investigation', Scene.CONTRACT_SELECT, '探查', (), (), (), (), (), preemptible=False),
    BattleSpec('斗技', 'duel', Scene.DUEL, '斗技', (), (), (), (), (), preemptible=False),
    BattleSpec('百鬼夜行', 'hyakki', Scene.HYAKKI, '准备', (), (), (), (), (), preemptible=False),
) + tuple(BattleSpec(name, key, Scene.ACTIVITY, group, (), (), (), (), (), preemptible=False)
          for name, key, group in (
              ('超鬼王', 'ultra', '超鬼王'), ('自动道馆', 'dojo', '寮突'), ('LBS现世', 'lbs', 'LBS现世'),
              ('每月活动', 'monthly', '活动')))
ADVANCED_BATTLES = (
    BattleSpec('活动爬塔', 'event_tower', Scene.ACTIVITY, 'event_tower', (), (), (), (), enabled_by_default=False),
    BattleSpec('真·八岐大蛇', 'true_orochi', Scene.EXPLORE, 'true_orochi', (), (), (), (), enabled_by_default=False),
    BattleSpec('妖气封印', 'yokai_seal', Scene.YOKAI_SEAL, 'yokai_seal', (), (), (), (), enabled_by_default=False),
    BattleSpec('六道进阶试炼', 'six_paths_realms', Scene.SIX_PATHS, 'six_paths_realm', (), (), (), (), enabled_by_default=False),
    BattleSpec('彼世逢魔', 'otherworld_demon', Scene.OTHERWORLD_DEMON, 'otherworld_demon',
               (), (), (), (), enabled_by_default=False, preemptible=False),
)
ADVANCED_KEYS = frozenset(spec.key for spec in ADVANCED_BATTLES)
ACTIVITY_KEYS = tuple(spec.key for spec in ACTIVITY_REGISTRY)
ALL_TASKS = REGISTRY + ROUND2_REGISTRY + ROUND3_REGISTRY + DUNGEON_REGISTRY + (LIUDAO,) + ACTIVITY_REGISTRY + ADVANCED_BATTLES
NON_BATTLE_ONCE_KEYS = frozenset(spec.key for spec in ROUND3_REGISTRY if spec.key != 'bounty')
BATTLE_OVERRIDE_KEYS = frozenset(
    spec.key for spec in REGISTRY + ROUND2_REGISTRY + DUNGEON_REGISTRY + (LIUDAO,) + ACTIVITY_REGISTRY + ADVANCED_BATTLES
)
# Device maintenance run from Settings, not a queue task: hidden from the add-task list and
# schedules, and never looped.
INTERNAL_TASK_KEYS = frozenset({'roster_catalog'})
DUAL_TEAM_PRESET_KEYS = frozenset({'liudao', 'liudao_jue', 'six_paths_realms'})
TEAM_PRESET_KEYS = frozenset({
    'team',
    'solo', 'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration', 'digui', 'secret', 'qiling',
    'hero_experience', 'hero_skill', 'investigation', 'monthly',
    'yinjie', 'event_tower', 'kirin', 'demon_encounter', 'guild_boss', 'otherworld_demon', 'duel', 'dojo',
}) | DUAL_TEAM_PRESET_KEYS
# These tasks treat times as a count of confirmed wins or completed chapters.
REMAINING_QUEUE_KEYS = frozenset({
    'solo', 'sougenbi', 'spirit', 'awakening', 'exploration', 'secret', 'hero_experience', 'hero_skill', 'investigation',
})


def validate_task_times(task, times):
    if times is not None and (type(times) is not int or times < 1):
        raise ValueError('执行次数必须为正整数，或留空使用配置')
    if task in NON_BATTLE_ONCE_KEYS and times not in (None, 1):
        raise ValueError('日常类任务每次执行一次')
    if task == 'otherworld_demon' and times is not None and times > OTHERWORLD_DAILY_MAX:
        raise ValueError(f'彼世逢魔单次任务最多 {OTHERWORLD_DAILY_MAX} 场')


def task_option_keys(task):
    keys = set(TASK_CHALLENGE_OPTIONS.get(task, {}))
    if task == 'weekly_shop':
        # Saved queues, plans and schedules can still specify scoped product choices.
        keys.update(('shelf', 'products'))
    if task in TEAM_PRESET_KEYS:
        keys.add('team_preset')
    if task == 'barrier_card':
        keys.add('card_types')
    return keys


# Options that older queues, plans and schedules may still hold.
RETIRED_OPTION_KEYS = frozenset({'mode', 'inspection_exit', 'genji_boss', 'end_location'})
RETIRED_OPTION_VALUES = {('qiling', 'target_policy'): frozenset({'inspect'})}


def strip_retired_options(task, options):
    """Drop retired per-run options from saved data."""
    if not isinstance(options, dict):
        return options
    kept = {}
    for key, value in options.items():
        if key in RETIRED_OPTION_KEYS and key not in TASK_CHALLENGE_OPTIONS.get(task, {}):
            continue
        if isinstance(value, str) and value in RETIRED_OPTION_VALUES.get((task, key), ()):
            continue
        kept[key] = value
    return kept


def validate_task_options(task, options):
    if options is None or options == {}:
        return {}
    if isinstance(options, dict):
        fields = TASK_CHALLENGE_OPTIONS.get(task, {})
        if set(options) <= task_option_keys(task):
            normalized = dict(options)
            for key, value in options.items():
                if key == 'card_types':
                    card_settings = BarrierCardSettings(card_types=value)
                    normalized[key] = list(card_settings.card_types)
                    continue
                if key == 'team_preset':
                    if value is False:
                        continue
                    if task in DUAL_TEAM_PRESET_KEYS:
                        normalized[key] = list(validate_six_paths_presets(value))
                    elif not valid_preset_reference(value):
                        raise ValueError('队伍预设请选择 1-1 至 8-4，或填写分组名/队伍名')
                    continue
                if task == 'weekly_shop' and key in ('products', 'selected_products'):
                    normalized[key] = list(validate_shop_products(value))
                    continue
                if task == 'weekly_shop' and key == 'shelf':
                    if not isinstance(value, str) or value not in WEEKLY_SHOP_SHELVES:
                        raise ValueError('请选择有效的每周商店货架')
                    continue
                field = fields[key]
                if field.get('kind') == 'text':
                    if task == 'roster_catalog' and key == 'group':
                        normalized[key] = validate_roster_group(value)
                        continue
                    if not isinstance(value, str) or not value.strip() or '\n' in value or '\r' in value:
                        raise ValueError(f'请填写一行完整的{field["label"]}')
                    normalized[key] = value.strip()
                    validate_page_title(normalized[key], label=field['label'])
                    continue
                if field.get('kind') == 'number':
                    if type(value) is not int or not field['min_value'] <= value <= field['max_value']:
                        raise ValueError(f'「{field["label"]}」必须为 {field["min_value"]}～{field["max_value"]} 的整数')
                    continue
                if type(value) is not type(field['values'][0]) or value not in field['values']:
                    raise ValueError(f'「{field["label"]}」超出可选范围')
            if task == 'digui' and options.get('extreme') and 'normal_level' in options:
                raise ValueError('普通等级仅适用于普通难度')
            if task == 'roster_catalog' and normalized.get('mode') == 'group' and not normalized.get('group'):
                raise ValueError('请选择或填写要读取的分组名')
            return normalized
    raise ValueError('Task options are not supported; use the validated config editor')


def validate_task_run(settings, task, times):
    validate_task_times(task, times)
    if task in ADVANCED_KEYS and not getattr(settings, task).enabled:
        raise ValueError(f'{task}: 须在设备配置中显式设置 enabled=true')
    if task == 'event_tower' and not settings.plugins.event_id and not settings.event_tower.page_title.strip():
        raise ValueError('event_tower.page_title 须设为本期活动标题')
    if task == 'yinjie' and not settings.yinjie.preset_enabled:
        raise ValueError('请先为阴界之门选择队伍预设')
    if task in ('barrier_synth', 'bet') and not getattr(settings, task).enabled:
        raise ValueError(f'{task}: 须先在设备配置中开启')
    if task in ACTIVITY_KEYS:
        config = getattr(settings, task)
        if not getattr(config, 'enabled', True):
            raise ValueError(f'{task}: event disabled by default; set enabled=true explicitly')
        if task == 'monthly' and not settings.plugins.event_id and not config.page_title.strip():
            raise ValueError(f'{task}.page_title must be the current event title before connecting')
        if task == 'monthly' and config.page_title.strip() == GENJI_EVENT_TITLE:
            raise ValueError('源氏秘造挑战不支持自动挑战')


def task_run_settings(settings, task, times, *, options=None):
    """Apply validated per-run overrides without changing the stored profile."""
    explicit_keys = settings.explicit_keys
    if task == 'digui' and times is None:
        times = DiguiSettings.times  # The game's remaining slots determine the default goal.
    if task == 'bounty' and times is not None:
        settings = replace(settings, bounty=replace(settings.bounty, times=times))
    if options:
        selected_keys = task_option_keys(task) | {'team_preset'}
        challenge = validate_task_options(task, {key: value for key, value in options.items() if key in selected_keys})
        team_preset = challenge.pop('team_preset', None)
        if task == 'qiling' and 'target' in challenge and settings.qiling.mode != 'single':
            raise ValueError('逐条选择契灵目标适用于单人模式，组队请使用「按设备配置」')
        if task == 'qiling' and 'target_policy' in challenge and settings.qiling.mode != 'single':
            raise ValueError('逐条选择契灵目标处理方式适用于单人模式，组队请使用「按设备配置」')
        if task == 'qiling' and 'search_attack_limit' in challenge:
            policy = challenge.get('target_policy', settings.qiling.target_policy)
            if settings.qiling.mode != 'single' or policy != 'search':
                raise ValueError('探查上限适用于单人契灵的「未出现时探查」')
        if task == 'qiling' and 'teammate_wait_seconds' in challenge and settings.qiling.mode == 'single':
            raise ValueError('契灵等候时限适用于队长或队员，请检查设备的契灵参与方式')
        if task == 'digui' and 'normal_level' in challenge:
            challenge.setdefault('extreme', False)
        if task == 'weekly_shop' and 'selected_products' in challenge:
            selected = challenge.pop('selected_products')
            # Pre-extension saved runs with the "all" token covered the original four shops.
            # Extend those only for shelves explicitly enabled in the device's profile.
            pages = (tuple(dict.fromkeys((*DEFAULT_SHOP_PAGES, *settings.weekly_shop.pages)))
                     if tuple(selected) == (ALL_SHOP_PRODUCTS,) else WEEKLY_SHOP_PAGES)
            challenge.update(
                products=selected, pages=pages, shelf='profile_pages',
            )
        if team_preset is not None:
            challenge['preset_enabled'] = team_preset is not False
            if team_preset is not False:
                challenge['preset'] = team_preset
            elif task in ('kirin', 'demon_encounter'):
                challenge['weekday_presets'] = ('',) * len(getattr(settings, task).weekday_presets)
                if task == 'demon_encounter':
                    challenge.update(normal_weekday_presets=(), extreme_weekday_presets=())
            if task == 'event_tower':
                challenge.update((name + '_preset', '') for name in ('climb', 'ticket', 'stamina', 'boss'))
            explicit_keys |= {f'{task}.preset_enabled'}
        if challenge:
            settings = replace(settings, **{task: replace(getattr(settings, task), **challenge)})
    if settings.explicit_keys != explicit_keys:
        object.__setattr__(settings, 'explicit_keys', explicit_keys)
    overrides = {task: {'times': times}} if times is not None and task in BATTLE_OVERRIDE_KEYS else None
    return settings, overrides


TASK_NAME_ALIASES = {
    '孔雀国': 'liudao_jue', '活动': 'monthly', '月之海': 'liudao', '六道': 'liudao',
    '组队副本': 'team', '英杰经验': 'hero_experience', '英杰技能': 'hero_skill',
    '领取邮箱': 'mail', '庭院事务': 'agency', '羁绊': 'bond', '商店购买': 'shop',
    '分享蓝票': 'share', '每日分享首领绘卷领取蓝票': 'share',
    '每周商店': 'weekly_shop', '妖气探索': 'yokai_seal',
}


def find_task(name):
    name = TASK_NAME_ALIASES.get(name, name)
    for spec in ALL_TASKS:
        if name in (spec.name, spec.key):
            return spec
    raise ValueError(f'未知任务: {name}')


def _task_config(settings, key, overrides):
    config = getattr(settings, key)
    return replace(config, **overrides[key]) if overrides and key in overrides else config


def register_tasks(app, settings, *, overrides=None, plugin_host=None):
    from .handlers.awakening import AwakeningHandler
    from .handlers.exploration import ExplorationHandler
    from .handlers.guild import GuildHandler
    from .handlers.liudao import LiudaoHandler
    from .handlers.personal import PersonalHandler
    from .handlers.solo import SoloHandler
    from .handlers.sougenbi import SougenbiHandler
    from .handlers.spirit import SpiritHandler

    handlers = {
        'solo': SoloHandler, 'sougenbi': SougenbiHandler, 'spirit': SpiritHandler,
        'awakening': AwakeningHandler, 'personal': PersonalHandler, 'guild': GuildHandler,
        'exploration': ExplorationHandler,
    }
    result = {}
    for spec in REGISTRY + ROUND2_REGISTRY:
        config = _task_config(settings, spec.key, overrides)
        args = (spec, config, app.navigator) if spec.key in ('exploration', 'solo', 'sougenbi', 'spirit') else (spec, config)
        handler = handlers[spec.key](*args)
        context = None if spec.key in ('solo', 'exploration') else spec.scene
        before_route = None
        if spec.key == 'spirit':
            before_route = lambda tick, h=handler: tick.state.__setitem__('spirit_boss', h.settings.boss)
        elif spec.key == 'awakening':
            before_route = lambda tick, h=handler: tick.state.__setitem__('awakening_kirin', h.settings.kirin)
        extra = {'before_route': before_route} if before_route is not None and isinstance(app, NavigationApp) else {}
        result[spec.key] = (app.task(spec.name, traced_handler(handler), context=context, priority=spec.priority,
                                     timeout=config.timeout_ms, navigation_timeout=config.wait_timeout_ms,
                                     navigation_max_steps=100, retries=0, **extra), handler)
    # submit/every/at belong to the caller; never launch unrequested work here.
    result.update(register_daily_tasks(app, settings))
    result.update(register_dungeon_tasks(app, settings, overrides))
    liudao_cfg = _task_config(settings, 'liudao', overrides)
    liudao_handler = LiudaoHandler(LIUDAO, liudao_cfg, getattr(app, 'navigator', None))
    result['liudao'] = (app.task(LIUDAO.name, traced_handler(liudao_handler), timeout=liudao_cfg.timeout_ms, retries=0),
                        liudao_handler)
    result.update(register_activity_tasks(app, settings, overrides, plugin_host=plugin_host))
    from .handlers.true_orochi import TrueOrochiHandler
    from .handlers.yokai_seal import YokaiSealHandler
    from .handlers.six_paths_realms import SixRealmHandler
    from .handlers.event_tower import EventTowerHandler
    from .handlers.otherworld_demon import OtherworldDemonHandler
    advanced_handlers = {'true_orochi': TrueOrochiHandler, 'yokai_seal': YokaiSealHandler,
                         'six_paths_realms': SixRealmHandler, 'otherworld_demon': OtherworldDemonHandler}
    for spec in ADVANCED_BATTLES:
        config = _task_config(settings, spec.key, overrides)
        if spec.key == 'event_tower':
            handler = EventTowerHandler(config, getattr(app, 'workspace_dir', None), plugin_host=plugin_host)
            handler.profile = settings
        else:
            handler = advanced_handlers[spec.key](config, getattr(app, 'navigator', None))
        result[spec.key] = (app.task(spec.name, traced_handler(handler), timeout=config.timeout_ms, retries=0), handler)
    return result


def register_activity_tasks(app, settings, overrides=None, *, plugin_host=None):
    from .handlers.dark_domain import DarkDomainHandler
    from .handlers.dojo import DojoHandler
    from .handlers.duel import DuelHandler
    from .handlers.hyakki import HyakkiHandler
    from .handlers.investigation import InvestigationHandler
    from .handlers.lbs import LBSHandler
    from .handlers.liudao_jue import JueHandler
    from .handlers.monthly import MonthlyHandler
    from .handlers.ultra import UltraHandler

    handlers = {
        'liudao_jue': JueHandler, 'dark_domain': DarkDomainHandler, 'investigation': InvestigationHandler,
        'duel': DuelHandler, 'hyakki': HyakkiHandler, 'ultra': UltraHandler, 'dojo': DojoHandler,
        'lbs': LBSHandler, 'monthly': MonthlyHandler,
    }
    navigator = getattr(app, 'navigator', None)
    result = {}
    for spec in ACTIVITY_REGISTRY:
        config = _task_config(settings, spec.key, overrides)
        args = (spec, config, navigator) if spec.key in ('liudao_jue', 'ultra', 'dark_domain', 'lbs', 'dojo') else (spec, config)
        if spec.key == 'monthly' and settings.plugins.event_id:
            # Non-monthly queues can register all built-ins without activating a configured plugin.
            # Registration still defaults to a content check if a caller actually submits it.
            if plugin_host is None:
                from .handlers.declarative_event import PendingEventHandler
                handler = PendingEventHandler(spec, config, settings, getattr(app, 'workspace_dir', None))
            else:
                handler = plugin_host.register_task(spec, config)
        else:
            handler = handlers[spec.key](*args)
        auto = spec.scene in (Scene.CONTRACT_SELECT, Scene.HYAKKI) or (spec.scene is Scene.DUEL and config.page_title in ('', '斗技'))
        route = {'context': spec.scene, 'navigation_timeout': config.wait_timeout_ms, 'navigation_max_steps': 100} if auto and navigator is not None else {}
        result[spec.key] = (app.task(spec.name, traced_handler(handler), timeout=config.timeout_ms, retries=0, **route), handler)
    return result


def register_daily_tasks(app, settings):
    from .handlers.soul_cleanup import SoulCleanupHandler
    from .handlers.shrine_return import ShrineReturnHandler
    from .handlers.demon_encounter import DemonEncounterHandler
    from .handlers.kirin import KirinHandler
    from .handlers.guild_boss import GuildBossHandler
    from .handlers.guild_feast import GuildFeastHandler
    from .handlers.guild_daily import GuildDailyHandler
    from .handlers.flower import FlowerHandler
    from .handlers.agency import AgencyHandler
    from .handlers.courtyard_sweep import CourtyardSweepHandler
    from .handlers.account_switch import AccountSwitchHandler
    from .handlers.bet import BetHandler
    from .handlers.barrier_synth import BarrierSynthHandler
    from .handlers.barrier_card import BarrierCardHandler
    from .handlers.experience_box import ExperienceBoxHandler
    from .handlers.stamina_box import StaminaBoxHandler
    from .handlers.delegation import DelegationHandler
    from .handlers.bond import BondHandler
    from .handlers.bounty import BountyHandler
    from .handlers.foster import FosterHandler
    from .handlers.mail import MailHandler
    from .handlers.roster_catalog import RosterCatalogHandler
    from .handlers.share import ShareHandler
    from .handlers.shop import GiftHandler
    from .handlers.weekly_shop import WeeklyShopHandler
    from .handlers.yinjie import YinjieHandler

    handlers = {
        'agency': AgencyHandler, 'courtyard_sweep': CourtyardSweepHandler,
        'mail': MailHandler, 'share': ShareHandler, 'account_switch': AccountSwitchHandler,
        'bet': BetHandler, 'barrier_synth': BarrierSynthHandler,
        'bond': BondHandler, 'shop': GiftHandler, 'weekly_shop': WeeklyShopHandler,
        'foster': FosterHandler, 'barrier_card': BarrierCardHandler, 'stamina_box': StaminaBoxHandler,
        'experience_box': ExperienceBoxHandler, 'delegation': DelegationHandler,
        'flower': FlowerHandler, 'kirin': KirinHandler, 'demon_encounter': DemonEncounterHandler, 'soul_cleanup': SoulCleanupHandler,
        'guild_boss': GuildBossHandler, 'guild_feast': GuildFeastHandler, 'guild_daily': GuildDailyHandler,
        'shrine_return': ShrineReturnHandler,
        'bounty': BountyHandler, 'roster_catalog': RosterCatalogHandler, 'yinjie': YinjieHandler,
    }
    contexts = {'account_switch': None, 'bet': None, 'barrier_synth': None, 'shop': None, 'weekly_shop': None, 'roster_catalog': None, 'foster': None,
                'agency': None, 'courtyard_sweep': None, 'share': None, 'bond': Scene.COURTYARD,
                'yinjie': None, 'kirin': None, 'demon_encounter': None, 'delegation': None,
                'soul_cleanup': None, 'shrine_return': None, 'guild_boss': None, 'guild_feast': None, 'guild_daily': None}
    result = {}
    for spec in ROUND3_REGISTRY:
        config = getattr(settings, spec.key)
        handler = handlers[spec.key](config, app.navigator)
        if spec.key == 'demon_encounter':
            handler.workspace = getattr(app, 'workspace_dir', None)
        result[spec.key] = (app.task(spec.name, traced_handler(handler), context=contexts.get(spec.key, spec.scene),
                                     priority=spec.priority, timeout=None if spec.key == 'yinjie' else config.timeout_ms,
                                     navigation_timeout=config.wait_timeout_ms, navigation_max_steps=100, retries=0), handler)
    return result


def register_dungeon_tasks(app, settings, overrides=None):
    from .handlers.digui import DiguiHandler
    from .handlers.hero_experience import HeroExperienceHandler
    from .handlers.hero_skill import HeroSkillHandler
    from .handlers.qiling import QilingHandler
    from .handlers.secret import SecretHandler
    from .handlers.team import TeamHandler

    handlers = {'digui': DiguiHandler, 'team': TeamHandler}
    dungeon_handlers = {'secret': SecretHandler, 'hero_experience': HeroExperienceHandler, 'hero_skill': HeroSkillHandler}
    result = {}
    for spec in DUNGEON_REGISTRY:
        config = _task_config(settings, spec.key, overrides)
        if spec.key == 'qiling':
            handler = QilingHandler(config, app.navigator, settings.investigation)
        elif spec.key in handlers:
            handler = handlers[spec.key](config, app.navigator)
        else:
            handler = dungeon_handlers[spec.key](config, app.navigator, spec)
        no_route = (spec.key == 'qiling'
                    or (spec.key == 'team' and not config.create_room)
                    or (spec.key in ('hero_experience', 'hero_skill') and config.target_hero)
                    or (spec.key == 'secret' and (config.dungeon != SECRET_AUTO_DUNGEON or config.floor)))
        result[spec.key] = (app.task(spec.name, traced_handler(handler), context=None if no_route else spec.scene,
                                     timeout=config.timeout_ms, navigation_timeout=config.wait_timeout_ms,
                                     navigation_max_steps=200, retries=0), handler)
    return result
