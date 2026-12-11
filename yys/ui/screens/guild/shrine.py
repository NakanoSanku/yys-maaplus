"""阴阳寮神社页。"""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'shrine'
SCREEN_NAME = '阴阳寮神社页'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ('tests/fixtures/live/shrine/expected.json',)

class ShrineUI(UI):
    神社页签 = JTemplateMatch(template=['一键每日/每周商店/功勋商店.png'], roi=(1152, 346, 88, 136), threshold=[0.8])

LOCATORS = ShrineUI.locators()

LEGACY = {('每周商店', '功勋商店'): '功勋商店牌题'}

CLICK_AREAS = {'功勋商店牌题': (675, 435, 162, 145), '功勋商店标题': (675, 435, 162, 145)}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/merit_shop/expected.json',)

class ShrineEntranceUI(UI):
    神社返回 = JTemplateMatch(template=['live/wave4_tour_shrine_back.png'], roi=(8, 5, 75, 64), threshold=[.88])
    功勋商店卡片 = JTemplateMatch(template=['一键每日/每周商店/神社功勋商品入口.png'],
                             roi=(646, 456, 218, 113), threshold=[.86])
    功勋商店牌题 = JTemplateMatch(template=['live/wave4_shrine_merit.png'], roi=(666, 413, 178, 56), threshold=[.89])
    道馆卡片 = JOCR(roi=(437, 159, 147, 69), expected=['^道馆$'], threshold=.76)
    # Sparkles pass over the item art while the title remains steady.
    功勋商店标题 = JOCR(roi=(668, 418, 170, 48), expected=['^功勋商店$'], threshold=.76)

LOCATORS.update(ShrineEntranceUI.locators())


class ReviewedCaptureUI(UI):
    首领退治入口 = JTemplateMatch(template=['live/calibrated/shrine/435382fd95ce50ff552b.png'], roi=(659, 161, 196, 163), threshold=[0.90])
    阴阳寮宴会入口 = JTemplateMatch(template=['live/calibrated/shrine/b14590c27ef7eaaf02c0.png'], roi=(899, 160, 206, 165), threshold=[0.90])
    祈愿页签 = JTemplateMatch(template=['live/calibrated/shrine/6c0eb2b366d5f47e983c.png'], roi=(1162, 233, 83, 115), threshold=[0.90])

LOCATORS.update(ReviewedCaptureUI.locators())
