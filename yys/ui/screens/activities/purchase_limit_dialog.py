"""活动限购提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'purchase_limit_dialog'
SCREEN_NAME = '活动限购提示'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class PurchaseLimitDialogUI(UI):
    活动_限购界面 = JTemplateMatch(template=['活动/限购界面.png'], roi=(254, 162, 742, 155), threshold=[0.8])
    活动二_限购界面 = JTemplateMatch(template=['活动/限购界面.png'], roi=(254, 162, 742, 155), threshold=[0.8])

LOCATORS = PurchaseLimitDialogUI.locators()

LEGACY = {('活动', '限购界面'): '活动_限购界面', ('活动二', '限购界面'): '活动二_限购界面'}

CLICK_AREAS = {'活动_限购界面': (18, 75, 131, 102), '活动二_限购界面': (18, 75, 131, 102)}
