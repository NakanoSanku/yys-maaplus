"""Per-run and per-device task form metadata."""

from .dungeon_choices import (
    AWAKENING_CURRENT_FLOOR, AWAKENING_KIRINS, AWAKENING_MAX_FLOOR, BOUNTY_MODES, BOUNTY_ROUTES,
    DARK_BATTLE_SECONDS, DARK_DOMAINS, DARK_ORDERS, DIGUI_HOT_RANKS, DIGUI_MAX_LEVEL,
    EXPLORATION_CHAPTERS, EXPLORATION_DIFFICULTIES, EXPLORATION_FODDER_LIMIT, EXPLORATION_FODDER_MODES,
    HERO_EXPERIENCE_MODES, HERO_SKILL_STAGE_LIMITS, HYAKKI_BEAN_COUNTS, HYAKKI_GHOST_POSITIONS,
    HYAKKI_MAX_TICKET_RESERVE, HYAKKI_THROW_INTERVALS_MS, INVESTIGATION_MODES, INVESTIGATION_NO_TARGET,
    INVESTIGATION_STOP_TARGETS, OROCHI_STAGE_ROWS, QILING_TARGETS, QILING_MAX_SEARCH_ATTACKS,
    QILING_TARGET_POLICIES, SECRET_CHOICES, SECRET_FLOOR_PREFIXES, SIX_PATHS_LOW_RATING_LIMITS,
    SOLO_SOUL_STAGES, SOUGENBI_FORMATIONS, SPIRIT_BOSSES, SPIRIT_CURRENT_FLOOR, SPIRIT_MAX_FLOOR,
    TEAM_DUNGEONS, TEAM_WAIT_SECONDS,
)
from .settings import (
    FOSTER_MAX_PAGES, FOSTER_SEARCH_SCOPES, FOSTER_STRATEGIES, GUILD_MAX_SCROLLS,
    MAIL_CONFIRM_WAIT_SECONDS, MAX_PAGE_TITLE_LENGTH, MAX_ROSTER_GROUP_LENGTH, PERSONAL_STRATEGIES,
    RAID_MAX_ATTACKS, ROSTER_READ_MODES, SHARE_FEEDBACK_WAIT_SECONDS, SOLO_START_WAIT_SECONDS, YOKAI_TARGETS,
)
from .settings.daily import OTHERWORLD_DAILY_MAX, OTHERWORLD_RESERVE_MAX
from .shop_choices import ALL_SHOP_PRODUCTS, WEEKLY_SHOP_PRODUCT_GROUPS, WEEKLY_SHOP_PRODUCT_LABELS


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
    'otherworld_demon': {
        'max_daily_challenges': {'label': '每日挑战上限', 'kind': 'number', 'min_value': 1,
                                 'max_value': OTHERWORLD_DAILY_MAX, 'unit': '次'},
        'stamina_reserve': {'label': '保留体力', 'kind': 'number', 'min_value': 0,
                            'max_value': OTHERWORLD_RESERVE_MAX, 'unit': '点'},
        'ticket_reserve': {'label': '保留门票', 'kind': 'number', 'min_value': 0,
                           'max_value': OTHERWORLD_RESERVE_MAX, 'unit': '张',
                           'description': '设为正数时，须能在玩法界面核对门票余额才会出战。'},
        'lock_team': {'label': '开战前锁定阵容', 'values': (True, False),
                      'value_labels': {'true': '主动锁定并核对', 'false': '沿用当前阵容状态'}},
    },
    'true_orochi': {'mode': {'label': '挑战人数', 'values': ('solo', 'duo'),
                             'value_labels': {'solo': '单人', 'duo': '双人'}}},
    'yokai_seal': {
        'target': {'label': '目标副本', 'values': YOKAI_TARGETS},
        'match_mode': {'label': '加入方式', 'values': ('match', 'join'),
                       'value_labels': {'match': '匹配', 'join': '加入目标队伍'}},
    },
    'six_paths_realms': {'realm': {'label': '六道副本', 'values': ('香行域', '净佛刹', '错季森')}},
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
            'label': '自动建房关卡', 'values': tuple(TEAM_DUNGEONS), 'value_labels': TEAM_DUNGEONS,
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
        'monster_filter': {'label': '探索目标', 'values': ('all', 'exp_only', 'exp_then_all'),
                           'value_labels': {'all': '全部', 'exp_only': '仅经验怪', 'exp_then_all': '优先经验怪'}},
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
        'ticket_trigger_threshold': {
            'label': '清票阈值', 'values': tuple(range(24, 31)),
            'value_labels': {str(count): f'{count} 张' for count in range(24, 31)},
            'visible_when': {'field': 'stop_when_tickets_full', 'one_of': (True,)},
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
        'floor': {'label': '秘闻层数', 'values': tuple(range(len(SECRET_FLOOR_PREFIXES) + 2)),
                  'value_labels': {'0': '每周逐层挑战，其他副本沿用当前层', '11': '番外'}},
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
        'target': {'label': '契灵目标（单人）', 'values': QILING_TARGETS,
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
                             **{target: f'发现{target}即停' for target in QILING_TARGETS}},
            'description': '开打前和每场结算后查看地图。发现指定契灵或达到目标胜场时结束。',
        },
        'start_wait_seconds': {
            **DUNGEON_START_WAIT_OPTION,
            'description': '指定秒数后每场只提交一次探查。出现提醒时，确认后重新计时。',
        },
    },
    'duel': {
        'target_score': {'label': '目标积分', 'kind': 'number', 'min_value': 0, 'max_value': 9999},
        'stop_on_honor_full': {'label': '本周荣誉满即停', 'values': (False, True)},
        'max_loss_streak': {'label': '连败上限', 'kind': 'number', 'min_value': 0, 'max_value': 100},
        'mode': {'label': '斗技模式', 'values': ('auto_battle', 'quick_retreat'),
                 'value_labels': {'auto_battle': '正常战斗', 'quick_retreat': '入战后速退'}},
        'start_wait_seconds': {
        'label': '匹配确认时限', 'values': SOLO_START_WAIT_SECONDS,
        'value_labels': {'0': '沿用任务重试策略',
                         **{str(seconds): f'匹配等待 {seconds} 秒' for seconds in SOLO_START_WAIT_SECONDS if seconds}},
        'description': '指定时限后，每局只提交一次匹配，等待匹配成功、备战、战斗或结算画面。',
    }},
    'hyakki': {
        'flying_buffs': {'label': '优先点击飞行加成', 'values': (False, True)},
        'dynamic_beans': {'label': '动态调整投豆数量', 'values': (False, True)},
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
    'otherworld_demon': {'enabled': {'label': '启用彼世逢魔', 'values': (False, True)},
                        **TASK_CHALLENGE_OPTIONS['otherworld_demon']},
    'event_tower': {
        'enabled': {'label': '启用爬塔', 'values': (False, True)},
        **{name: {'label': label, 'kind': 'number', 'min_value': 0, 'max_value': 999}
           for name, label in (('ticket_budget', '门票场数'), ('stamina_budget', '体力场数'), ('boss_budget', '首领场数'))},
    },
    'true_orochi': {'enabled': {'label': '启用真蛇', 'values': (False, True)},
                    'mode': {'label': '挑战人数', 'values': ('solo', 'duo'), 'value_labels': {'solo': '单人', 'duo': '双人'}}},
    'yokai_seal': {'enabled': {'label': '启用妖气封印', 'values': (False, True)},
                   'target': {'label': '副本类别', 'values': ('妖气封印', '经验妖怪', '金币妖怪', '年兽', '石距')},
                   'match_mode': {'label': '进入方式', 'values': ('match', 'join'), 'value_labels': {'match': '自动匹配', 'join': '加入队伍'}}},
    'six_paths_realms': {'enabled': {'label': '启用六道进阶', 'values': (False, True)},
                         'realm': {'label': '六道副本', 'values': ('香行域', '净佛刹', '错季森')}, **SIX_PATHS_OPTIONS},
    'barrier_synth': {'enabled': {'label': '启用结界卡合成', 'values': (False, True)},
                      'strategy': {'label': '合成材料策略', 'values': ('high_taiyin','three_low_mutants'),
                                   'value_labels': {'high_taiyin':'高星太阴加低星材料','three_low_mutants':'三张低星变异卡'}},
                      'max_batches': {'label': '每日合成上限', 'kind': 'number', 'min_value': 1, 'max_value': 100}},
    'bet': {'enabled': {'label': '启用对弈竞猜', 'values': (False, True)},
            'side': {'label': '应援阵营', 'values': ('left', 'right'), 'value_labels': {'left': '左方', 'right': '右方'}},
            'stake': {'label': '单场金币', 'kind': 'number', 'min_value': 1, 'max_value': 300000}},
    **{key: {
        'enabled': {'label': '启用活动', 'values': (False, True)},
        **ACTIVITY_TITLE_OPTIONS,
        **TASK_CHALLENGE_OPTIONS[key],
    } for key in ('ultra', 'dojo', 'lbs', 'monthly')},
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
