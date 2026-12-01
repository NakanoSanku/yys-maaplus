"""探索狗粮选择面板。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'explore_fodder'
SCREEN_NAME = '探索狗粮选择面板'
SCENARIO = 'exploration'
SCENARIO_NAME = '探索'
FIXTURES = ()


class ExploreFodderUI(UI):
    一键清空 = JTemplateMatch(template=['探索/一键清空.png'], roi=(933, 391, 174, 63), threshold=[0.8])
    全部 = JTemplateMatch(template=['探索/全部.png'], roi=(16, 601, 107, 109), threshold=[0.8])
    N卡 = JTemplateMatch(template=['探索/N卡.png'], roi=(19, 246, 181, 145), threshold=[0.8])
    素材 = JTemplateMatch(template=['探索/素材.png'], roi=(19, 246, 181, 145), threshold=[0.8])
    狗粮确定 = JTemplateMatch(template=['探索/确定.png'], roi=(1090, 374, 135, 132), threshold=[0.8])
    滑动块 = JTemplateMatch(template=['探索/滑动块.png'], roi=(115, 664, 1008, 55), threshold=[0.6])
    狗粮 = JCustomRecognition(roi=(159, 496, 955, 200), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['探索/狗粮.png'], 'thresholds': [0.7], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    狗粮未选择图色 = JCustomRecognition(roi=(151, 636, 937, 66), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#6aa0ba', 'points': [[2, -3, '#304251'], [1, 0, '#669bb5'], [19, -1, '#77abc9'], [16, 1, '#6ba0c1'], [18, -1, '#70aac6'], [29, -1, '#857474'], [34, 1, '#938d8d'], [47, 1, '#938888'], [48, 0, '#938686'], [56, -1, '#8d8181'], [59, 3, '#969192'], [70, -1, '#948888'], [74, 1, '#938787'], [76, 0, '#948484']], 'tolerance': 20, 'max': 12, 'maskWidth': 90, 'maskHeight': 18, 'estimateWidth': 80, 'estimateHeight': 12})
    滑动到头 = JTemplateMatch(template=['探索/滑动到头.png'], roi=(964, 198, 309, 151), threshold=[0.8])
    狗粮等级满 = JTemplateMatch(template=['探索/狗粮等级满.png'], roi=(146, 489, 283, 111), threshold=[0.8])
    数量满 = JTemplateMatch(template=['探索/狗粮数量满.png'], roi=(1028, 110, 140, 58), threshold=[0.95])

LOCATORS = ExploreFodderUI.locators()

LEGACY = {('探索', 'N卡'): 'N卡',
 ('探索', '一键清空'): '一键清空',
 ('探索', '全部'): '全部',
 ('探索', '数量满'): '数量满',
 ('探索', '滑动到头'): '滑动到头',
 ('探索', '滑动块'): '滑动块',
 ('探索', '狗粮'): '狗粮',
 ('探索', '狗粮未选择图色'): '狗粮未选择图色',
 ('探索', '狗粮确定'): '狗粮确定',
 ('探索', '狗粮等级满'): '狗粮等级满',
 ('探索', '素材'): '素材'}

CLICK_AREAS = {}

METADATA = {'N卡': {'region': [19, 246, 200, 391], 'template': './img/探索/N卡.bmp', 'threshold': 0.8},
 '一键清空': {'region': [933, 391, 1107, 454], 'template': './img/探索/一键清空.bmp', 'threshold': 0.8},
 '全部': {'region': [16, 601, 123, 710], 'template': './img/探索/全部.bmp', 'threshold': 0.8},
 '数量满': {'region': [1028, 110, 1168, 168], 'template': './img/探索/狗粮数量满.bmp', 'threshold': 0.95},
 '滑动到头': {'region': [964, 198, 1273, 349], 'template': './img/探索/滑动到头.bmp', 'threshold': 0.8},
 '滑动块': {'region': [115, 664, 1123, 719], 'template': './img/探索/滑动块.bmp', 'threshold': 0.6},
 '狗粮': {'colorThreshold': 30,
        'isColor': True,
        'macMax': 12,
        'region': [159, 496, 1114, 696],
        'silent': True,
        'template': './img/探索/狗粮.bmp',
        'threshold': 0.7},
 '狗粮未选择图色': {'colorS': [[2, -3, '#304251'],
                        [1, 0, '#669bb5'],
                        [19, -1, '#77abc9'],
                        [16, 1, '#6ba0c1'],
                        [18, -1, '#70aac6'],
                        [29, -1, '#857474'],
                        [34, 1, '#938d8d'],
                        [47, 1, '#938888'],
                        [48, 0, '#938686'],
                        [56, -1, '#8d8181'],
                        [59, 3, '#969192'],
                        [70, -1, '#948888'],
                        [74, 1, '#938787'],
                        [76, 0, '#948484']],
             'estimateHeight': 12,
             'estimateWidth': 80,
             'firstColor': '#6aa0ba',
             'maskHeight': 18,
             'maskWidth': 90,
             'max': 12,
             'region': [151, 636, 1088, 702],
             'silent': True,
             'template': '狗粮未选择',
             'threshold': 20},
 '狗粮确定': {'region': [1090, 374, 1225, 506], 'template': './img/探索/确定.bmp', 'threshold': 0.8},
 '狗粮等级满': {'region': [146, 489, 429, 600], 'template': './img/探索/狗粮等级满.bmp', 'threshold': 0.8},
 '素材': {'region': [19, 246, 200, 391], 'template': './img/探索/素材.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class FodderEditorUI(UI):
    标题 = JTemplateMatch(template=['live/explore_fodder_title.png'], roi=(496, 40, 284, 62), threshold=[0.86])
    关闭 = JTemplateMatch(template=['live/explore_fodder_close.png'], roi=(1134, 41, 80, 68), threshold=[0.82])
    候补已选 = JTemplateMatch(template=['live/explore_fodder_bench_selected.png', 'live/explore_fodder_bench_dim.png'],
                                roi=(465, 146, 53, 47), threshold=[0.91, 0.91])
    候补人数 = JOCR(roi=(1085, 119, 79, 36), expected=[r'^[0-9]+\s*/\s*50$'], threshold=0.48, only_rec=True)
    N已选 = JTemplateMatch(template=['live/explore_fodder_n_selected.png'], roi=(25, 614, 87, 81), threshold=[0.9])
    素材已选 = JTemplateMatch(template=['live/explore_fodder_material_selected.png'],
                                roi=(25, 614, 87, 81), threshold=[0.9])


LOCATORS.update(FodderEditorUI.locators())
