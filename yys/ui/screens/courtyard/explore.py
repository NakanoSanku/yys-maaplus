"""探索主界面。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'explore'
SCREEN_NAME = '探索主界面'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/explore/expected.json',)


class ExploreUI(UI):
    一键每日_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(217, 5, 300, 82), threshold=[0.8])
    一键每日_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(0, 0, 180, 90), threshold=[0.8])
    御魂入口 = JTemplateMatch(template=['副本/业原火/御魂入口.png'], roi=(20, 615, 1131, 99), threshold=[0.8])
    六道椒图_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(217, 5, 300, 82), threshold=[0.8])
    六道之门入口 = JTemplateMatch(template=['六道觉/六道之门入口.png'], roi=(31, 603, 1153, 110), threshold=[0.8])
    六道觉_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(408, 44, 34, 27), threshold=[0.8])
    副本组队_结界突破 = JTemplateMatch(template=['副本/副本组队/结界突破.png'], roi=(12, 593, 1261, 123), threshold=[0.8])
    加成管理_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(171, 2, 541, 106), threshold=[0.8])
    商店购买_返回庭院 = JCustomRecognition(roi=(0, 0, 180, 90), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['公用/返回庭院.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    地鬼入口 = JTemplateMatch(template=['副本/地域鬼王/地鬼入口.png'], roi=(35, 609, 1123, 101), threshold=[0.8])
    地域鬼王_返回庭院 = JTemplateMatch(template=['副本/地域鬼王/返回庭院.png'], roi=(21, 1, 175, 91), threshold=[0.6])
    契灵_契灵之境入口 = JTemplateMatch(template=['副本/契灵/契灵之境入口.png'], roi=(38, 602, 1153, 112), threshold=[0.8])
    契灵_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(217, 5, 300, 82), threshold=[0.8])
    寄养_返回庭院 = JTemplateMatch(template=['阴阳寮/寄养/返回庭院.png'], roi=(6, 0, 225, 121), threshold=[0.7])
    探索界面 = JTemplateMatch(template=['探索/探索界面.png'], roi=(975, 586, 214, 46), threshold=[0.8])
    探索界面加成 = JTemplateMatch(template=['阴阳寮/寄养/探索界面加成.png'], roi=(385, 3, 125, 84), threshold=[0.8])
    探索按钮 = JTemplateMatch(template=['探索/探索按钮.png'], roi=(819, 397, 441, 318), threshold=[0.8])
    寄养_结界突破 = JTemplateMatch(template=['突破/结界突破.png'], roi=(12, 593, 1261, 123), threshold=[0.8])
    御灵入口 = JTemplateMatch(template=['副本/御灵/御灵入口.png'], roi=(19, 614, 1146, 103), threshold=[0.8])
    悬赏封印_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(0, 0, 280, 100), threshold=[0.85])
    悬赏封印_结界突破 = JTemplateMatch(template=['突破/结界突破.png'], roi=(12, 593, 1261, 123), threshold=[0.85])
    探查_契灵之境入口 = JTemplateMatch(template=['副本/契灵/契灵之境入口.png'], roi=(38, 602, 1153, 112), threshold=[0.8])
    探查_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(217, 5, 300, 82), threshold=[0.8])
    第二十八章 = JTemplateMatch(template=['探索/第二十八章.png'], roi=(1065, 455, 113, 33), threshold=[0.9])
    第一章 = JTemplateMatch(template=['探索/第一章.png'], roi=(1050, 204, 218, 354), threshold=[0.95])
    玩法界面 = JTemplateMatch(template=['探索/玩法界面.png'], roi=(1059, 212, 202, 336), threshold=[0.9])
    宝箱 = JCustomRecognition(roi=(138, 95, 920, 510), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e3944a', 'points': [[35, 15, '#4d0405'], [31, 12, '#ac3017'], [10, 19, '#e3a427'], [35, 8, '#4c0305'], [31, 10, '#b03117'], [2, 11, '#ae2b19'], [11, 23, '#d28c1e'], [39, 21, '#4d0405'], [38, 1, '#891d10']], 'tolerance': 15})
    探索界面宝箱 = JCustomRecognition(roi=(6, 504, 470, 127), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e36450', 'points': [[19, 17, '#9e2216'], [20, 12, '#b23419'], [25, 0, '#d08a39'], [24, 25, '#c98b12'], [29, 3, '#4f0707'], [18, 11, '#b23519'], [9, 17, '#f4d855'], [11, 0, '#e75517'], [13, 23, '#951c16']], 'tolerance': 15})
    突破界面 = JTemplateMatch(template=['突破/结界突破标识.png'], roi=(513, 54, 257, 91), threshold=[0.7])
    探索_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(15, 3, 242, 90), threshold=[0.7])
    探索_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(217, 5, 300, 82), threshold=[0.8])
    探索_妖气封印 = JTemplateMatch(template=['探索/妖气封印.png'], roi=(49, 404, 105, 79), threshold=[0.8])
    探索_结界突破 = JTemplateMatch(template=['突破/结界突破.png'], roi=(12, 593, 1261, 123), threshold=[0.8])
    每周商店_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(0, 0, 180, 90), threshold=[0.8])
    活动二_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(0, 0, 280, 100), threshold=[0.85])
    清理御魂_结界突破 = JTemplateMatch(template=['突破/结界突破.png'], roi=(38, 601, 1078, 113), threshold=[0.8])
    秘闻副本入口 = JTemplateMatch(template=['副本/秘闻副本/秘闻副本入口.png'], roi=(26, 612, 1120, 102), threshold=[0.7])
    英杰技能本_英杰试炼入口 = JTemplateMatch(template=['副本/英杰试炼/英杰试炼入口.png'], roi=(13, 610, 1134, 102), threshold=[0.8])
    英杰经验本_英杰试炼入口 = JTemplateMatch(template=['副本/英杰试炼/英杰试炼入口.png'], roi=(13, 610, 1134, 102), threshold=[0.8])
    觉醒入口 = JTemplateMatch(template=['副本/觉醒副本/觉醒入口.png'], roi=(14, 608, 1210, 111), threshold=[0.8])
    进入突破界面_结界突破 = JTemplateMatch(template=['突破/结界突破.png'], roi=(12, 593, 1261, 123), threshold=[0.8])
    进入突破界面_妖气封印 = JTemplateMatch(template=['探索/妖气封印.png'], roi=(49, 404, 105, 79), threshold=[0.8])
    进入突破界面_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(15, 3, 242, 90), threshold=[0.7])
    进入突破界面_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(217, 5, 300, 82), threshold=[0.8])

LOCATORS = ExploreUI.locators()

LEGACY = {('一键每日', '探索主界面加成'): '一键每日_探索主界面加成',
 ('一键每日', '返回庭院'): '一键每日_返回庭院',
 ('业原火', '御魂入口'): '御魂入口',
 ('六道椒图', '探索主界面加成'): '六道椒图_探索主界面加成',
 ('六道觉', '六道之门入口'): '六道之门入口',
 ('六道觉', '探索主界面加成'): '六道觉_探索主界面加成',
 ('副本组队', '结界突破'): '副本组队_结界突破',
 ('加成管理', '探索主界面加成'): '加成管理_探索主界面加成',
 ('商店购买', '返回庭院'): '商店购买_返回庭院',
 ('地域鬼王', '地鬼入口'): '地鬼入口',
 ('地域鬼王', '返回庭院'): '地域鬼王_返回庭院',
 ('契灵', '契灵之境入口'): '契灵_契灵之境入口',
 ('契灵', '探索主界面加成'): '契灵_探索主界面加成',
 ('寄养', '探索按钮'): '探索按钮',
 ('寄养', '探索界面'): '探索界面',
 ('寄养', '探索界面加成'): '探索界面加成',
 ('寄养', '结界突破'): '寄养_结界突破',
 ('寄养', '返回庭院'): '寄养_返回庭院',
 ('御灵', '御灵入口'): '御灵入口',
 ('悬赏封印', '结界突破'): '悬赏封印_结界突破',
 ('悬赏封印', '返回庭院'): '悬赏封印_返回庭院',
 ('探查', '契灵之境入口'): '探查_契灵之境入口',
 ('探查', '探索主界面加成'): '探查_探索主界面加成',
 ('探索', '妖气封印'): '探索_妖气封印',
 ('探索', '宝箱'): '宝箱',
 ('探索', '探索主界面加成'): '探索_探索主界面加成',
 ('探索', '探索界面宝箱'): '探索界面宝箱',
 ('探索', '玩法界面'): '玩法界面',
 ('探索', '突破界面'): '突破界面',
 ('探索', '第一章'): '第一章',
 ('探索', '第二十八章'): '第二十八章',
 ('探索', '结界突破'): '探索_结界突破',
 ('探索', '返回庭院'): '探索_返回庭院',
 ('每周商店', '返回庭院'): '每周商店_返回庭院',
 ('活动二', '返回庭院'): '活动二_返回庭院',
 ('清理御魂', '结界突破'): '清理御魂_结界突破',
 ('秘闻副本', '秘闻副本入口'): '秘闻副本入口',
 ('英杰技能本', '英杰试炼入口'): '英杰技能本_英杰试炼入口',
 ('英杰经验本', '英杰试炼入口'): '英杰经验本_英杰试炼入口',
 ('觉醒副本', '觉醒入口'): '觉醒入口',
 ('进入突破界面', '妖气封印'): '进入突破界面_妖气封印',
 ('进入突破界面', '探索主界面加成'): '进入突破界面_探索主界面加成',
 ('进入突破界面', '结界突破'): '进入突破界面_结界突破',
 ('进入突破界面', '返回庭院'): '进入突破界面_返回庭院'}

CLICK_AREAS = {'玩法界面': (1065, 174, 84, 24), '第二十八章': (1078, 464, 168, 76)}

METADATA = {'一键每日_探索主界面加成': {'region': [217, 5, 517, 87], 'template': './img/探索/探索主界面加成.bmp', 'threshold': 0.8},
 '一键每日_返回庭院': {'region': [0, 0, 180, 90], 'template': './img/公用/返回庭院.bmp', 'threshold': 0.8},
 '六道之门入口': {'region': [31, 603, 1184, 713], 'template': './img/六道觉/六道之门入口.bmp', 'threshold': 0.8},
 '六道椒图_探索主界面加成': {'region': [217, 5, 517, 87], 'template': './img/探索/探索主界面加成.bmp', 'threshold': 0.8},
 '六道觉_探索主界面加成': {'region': [408, 44, 442, 71], 'template': './img/探索/探索主界面加成.bmp', 'threshold': 0.8},
 '副本组队_结界突破': {'region': [12, 593, 1273, 716], 'template': './img/副本/副本组队/结界突破.bmp', 'threshold': 0.8},
 '加成管理_探索主界面加成': {'disableGesture': True,
                  'region': [171, 2, 712, 108],
                  'silent': True,
                  'template': './img/探索/探索主界面加成.bmp',
                  'threshold': 0.8},
 '商店购买_返回庭院': {'colorMatchRatio': 0.5,
               'colorSampleCount': 9,
               'colorThreshold': 20,
               'disableGesture': True,
               'isColor': True,
               'region': [0, 0, 180, 90],
               'template': './img/公用/返回庭院.bmp',
               'threshold': 0.8},
 '地域鬼王_返回庭院': {'region': [21, 1, 196, 92], 'template': './img/副本/地域鬼王/返回庭院.bmp', 'threshold': 0.6},
 '地鬼入口': {'region': [35, 609, 1158, 710], 'template': './img/副本/地域鬼王/地鬼入口.bmp', 'threshold': 0.8},
 '契灵_契灵之境入口': {'region': [38, 602, 1191, 714], 'template': './img/副本/契灵/契灵之境入口.bmp', 'threshold': 0.8},
 '契灵_探索主界面加成': {'region': [217, 5, 517, 87], 'template': './img/探索/探索主界面加成.bmp', 'threshold': 0.8},
 '宝箱': {'colorS': [[35, 15, '#4d0405'],
                   [31, 12, '#ac3017'],
                   [10, 19, '#e3a427'],
                   [35, 8, '#4c0305'],
                   [31, 10, '#b03117'],
                   [2, 11, '#ae2b19'],
                   [11, 23, '#d28c1e'],
                   [39, 21, '#4d0405'],
                   [38, 1, '#891d10']],
        'disableGesture': True,
        'firstColor': '#e3944a',
        'region': [138, 95, 1058, 605],
        'template': '宝箱',
        'threshold': 15},
 '寄养_结界突破': {'region': [12, 593, 1273, 716], 'template': './img/突破/结界突破.bmp', 'threshold': 0.8},
 '寄养_返回庭院': {'region': [6, 0, 231, 121], 'template': './img/阴阳寮/寄养/返回庭院.bmp', 'threshold': 0.7},
 '御灵入口': {'disableGesture': True,
          'region': [19, 614, 1165, 717],
          'template': './img/副本/御灵/御灵入口.bmp',
          'threshold': 0.8},
 '御魂入口': {'disableGesture': True,
          'region': [20, 615, 1151, 714],
          'template': './img/副本/业原火/御魂入口.bmp',
          'threshold': 0.8},
 '悬赏封印_结界突破': {'region': [12, 593, 1273, 716], 'template': './img/突破/结界突破.bmp', 'threshold': 0.85},
 '悬赏封印_返回庭院': {'region': [0, 0, 280, 100], 'template': './img/公用/返回庭院.bmp', 'threshold': 0.85},
 '探查_契灵之境入口': {'region': [38, 602, 1191, 714], 'template': './img/副本/契灵/契灵之境入口.bmp', 'threshold': 0.8},
 '探查_探索主界面加成': {'region': [217, 5, 517, 87], 'template': './img/探索/探索主界面加成.bmp', 'threshold': 0.8},
 '探索_妖气封印': {'region': [49, 404, 154, 483], 'template': './img/探索/妖气封印.bmp', 'threshold': 0.8},
 '探索_探索主界面加成': {'region': [217, 5, 517, 87], 'template': './img/探索/探索主界面加成.bmp', 'threshold': 0.8},
 '探索_结界突破': {'region': [12, 593, 1273, 716], 'template': './img/突破/结界突破.bmp', 'threshold': 0.8},
 '探索_返回庭院': {'region': [15, 3, 257, 93], 'template': './img/公用/返回庭院.bmp', 'threshold': 0.7},
 '探索按钮': {'region': [819, 397, 1260, 715], 'template': './img/探索/探索按钮.bmp', 'threshold': 0.8},
 '探索界面': {'region': [975, 586, 1189, 632], 'template': './img/探索/探索界面.bmp', 'threshold': 0.8},
 '探索界面加成': {'region': [385, 3, 510, 87], 'template': './img/阴阳寮/寄养/探索界面加成.bmp', 'threshold': 0.8},
 '探索界面宝箱': {'colorS': [[19, 17, '#9e2216'],
                       [20, 12, '#b23419'],
                       [25, 0, '#d08a39'],
                       [24, 25, '#c98b12'],
                       [29, 3, '#4f0707'],
                       [18, 11, '#b23519'],
                       [9, 17, '#f4d855'],
                       [11, 0, '#e75517'],
                       [13, 23, '#951c16']],
            'disableGesture': True,
            'firstColor': '#e36450',
            'region': [6, 504, 476, 631],
            'template': '探索界面宝箱',
            'threshold': 15},
 '每周商店_返回庭院': {'region': [0, 0, 180, 90], 'template': './img/公用/返回庭院.bmp', 'threshold': 0.8},
 '活动二_返回庭院': {'region': [0, 0, 280, 100], 'template': './img/公用/返回庭院.bmp', 'threshold': 0.85},
 '清理御魂_结界突破': {'region': [38, 601, 1116, 714], 'template': './img/突破/结界突破.bmp', 'threshold': 0.8},
 '玩法界面': {'clickRegion': [1065, 174, 1149, 198],
          'disableGesture': True,
          'region': [1059, 212, 1261, 548],
          'template': './img/探索/玩法界面.bmp',
          'threshold': 0.9},
 '秘闻副本入口': {'disableGesture': True,
            'region': [26, 612, 1146, 714],
            'template': './img/副本/秘闻副本/秘闻副本入口.bmp',
            'threshold': 0.7},
 '突破界面': {'region': [513, 54, 770, 145], 'template': './img/突破/结界突破标识.bmp', 'threshold': 0.7},
 '第一章': {'region': [1050, 204, 1268, 558], 'template': './img/探索/第一章.bmp', 'threshold': 0.95},
 '第二十八章': {'clickRegion': [1078, 464, 1246, 540],
           'disableGesture': True,
           'region': [1065, 455, 1178, 488],
           'template': './img/探索/第二十八章.bmp',
           'threshold': 0.9},
 '英杰技能本_英杰试炼入口': {'disableGesture': True,
                  'region': [13, 610, 1147, 712],
                  'template': './img/副本/英杰试炼/英杰试炼入口.bmp',
                  'threshold': 0.8},
 '英杰经验本_英杰试炼入口': {'disableGesture': True,
                  'region': [13, 610, 1147, 712],
                  'template': './img/副本/英杰试炼/英杰试炼入口.bmp',
                  'threshold': 0.8},
 '觉醒入口': {'disableGesture': True,
          'region': [14, 608, 1224, 719],
          'template': './img/副本/觉醒副本/觉醒入口.bmp',
          'threshold': 0.8},
 '进入突破界面_妖气封印': {'region': [49, 404, 154, 483], 'template': './img/探索/妖气封印.bmp', 'threshold': 0.8},
 '进入突破界面_探索主界面加成': {'region': [217, 5, 517, 87], 'template': './img/探索/探索主界面加成.bmp', 'threshold': 0.8},
 '进入突破界面_结界突破': {'region': [12, 593, 1273, 716], 'template': './img/突破/结界突破.bmp', 'threshold': 0.8},
 '进入突破界面_返回庭院': {'region': [15, 3, 257, 93], 'template': './img/公用/返回庭院.bmp', 'threshold': 0.7}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

from ....dungeon_choices import CHAPTER_TITLE_PATTERN

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class ExploreUI(ExploreUI):
    主线章节列表 = JOCR(roi=(1066, 204, 168, 349), threshold=0.45, expected=[CHAPTER_TITLE_PATTERN])
    explore_back = JTemplateMatch(
        template=['live/explore_back.png'], roi=(0, 0, 80, 80), threshold=[0.9]
    )
    六道快捷入口 = JTemplateMatch(template=['live/six_paths_explore_shortcut.png'],
                         roi=(891, 674, 125, 46), threshold=[0.91])
    御灵地图招牌 = JTemplateMatch(template=['副本/御灵/地图御灵招牌.png'],
                           roi=(340, 174, 476, 302), threshold=[0.91])

setattr(ExploreUI, LEGACY['进入突破界面', '返回庭院'], ExploreUI.explore_back)

LOCATORS = ExploreUI.locators()
CLICK_AREAS['六道快捷入口'] = (926, 633, 56, 48)
