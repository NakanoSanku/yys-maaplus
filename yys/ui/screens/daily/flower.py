"""花合战任务页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'flower'
SCREEN_NAME = '花合战任务页'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ('tests/fixtures/live/flower_task_tab/expected.json',)
REWARDS_TAB_AREA = (1191, 181, 52, 102)
GIFT_REWARD_LABELS = ('御魂养成', '货币', '玩法体力')
GIFT_AMOUNT_PATTERN = r'^(?:[0-9]{1,8}|[0-9]{1,3}(?:,[0-9]{3}){1,2})$'
GIFT_REWARD_PATTERNS = [*(f'^{label}$' for label in GIFT_REWARD_LABELS), GIFT_AMOUNT_PATTERN]


class FlowerUI(UI):
    奖励页签已选 = JCustomRecognition(
        roi=(1196, 192, 2, 2), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#b3c0df', 'tolerance': 18,
            'points': [[42, 0, '#ccd1da'], [24, 25, '#a2a4b7'], [42, 69, '#d5d8d0']],
        },
    )
    等级奖励档位 = JOCR(roi=(605, 175, 457, 39), expected=[r'^\d{1,3}\s*级$'], threshold=.87)
    任务周期页签 = JOCR(roi=(503, 170, 471, 46), expected=['^今日$', '^本周', '^本月'], threshold=.87)
    花合战等级 = JOCR(roi=(571, 107, 88, 55), expected=[r'^\d{1,3}\s*级$'], threshold=.87)
    花合战经验进度 = JOCR(roi=(666, 117, 78, 24), expected=[r'^\d{1,3}\s*[/／]\s*\d{1,3}$'], threshold=.87)
    花札礼盒标题 = JOCR(roi=(377, 112, 522, 57), expected=[r'^[^，。]*花札三选一礼盒(?:\s*[（(][^）)]+[）)])?$'], threshold=.85)
    待选礼盒数量 = JOCR(roi=(697, 514, 208, 52), expected=[r'还剩\s*\d{1,3}\s*个可领取'], threshold=.82)
    左侧礼盒选项 = JOCR(roi=(180, 317, 191, 106), expected=GIFT_REWARD_PATTERNS, threshold=.80)
    遮挡礼盒左侧标签 = JOCR(roi=(226, 374, 99, 42), expected=['^御魂养成$'], threshold=.80, only_rec=True)
    中间礼盒选项 = JOCR(roi=(548, 317, 191, 106), expected=GIFT_REWARD_PATTERNS, threshold=.80)
    右侧礼盒选项 = JOCR(roi=(909, 317, 191, 106), expected=GIFT_REWARD_PATTERNS, threshold=.80)
    任务页签已选 = JCustomRecognition(
        roi=(1196, 325, 2, 2), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#b5c2e1', 'tolerance': 18,
            'points': [[42, 0, '#cdd4e2'], [24, 25, '#5a5478'], [42, 69, '#e2e9d4']],
        },
    )
    今日任务进度栏 = JCustomRecognition(
        roi=(499, 543, 2, 2), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#8787a9', 'tolerance': 16,
            'points': [[7, 2, '#7e81ac'], [33, 6, '#7e80aa'], [6, 30, '#75789b'], [38, 47, '#64638b']],
        },
    )
    全部领取 = JCustomRecognition(roi=(875, 581, 124, 109), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ffd27a', 'points': [[21, 29, '#fdd27e'], [16, 43, '#fbd282'], [49, 30, '#fece7c'], [48, 0, '#fcd37f'], [41, 13, '#5d4b2e'], [9, 35, '#eec777'], [11, 25, '#fdd37e'], [42, 33, '#ffcc7e'], [2, 44, '#fdd17e']], 'tolerance': 15})
    花合战经验图色 = JCustomRecognition(roi=(893, 226, 93, 278), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#704249', 'points': [[10, 9, '#c69d5a'], [0, 14, '#8c494f'], [15, 6, '#c2995b'], [6, 0, '#786921'], [17, 5, '#ddbc84'], [13, 10, '#d9aa69'], [6, 10, '#b58540'], [12, 1, '#ac7b36'], [16, 6, '#faeeb3']], 'tolerance': 15})
    花合战问号 = JCustomRecognition(roi=(73, 166, 141, 126), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#d7b863', 'points': [[-4, 3, '#845b49'], [-2, 3, '#835b49'], [2, 3, '#835b49'], [5, 3, '#85564a'], [11, -5, '#f2d280'], [8, -5, '#ead07c'], [3, -5, '#e7c663'], [1, -4, '#af801e'], [5, -4, '#ebce79']], 'tolerance': 15})
    花合战跳过 = JCustomRecognition(roi=(1076, 21, 198, 79), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#5147bc', 'points': [[39, 18, '#2c3c6b'], [42, 9, '#85898b'], [13, 25, '#2d38d4'], [53, 13, '#1948a4'], [15, 16, '#505252'], [35, 16, '#204aad'], [30, 3, '#2a3045'], [9, 10, '#c9cfcf'], [40, 14, '#e0e5e5'], [22, 18, '#32333d'], [27, 5, '#371e3e']], 'tolerance': 15})

LOCATORS = FlowerUI.locators()

LEGACY = {('一键每日', '全部领取'): '全部领取',
 ('一键每日', '花合战经验图色'): '花合战经验图色',
 ('一键每日', '花合战跳过'): '花合战跳过',
 ('一键每日', '花合战问号'): '花合战问号'}

CLICK_AREAS = {}

METADATA = {'全部领取': {'colorS': [[21, 29, '#fdd27e'],
                     [16, 43, '#fbd282'],
                     [49, 30, '#fece7c'],
                     [48, 0, '#fcd37f'],
                     [41, 13, '#5d4b2e'],
                     [9, 35, '#eec777'],
                     [11, 25, '#fdd37e'],
                     [42, 33, '#ffcc7e'],
                     [2, 44, '#fdd17e']],
          'firstColor': '#ffd27a',
          'region': [875, 581, 999, 690],
          'template': '全部领取',
          'threshold': 15},
 '花合战经验图色': {'colorS': [[10, 9, '#c69d5a'],
                        [0, 14, '#8c494f'],
                        [15, 6, '#c2995b'],
                        [6, 0, '#786921'],
                        [17, 5, '#ddbc84'],
                        [13, 10, '#d9aa69'],
                        [6, 10, '#b58540'],
                        [12, 1, '#ac7b36'],
                        [16, 6, '#faeeb3']],
             'firstColor': '#704249',
             'region': [893, 226, 986, 504],
             'template': '花合战经验图色',
             'threshold': 15},
 '花合战跳过': {'colorS': [[39, 18, '#2c3c6b'],
                      [42, 9, '#85898b'],
                      [13, 25, '#2d38d4'],
                      [53, 13, '#1948a4'],
                      [15, 16, '#505252'],
                      [35, 16, '#204aad'],
                      [30, 3, '#2a3045'],
                      [9, 10, '#c9cfcf'],
                      [40, 14, '#e0e5e5'],
                      [22, 18, '#32333d'],
                      [27, 5, '#371e3e']],
           'firstColor': '#5147bc',
           'region': [1076, 21, 1274, 100],
           'template': '花合战跳过',
           'threshold': 15},
 '花合战问号': {'colorS': [[-4, 3, '#845b49'],
                      [-2, 3, '#835b49'],
                      [2, 3, '#835b49'],
                      [5, 3, '#85564a'],
                      [11, -5, '#f2d280'],
                      [8, -5, '#ead07c'],
                      [3, -5, '#e7c663'],
                      [1, -4, '#af801e'],
                      [5, -4, '#ebce79']],
           'firstColor': '#d7b863',
           'region': [73, 166, 214, 292],
           'template': '花合战问号',
           'threshold': 15}}

SETTLEMENTS = {}

DATA = {('一键每日', '花合战任务页签区域'): [1194, 309, 1239, 415],
 ('一键每日', '花合战皮肤展示点击区域'): [1076, 21, 1274, 100],
 ('一键每日', '花合战返回区域'): [27, 22, 70, 56]}

# BEGIN SCREEN CUSTOMIZATIONS
