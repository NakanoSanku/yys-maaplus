"""英杰经验挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_experience_challenge'
SCREEN_NAME = '英杰经验挑战页'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ('tests/fixtures/live/hero_experience/expected.json',)


class HeroExperienceChallengeUI(UI):
    队伍预设 = JTemplateMatch(template=['live/hero_preset_badge.png'], roi=(894, 546, 67, 66), threshold=[0.9])
    式神录 = JTemplateMatch(template=['副本/英杰试炼/经验本/挑战.png'], roi=(1063, 521, 209, 191), threshold=[0.8])
    挑战 = JCustomRecognition(roi=(1063, 521, 209, 191), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/英杰试炼/经验本/挑战.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    经验本已上锁 = JCustomRecognition(roi=(739, 612, 146, 101), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#90734c', 'points': [[2, 19, '#73583d'], [7, 11, '#614e31'], [0, 3, '#826646'], [0, 14, '#7d6342'], [0, 9, '#836845'], [11, 1, '#896f49'], [4, 0, '#231b13'], [5, 19, '#b9a273'], [4, 7, '#826947']], 'tolerance': 15})
    经验本未上锁 = JCustomRecognition(roi=(739, 612, 146, 101), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#a78656', 'points': [[10, 6, '#8d754e'], [6, 5, '#af8e60'], [9, 0, '#947950'], [8, 14, '#796041'], [7, 5, '#987c53'], [0, 6, '#987e54'], [2, 6, '#927950'], [0, 8, '#816b47'], [6, 1, '#16120b']], 'tolerance': 15})

LOCATORS = HeroExperienceChallengeUI.locators()

LEGACY = {('英杰经验本', '式神录'): '式神录', ('英杰经验本', '挑战'): '挑战', ('英杰经验本', '经验本已上锁'): '经验本已上锁', ('英杰经验本', '经验本未上锁'): '经验本未上锁'}

CLICK_AREAS = {'式神录': (998, 561, 36, 37)}

METADATA = {'式神录': {'clickRegion': [998, 561, 1034, 598],
         'disableGesture': True,
         'region': [1063, 521, 1272, 712],
         'template': './img/副本/英杰试炼/经验本/挑战.bmp',
         'threshold': 0.8},
 '挑战': {'colorMatchRatio': 0.5,
        'colorSampleCount': 9,
        'colorThreshold': 20,
        'disableGesture': True,
        'isColor': True,
        'region': [1063, 521, 1272, 712],
        'template': './img/副本/英杰试炼/经验本/挑战.bmp',
        'threshold': 0.8},
 '经验本已上锁': {'colorS': [[2, 19, '#73583d'],
                       [7, 11, '#614e31'],
                       [0, 3, '#826646'],
                       [0, 14, '#7d6342'],
                       [0, 9, '#836845'],
                       [11, 1, '#896f49'],
                       [4, 0, '#231b13'],
                       [5, 19, '#b9a273'],
                       [4, 7, '#826947']],
            'firstColor': '#90734c',
            'region': [739, 612, 885, 713],
            'silent': True,
            'template': '经验本已上锁_图色',
            'threshold': 15},
 '经验本未上锁': {'colorS': [[10, 6, '#8d754e'],
                       [6, 5, '#af8e60'],
                       [9, 0, '#947950'],
                       [8, 14, '#796041'],
                       [7, 5, '#987c53'],
                       [0, 6, '#987e54'],
                       [2, 6, '#927950'],
                       [0, 8, '#816b47'],
                       [6, 1, '#16120b']],
            'firstColor': '#a78656',
            'region': [739, 612, 885, 713],
            'silent': True,
            'template': '经验本未上锁_图色',
            'threshold': 15}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class HeroExperienceChallengeUI(HeroExperienceChallengeUI):
    hero_experience_label = JTemplateMatch(
        template=['live/hero_experience_label.png'], roi=(10, 385, 230, 65), threshold=[0.85]
    )
    五倍未选 = JTemplateMatch(template=['live/hero_exp_normal_check.png'], roi=(875, 636, 67, 55), threshold=[0.92])
    五倍已选 = JTemplateMatch(template=['live/hero_exp_fivefold_check.png'], roi=(875, 636, 67, 55), threshold=[0.92])

LOCATORS = HeroExperienceChallengeUI.locators()
