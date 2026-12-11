"""香行域、净佛刹、错季森的选域、事件与关底结算。"""
from maa.pipeline import JOCR
from maaplus import UI
from ...shared_locators import DUNGEON_HEADER_TEXT

SCREEN_ID, SCREEN_NAME = 'six_paths_realm', '六道进阶试炼'
SCENARIO, SCENARIO_NAME = 'liudao', '六道之门·月之海'
FIXTURES = ()


class SixRealmUI(UI):
    标题 = DUNGEON_HEADER_TEXT
    副本 = JOCR(roi=(130, 96, 1040, 518), threshold=.76)
    岛屿 = JOCR(roi=(80, 165, 1120, 432), threshold=.76)
    操作 = JOCR(roi=(55, 300, 1215, 409), threshold=.78)


LOCATORS = SixRealmUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
