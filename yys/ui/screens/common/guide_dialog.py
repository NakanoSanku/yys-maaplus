"""攻略面板。"""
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
