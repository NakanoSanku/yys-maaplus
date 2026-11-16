"""皮肤推广页。只包含此画面的识别数据。"""
from maa.pipeline import JTemplateMatch, JOCR
from maaplus import UI

SCREEN_ID = 'skin_promotion'
SCREEN_NAME = '皮肤推广页'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ()
class SkinPromotionUI(UI):
    pass

LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
LOCATORS = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class SkinPromotionUI(SkinPromotionUI):
    skin_promotion = JTemplateMatch(
        template=['live/skin_promotion_title.png'], roi=(460, 10, 390, 90), threshold=[0.9]
    )
    skin_promotion_close = JTemplateMatch(
        template=['live/skin_promotion_close.png'], roi=(1165, 20, 80, 75), threshold=[0.85]
    )

LOCATORS = SkinPromotionUI.locators()

def close_skin_promotion(tick):
    if tick.match(SkinPromotionUI.skin_promotion):
        close = tick.match(SkinPromotionUI.skin_promotion_close)
        if close:
            return close.click()
    return False
