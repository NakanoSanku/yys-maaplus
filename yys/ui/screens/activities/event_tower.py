"""阶段活动的层数、消耗模式和通关收据。"""
from maa.pipeline import JOCR
from maaplus import UI

SCREEN_ID, SCREEN_NAME = 'event_tower', '活动爬塔'
SCENARIO, SCENARIO_NAME = 'activities', '活动与竞猜'
FIXTURES = ()


class EventTowerUI(UI):
    标题 = JOCR(roi=(0, 0, 1280, 180), threshold=.78)
    楼层 = JOCR(roi=(0, 75, 690, 235), threshold=.78)
    档位 = JOCR(roi=(100, 100, 1130, 310), threshold=.78)
    操作 = JOCR(roi=(85, 320, 1185, 390), threshold=.78)


LOCATORS = EventTowerUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
