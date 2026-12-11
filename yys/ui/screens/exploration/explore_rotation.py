"""探索自动轮换面板。"""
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

# BEGIN SCREEN CUSTOMIZATIONS

class RotationSwitchUI(UI):
    轮换设置 = JTemplateMatch(template=['live/explore_rotation_settings.png'], roi=(26, 627, 74, 91), threshold=[0.84])
    已开启自动轮换 = JCustomRecognition(
        roi=(105, 646, 57, 53), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/explore_rotation_switch_on.png'], 'thresholds': [0.83],
                                  'tolerance': 30, 'samples': 9, 'ratio': 0.7})

LOCATORS.update(RotationSwitchUI.locators())
