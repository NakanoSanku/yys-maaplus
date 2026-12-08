"""孔雀国·万相赐福购买弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_blessing_purchase'
SCREEN_NAME = '孔雀国·万相赐福购买弹窗'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()

class JueBlessingPurchaseUI(UI):
    取消按钮 = JTemplateMatch(template=['公用/通用取消按钮.png'], roi=(391, 378, 489, 125), threshold=[0.8])
    购买万相赐福 = JTemplateMatch(template=['六道椒图/购买万相赐福.png'], roi=(636, 284, 152, 54), threshold=[0.8])
    确定按钮 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(391, 378, 489, 125), threshold=[0.8])

LOCATORS = JueBlessingPurchaseUI.locators()

LEGACY = {('六道觉', '取消按钮'): '取消按钮', ('六道觉', '确定按钮'): '确定按钮', ('六道觉', '购买万相赐福'): '购买万相赐福'}
