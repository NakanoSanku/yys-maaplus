"""寄养式神选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'foster_placement'
SCREEN_NAME = '寄养式神选择页'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()
FOSTER_ENTRY_AREA = (1151, 58, 64, 57)


class FosterPlacementUI(UI):
    可寄养式神 = JTemplateMatch(template=['阴阳寮/寄养/可寄养式神.png'], roi=(1111, 30, 151, 139), threshold=[0.8])
    寄养界面 = JTemplateMatch(template=['阴阳寮/寄养/寄养界面.png'], roi=(546, 6, 457, 175), threshold=[0.8])
    智能放入 = JTemplateMatch(template=['阴阳寮/寄养/智能放入.png'], roi=(1092, 476, 147, 121), threshold=[0.8])
    结界卡确认 = JTemplateMatch(template=['阴阳寮/寄养/寄养确定.png'], roi=(634, 335, 263, 342), threshold=[0.8])
    已寄养 = JTemplateMatch(template=['阴阳寮/寄养/已寄养.png'], roi=(1139, 114, 40, 34), threshold=[0.8])

LOCATORS = FosterPlacementUI.locators()

LEGACY = {('寄养', '可寄养式神'): '可寄养式神',
 ('寄养', '寄养界面'): '寄养界面',
 ('寄养', '已寄养'): '已寄养',
 ('寄养', '智能放入'): '智能放入',
 ('寄养', '结界卡确认'): '结界卡确认'}

CLICK_AREAS = {'寄养界面': (21, 28, 40, 33)}

METADATA = {'可寄养式神': {'region': [1111, 30, 1262, 169], 'template': './img/阴阳寮/寄养/可寄养式神.bmp', 'threshold': 0.8},
 '寄养界面': {'clickRegion': [21, 28, 61, 61],
          'disableGesture': True,
          'region': [546, 6, 1003, 181],
          'template': './img/阴阳寮/寄养/寄养界面.bmp',
          'threshold': 0.8},
 '已寄养': {'region': [1139, 114, 1179, 148], 'template': './img/阴阳寮/寄养/已寄养.bmp', 'threshold': 0.8},
 '智能放入': {'region': [1092, 476, 1239, 597], 'template': './img/阴阳寮/寄养/智能放入.bmp', 'threshold': 0.8},
 '结界卡确认': {'region': [634, 335, 897, 677], 'template': './img/阴阳寮/寄养/寄养确定.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# This title is anchored over the spirit selection pane.
FosterPlacementUI.寄养界面.roi = (700, 35, 205, 119)
