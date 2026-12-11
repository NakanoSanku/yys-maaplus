"""月之海·万相赐福购买弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import SIX_PATHS_BUY_BLESSING

SCREEN_ID = 'liudao_blessing_purchase'
SCREEN_NAME = '月之海·万相赐福购买弹窗'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoBlessingPurchaseUI(UI):
    确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(390, 178, 524, 402), threshold=[0.8])
    取消 = JTemplateMatch(template=['公用/通用取消按钮.png'], roi=(415, 391, 209, 83), threshold=[0.8])
    购买万相赐福 = SIX_PATHS_BUY_BLESSING
    不再提醒 = JTemplateMatch(template=['公用/通用不再提醒未勾选.png'], roi=(506, 326, 197, 72), threshold=[0.8])

LOCATORS = LiudaoBlessingPurchaseUI.locators()

LEGACY = {('六道椒图', '不再提醒'): '不再提醒', ('六道椒图', '取消'): '取消', ('六道椒图', '确定'): '确定', ('六道椒图', '购买万相赐福'): '购买万相赐福'}
