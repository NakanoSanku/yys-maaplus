"""Shared CLI/scheduler registry, with independent handlers for each gameplay family."""
from __future__ import annotations
from collections.abc import Callable
from dataclasses import dataclass, replace
from maaplus import Tick
from .logic import traced_handler
from .navigation import Scene, SOLO_CHALLENGES, spirit_challenge_page
from .dungeon_choices import (
    AWAKENING_CURRENT_FLOOR, AWAKENING_KIRINS, AWAKENING_MAX_FLOOR, BOUNTY_MODES, BOUNTY_ROUTES,
    DARK_BATTLE_SECONDS, DARK_DOMAINS, DARK_ORDERS, DIGUI_HOT_RANKS, DIGUI_MAX_LEVEL, EXPLORATION_CHAPTERS,
    EXPLORATION_DIFFICULTIES, EXPLORATION_FODDER_LIMIT, EXPLORATION_FODDER_MODES, GENJI_EVENT_TITLE,
    HERO_EXPERIENCE_MODES, HERO_SKILL_STAGE_LIMITS, HYAKKI_BEAN_COUNTS, HYAKKI_GHOST_POSITIONS,
    HYAKKI_MAX_TICKET_RESERVE, HYAKKI_THROW_INTERVALS_MS, INVESTIGATION_MODES, INVESTIGATION_NO_TARGET,
    INVESTIGATION_STOP_TARGETS, OROCHI_STAGE_ROWS, QILING_HEIAN_TARGETS, QILING_MAX_SEARCH_ATTACKS,
    QILING_TARGET_POLICIES, SECRET_AUTO_DUNGEON, SECRET_CHOICES, SECRET_FLOOR_PREFIXES,
    SIX_PATHS_LOW_RATING_LIMITS, SOLO_SOUL_STAGES, SOUGENBI_FORMATIONS, SPIRIT_BOSSES, SPIRIT_CURRENT_FLOOR,
    SPIRIT_MAX_FLOOR, TEAM_SOUL_DUNGEONS, TEAM_WAIT_SECONDS,
)
from .settings import (
    BarrierCardSettings, DiguiSettings, FOSTER_MAX_PAGES, FOSTER_SEARCH_SCOPES, FOSTER_STRATEGIES,
    GUILD_MAX_SCROLLS, MAIL_CONFIRM_WAIT_SECONDS, MAX_PAGE_TITLE_LENGTH, MAX_ROSTER_GROUP_LENGTH,
    PERSONAL_STRATEGIES, RAID_MAX_ATTACKS, ROSTER_READ_MODES, SHARE_FEEDBACK_WAIT_SECONDS,
    SOLO_START_WAIT_SECONDS, WEEKLY_SHOP_PAGES, WEEKLY_SHOP_SHELVES, valid_preset_reference, validate_page_title,
    validate_roster_group, validate_six_paths_presets,
)
from .shop_choices import (
    ALL_SHOP_PRODUCTS, WEEKLY_SHOP_PRODUCT_GROUPS, WEEKLY_SHOP_PRODUCT_LABELS, validate_shop_products,
)
from .ui import any_hit
from .ui.screens.spirit.spirit_challenge import SPIRIT_CHALLENGE_BUTTONS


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

    def on_page(self, tick):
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
CUT_IN_KEYS = frozenset({'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration',
                         'agency', 'mail', 'share', 'bond', 'shop', 'weekly_shop',
                         'foster', 'barrier_card', 'bounty', 'yinjie'})
