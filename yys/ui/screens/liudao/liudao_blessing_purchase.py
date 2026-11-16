"""月之海·万相赐福购买弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_blessing_purchase'
SCREEN_NAME = '月之海·万相赐福购买弹窗'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoBlessingPurchaseUI(UI):
    确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(390, 178, 524, 402), threshold=[0.8])
    取消 = JTemplateMatch(template=['公用/通用取消按钮.png'], roi=(415, 391, 209, 83), threshold=[0.8])
    购买万相赐福 = JTemplateMatch(template=['六道椒图/购买万相赐福.png'], roi=(636, 284, 152, 54), threshold=[0.8])
    不再提醒 = JTemplateMatch(template=['公用/通用不再提醒未勾选.png'], roi=(506, 326, 197, 72), threshold=[0.8])

LOCATORS = LiudaoBlessingPurchaseUI.locators()

LEGACY = {('六道椒图', '不再提醒'): '不再提醒', ('六道椒图', '取消'): '取消', ('六道椒图', '确定'): '确定', ('六道椒图', '购买万相赐福'): '购买万相赐福'}

CLICK_AREAS = {}

METADATA = {'不再提醒': {'region': [506, 326, 703, 398], 'template': './img/公用/通用不再提醒未勾选.bmp', 'threshold': 0.8},
 '取消': {'region': [415, 391, 624, 474], 'template': './img/公用/通用取消按钮.bmp', 'threshold': 0.8},
 '确定': {'region': [390, 178, 914, 580], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8},
 '购买万相赐福': {'region': [636, 284, 788, 338], 'template': './img/六道椒图/购买万相赐福.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
