"""自选御魂弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'soul_choice_dialog'
SCREEN_NAME = '自选御魂弹窗'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()


class SoulChoiceDialogUI(UI):
    副本组队_自选御魂 = JTemplateMatch(template=['副本/副本组队/自选御魂.png'], roi=(917, 449, 147, 126), threshold=[0.8])
    单人挑战_自选御魂 = JTemplateMatch(template=['副本/副本组队/自选御魂.png'], roi=(917, 449, 147, 126), threshold=[0.8])
    guards_自选御魂 = JTemplateMatch(template=['公用/自选御魂.png'], roi=(917, 449, 147, 126), threshold=[0.8])

LOCATORS = SoulChoiceDialogUI.locators()

LEGACY = {('副本组队', '自选御魂'): '副本组队_自选御魂', ('单人挑战', '自选御魂'): '单人挑战_自选御魂', ('结算', 'guards/自选御魂'): 'guards_自选御魂'}

CLICK_AREAS = {'副本组队_自选御魂': (1110, 133, 42, 32), '单人挑战_自选御魂': (1110, 133, 42, 32)}

METADATA = {'guards_自选御魂': {'region': [917, 449, 1064, 575], 'template': './img/公用/自选御魂.bmp', 'threshold': 0.8},
 '副本组队_自选御魂': {'clickRegion': [1110, 133, 1152, 165],
               'region': [917, 449, 1064, 575],
               'template': './img/副本/副本组队/自选御魂.bmp',
               'threshold': 0.8},
 '单人挑战_自选御魂': {'clickRegion': [1110, 133, 1152, 165],
               'region': [917, 449, 1064, 575],
               'template': './img/副本/副本组队/自选御魂.bmp',
               'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