DEFAULT_CUT_IN_KEYS = frozenset({'foster', 'barrier_card'})
ROUND3_REGISTRY = tuple(
    BattleSpec(name, key, scene, group, (), (), (), (), (), preemptible=False,
               priority=INTERRUPT_PRIORITY if key == 'foster' else 10)
    for name, key, scene, group in (
        ('一键完成庭院事务', 'agency', Scene.COURTYARD_AGENCY, '庭院事务'),
        ('一键领取邮箱奖励', 'mail', Scene.MAIL, '领取邮箱'),
        ('分享首领绘卷领取每日蓝票', 'share', Scene.SHARE, '一键每日'),
        ('一键祝福吉闻', 'bond', Scene.JIWEN, '一键每日'),
        ('领取每日免费礼包', 'shop', Scene.SHOP_GIFT, '商店购买'),
        ('每周商店购买', 'weekly_shop', Scene.WEEKLY_SHOP, '每周商店'),
        ('寄养', 'foster', Scene.FOSTER, '寄养'),
        ('放置结界卡', 'barrier_card', Scene.BARRIER_CARDS, 'barrier_cards'),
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
ACTIVITY_KEYS = tuple(spec.key for spec in ACTIVITY_REGISTRY)
ALL_TASKS = REGISTRY + ROUND2_REGISTRY + ROUND3_REGISTRY + DUNGEON_REGISTRY + (LIUDAO,) + ACTIVITY_REGISTRY
NON_BATTLE_ONCE_KEYS = frozenset(spec.key for spec in ROUND3_REGISTRY if spec.key != 'bounty')
BATTLE_OVERRIDE_KEYS = frozenset(
    spec.key for spec in REGISTRY + ROUND2_REGISTRY + DUNGEON_REGISTRY + (LIUDAO,) + ACTIVITY_REGISTRY
)
# Device maintenance run from Settings, not a queue task: hidden from the add-task list and
# schedules, and never looped.
INTERNAL_TASK_KEYS = frozenset({'roster_catalog'})
DUAL_TEAM_PRESET_KEYS = frozenset({'liudao', 'liudao_jue'})
TEAM_PRESET_KEYS = frozenset({
    'solo', 'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration', 'digui', 'secret', 'qiling',
    'hero_experience', 'hero_skill', 'investigation', 'monthly',
    'yinjie',
}) | DUAL_TEAM_PRESET_KEYS
# These tasks treat times as a count of confirmed wins or completed chapters.
REMAINING_QUEUE_KEYS = frozenset({
    'solo', 'sougenbi', 'spirit', 'awakening', 'exploration', 'secret', 'hero_experience', 'hero_skill', 'investigation',
})
SIX_PATHS_OPTIONS = {'low_rating_limit': {
    'label': '连续低评分上限', 'values': SIX_PATHS_LOW_RATING_LIMITS,
    'value_labels': {str(limit): f'连续 {limit} 局未达「极」后停止' for limit in SIX_PATHS_LOW_RATING_LIMITS},
}}
TEAM_WAIT_OPTION = {
    'label': '等候队友或邀请', 'values': TEAM_WAIT_SECONDS,
    'value_labels': {str(seconds): f'{seconds} 秒' for seconds in TEAM_WAIT_SECONDS},
}
RAID_OPTIONS = {'attack_limit': {
    'label': '进攻上限', 'values': tuple(range(RAID_MAX_ATTACKS + 1)),
    'value_labels': {'0': '不限进攻次数', **{str(n): f'{n} 次进攻' for n in range(1, RAID_MAX_ATTACKS + 1)}},
    'description': '按确认入战计，包含战败和主动退战',
}}
BOUNTY_FIGHT_MODES = {'field': 'mode', 'one_of': ('fight', 'fight_owned'), 'show_when_unset': True}
ACTIVITY_TITLE_OPTIONS = {'page_title': {
    'kind': 'text', 'label': '挑战页标题', 'max_length': MAX_PAGE_TITLE_LENGTH,
    'description': '填写游戏挑战页显示的完整标题。',
}}
DARK_DOMAIN_OPTIONS = {
    'first_domain': {'label': '首选区域', 'values': DARK_DOMAINS},
    'second_domain': {'label': '次选区域', 'values': DARK_DOMAINS,
                      'description': '与首选相同时只访问一次该区域。'},
    'fallback_domains': {'label': '其余区域', 'values': (True, False),
                         'value_labels': {'true': '允许候补区域', 'false': '仅首选和次选'}},
    'order': {'label': '进攻顺序', 'values': tuple(DARK_ORDERS), 'value_labels': DARK_ORDERS},
    'only_snake': {'label': '挑战目标', 'values': (False, True),
                   'value_labels': {'false': '从普通目标开始', 'true': '仅蛇魔'}},
    'enable_snake': {'label': '普通目标完成后', 'values': (False, True),
                     'value_labels': {'false': '结束任务', 'true': '继续挑战蛇魔'},
                     'visible_when': {'field': 'only_snake', 'equals': False, 'show_when_unset': True}},
    'timed_battle': {'label': '普通战斗结束方式', 'values': (True, False),
                     'value_labels': {'true': '到时退战', 'false': '等待自然结算'}},
    **{key: {'kind': 'number', 'label': label, 'min_value': DARK_BATTLE_SECONDS[0],
             'max_value': DARK_BATTLE_SECONDS[1], 'unit': '秒',
             'visible_when': {'field': 'timed_battle', 'equals': True, 'show_when_unset': True}}
       for key, label in (('elite_seconds', '精英退战时间'), ('deputy_seconds', '副将退战时间'),
                          ('leader_seconds', '首领退战时间'))},
}
SOLO_START_WAIT_OPTION = {
    'label': '入战等待时限', 'values': SOLO_START_WAIT_SECONDS,
    'value_labels': {'0': '沿用任务等待时限',
                     **{str(seconds): f'入战等待 {seconds} 秒' for seconds in SOLO_START_WAIT_SECONDS if seconds}},
    'description': '从点击挑战开始，等待确认备战、战斗或结算画面。',
}
DUNGEON_START_WAIT_OPTION = {
    **SOLO_START_WAIT_OPTION,
    'value_labels': {**SOLO_START_WAIT_OPTION['value_labels'], '0': '沿用任务重试策略'},
    'description': '指定秒数后每场只提交一次挑战。英杰出现「开始挑战」确认时，从确认后重新计时。',
}


TASK_CHALLENGE_OPTIONS = {
    'mail': {
        'confirm_wait_seconds': {
            'label': '领取确认框等待时限', 'values': MAIL_CONFIRM_WAIT_SECONDS,
            'value_labels': {'0': '沿用任务等待时限',
                             **{str(seconds): f'等待 {seconds} 秒' for seconds in MAIL_CONFIRM_WAIT_SECONDS if seconds}},
            'description': '从点击「一键领取」到看到确认框。每次只提交一次。',
        },
    },
    'share': {
        'feedback_wait_seconds': {
            'label': '分享反馈等待时限', 'values': SHARE_FEEDBACK_WAIT_SECONDS,
            'value_labels': {str(seconds): f'等待 {seconds} 秒' for seconds in SHARE_FEEDBACK_WAIT_SECONDS},
            'description': '绘卷画面持续停留时，等候微信提示、二维码或奖励。',
        },
    },
    'roster_catalog': {
        'mode': {'label': '预设读取范围', 'values': tuple(ROSTER_READ_MODES), 'value_labels': ROSTER_READ_MODES},
        'group': {'kind': 'text', 'label': '要读取的分组', 'max_length': MAX_ROSTER_GROUP_LENGTH,
                  'visible_when': {'field': 'mode', 'equals': 'group'}},
    },
    'personal': {
        'strategy': {'label': '个人突破策略', 'values': tuple(PERSONAL_STRATEGIES), 'value_labels': PERSONAL_STRATEGIES,
                     'description': '自动策略按对手等级选择。保级和降级会主动退战。'},
        'attack_limit': RAID_OPTIONS['attack_limit'],
    },
    'guild': {
        'attack_limit': RAID_OPTIONS['attack_limit'],
        'max_scrolls': {'label': '最多向下翻页', 'values': tuple(range(GUILD_MAX_SCROLLS + 1)),
                        'value_labels': {'0': '仅当前屏', **{str(n): f'最多 {n} 次' for n in range(1, GUILD_MAX_SCROLLS + 1)}}},
    },
    'dark_domain': DARK_DOMAIN_OPTIONS,
    'weekly_shop': {
        'selected_products': {
            'kind': 'multiple', 'label': '商品清单', 'all_value': ALL_SHOP_PRODUCTS,
            'groups': WEEKLY_SHOP_PRODUCT_GROUPS, 'value_labels': WEEKLY_SHOP_PRODUCT_LABELS,
            'group_labels': {'勋章': '杂货铺·勋章', '功勋商店': '阴阳寮·功勋商店'},
            'description': '只购买勾选的商品，消耗各货架对应的货币。',
        },
    },
    'bounty': {
        'mode': {'label': '悬赏执行方式', 'values': tuple(BOUNTY_MODES), 'value_labels': BOUNTY_MODES},
        'route': {
            'label': '悬赏挑战路线', 'values': tuple(BOUNTY_ROUTES), 'value_labels': BOUNTY_ROUTES,
            'description': '自动选择在同一画面优先式神碎片。',
            'visible_when': BOUNTY_FIGHT_MODES,
        },
        'start_wait_seconds': {**SOLO_START_WAIT_OPTION, 'visible_when': BOUNTY_FIGHT_MODES},
    },
    'foster': {
        'search_scope': {
            'label': '寄养扫描范围', 'values': tuple(FOSTER_SEARCH_SCOPES), 'value_labels': FOSTER_SEARCH_SCOPES,
            'description': '只在所选页签找卡，扫描上限按每个页签计算。',
        },
        'strategy': {
            'label': '寄养选卡偏好', 'values': tuple(FOSTER_STRATEGIES), 'value_labels': FOSTER_STRATEGIES,
            'description': '「优先」可改选其他卡种。「仅」只搜索指定卡种。',
        },
        'max_pages': {
            'label': '每个页签最多扫描', 'values': tuple(range(1, FOSTER_MAX_PAGES + 1)),
            'value_labels': {str(pages): f'{pages} 页' for pages in range(1, FOSTER_MAX_PAGES + 1)},
        },
    },
    'solo': {
        'soul_stage': {'label': '御魂关卡', 'values': SOLO_SOUL_STAGES,
                       'value_labels': {stage: f'八岐大蛇 · {stage}' for stage in OROCHI_STAGE_ROWS}},
        'start_wait_seconds': SOLO_START_WAIT_OPTION,
    },
    'team': {
        'dungeon': {
            'label': '自动建房关卡', 'values': tuple(TEAM_SOUL_DUNGEONS), 'value_labels': TEAM_SOUL_DUNGEONS,
            'description': '设备开启队长自动建房时使用。通过邀请入队时沿用房间关卡。',
        },
        'teammate_wait_seconds': TEAM_WAIT_OPTION,
    },
    'sougenbi': {
        'formation': {'label': '业原火关卡', 'values': SOUGENBI_FORMATIONS},
        'start_wait_seconds': SOLO_START_WAIT_OPTION,
    },
    'spirit': {
        'boss': {'label': '御灵种类', 'values': SPIRIT_BOSSES},
        'difficulty': {
            'label': '挑战层数', 'values': tuple(range(SPIRIT_CURRENT_FLOOR, SPIRIT_MAX_FLOOR + 1)),
            'value_labels': {str(SPIRIT_CURRENT_FLOOR): '沿用当前层数'},
            'description': '选「沿用当前层数」时，首战前确认所选御灵的层数，整次任务使用该层。',
        },
        'start_wait_seconds': SOLO_START_WAIT_OPTION,
    },
    'awakening': {
        'kirin': {'label': '麒麟种类', 'values': AWAKENING_KIRINS},
        'difficulty': {
            'label': '挑战层数', 'values': tuple(range(AWAKENING_CURRENT_FLOOR, AWAKENING_MAX_FLOOR + 1)),
            'value_labels': {str(AWAKENING_CURRENT_FLOOR): '沿用当前层数'},
            'description': '选「沿用当前层数」时，首战前确认所选麒麟的层数，整次任务使用该层。',
        },
        'start_wait_seconds': SOLO_START_WAIT_OPTION,
    },
    'exploration': {
        'chapter': {'label': '探索章节', 'values': EXPLORATION_CHAPTERS,
                    'value_labels': {str(number): f'第{number}章' for number in EXPLORATION_CHAPTERS}},
        'difficulty_mode': {'label': '探索难度', 'values': tuple(EXPLORATION_DIFFICULTIES),
                            'value_labels': EXPLORATION_DIFFICULTIES},
        'start_wait_seconds': {
            **DUNGEON_START_WAIT_OPTION,
            'description': '指定秒数后每次只点怪一次，等待备战、战斗或结算画面。',
        },
        'fodder': {'label': '探索阵容', 'values': tuple(EXPLORATION_FODDER_MODES),
                   'value_labels': EXPLORATION_FODDER_MODES},
        'fodder_limit': {
            'label': '补充至候补人数', 'values': tuple(range(1, EXPLORATION_FODDER_LIMIT + 1)),
            'value_labels': {str(count): f'{count} 位' for count in range(1, EXPLORATION_FODDER_LIMIT + 1)},
            'description': '保留已有候补，人数达到目标便停止添加。',
            'visible_when': {'field': 'fodder', 'one_of': ('n', 'material')},
        },
        'stop_when_tickets_full': {
            'label': '突破券满时', 'values': (False, True),
            'value_labels': {'false': '继续探索', 'true': '满券后结束'},
            'description': '确认满券后返回探索列表，领取可见的地图宝箱。',
        },
    },
    'digui': {
        'hot_rank': {
            'label': '热门榜名次', 'values': DIGUI_HOT_RANKS,
            'value_labels': {'0': '自动选择', **{str(rank): f'第 {rank} 名' for rank in DIGUI_HOT_RANKS[1:]}},
            'description': '以运行时的榜单为准。固定名次最多完成一场胜利。',
        },
        'extreme': {'label': '地域鬼王难度', 'values': (False, True),
                    'value_labels': {'false': '普通', 'true': '极境'}},
        'normal_level': {
            'label': '普通等级', 'values': tuple(range(1, DIGUI_MAX_LEVEL + 1)),
            'value_labels': {str(level): f'{level} 级' for level in range(1, DIGUI_MAX_LEVEL + 1)},
            'visible_when': {'field': 'extreme', 'equals': False},
        },
        'start_wait_seconds': {
            **DUNGEON_START_WAIT_OPTION,
            'description': '选择秒数后每场只点一次挑战。等待备战、战斗或结算，超时保留画面。',
        },
    },
    'secret': {
        'dungeon': {'label': '副本选择', 'values': SECRET_CHOICES},
        'floor': {'label': '秘闻层数', 'values': tuple(range(len(SECRET_FLOOR_PREFIXES) + 1)),
                  'value_labels': {'0': '跟随游戏层数'}},
        'start_wait_seconds': DUNGEON_START_WAIT_OPTION,
    },
    'hero_experience': {
        'experience_mode': {'label': '经验倍率', 'values': tuple(HERO_EXPERIENCE_MODES),
                            'value_labels': HERO_EXPERIENCE_MODES},
        'start_wait_seconds': DUNGEON_START_WAIT_OPTION,
    },
    'hero_skill': {
        'stage_limit': {
            'label': '最高挑战关卡', 'values': HERO_SKILL_STAGE_LIMITS,
            'value_labels': {'0': '不限', **{str(stage): f'第 {stage} 关' for stage in HERO_SKILL_STAGE_LIMITS[1:]}},
            'description': '进度超过所选关卡时结束任务。',
        },
        'start_wait_seconds': DUNGEON_START_WAIT_OPTION,
    },
    'qiling': {
        'teammate_wait_seconds': {
            **TEAM_WAIT_OPTION,
            'visible_when': {'field': 'mode', 'one_of': ('leader', 'member')},
        },
        'target': {'label': '契灵目标（单人）', 'values': QILING_HEIAN_TARGETS,
                   'visible_when': {'field': 'mode', 'equals': 'single', 'show_when_unset': True}},
        'target_policy': {
            'label': '目标处理方式（单人）', 'values': tuple(QILING_TARGET_POLICIES),
            'value_labels': QILING_TARGET_POLICIES,
            'description': '仅结契已有目标时，数量为零便结束。',
            'visible_when': {'field': 'mode', 'equals': 'single', 'show_when_unset': True},
        },
        'search_attack_limit': {
            'label': '探查上限', 'kind': 'number', 'min_value': 0, 'max_value': QILING_MAX_SEARCH_ATTACKS, 'unit': '场',
            'value_labels': {'0': '不限探查场数'},
            'description': '0 为不限。普通和五倍探查均按确认入战计，每场计 1 次。',
            'visible_when': {'all_of': (
                {'field': 'mode', 'equals': 'single'}, {'field': 'target_policy', 'equals': 'search'},
            ), 'show_when_unset': True},
        },
    },
    'investigation': {
        'search_mode': {
            'label': '探查倍率', 'values': tuple(INVESTIGATION_MODES),
            'value_labels': {**INVESTIGATION_MODES, 'normal': '普通 · 6 体力', 'fivefold': '五倍 · 30 体力 + 1 张符'},
        },
        'stop_target': {
            'label': '发现目标即停', 'values': INVESTIGATION_STOP_TARGETS,
            'value_labels': {INVESTIGATION_NO_TARGET: '按胜场停止',
                             **{target: f'发现{target}即停' for target in QILING_HEIAN_TARGETS}},
            'description': '开打前和每场结算后查看地图。发现指定契灵或达到目标胜场时结束。',
        },
        'start_wait_seconds': {
            **DUNGEON_START_WAIT_OPTION,
            'description': '指定秒数后每场只提交一次探查。出现提醒时，确认后重新计时。',
        },
    },
    'duel': {'start_wait_seconds': {
        'label': '匹配确认时限', 'values': SOLO_START_WAIT_SECONDS,
        'value_labels': {'0': '沿用任务重试策略',
                         **{str(seconds): f'匹配等待 {seconds} 秒' for seconds in SOLO_START_WAIT_SECONDS if seconds}},
        'description': '指定时限后，每局只提交一次匹配，等待匹配成功、备战、战斗或结算画面。',
    }},
    'hyakki': {
        'ticket_reserve': {
            'label': '至少保留门票', 'kind': 'number', 'min_value': 0, 'max_value': HYAKKI_MAX_TICKET_RESERVE, 'unit': '张',
            'description': '门票达到保留数量时停止入场。填 0 按设定局数执行。',
        },
        'ghost_position': {
            'label': '鬼王位置', 'values': tuple(HYAKKI_GHOST_POSITIONS), 'value_labels': HYAKKI_GHOST_POSITIONS,
            'description': '固定位置会核对每局押注。随机模式遇到已有押注时沿用当前选择。',
        },
        'beans_per_throw': {
            'label': '每次投豆数量', 'values': HYAKKI_BEAN_COUNTS,
            'value_labels': {'0': '沿用游戏', **{str(count): f'{count} 颗' for count in HYAKKI_BEAN_COUNTS[1:]}},
            'description': '每局首次投豆前核对滑块上的数字。',
        },
        'throw_interval_ms': {
            'label': '投豆间隔', 'values': HYAKKI_THROW_INTERVALS_MS,
            'value_labels': {'0': '随机间隔', **{str(ms): f'{ms / 1000:g} 秒' for ms in HYAKKI_THROW_INTERVALS_MS[1:]}},
        },
    },
    'ultra': {'page_title': {
        **ACTIVITY_TITLE_OPTIONS['page_title'],
        'description': '填写挑战页标题，或填「祸至无日」从庭院检查本期入口。',
    }},
    'dojo': {
        'attack_limit': {
            **RAID_OPTIONS['attack_limit'],
            'description': '先在游戏内进入已开启的道馆挑战页。胜负都计入已确认进攻，达到上限后在结算完成时停止。',
        },
    },
    'lbs': {'page_title': {
        **ACTIVITY_TITLE_OPTIONS['page_title'],
        'description': '先通过邀请进入现世挑战房间，再填写挑战页标题。',
    }},
    'monthly': {'page_title': {
        **ACTIVITY_TITLE_OPTIONS['page_title'],
        'description': '先在游戏内打开活动挑战页，再填写页标题。',
    }},
    'liudao': SIX_PATHS_OPTIONS,
    'liudao_jue': SIX_PATHS_OPTIONS,
}

# Device defaults include participation settings that cannot be overridden per run.
TEAM_ROOM_OPTION = {
    'label': '房间创建方式', 'values': (False, True),
    'value_labels': {'false': '沿用游戏内已有房间', 'true': '自动创建仅邀请房间'},
}
TASK_DEVICE_OPTIONS = {
    'team': {
        'role': {
            'label': '组队角色', 'values': ('member', 'leader'),
            'value_labels': {'member': '队员 · 在游戏内接受邀请', 'leader': '队长 · 在游戏内邀请队友'},
        },
        'create_room': {**TEAM_ROOM_OPTION, 'visible_when': {'field': 'role', 'equals': 'leader'}},
        **TASK_CHALLENGE_OPTIONS['team'],
    },
    'qiling': {
        'mode': {
            'label': '契灵参与方式', 'values': ('single', 'leader', 'member'),
            'value_labels': {'single': '单人', 'leader': '组队队长', 'member': '组队队员'},
        },
        'create_room': {**TEAM_ROOM_OPTION, 'visible_when': {'field': 'mode', 'equals': 'leader'}},
        **TASK_CHALLENGE_OPTIONS['qiling'],
        'target': {
            **TASK_CHALLENGE_OPTIONS['qiling']['target'],
            'label': '契灵目标',
            'visible_when': {'field': 'mode', 'one_of': ('single', 'leader')},
        },
    },
}


def validate_task_times(task, times):
    if times is not None and (type(times) is not int or times < 1):
        raise ValueError('执行次数必须为正整数，或留空使用配置')
    if task in NON_BATTLE_ONCE_KEYS and times not in (None, 1):
        raise ValueError('日常类任务每次执行一次')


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
    if task == 'yinjie' and not settings.yinjie.preset_enabled:
        raise ValueError('请先为阴界之门选择队伍预设')
    if task in ACTIVITY_KEYS:
        config = getattr(settings, task)
        if not getattr(config, 'enabled', True):
            raise ValueError(f'{task}: event disabled by default; set enabled=true explicitly')
        if task == 'monthly' and not config.page_title.strip():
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
            challenge.update(
                products=challenge.pop('selected_products'), pages=WEEKLY_SHOP_PAGES, shelf='profile_pages',
            )
        if team_preset is not None:
            challenge['preset_enabled'] = team_preset is not False
            if team_preset is not False:
                challenge['preset'] = team_preset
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
    '每周商店': 'weekly_shop',
}


def find_task(name):
    name = TASK_NAME_ALIASES.get(name, name)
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
        args = (spec, config, app.navigator) if spec.key in ('exploration', 'solo', 'sougenbi', 'spirit') else (spec, config)
        handler = handlers[spec.key](*args)
        # Solo handles either an explicit soul stage or the current supported challenge.
        # Exploration confirms the requested chapter before accepting the generic map scene.
        context = None if spec.key in ('solo', 'exploration') else spec.scene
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
    result = {}
    for spec in ACTIVITY_REGISTRY:
        config = getattr(settings, spec.key)
        if overrides and spec.key in overrides:
            config = replace(config, **overrides[spec.key])
        navigator = getattr(app, 'navigator', None)
        args = ((spec, config, navigator) if spec.key in ('liudao_jue', 'ultra', 'dark_domain', 'lbs', 'dojo')
                else (spec, config))
        handler = handlers[spec.key](*args)
        automatic_route = spec.scene in (Scene.CONTRACT_SELECT, Scene.HYAKKI) or (
            spec.scene is Scene.DUEL and config.page_title in ('', '斗技'))
        route = ({'context': spec.scene, 'navigation_timeout': config.wait_timeout_ms, 'navigation_max_steps': 100}
                 if automatic_route and getattr(app, 'navigator', None) is not None else {})
        result[spec.key] = (app.task(spec.name, traced_handler(handler), timeout=config.timeout_ms,
                                    retries=0, **route), handler)
    return result


def register_daily_tasks(app, settings):
    from .handlers.agency import AgencyHandler
    from .handlers.barrier_card import BarrierCardHandler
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
        'agency': AgencyHandler, 'mail': MailHandler, 'share': ShareHandler,
        'bond': BondHandler, 'shop': GiftHandler, 'weekly_shop': WeeklyShopHandler,
        'foster': FosterHandler, 'barrier_card': BarrierCardHandler,
        'bounty': BountyHandler, 'roster_catalog': RosterCatalogHandler, 'yinjie': YinjieHandler,
    }
    # The weekly shop checks its journal before navigating to the first required shelf.
    contexts = {'shop': None, 'weekly_shop': None, 'roster_catalog': None, 'foster': None,
                'agency': None, 'share': None, 'bond': Scene.COURTYARD, 'yinjie': None}
    result = {}
    for spec in ROUND3_REGISTRY:
        config = getattr(settings, spec.key)
        handler = handlers[spec.key](config, app.navigator)
        context = contexts.get(spec.key, spec.scene)
        # 阴界之门 enforces its launch deadline in the handler, then owns the screen until it returns.
        timeout = None if spec.key == 'yinjie' else config.timeout_ms
        handle = app.task(spec.name, traced_handler(handler), context=context, priority=spec.priority,
                           timeout=timeout, navigation_timeout=config.wait_timeout_ms,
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
        if spec.key == 'qiling':
            context = None  # Resume a verified room or detail page, or navigate from the handler.
        if spec.key == 'team' and not config.create_room:
            context = None  # Observe manual invitations without navigating to the public list.
        if spec.key == 'secret' and (config.dungeon != SECRET_AUTO_DUNGEON or config.floor):
            context = None  # Select and verify the requested dungeon before going through the default entry.
        handle = app.task(spec.name, traced_handler(handler), context=context, timeout=config.timeout_ms,
                          navigation_timeout=config.wait_timeout_ms, navigation_max_steps=200, retries=0)
        result[spec.key] = (handle, handler)
    return result
