"""月之海·双倍宝箱弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_double_chest'
SCREEN_NAME = '月之海·双倍宝箱弹窗'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoDoubleChestUI(UI):
    双倍宝箱取消 = JTemplateMatch(template=['六道椒图/消耗.png'], roi=(563, 228, 68, 35), threshold=[0.7])
    双倍宝箱使用 = JTemplateMatch(template=['六道椒图/消耗.png'], roi=(563, 228, 68, 35), threshold=[0.7])

LOCATORS = LiudaoDoubleChestUI.locators()

LEGACY = {('六道椒图', '双倍宝箱使用'): '双倍宝箱使用', ('六道椒图', '双倍宝箱取消'): '双倍宝箱取消'}

CLICK_AREAS = {'双倍宝箱使用': (652, 403, 161, 79), '双倍宝箱取消': (415, 391, 209, 83)}
