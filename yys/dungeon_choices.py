"""Supported choices for individual dungeon challenges."""

SOUGENBI_FORMATIONS = ('贪之阵', '嗔之阵', '痴之阵')
SOLO_CURRENT_PAGE = '当前挑战页'
OROCHI_STAGE_ROWS = {
    **{f'第{number}层': f'{digit}层' for number, digit in enumerate('壹贰叁肆伍陆柒捌玖拾', 1)},
    '悲鸣': '悲鸣',
    '神罚': '神罚',
    '虚无': '虚无',
}
_SEA_AND_SUN_COSTS = {'永生之海': (18, 24, 30, 30), '日轮之陨': (6, 9, 12)}
SOLO_SEA_AND_SUN_STAGES = {
    f'{name}{number}层': (name, f'{digit}层')
    for name, costs in _SEA_AND_SUN_COSTS.items()
    for number, digit in enumerate('壹贰叁肆'[:len(costs)], 1)
}
SOLO_SEA_AND_SUN_STAMINA = {
    f'{name}{number}层': cost
    for name, costs in _SEA_AND_SUN_COSTS.items()
    for number, cost in enumerate(costs, 1)
}
SOLO_SOUL_STAGES = (SOLO_CURRENT_PAGE, *OROCHI_STAGE_ROWS, *SOLO_SEA_AND_SUN_STAGES)
TEAM_SOUL_DUNGEONS = {'魂十': '拾层', '魂土': '悲鸣', '魂王': '神罚', '虚无': '虚无'}
TEAM_WAIT_SECONDS = (15, 30, 60, 90, 120)
AWAKENING_KIRINS = ('火麒麟', '风麒麟', '水麒麟', '雷麒麟')
TEAM_EXTRA_DUNGEONS = {
    **{f'永生之海{i}层': ('永生之海', '', i) for i in range(1, 5)},
    '日轮之陨3层': ('日轮之陨', '', 3),
    **{f'觉醒·{kirin}{i}层': ('觉醒', kirin, i) for kirin in AWAKENING_KIRINS for i in range(1, 11)},
}
TEAM_DUNGEONS = {**TEAM_SOUL_DUNGEONS, **{name: name for name in TEAM_EXTRA_DUNGEONS}}
AWAKENING_CURRENT_FLOOR = 0
AWAKENING_MAX_FLOOR = 10
SPIRIT_BOSSES = ('暗神龙', '暗白藏主', '暗黑豹', '暗孔雀')
SPIRIT_CURRENT_FLOOR = 0
SPIRIT_MAX_FLOOR = 3
DIGUI_MAX_LEVEL = 60
DIGUI_HOT_RANKS = tuple(range(6))
BOUNTY_MODES = {
    'fight': '领奖并挑战勾玉悬赏',
    'claim_only': '仅领取奖励',
    'fight_owned': '领奖并挑战已接委托',
}
BOUNTY_ROUTES = {'auto': '自动选择', 'fragment': '仅式神碎片', 'secret': '仅秘闻挑战',
                 'exploration': '仅探索章节', 'soul': '仅御魂副本', 'awakening': '仅觉醒副本', 'all_routes': '所有路线'}
SECRET_AUTO_DUNGEON = '按游戏选择'
SECRET_CURRENT_RACE = '本期竞速'
SECRET_CURRENT_BAIZHAN = '本期百战'
SECRET_FLOOR_PREFIXES = '壹贰叁肆伍陆柒捌玖拾'
SECRET_DUNGEONS = (
    '棺中奇梦', '花赠我心人', '汪道伏魔', '蚀樱之羽', '溯问鲤踪', '且试新妆', '幽幡引魄',
    '蚕食之蛊', '溃鸦泣咒', '流萤之夏', '拾花旧忆', '盛宴终刻', '逐路之争', '烽火寄情', '骁武浪升',
    '夜雪无声', '山巅之禁', '浪客远道', '安梦奇缘', '呱士无双', '征服世界', '雪之回忆', '道成夙怨',
    '黄泉彼岸', '狐生百魅', '鲜血之月', '青灯百物语',
    '海怪的温柔', '意志的觉醒', '夏之风物诗', '伞剑的守护', '暴风之巅', '荒川之怒', '雨女的等候',
    '河畔童谣', '妖刀之秘籍', '红叶的羁绊',
)
SECRET_CHOICES = (SECRET_AUTO_DUNGEON, SECRET_CURRENT_RACE, SECRET_CURRENT_BAIZHAN, *SECRET_DUNGEONS)
QILING_HEIAN_TARGETS = ('镇墓兽', '火灵', '茨球', '小黑')
QILING_TARGETS = (*QILING_HEIAN_TARGETS, '针女', '薙魂', '月魔兔', '狐火')
QILING_TARGET_POLICIES = {'search': '未出现时探查', 'existing_only': '仅结契已有目标'}
QILING_MAX_SEARCH_ATTACKS = 999_999
INVESTIGATION_MODES = {'current': '按游戏选择', 'normal': '普通', 'fivefold': '五倍'}
INVESTIGATION_NO_TARGET = 'none'
INVESTIGATION_STOP_TARGETS = (INVESTIGATION_NO_TARGET, *QILING_TARGETS)
HERO_EXPERIENCE_MODES = {'normal': '普通', 'fivefold': '五倍（每场 5 勾玉）', 'current': '按游戏选择'}
HERO_SKILL_STAGE_LIMITS = tuple(range(100))
DARK_DOMAINS = ('孔雀', '白藏主', '神龙', '黑豹')
DARK_ORDERS = {
    'per_domain_forward': '逐区域 · 精英优先',
    'per_domain_reverse': '逐区域 · 首领优先',
    'type_forward': '逐类型 · 精英优先',
    'type_reverse': '逐类型 · 首领优先',
}
DARK_BATTLE_SECONDS = (1, 180)
HYAKKI_GHOST_POSITIONS = {'random': '随机鬼王', 'left': '左侧鬼王', 'center': '中间鬼王', 'right': '右侧鬼王'}
HYAKKI_BEAN_COUNTS = tuple(range(11))
HYAKKI_THROW_INTERVALS_MS = (0, 1000, 1500, 2500)
HYAKKI_MAX_TICKET_RESERVE = 999_999
GENJI_EVENT_TITLE = '源氏秘造挑战'
GENJI_BOSS_SLOTS = (1, 2, 3)
SIX_PATHS_DEFAULT_LOW_RATING_LIMIT = 3
SIX_PATHS_LOW_RATING_LIMITS = tuple(range(1, 11))

_CHINESE_DIGITS = '一二三四五六七八九'
EXPLORATION_CHAPTER_TITLES = (
    *(f'第{digit}章' for digit in _CHINESE_DIGITS + '十'),
    *(f'第十{digit}章' for digit in _CHINESE_DIGITS),
    '第二十章',
    *(f'第二十{digit}章' for digit in _CHINESE_DIGITS[:8]),
)
EXPLORATION_CHAPTERS = tuple(range(1, len(EXPLORATION_CHAPTER_TITLES) + 1))
CHAPTER_TITLE_PATTERN = r'^第[一二三四五六七八九十]{1,3}章[!！]?$'
EXPLORATION_GAME_DIFFICULTY = 'current'
EXPLORATION_DIFFICULTIES = {EXPLORATION_GAME_DIFFICULTY: '按游戏选择', 'normal': '普通', 'hard': '困难'}
EXPLORATION_FODDER_LIMIT = 50
EXPLORATION_FODDER_MODES = {
    'off': '固定阵容',
    'saved': '沿用游戏候补名单',
    'n': '补充 N 卡候补',
    'material': '补充素材候补',
}
