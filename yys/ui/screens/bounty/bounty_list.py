"""悬赏封印任务列表。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bounty_list'
SCREEN_NAME = '悬赏封印任务列表'
SCENARIO = 'bounty'
SCENARIO_NAME = '悬赏封印'
FIXTURES = ('tests/fixtures/live/bounty/expected.json',)


class BountyListUI(UI):
    悬赏封印界面 = JCustomRecognition(roi=(557, 36, 196, 77), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['悬赏/悬赏封印界面.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    悬赏领取 = JTemplateMatch(template=['悬赏/悬赏领取.png'], roi=(118, 353, 1043, 120), threshold=[0.8])
    线索 = JTemplateMatch(template=['悬赏/线索.png'], roi=(738, 329, 140, 91), threshold=[0.8])
    悬赏_自己进度已满 = JCustomRecognition(roi=(94, 438, 1116, 69), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['悬赏/悬赏进度满.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    勾协图色 = JCustomRecognition(roi=(121, 521, 1041, 79), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#b17e6f', 'points': [[6, 5, '#c01414'], [25, 11, '#ef3615'], [4, 2, '#b8140c'], [4, 13, '#d4b498'], [14, 9, '#eb371f'], [0, 8, '#7b6249'], [23, 16, '#ed300e'], [14, 0, '#9a1914'], [8, 15, '#c6a88a'], [17, 3, '#ca1c0d'], [24, 6, '#f75730']], 'tolerance': 30, 'macMax': 4, 'maskWidth': 60, 'maskHeight': 60, 'estimateWidth': 29, 'estimateHeight': 13})

LOCATORS = BountyListUI.locators()

LEGACY = {('悬赏封印', '勾协图色'): '勾协图色',
 ('悬赏封印', '悬赏_自己进度已满'): '悬赏_自己进度已满',
 ('悬赏封印', '悬赏封印界面'): '悬赏封印界面',
 ('悬赏封印', '悬赏领取'): '悬赏领取',
 ('悬赏封印', '线索'): '线索'}

CLICK_AREAS = {'悬赏封印界面': (1188, 88, 42, 42), '线索': (1184, 112, 34, 34)}

METADATA = {'勾协图色': {'cardOffset': [-71.5, -384.5, 28.5, -232.5],
          'colorS': [[6, 5, '#c01414'],
                     [25, 11, '#ef3615'],
                     [4, 2, '#b8140c'],
                     [4, 13, '#d4b498'],
                     [14, 9, '#eb371f'],
                     [0, 8, '#7b6249'],
                     [23, 16, '#ed300e'],
                     [14, 0, '#9a1914'],
                     [8, 15, '#c6a88a'],
                     [17, 3, '#ca1c0d'],
                     [24, 6, '#f75730']],
          'disableGesture': True,
          'estimateHeight': 13,
          'estimateWidth': 29,
          'firstColor': '#b17e6f',
          'macMax': 4,
          'maskHeight': 60,
          'maskWidth': 60,
          'region': [121, 521, 1162, 600],
          'silent': True,
          'template': '勾协图色',
          'threshold': 30},
 '悬赏_自己进度已满': {'colorThreshold': 30,
               'isColor': True,
               'macMax': 8,
               'region': [94, 438, 1210, 507],
               'silent': True,
               'template': './img/悬赏/悬赏进度满.bmp',
               'threshold': 0.8},
 '悬赏封印界面': {'clickRegion': [1188, 88, 1230, 130],
            'colorMatchRatio': 0.5,
            'colorSampleCount': 9,
            'colorThreshold': 20,
            'disableGesture': True,
            'isColor': True,
            'region': [557, 36, 753, 113],
            'template': './img/悬赏/悬赏封印界面.bmp',
            'threshold': 0.8},
 '悬赏领取': {'region': [118, 353, 1161, 473], 'template': './img/悬赏/悬赏领取.bmp', 'threshold': 0.8},
 '线索': {'clickRegion': [1184, 112, 1218, 146],
        'region': [738, 329, 878, 420],
        'template': './img/悬赏/线索.bmp',
        'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('悬赏封印', '勾玉奖励完整卡片X范围'): [100, 1180], ('悬赏封印', '悬赏卡片横向滑动区域'): [242, 216, 998, 334]}

# BEGIN SCREEN CUSTOMIZATIONS


class BountyProgressUI(UI):
    委托进度 = JOCR(roi=(128, 444, 1045, 80), expected=[r'^[0-9]+\s*/\s*[0-9]+$'], threshold=0.7)


LOCATORS.update(BountyProgressUI.locators())
