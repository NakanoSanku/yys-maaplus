"""攻略面板。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'guide_dialog'
SCREEN_NAME = '攻略面板'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()


class GuideDialogUI(UI):
    关闭攻略 = JTemplateMatch(template=['奉纳御魂/关闭攻略.png'], roi=(1129, 2, 133, 68), threshold=[0.8])

LOCATORS = GuideDialogUI.locators()

LEGACY = {('清理御魂', '关闭攻略'): '关闭攻略'}

CLICK_AREAS = {}

METADATA = {'关闭攻略': {'region': [1129, 2, 1262, 70], 'template': './img/奉纳御魂/关闭攻略.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
