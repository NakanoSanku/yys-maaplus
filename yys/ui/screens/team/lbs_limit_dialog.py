"""现世挑战次数不足提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'lbs_limit_dialog'
SCREEN_NAME = '现世挑战次数不足提示'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()


class LbsLimitDialogUI(UI):
    LBS现世_无次数 = JTemplateMatch(template=['测试/无次数.png'], roi=(997, 667, 189, 47), threshold=[0.95])
    测试_无次数 = JTemplateMatch(template=['测试/无次数.png'], roi=(997, 667, 189, 47), threshold=[0.95])

LOCATORS = LbsLimitDialogUI.locators()

LEGACY = {('LBS现世', '无次数'): 'LBS现世_无次数', ('测试', '无次数'): '测试_无次数'}

CLICK_AREAS = {}

METADATA = {'LBS现世_无次数': {'region': [997, 667, 1186, 714], 'template': './img/测试/无次数.bmp', 'threshold': 0.95},
 '测试_无次数': {'region': [997, 667, 1186, 714], 'template': './img/测试/无次数.bmp', 'threshold': 0.95}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
