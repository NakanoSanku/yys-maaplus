"""真·八岐大蛇的入口、楼层、大名单与战斗标记。"""
from maa.pipeline import JOCR
from maaplus import UI
from ...shared_locators import DUNGEON_HEADER_TEXT

SCREEN_ID, SCREEN_NAME = 'true_orochi', '真·八岐大蛇'
SCENARIO, SCENARIO_NAME = 'dungeons', '其他挑战副本'
FIXTURES = ()


class TrueOrochiUI(UI):
    标题 = DUNGEON_HEADER_TEXT
    楼层 = JOCR(roi=(0, 0, 660, 280), threshold=.78)
    入口列表 = JOCR(roi=(20, 98, 1240, 540), threshold=.78)
    操作 = JOCR(roi=(80, 280, 1200, 430), threshold=.78)
    待选式神 = JOCR(roi=(32, 110, 685, 445), threshold=.78)
    已选式神 = JOCR(roi=(727, 110, 520, 445), threshold=.78)
    敌方 = JOCR(roi=(280, 65, 930, 310), threshold=.78)


LOCATORS = TrueOrochiUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
