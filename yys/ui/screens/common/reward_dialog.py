"""获得奖励弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'reward_dialog'
SCREEN_NAME = '获得奖励弹窗'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()


class RewardDialogUI(UI):
    一键每日_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(337, 47, 595, 654), threshold=[0.8])
    六道觉_获得奖励 = JTemplateMatch(template=['六道觉/获得奖励.png'], roi=(632, 639, 114, 64), threshold=[0.8])
    商店购买_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(337, 47, 595, 654), threshold=[0.8])
    地域鬼王_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(605, 230, 130, 62), threshold=[0.8])
    寄养_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(510, 191, 268, 305), threshold=[0.8])
    领取成功界面 = JCustomRecognition(roi=(230, 6, 372, 106), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#893922', 'points': [[133, 35, '#dfb846'], [48, 27, '#8a3820'], [163, 22, '#fee885'], [37, 12, '#cea064'], [155, 1, '#903e25'], [53, 23, '#ffe88d'], [5, 37, '#c59763'], [113, 18, '#e8c883'], [159, 2, '#8e3f25']], 'tolerance': 15})
    悬赏封印_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(605, 230, 130, 62), threshold=[0.8])
    每周商店_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(605, 230, 130, 62), threshold=[0.8])
    购买成功 = JTemplateMatch(template=['一键每日/每周商店/购买成功.png'], roi=(330, 14, 717, 342), threshold=[0.8])
    奉纳奖励 = JTemplateMatch(template=['奉纳御魂/奉纳奖励.png'], roi=(327, 88, 632, 581), threshold=[0.8])
    狭间暗域_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(510, 191, 268, 305), threshold=[0.8])
    秘闻副本_获得奖励 = JTemplateMatch(template=['副本/秘闻副本/获得奖励.png'], roi=(227, 107, 824, 465), threshold=[0.8])
    imageTemplates_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    colorPatterns_获得奖励通用图色 = JCustomRecognition(roi=(336, 225, 78, 62), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#483728', 'points': [[10, 17, '#bda992'], [9, 10, '#9a8067'], [4, 0, '#a78d55'], [23, 6, '#3d2c22'], [2, 7, '#594130'], [26, 5, '#402d23'], [16, 6, '#3d2c22'], [24, 10, '#9a826b'], [17, 0, '#573d2c'], [21, 14, '#b6a28b'], [22, 17, '#beaa93']], 'tolerance': 15})
    colorPatterns_活动获得奖励 = JCustomRecognition(roi=(65, 87, 1171, 278), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#d2bb74', 'points': [[11, 15, '#947643'], [22, 14, '#6f401c'], [5, 0, '#1b110a'], [11, 11, '#a5894e'], [4, 16, '#23180f'], [1, 16, '#302318'], [7, 3, '#2d2216'], [0, 11, '#201a0b'], [1, 4, '#774416'], [23, 21, '#37281c'], [17, 7, '#ba9e5c']], 'tolerance': 15})
    settlements_宝箱奖励 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(478, 540, 126, 111), threshold=[0.8])
    settlements_获得奖励通用图色 = JCustomRecognition(roi=(699, 152, 118, 101), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#483728', 'points': [[10, 17, '#bda992'], [9, 10, '#9a8067'], [4, 0, '#a78d55'], [23, 6, '#3d2c22'], [2, 7, '#594130'], [26, 5, '#402d23'], [16, 6, '#3d2c22'], [24, 10, '#9a826b'], [17, 0, '#573d2c'], [21, 14, '#b6a28b'], [22, 17, '#beaa93']], 'tolerance': 15})
    settlements_活动获得奖励 = JCustomRecognition(roi=(699, 152, 118, 101), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#d2bb74', 'points': [[11, 15, '#947643'], [22, 14, '#6f401c'], [5, 0, '#1b110a'], [11, 11, '#a5894e'], [4, 16, '#23180f'], [1, 16, '#302318'], [7, 3, '#2d2216'], [0, 11, '#201a0b'], [1, 4, '#774416'], [23, 21, '#37281c'], [17, 7, '#ba9e5c']], 'tolerance': 15})
    settlements_jiangli = JTemplateMatch(template=['结算/获得奖励.png'], roi=(605, 230, 130, 62), threshold=[0.8])
    领取邮箱_获得奖励 = JTemplateMatch(template=['结算/获得奖励.png'], roi=(337, 47, 595, 654), threshold=[0.8])

LOCATORS = RewardDialogUI.locators()

LEGACY = {('一键每日', '获得奖励'): '一键每日_获得奖励',
 ('六道觉', '获得奖励'): '六道觉_获得奖励',
 ('商店购买', '获得奖励'): '商店购买_获得奖励',
 ('地域鬼王', '获得奖励'): '地域鬼王_获得奖励',
 ('寄养', '获得奖励'): '寄养_获得奖励',
 ('庭院事务', '领取成功界面'): '领取成功界面',
 ('悬赏封印', '获得奖励'): '悬赏封印_获得奖励',
 ('每周商店', '获得奖励'): '每周商店_获得奖励',
 ('每周商店', '购买成功'): '购买成功',
 ('清理御魂', '奉纳奖励'): '奉纳奖励',
 ('狭间暗域', '获得奖励'): '狭间暗域_获得奖励',
 ('秘闻副本', '获得奖励'): '秘闻副本_获得奖励',
 ('结算', 'colorPatterns/活动获得奖励'): 'colorPatterns_活动获得奖励',
 ('结算', 'colorPatterns/获得奖励通用图色'): 'colorPatterns_获得奖励通用图色',
 ('结算', 'imageTemplates/获得奖励'): 'imageTemplates_获得奖励',
 ('结算', 'settlements/jiangli'): 'settlements_jiangli',
 ('结算', 'settlements/宝箱奖励'): 'settlements_宝箱奖励',
 ('结算', 'settlements/活动获得奖励'): 'settlements_活动获得奖励',
 ('结算', 'settlements/获得奖励通用图色'): 'settlements_获得奖励通用图色',
 ('领取邮箱', '获得奖励'): '领取邮箱_获得奖励'}

CLICK_AREAS = {'一键每日_获得奖励': (257, 643, 710, 57),
 '商店购买_获得奖励': (1040, 158, 109, 406),
 '地域鬼王_获得奖励': (902, 240, 288, 225),
 '奉纳奖励': (601, 501, 480, 195),
 '寄养_获得奖励': (1008, 213, 230, 348),
 '悬赏封印_获得奖励': (257, 643, 710, 57),
 '每周商店_获得奖励': (1046, 106, 106, 338),
 '狭间暗域_获得奖励': (1008, 213, 230, 348),
 '秘闻副本_获得奖励': (398, 587, 207, 102),
 '购买成功': (1046, 106, 106, 338),
 '领取成功界面': (1167, 241, 97, 303),
 '领取邮箱_获得奖励': (257, 643, 710, 57)}

METADATA = {'colorPatterns_活动获得奖励': {'colorS': [[11, 15, '#947643'],
                                     [22, 14, '#6f401c'],
                                     [5, 0, '#1b110a'],
                                     [11, 11, '#a5894e'],
                                     [4, 16, '#23180f'],
                                     [1, 16, '#302318'],
                                     [7, 3, '#2d2216'],
                                     [0, 11, '#201a0b'],
                                     [1, 4, '#774416'],
                                     [23, 21, '#37281c'],
                                     [17, 7, '#ba9e5c']],
                          'firstColor': '#d2bb74',
                          'region': [65, 87, 1236, 365],
                          'threshold': 15},
 'colorPatterns_获得奖励通用图色': {'colorS': [[10, 17, '#bda992'],
                                       [9, 10, '#9a8067'],
                                       [4, 0, '#a78d55'],
                                       [23, 6, '#3d2c22'],
                                       [2, 7, '#594130'],
                                       [26, 5, '#402d23'],
                                       [16, 6, '#3d2c22'],
                                       [24, 10, '#9a826b'],
                                       [17, 0, '#573d2c'],
                                       [21, 14, '#b6a28b'],
                                       [22, 17, '#beaa93']],
                            'firstColor': '#483728',
                            'region': [336, 225, 414, 287],
                            'threshold': 15},
 'imageTemplates_获得奖励': {'template': './img/结算/获得奖励.bmp'},
 'settlements_jiangli': {'region': [605, 230, 735, 292], 'template': './img/结算/获得奖励.bmp', 'threshold': 0.8},
 'settlements_宝箱奖励': {'region': [478, 540, 604, 651], 'template': './img/结算/通用达摩奖励.bmp', 'threshold': 0.8},
 'settlements_活动获得奖励': {'colorS': [[11, 15, '#947643'],
                                   [22, 14, '#6f401c'],
                                   [5, 0, '#1b110a'],
                                   [11, 11, '#a5894e'],
                                   [4, 16, '#23180f'],
                                   [1, 16, '#302318'],
                                   [7, 3, '#2d2216'],
                                   [0, 11, '#201a0b'],
                                   [1, 4, '#774416'],
                                   [23, 21, '#37281c'],
                                   [17, 7, '#ba9e5c']],
                        'firstColor': '#d2bb74',
                        'region': [699, 152, 817, 253],
                        'threshold': 15},
 'settlements_获得奖励通用图色': {'colorS': [[10, 17, '#bda992'],
                                     [9, 10, '#9a8067'],
                                     [4, 0, '#a78d55'],
                                     [23, 6, '#3d2c22'],
                                     [2, 7, '#594130'],
                                     [26, 5, '#402d23'],
                                     [16, 6, '#3d2c22'],
                                     [24, 10, '#9a826b'],
                                     [17, 0, '#573d2c'],
                                     [21, 14, '#b6a28b'],
                                     [22, 17, '#beaa93']],
                          'firstColor': '#483728',
                          'region': [699, 152, 817, 253],
                          'threshold': 15},
 '一键每日_获得奖励': {'clickRegion': [257, 643, 967, 700],
               'region': [337, 47, 932, 701],
               'template': './img/结算/获得奖励.bmp',
               'threshold': 0.8},
 '六道觉_获得奖励': {'region': [632, 639, 746, 703], 'template': './img/六道觉/获得奖励.bmp', 'threshold': 0.8},
 '商店购买_获得奖励': {'clickRegion': [1040, 158, 1149, 564],
               'region': [337, 47, 932, 701],
               'template': './img/结算/获得奖励.bmp',
               'threshold': 0.8},
 '地域鬼王_获得奖励': {'clickRegion': [902, 240, 1190, 465],
               'disableGesture': True,
               'region': [605, 230, 735, 292],
               'template': './img/结算/获得奖励.bmp',
               'threshold': 0.8},
 '奉纳奖励': {'clickRegion': [601, 501, 1081, 696],
          'region': [327, 88, 959, 669],
          'template': './img/奉纳御魂/奉纳奖励.bmp',
          'threshold': 0.8},
 '寄养_获得奖励': {'clickRegion': [1008, 213, 1238, 561],
             'region': [510, 191, 778, 496],
             'template': './img/结算/获得奖励.bmp',
             'threshold': 0.8},
 '悬赏封印_获得奖励': {'clickRegion': [257, 643, 967, 700],
               'region': [605, 230, 735, 292],
               'template': './img/结算/获得奖励.bmp',
               'threshold': 0.8},
 '每周商店_获得奖励': {'clickRegion': [1046, 106, 1152, 444],
               'region': [605, 230, 735, 292],
               'template': './img/结算/获得奖励.bmp',
               'threshold': 0.8},
 '狭间暗域_获得奖励': {'clickRegion': [1008, 213, 1238, 561],
               'region': [510, 191, 778, 496],
               'template': './img/结算/获得奖励.bmp',
               'threshold': 0.8},
 '秘闻副本_获得奖励': {'clickRegion': [398, 587, 605, 689],
               'disableGesture': True,
               'region': [227, 107, 1051, 572],
               'template': './img/副本/秘闻副本/获得奖励.bmp',
               'threshold': 0.8},
 '购买成功': {'clickRegion': [1046, 106, 1152, 444],
          'region': [330, 14, 1047, 356],
          'template': './img/一键每日/每周商店/购买成功.bmp',
          'threshold': 0.8},
 '领取成功界面': {'clickRegion': [1167, 241, 1264, 544],
            'colorS': [[133, 35, '#dfb846'],
                       [48, 27, '#8a3820'],
                       [163, 22, '#fee885'],
                       [37, 12, '#cea064'],
                       [155, 1, '#903e25'],
                       [53, 23, '#ffe88d'],
                       [5, 37, '#c59763'],
                       [113, 18, '#e8c883'],
                       [159, 2, '#8e3f25']],
            'disableGesture': True,
            'firstColor': '#893922',
            'region': [230, 6, 602, 112],
            'template': '领取成功界面',
            'threshold': 15},
 '领取邮箱_获得奖励': {'clickRegion': [257, 643, 967, 700],
               'region': [337, 47, 932, 701],
               'template': './img/结算/获得奖励.bmp',
               'threshold': 0.8}}

SETTLEMENTS = {'settlements_jiangli': {'areas': [(946, 393, 210, 187)], 'method': 1},
 'settlements_宝箱奖励': {'areas': [(465, 478, 326, 137)], 'method': 1},
 'settlements_活动获得奖励': {'areas': [(368, 539, 329, 169),
                                  (1027, 429, 241, 102),
                                  (26, 106, 303, 252),
                                  (945, 123, 200, 198)],
                        'method': 1},
 'settlements_获得奖励通用图色': {'areas': [(368, 539, 329, 169),
                                    (1027, 429, 241, 102),
                                    (26, 106, 303, 252),
                                    (945, 123, 200, 198)],
                          'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

class RewardDialogUI(RewardDialogUI):
    庭院事务领取成功标题 = JOCR(roi=(291, 20, 207, 65), expected=['^领取成功$'], threshold=0.62)
    庭院事务领取关闭提示 = JOCR(roi=(552, 671, 175, 44), expected=['^点击空白处关闭$'], threshold=0.63)


LOCATORS = RewardDialogUI.locators()


AGENCY_REWARD_CLOSE_AREAS = ((570, 678, 140, 28), (708, 55, 30, 12))


def agency_reward_visible(tick):
    return bool(tick.match(RewardDialogUI.领取成功界面) or (
        tick.match(RewardDialogUI.庭院事务领取成功标题) and tick.match(RewardDialogUI.庭院事务领取关闭提示)
    ))
