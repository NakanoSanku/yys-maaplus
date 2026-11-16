"""狭间暗域战报页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'dark_report'
SCREEN_NAME = '狭间暗域战报页'
SCENARIO = 'dark_domain'
SCENARIO_NAME = '狭间暗域'
FIXTURES = ()


class DarkReportUI(UI):
    战报红叉图色 = JCustomRecognition(roi=(1119, 72, 109, 93), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#c24669', 'points': [[19, 18, '#e9d3c8'], [24, 9, '#e9d3cf'], [31, 9, '#a23a93'], [19, 24, '#b53a7b'], [10, 22, '#e4c7c5'], [8, 3, '#e9d3cf'], [14, 20, '#eacdce'], [27, 25, '#e4a7a8'], [13, 9, '#eacfcf']], 'tolerance': 30})
    已击破图色 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#d01323', 'points': [[18, 2, '#df1f2b'], [19, 11, '#e22631'], [43, 10, '#e01c1c'], [33, 17, '#c30314'], [-4, 19, '#ce0311'], [0, 1, '#ce1a28'], [2, 13, '#c61c1f'], [-1, 14, '#e41b28'], [18, 3, '#d92430']], 'tolerance': 30})
    封印红达摩图色 = JCustomRecognition(roi=(0, 0, 1280, 720), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ff692a', 'points': [[15, 12, '#ff2620'], [19, 0, '#ff6e2a'], [22, 13, '#ee1916'], [20, 5, '#ff432d'], [28, 7, '#ff3528'], [22, 8, '#ff3f2f'], [5, 12, '#f9361f'], [14, 3, '#ff6e26'], [14, 0, '#ffa46f']], 'tolerance': 30})
    战报图色 = JCustomRecognition(roi=(1185, 348, 82, 103), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#353e55', 'points': [[1, 32, '#454d67'], [1, 42, '#aca387'], [23, 21, '#bfab8d'], [1, 7, '#86857c'], [15, 21, '#686869'], [26, 5, '#d2cba3'], [29, 42, '#3b3433'], [27, 38, '#47506a'], [10, 3, '#3d435b']], 'tolerance': 30})
    当前图色 = JCustomRecognition(roi=(93, 79, 143, 593), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#a1171e', 'points': [[24, 17, '#b98684'], [40, 14, '#9f131e'], [34, 2, '#89403c'], [12, 14, '#e6d4ce'], [32, 0, '#cdb8ac'], [6, 19, '#b7918f'], [37, 20, '#990d1a'], [25, 10, '#b27b7b'], [35, 19, '#770d17']], 'tolerance': 30})

LOCATORS = DarkReportUI.locators()

LEGACY = {('狭间暗域', '封印红达摩图色'): '封印红达摩图色',
 ('狭间暗域', '已击破图色'): '已击破图色',
 ('狭间暗域', '当前图色'): '当前图色',
 ('狭间暗域', '战报图色'): '战报图色',
 ('狭间暗域', '战报红叉图色'): '战报红叉图色'}

CLICK_AREAS = {}

METADATA = {'封印红达摩图色': {'colorS': [[15, 12, '#ff2620'],
                        [19, 0, '#ff6e2a'],
                        [22, 13, '#ee1916'],
                        [20, 5, '#ff432d'],
                        [28, 7, '#ff3528'],
                        [22, 8, '#ff3f2f'],
                        [5, 12, '#f9361f'],
                        [14, 3, '#ff6e26'],
                        [14, 0, '#ffa46f']],
             'firstColor': '#ff692a',
             'threshold': 30},
 '已击破图色': {'colorS': [[18, 2, '#df1f2b'],
                      [19, 11, '#e22631'],
                      [43, 10, '#e01c1c'],
                      [33, 17, '#c30314'],
                      [-4, 19, '#ce0311'],
                      [0, 1, '#ce1a28'],
                      [2, 13, '#c61c1f'],
                      [-1, 14, '#e41b28'],
                      [18, 3, '#d92430']],
           'firstColor': '#d01323',
           'threshold': 30},
 '当前图色': {'colorS': [[24, 17, '#b98684'],
                     [40, 14, '#9f131e'],
                     [34, 2, '#89403c'],
                     [12, 14, '#e6d4ce'],
                     [32, 0, '#cdb8ac'],
                     [6, 19, '#b7918f'],
                     [37, 20, '#990d1a'],
                     [25, 10, '#b27b7b'],
                     [35, 19, '#770d17']],
          'firstColor': '#a1171e',
          'region': [93, 79, 236, 672],
          'threshold': 30},
 '战报图色': {'colorS': [[1, 32, '#454d67'],
                     [1, 42, '#aca387'],
                     [23, 21, '#bfab8d'],
                     [1, 7, '#86857c'],
                     [15, 21, '#686869'],
                     [26, 5, '#d2cba3'],
                     [29, 42, '#3b3433'],
                     [27, 38, '#47506a'],
                     [10, 3, '#3d435b']],
          'firstColor': '#353e55',
          'region': [1185, 348, 1267, 451],
          'threshold': 30},
 '战报红叉图色': {'colorS': [[19, 18, '#e9d3c8'],
                       [24, 9, '#e9d3cf'],
                       [31, 9, '#a23a93'],
                       [19, 24, '#b53a7b'],
                       [10, 22, '#e4c7c5'],
                       [8, 3, '#e9d3cf'],
                       [14, 20, '#eacdce'],
                       [27, 25, '#e4a7a8'],
                       [13, 9, '#eacfcf']],
            'firstColor': '#c24669',
            'region': [1119, 72, 1228, 165],
            'threshold': 30}}

SETTLEMENTS = {}

DATA = {('狭间暗域', '暗域区域'): {'孔雀': [124, 285, 199, 346],
                    '白藏主': [128, 416, 203, 479],
                    '神龙': [129, 146, 194, 215],
                    '黑豹': [130, 549, 206, 608]},
 ('狭间暗域', '目标区域'): {'副将1': [534, 293, 614, 372],
                    '副将2': [845, 293, 922, 372],
                    '精英1': [442, 414, 520, 494],
                    '精英2': [682, 414, 762, 494],
                    '精英3': [925, 414, 1005, 495],
                    '蛇魔小怪': [460, 538, 544, 622],
                    '首领1': [680, 151, 758, 231]}}

# BEGIN SCREEN CUSTOMIZATIONS

from copy import deepcopy
DOMAINS = DATA['狭间暗域', '暗域区域']
TARGETS = DATA['狭间暗域', '目标区域']


def roi_marker(key, region, pad):
    marker = deepcopy(getattr(DarkReportUI, key))
    x1, y1, x2, y2 = region
    marker.roi = (max(0,x1-pad), max(0,y1-pad), min(1280,x2+pad)-max(0,x1-pad), min(720,y2+pad)-max(0,y1-pad))
    return marker


ReportUI = type('DarkReportUI', (UI,), {
    **{f'defeated_{name}': roi_marker('已击破图色', region, 8) for name, region in TARGETS.items()},
    **{f'sealed_{name}': roi_marker('封印红达摩图色', region, 40) for name, region in DOMAINS.items()},
})


LOCATORS.update({f'report_{k}':v for k,v in ReportUI.locators().items()})
