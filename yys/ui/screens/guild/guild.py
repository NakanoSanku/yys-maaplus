"""阴阳寮主页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'guild'
SCREEN_NAME = '阴阳寮主页'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()


class GuildUI(UI):
    进入结界 = JCustomRecognition(roi=(1020, 590, 137, 126), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['阴阳寮/寄养/结界.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    进入结界2 = JTemplateMatch(template=['阴阳寮/寄养/进入结界.png'], roi=(734, 490, 298, 147), threshold=[0.8])
    阴阳寮返回 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(15, 3, 242, 90), threshold=[0.7])
    寮信息 = JTemplateMatch(template=['一键每日/每周商店/寮信息.png'], roi=(1140, 598, 129, 110), threshold=[0.8])

LOCATORS = GuildUI.locators()

LEGACY = {('寄养', '进入结界'): '进入结界', ('寄养', '进入结界2'): '进入结界2', ('庭院事务', '阴阳寮返回'): '阴阳寮返回', ('每周商店', '寮信息'): '寮信息'}

CLICK_AREAS = {}

METADATA = {'寮信息': {'disableGesture': True,
         'region': [1140, 598, 1269, 708],
         'template': './img/一键每日/每周商店/寮信息.bmp',
         'threshold': 0.8},
 '进入结界': {'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [1020, 590, 1157, 716],
          'template': './img/阴阳寮/寄养/结界.bmp',
          'threshold': 0.8},
 '进入结界2': {'region': [734, 490, 1032, 637], 'template': './img/阴阳寮/寄养/进入结界.bmp', 'threshold': 0.8},
 '阴阳寮返回': {'disableGesture': True,
           'region': [15, 3, 257, 93],
           'template': './img/公用/返回庭院.bmp',
           'threshold': 0.7}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

class GuildTodoUI(UI):
    阴界之门入口 = JTemplateMatch(template=['live/yinjie_guild_entry.png'], roi=(18, 153, 150, 318), threshold=[0.92])
    # The activity list toggle is at the right edge of the expanded rows.
    活动列表已展开 = JTemplateMatch(template=['live/guild_activities_expanded.png'], roi=(247, 143, 50, 48),
                                 threshold=[0.88])


LOCATORS.update(GuildTodoUI.locators())

# BEGIN SCREEN CUSTOMIZATIONS
