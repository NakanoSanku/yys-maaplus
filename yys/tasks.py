"""Shared CLI/scheduler registry, with independent handlers for each gameplay family."""
from __future__ import annotations
from dataclasses import dataclass, replace
from .logic import traced_handler
from .navigation import Scene, SOLO_CHALLENGES
from .settings import BarrierCardSettings
from .ui import any_hit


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

    def on_page(self, tick):
        return any_hit(tick, self.group, self.challenges)


REGISTRY = (
    BattleSpec('单人副本', 'solo', Scene.SOLO, '单人挑战', SOLO_CHALLENGES,
               ('单人副本解锁', '大蛇阵容解锁', '解锁_彼世逢魔', '式神挑战解锁', '幻境解锁'),
               ('单人副本上锁', '大蛇阵容上锁', '上锁_彼世逢魔', '式神挑战上锁', '幻境上锁'),
               ('通关时间结算', '单人副本结算', '通用达摩奖励'), preemptible=False),
    BattleSpec('业原火', 'sougenbi', Scene.SOUGENBI, '业原火', ('业原火挑战',),
               ('业原火解锁',), ('业原火上锁',), ('业原火胜利结算',), ('业原火失败结算', '失败结算通用')),
    BattleSpec('御灵', 'spirit', Scene.SPIRIT, '御灵', ('御灵挑战按钮',),
               ('御灵阵容解锁',), ('御灵阵容上锁',), ('御灵胜利结算',), ('御灵失败结算', '失败结算通用')),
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
# on a page the graph can leave. Manual-entry tasks (单人副本, 六道) and composite ones
# (一键每日, 一键绘卷) are not here; they wait their turn at the front of the queue instead.
CUT_IN_KEYS = frozenset({'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration',
                         'signin', 'agency', 'mail', 'share', 'bond', 'flower', 'shop', 'weekly_shop',
                         'foster', 'bounty', 'illustration', 'courtyard_bonus'})
ROUND3_REGISTRY = tuple(
    BattleSpec(name, key, scene, group, (), (), (), (), (), preemptible=False,
               priority=INTERRUPT_PRIORITY if key == 'foster' else 10)
    for name, key, scene, group in (
        ('每日一签', 'signin', Scene.COURTYARD_AGENCY, '庭院事务'),
        ('庭院事务', 'agency', Scene.COURTYARD_AGENCY, '庭院事务'),
        ('领取邮箱', 'mail', Scene.MAIL, '领取邮箱'),
        ('分享蓝票', 'share', Scene.SHARE, '一键每日'),
        ('羁绊', 'bond', Scene.JIWEN, '一键每日'),
        ('花合战', 'flower', Scene.FLOWER, '一键每日'),
        ('商店购买', 'shop', Scene.SHOP_GIFT, '商店购买'),
        ('每周商店', 'weekly_shop', Scene.WEEKLY_SHOP, '每周商店'),
        ('寄养', 'foster', Scene.FOSTER, '寄养'),
        ('放置结界卡', 'barrier_card', Scene.BARRIER_CARDS, 'barrier_cards'),
        ('悬赏封印', 'bounty', Scene.BOUNTY, '悬赏封印'),
        ('插画', 'illustration', Scene.COURTYARD, '一键每日'),
        ('庭院加成', 'courtyard_bonus', Scene.COURTYARD, '一键每日'),
    )
)
DAILY = BattleSpec('一键每日', 'daily', Scene.COURTYARD, '一键每日', (), (), (), (), ())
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
SCROLL = BattleSpec('一键绘卷', 'scroll', Scene.EXPLORE, '探索', (), (), (), (), ())
LIUDAO = BattleSpec('六道椒图', 'liudao', Scene.LIUDAO, '六道椒图', (), (), (), ('六道通关结算',), (), preemptible=False)
ACTIVITY_REGISTRY = (
    BattleSpec('六道觉', 'liudao_jue', Scene.LIUDAO_JUE, '六道觉', (), (), (), (), (), preemptible=False),
    BattleSpec('狭间暗域', 'dark_domain', Scene.DARK_REALM, '狭间暗域', (), (), (), (), (), preemptible=False),
    BattleSpec('探查', 'investigation', Scene.CONTRACT_SELECT, '探查', (), (), (), (), (), preemptible=False),
    BattleSpec('斗技', 'duel', Scene.ACTIVITY, '斗技', (), (), (), (), (), preemptible=False),
    BattleSpec('百鬼夜行', 'hyakki', Scene.HYAKKI, '准备', (), (), (), (), (), preemptible=False),
) + tuple(BattleSpec(name, key, Scene.ACTIVITY, group, (), (), (), (), (),
                     preemptible=False, enabled_by_default=key not in ('golden', 'event_phase2'))
          for name, key, group in (
              ('超鬼王', 'ultra', '超鬼王'), ('自动道馆', 'dojo', '寮突'), ('LBS现世', 'lbs', 'LBS现世'),
              ('每月活动', 'monthly', '活动'), ('黄金之河', 'golden', '活动二'), ('活动二阶段', 'event_phase2', '活动')))
ACTIVITY_KEYS = tuple(spec.key for spec in ACTIVITY_REGISTRY)
ALL_TASKS = REGISTRY + ROUND2_REGISTRY + ROUND3_REGISTRY + DUNGEON_REGISTRY + (DAILY, SCROLL, LIUDAO) + ACTIVITY_REGISTRY
NON_BATTLE_ONCE_KEYS = frozenset({'daily', *(spec.key for spec in ROUND3_REGISTRY if spec.key != 'bounty')})
BATTLE_OVERRIDE_KEYS = frozenset(
    spec.key for spec in REGISTRY + ROUND2_REGISTRY + DUNGEON_REGISTRY + (LIUDAO,) + ACTIVITY_REGISTRY
)


def validate_task_times(task, times):
    if times is not None and (type(times) is not int or times < 1):
        raise ValueError('执行次数必须为正整数，或留空使用配置')
    if task in NON_BATTLE_ONCE_KEYS and times not in (None, 1):
        raise ValueError('日常类任务每次执行一次')


def validate_task_options(task, options):
    if options is None or options == {}:
        return {}
    if task != 'barrier_card' or not isinstance(options, dict) or set(options) != {'card_types'}:
        raise ValueError('Task options are not supported; use the validated config editor')
    card_settings = BarrierCardSettings(card_types=options['card_types'])
    return {'card_types': list(card_settings.card_types)}


def validate_task_run(settings, task, times):
    validate_task_times(task, times)
    if task in ACTIVITY_KEYS:
        config = getattr(settings, task)
        if not getattr(config, 'enabled', True):
            raise ValueError(f'{task}: event disabled by default; set enabled=true explicitly')
        if task in ('monthly', 'event_phase2') and not config.page_title.strip():
            raise ValueError(f'{task}.page_title must be the current event title before connecting')


def task_run_settings(settings, task, times, *, options=None):
    """Apply validated per-run overrides without changing the stored profile."""
    if task == 'scroll':
        scroll = replace(settings.scroll, times=times or settings.scroll.times)
        exploration = replace(settings.exploration, times=scroll.exploration_times, stop_when_tickets_full=True)
        personal = replace(settings.personal, times=scroll.personal_times)
        settings = replace(settings, scroll=scroll, exploration=exploration, personal=personal)
    if task == 'bounty' and times is not None:
        settings = replace(settings, bounty=replace(settings.bounty, times=times))
    if task == 'barrier_card' and options and 'card_types' in options:
        settings = replace(settings, barrier_card=replace(settings.barrier_card, card_types=options['card_types']))
    overrides = {task: {'times': times}} if times is not None and task in BATTLE_OVERRIDE_KEYS else None
    return settings, overrides


def find_task(name):
    name = {'孔雀国': 'liudao_jue', '活动': 'monthly', '活动-黄金之河': 'golden', '月之海': 'liudao', '六道': 'liudao', '组队副本': 'team', '英杰经验': 'hero_experience', '英杰技能': 'hero_skill'}.get(name, name)
    for spec in ALL_TASKS:
        if name in (spec.name, spec.key):
            return spec
    raise ValueError(f'未知任务: {name}')


def register_tasks(app, settings, *, overrides=None):
    from .handlers.awakening import AwakeningHandler
    from .handlers.exploration import ExplorationHandler
    from .handlers.guild import GuildHandler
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
        config = getattr(settings, spec.key)
        if overrides and spec.key in overrides:
            config = replace(config, **overrides[spec.key])
        args = (spec, config, app.navigator) if spec.key in ('exploration', 'spirit') else (spec, config)
        handler = handlers[spec.key](*args)
        # Solo accepts an already-open supported challenge page, including a more specific
        # named scene such as AWAKENING. It has no automatic route to invent.
        context = None if spec.key == 'solo' else spec.scene
        handle = app.task(spec.name, traced_handler(handler), context=context, priority=spec.priority,
                          timeout=config.timeout_ms, navigation_timeout=config.wait_timeout_ms,
                          navigation_max_steps=100, retries=0)
        result[spec.key] = (handle, handler)
    # submit/every/at belong to the caller; never launch unrequested work here.
    result.update(register_daily_tasks(app, settings))
    result.update(register_dungeon_tasks(app, settings, overrides))
    from .handlers.liudao import LiudaoHandler
    config = settings.liudao
    if overrides and 'liudao' in overrides:
        config = replace(config, **overrides['liudao'])
    handler = LiudaoHandler(LIUDAO, config, getattr(app, 'navigator', None))
    # The handler routes from public pages and can also resume on a private round screen.
    result['liudao'] = (app.task(LIUDAO.name, traced_handler(handler), timeout=config.timeout_ms, retries=0), handler)
    result.update(register_activity_tasks(app, settings, overrides))
    return result


def register_activity_tasks(app, settings, overrides=None):
    from .handlers.dark_domain import DarkDomainHandler
    from .handlers.dojo import DojoHandler
    from .handlers.duel import DuelHandler
    from .handlers.event_phase2 import EventPhase2Handler
    from .handlers.golden import GoldenHandler
    from .handlers.hyakki import HyakkiHandler
    from .handlers.investigation import InvestigationHandler
    from .handlers.lbs import LBSHandler
    from .handlers.liudao_jue import JueHandler
    from .handlers.monthly import MonthlyHandler
    from .handlers.ultra import UltraHandler

    handlers = {
        'liudao_jue': JueHandler, 'dark_domain': DarkDomainHandler, 'investigation': InvestigationHandler,
        'duel': DuelHandler, 'hyakki': HyakkiHandler, 'ultra': UltraHandler, 'dojo': DojoHandler,
        'lbs': LBSHandler, 'monthly': MonthlyHandler, 'golden': GoldenHandler, 'event_phase2': EventPhase2Handler,
    }
    result = {}
    for spec in ACTIVITY_REGISTRY:
        config = getattr(settings, spec.key)
        if overrides and spec.key in overrides:
            config = replace(config, **overrides[spec.key])
        args = (spec, config, getattr(app, 'navigator', None)) if spec.key == 'liudao_jue' else (spec, config)
        handler = handlers[spec.key](*args)
        route = ({'context': spec.scene, 'navigation_timeout': config.wait_timeout_ms, 'navigation_max_steps': 100}
                 if spec.scene in (Scene.CONTRACT_SELECT, Scene.HYAKKI)
                 and getattr(app, 'navigator', None) is not None else {})
        result[spec.key] = (app.task(spec.name, traced_handler(handler), timeout=config.timeout_ms,
                                    retries=0, **route), handler)
    return result


def register_daily_tasks(app, settings):
    from .handlers.agency import AgencyHandler
    from .handlers.barrier_card import BarrierCardHandler
    from .handlers.bond import BondHandler
    from .handlers.bounty import BountyHandler
    from .handlers.courtyard_bonus import CourtyardBonusHandler
    from .handlers.flower import FlowerHandler
    from .handlers.foster import FosterHandler
    from .handlers.illustration import IllustrationHandler
    from .handlers.mail import MailHandler
    from .handlers.share import ShareHandler
    from .handlers.shop import GiftHandler
    from .handlers.signin import SigninHandler
    from .handlers.weekly_shop import WeeklyShopHandler

    handlers = {
        'signin': SigninHandler, 'agency': AgencyHandler, 'mail': MailHandler, 'share': ShareHandler,
        'flower': FlowerHandler, 'bond': BondHandler, 'shop': GiftHandler, 'weekly_shop': WeeklyShopHandler,
        'foster': FosterHandler, 'barrier_card': BarrierCardHandler,
        'bounty': BountyHandler, 'illustration': IllustrationHandler,
        'courtyard_bonus': CourtyardBonusHandler,
    }
    contexts = {'illustration': None, 'bond': Scene.COURTYARD, 'courtyard_bonus': Scene.COURTYARD_AGENCY}
    result = {}
    for spec in ROUND3_REGISTRY:
        config = getattr(settings, spec.key)
        handler = handlers[spec.key](config, app.navigator)
        context = contexts.get(spec.key, spec.scene)
        handle = app.task(spec.name, traced_handler(handler), context=context, priority=spec.priority,
                          timeout=config.timeout_ms, navigation_timeout=config.wait_timeout_ms,
                          navigation_max_steps=100, retries=0)
        result[spec.key] = (handle, handler)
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
        config = getattr(settings, spec.key)
        if overrides and spec.key in overrides:
            config = replace(config, **overrides[spec.key])
        if spec.key == 'qiling':
            handler = QilingHandler(config, app.navigator, settings.investigation)
        elif spec.key in handlers:
            handler = handlers[spec.key](config, app.navigator)
        else:
            handler = dungeon_handlers[spec.key](config, app.navigator, spec)
        context = spec.scene
        if spec.key == 'qiling' and config.mode == 'member':
            context = None  # waits for task-scoped invitation guard, no invented entry
        handle = app.task(spec.name, traced_handler(handler), context=context, timeout=config.timeout_ms,
                          navigation_timeout=config.wait_timeout_ms, navigation_max_steps=200, retries=0)
        result[spec.key] = (handle, handler)
    return result
