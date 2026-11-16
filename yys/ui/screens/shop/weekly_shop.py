"""杂货铺商品列表。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'weekly_shop'
SCREEN_NAME = '杂货铺商品列表'
SCENARIO = 'shop'
SCENARIO_NAME = '商店'
FIXTURES = ()


class WeeklyShopUI(UI):
    杂货铺 = JTemplateMatch(template=['一键每日/每周商店/杂货铺.png'], roi=(818, 630, 155, 90), threshold=[0.8])
    特殊 = JTemplateMatch(template=['一键每日/每周商店/特殊.png'], roi=(1160, 84, 95, 89), threshold=[0.8])
    勋章 = JTemplateMatch(template=['一键每日/每周商店/勋章.png'], roi=(1161, 385, 96, 95), threshold=[0.8])
    友情页 = JTemplateMatch(template=['一键每日/每周商店/友情页.png'], roi=(1135, 83, 133, 535), threshold=[0.8])
    御灵门票 = JCustomRecognition(roi=(137, 81, 876, 538), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/御灵门票.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    神秘符咒 = JCustomRecognition(roi=(144, 94, 902, 496), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/神秘符咒.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    御行达摩 = JCustomRecognition(roi=(144, 94, 902, 496), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/御行达摩.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    随机六星御魂 = JCustomRecognition(roi=(144, 94, 902, 496), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/随机六星御魂.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    式神挑战券 = JCustomRecognition(roi=(144, 94, 902, 496), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/式神挑战券.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    item_100体力 = JCustomRecognition(roi=(144, 94, 902, 496), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/100体力.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    奉为达摩 = JCustomRecognition(roi=(147, 77, 871, 491), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/奉为达摩.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    一键返回 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(15, 3, 242, 90), threshold=[0.7])

LOCATORS = WeeklyShopUI.locators()

LEGACY = {('每周商店', '100体力'): 'item_100体力',
 ('每周商店', '一键返回'): '一键返回',
 ('每周商店', '勋章'): '勋章',
 ('每周商店', '友情页'): '友情页',
 ('每周商店', '奉为达摩'): '奉为达摩',
 ('每周商店', '式神挑战券'): '式神挑战券',
 ('每周商店', '御灵门票'): '御灵门票',
 ('每周商店', '御行达摩'): '御行达摩',
 ('每周商店', '杂货铺'): '杂货铺',
 ('每周商店', '特殊'): '特殊',
 ('每周商店', '神秘符咒'): '神秘符咒',
 ('每周商店', '随机六星御魂'): '随机六星御魂'}

CLICK_AREAS = {}

METADATA = {'item_100体力': {'colorMatchRatio': 0.5,
                'colorSampleCount': 9,
                'colorThreshold': 20,
                'disableGesture': True,
                'isColor': True,
                'region': [144, 94, 1046, 590],
                'template': './img/一键每日/每周商店/100体力.bmp',
                'threshold': 0.8},
 '一键返回': {'region': [15, 3, 257, 93], 'template': './img/公用/返回庭院.bmp', 'threshold': 0.7},
 '勋章': {'disableGesture': True,
        'region': [1161, 385, 1257, 480],
        'template': './img/一键每日/每周商店/勋章.bmp',
        'threshold': 0.8},
 '友情页': {'disableGesture': True,
         'region': [1135, 83, 1268, 618],
         'template': './img/一键每日/每周商店/友情页.bmp',
         'threshold': 0.8},
 '奉为达摩': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [147, 77, 1018, 568],
          'template': './img/一键每日/每周商店/奉为达摩.bmp',
          'threshold': 0.8},
 '式神挑战券': {'colorMatchRatio': 0.5,
           'colorSampleCount': 9,
           'colorThreshold': 20,
           'disableGesture': True,
           'isColor': True,
           'region': [144, 94, 1046, 590],
           'template': './img/一键每日/每周商店/式神挑战券.bmp',
           'threshold': 0.8},
 '御灵门票': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [137, 81, 1013, 619],
          'template': './img/一键每日/每周商店/御灵门票.bmp',
          'threshold': 0.8},
 '御行达摩': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [144, 94, 1046, 590],
          'template': './img/一键每日/每周商店/御行达摩.bmp',
          'threshold': 0.8},
 '杂货铺': {'disableGesture': True,
         'region': [818, 630, 973, 720],
         'template': './img/一键每日/每周商店/杂货铺.bmp',
         'threshold': 0.8},
 '特殊': {'disableGesture': True,
        'region': [1160, 84, 1255, 173],
        'template': './img/一键每日/每周商店/特殊.bmp',
        'threshold': 0.8},
 '神秘符咒': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [144, 94, 1046, 590],
          'template': './img/一键每日/每周商店/神秘符咒.bmp',
          'threshold': 0.8},
 '随机六星御魂': {'colorMatchRatio': 0.5,
            'colorSampleCount': 9,
            'colorThreshold': 20,
            'disableGesture': True,
            'isColor': True,
            'region': [144, 94, 1046, 590],
            'template': './img/一键每日/每周商店/随机六星御魂.bmp',
            'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
