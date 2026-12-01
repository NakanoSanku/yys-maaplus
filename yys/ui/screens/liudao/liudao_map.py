"""月之海·岛屿选择地图。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_map'
SCREEN_NAME = '月之海·岛屿选择地图'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoMapUI(UI):
    鏖战 = JTemplateMatch(template=['六道椒图/鏖战.png'], roi=(168, 340, 896, 226), threshold=[0.7])
    鏖战_图色 = JCustomRecognition(roi=(168, 340, 896, 226), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e0d6ba', 'points': [[0, 5, '#a89b80'], [0, 9, '#d7cbac'], [0, 14, '#ccbca1'], [0, 17, '#e7dabd'], [0, 24, '#ebddc2'], [0, 32, '#efe1c7'], [0, 38, '#a69c8d'], [3, 42, '#e3d7ba'], [3, 43, '#e9dcbe'], [8, 48, '#e6d6b5']], 'tolerance': 15})
    神秘 = JTemplateMatch(template=['六道椒图/神秘.png'], roi=(253, 272, 835, 212), threshold=[0.7])
    神秘_图色 = JCustomRecognition(roi=(253, 272, 835, 212), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f2e4c9', 'points': [[4, 0, '#d9ccb0'], [6, 0, '#e4d7bc'], [10, 0, '#b5a086'], [10, 4, '#bba58d'], [6, 6, '#daceb1'], [3, 7, '#938661'], [6, 9, '#e4d7bc'], [5, 17, '#e9e4c9'], [5, 20, '#908363'], [7, 12, '#bfaf88']], 'tolerance': 15})
    星之屿 = JTemplateMatch(template=['六道椒图/星之屿.png'], roi=(632, 421, 51, 118), threshold=[0.8])
    星之屿_图色 = JCustomRecognition(roi=(632, 421, 51, 118), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#a5adbb', 'points': [[17, 4, '#ddd5c2'], [19, 4, '#c8c7be'], [2, 11, '#f0f1de'], [5, 9, '#fcfcdc'], [13, 21, '#9fa5b3'], [15, 0, '#f0e3bc'], [28, 2, '#9fa5b5'], [1, 23, '#a7adbb'], [25, 11, '#f2e4c9'], [7, 9, '#bfc6ca'], [4, 0, '#a6aebb']], 'tolerance': 15})
    回合 = JTemplateMatch(template=['六道椒图/回合.png'], roi=(1073, 231, 12, 23), threshold=[0.6])
    混沌 = JTemplateMatch(template=['六道椒图/混沌.png'], roi=(253, 272, 835, 212), threshold=[0.8])
    混沌_图色 = JCustomRecognition(roi=(253, 272, 835, 212), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#eddec4', 'points': [[8, 0, '#e9d4b6'], [6, 8, '#e4d7bc'], [-3, 14, '#f1f0d5'], [-3, 21, '#ededd1'], [11, 22, '#e1ccae'], [1, 32, '#eeddbc'], [-3, 46, '#f2e4c9'], [7, 43, '#eadfbe'], [2, 51, '#e9d9bd'], [8, 52, '#eadabb']], 'tolerance': 20})
    宁息 = JTemplateMatch(template=['六道椒图/宁息.png'], roi=(253, 272, 835, 212), threshold=[0.8])
    宁息_图色 = JCustomRecognition(roi=(253, 272, 835, 212), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ece5cb', 'points': [[3, 0, '#e2dbc0'], [7, -1, '#f2e6c5'], [6, 0, '#e1d4b4'], [6, 4, '#dbceac'], [5, 11, '#f0e4c9'], [3, 22, '#f2e4c9'], [8, 26, '#ecdfbe'], [7, 30, '#c8ba9f'], [8, 35, '#ecdebd'], [7, 35, '#f1e2bf']], 'tolerance': 15})
    退出 = JTemplateMatch(template=['六道椒图/退出.png'], roi=(6, 3, 68, 71), threshold=[0.8])
    唤息 = JTemplateMatch(template=['六道椒图/唤息.png'], roi=(1099, 579, 113, 121), threshold=[0.8])
    唤息一 = JTemplateMatch(template=['六道椒图/唤息一.png'], roi=(1099, 579, 113, 121), threshold=[0.8])
    左上角返回 = JTemplateMatch(template=['六道觉/左上角返回.png'], roi=(0, 6, 79, 73), threshold=[0.8])
    场景加载 = JTemplateMatch(template=['live/liudao_transition_loading.png'], roi=(603, 325, 74, 70), threshold=[0.86])

LOCATORS = LiudaoMapUI.locators()

LEGACY = {('六道椒图', '唤息'): '唤息',
 ('六道椒图', '唤息一'): '唤息一',
 ('六道椒图', '回合'): '回合',
 ('六道椒图', '宁息'): '宁息',
 ('六道椒图', '宁息_图色'): '宁息_图色',
 ('六道椒图', '左上角返回'): '左上角返回',
 ('六道椒图', '星之屿'): '星之屿',
 ('六道椒图', '星之屿_图色'): '星之屿_图色',
 ('六道椒图', '混沌'): '混沌',
 ('六道椒图', '混沌_图色'): '混沌_图色',
 ('六道椒图', '神秘'): '神秘',
 ('六道椒图', '神秘_图色'): '神秘_图色',
 ('六道椒图', '退出'): '退出',
 ('六道椒图', '鏖战'): '鏖战',
 ('六道椒图', '鏖战_图色'): '鏖战_图色'}

CLICK_AREAS = {}

METADATA = {'唤息': {'region': [1099, 579, 1212, 700], 'template': './img/六道椒图/唤息.bmp', 'threshold': 0.8},
 '唤息一': {'region': [1099, 579, 1212, 700], 'template': './img/六道椒图/唤息一.bmp', 'threshold': 0.8},
 '回合': {'region': [1073, 231, 1085, 254], 'template': './img/六道椒图/回合.bmp', 'threshold': 0.6},
 '宁息': {'region': [253, 272, 1088, 484], 'template': './img/六道椒图/宁息.bmp', 'threshold': 0.8},
 '宁息_图色': {'colorS': [[3, 0, '#e2dbc0'],
                      [7, -1, '#f2e6c5'],
                      [6, 0, '#e1d4b4'],
                      [6, 4, '#dbceac'],
                      [5, 11, '#f0e4c9'],
                      [3, 22, '#f2e4c9'],
                      [8, 26, '#ecdfbe'],
                      [7, 30, '#c8ba9f'],
                      [8, 35, '#ecdebd'],
                      [7, 35, '#f1e2bf']],
           'firstColor': '#ece5cb',
           'region': [253, 272, 1088, 484],
           'template': '宁息_图色',
           'threshold': 15},
 '左上角返回': {'region': [0, 6, 79, 79], 'template': './img/六道觉/左上角返回.bmp', 'threshold': 0.8},
 '星之屿': {'region': [632, 421, 683, 539], 'template': './img/六道椒图/星之屿.bmp', 'threshold': 0.8},
 '星之屿_图色': {'colorS': [[17, 4, '#ddd5c2'],
                       [19, 4, '#c8c7be'],
                       [2, 11, '#f0f1de'],
                       [5, 9, '#fcfcdc'],
                       [13, 21, '#9fa5b3'],
                       [15, 0, '#f0e3bc'],
                       [28, 2, '#9fa5b5'],
                       [1, 23, '#a7adbb'],
                       [25, 11, '#f2e4c9'],
                       [7, 9, '#bfc6ca'],
                       [4, 0, '#a6aebb']],
            'firstColor': '#a5adbb',
            'region': [632, 421, 683, 539],
            'template': '星之屿_图色',
            'threshold': 15},
 '混沌': {'region': [253, 272, 1088, 484], 'template': './img/六道椒图/混沌.bmp', 'threshold': 0.8},
 '混沌_图色': {'colorS': [[8, 0, '#e9d4b6'],
                      [6, 8, '#e4d7bc'],
                      [-3, 14, '#f1f0d5'],
                      [-3, 21, '#ededd1'],
                      [11, 22, '#e1ccae'],
                      [1, 32, '#eeddbc'],
                      [-3, 46, '#f2e4c9'],
                      [7, 43, '#eadfbe'],
                      [2, 51, '#e9d9bd'],
                      [8, 52, '#eadabb']],
           'firstColor': '#eddec4',
           'region': [253, 272, 1088, 484],
           'template': '混沌_图色',
           'threshold': 20},
 '神秘': {'region': [253, 272, 1088, 484], 'template': './img/六道椒图/神秘.bmp', 'threshold': 0.7},
 '神秘_图色': {'colorS': [[4, 0, '#d9ccb0'],
                      [6, 0, '#e4d7bc'],
                      [10, 0, '#b5a086'],
                      [10, 4, '#bba58d'],
                      [6, 6, '#daceb1'],
                      [3, 7, '#938661'],
                      [6, 9, '#e4d7bc'],
                      [5, 17, '#e9e4c9'],
                      [5, 20, '#908363'],
                      [7, 12, '#bfaf88']],
           'firstColor': '#f2e4c9',
           'region': [253, 272, 1088, 484],
           'template': '神秘_图色',
           'threshold': 15},
 '退出': {'region': [6, 3, 74, 74], 'template': './img/六道椒图/退出.bmp', 'threshold': 0.8},
 '鏖战': {'region': [168, 340, 1064, 566], 'template': './img/六道椒图/鏖战.bmp', 'threshold': 0.7},
 '鏖战_图色': {'colorS': [[0, 5, '#a89b80'],
                      [0, 9, '#d7cbac'],
                      [0, 14, '#ccbca1'],
                      [0, 17, '#e7dabd'],
                      [0, 24, '#ebddc2'],
                      [0, 32, '#efe1c7'],
                      [0, 38, '#a69c8d'],
                      [3, 42, '#e3d7ba'],
                      [3, 43, '#e9dcbe'],
                      [8, 48, '#e6d6b5']],
           'firstColor': '#e0d6ba',
           'region': [168, 340, 1064, 566],
           'template': '鏖战_图色',
           'threshold': 15}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
