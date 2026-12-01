"""探索自动轮换面板。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'explore_rotation'
SCREEN_NAME = '探索自动轮换面板'
SCENARIO = 'exploration'
SCENARIO_NAME = '探索'
FIXTURES = ()


class ExploreRotationUI(UI):
    未开启自动轮换 = JCustomRecognition(roi=(86, 647, 105, 50), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#120A05', 'points': [[13, 5, '#0E0702'], [18, 20, '#150A04'], [-1, 32, '#120902'], [-14, 16, '#120904'], [-9, 5, '#100703'], [2, 16, '#1E245C']], 'tolerance': 10})
    未开启自动轮换_imgconfig = JTemplateMatch(template=['探索/未开启自动轮换.png'], roi=(0, 0, 1280, 720), threshold=[0.9])

LOCATORS = ExploreRotationUI.locators()

LEGACY = {('探索', '未开启自动轮换'): '未开启自动轮换', ('探索', '未开启自动轮换/imgconfig'): '未开启自动轮换_imgconfig'}

CLICK_AREAS = {}

METADATA = {'未开启自动轮换': {'colorS': [[13, 5, '#0E0702'],
                        [18, 20, '#150A04'],
                        [-1, 32, '#120902'],
                        [-14, 16, '#120904'],
                        [-9, 5, '#100703'],
                        [2, 16, '#1E245C']],
             'firstColor': '#120A05',
             'imgconfig': {'template': './img/探索/未开启自动轮换.bmp'},
             'region': [86, 647, 191, 697],
             'template': '未开启自动轮换',
             'threshold': 10},
 '未开启自动轮换_imgconfig': {'template': './img/探索/未开启自动轮换.bmp'}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class RotationSwitchUI(UI):
    轮换设置 = JTemplateMatch(template=['live/explore_rotation_settings.png'], roi=(26, 627, 74, 91), threshold=[0.84])
    已开启自动轮换 = JCustomRecognition(
        roi=(105, 646, 57, 53), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/explore_rotation_switch_on.png'], 'thresholds': [0.83],
                                  'tolerance': 30, 'samples': 9, 'ratio': 0.7})


LOCATORS.update(RotationSwitchUI.locators())
