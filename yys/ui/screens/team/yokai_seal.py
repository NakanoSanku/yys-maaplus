"""妖气封印页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'yokai_seal'
SCREEN_NAME = '妖气封印页'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()


class YokaiSealUI(UI):
    探索_妖气封印红叉 = JTemplateMatch(template=['公用/妖气封印红叉.png'], roi=(1071, 48, 151, 114), threshold=[0.8])
    进入突破界面_妖气封印红叉 = JTemplateMatch(template=['公用/妖气封印红叉.png'], roi=(1071, 48, 151, 114), threshold=[0.8])

LOCATORS = YokaiSealUI.locators()

LEGACY = {('探索', '妖气封印红叉'): '探索_妖气封印红叉', ('进入突破界面', '妖气封印红叉'): '进入突破界面_妖气封印红叉'}

CLICK_AREAS = {}

METADATA = {'探索_妖气封印红叉': {'region': [1071, 48, 1222, 162], 'template': './img/公用/妖气封印红叉.bmp', 'threshold': 0.8},
 '进入突破界面_妖气封印红叉': {'region': [1071, 48, 1222, 162], 'template': './img/公用/妖气封印红叉.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
