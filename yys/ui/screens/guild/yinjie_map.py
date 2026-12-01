"""狩猎战地图的阴界之门卡片。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'yinjie_map'
SCREEN_NAME = '狩猎战·阴界之门地图'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()


class YinjieMapUI(UI):
    标题 = JTemplateMatch(template=['live/yinjie_map_title.png'], roi=(450, 5, 392, 64), threshold=[0.90])
    阴界之门入口 = JTemplateMatch(template=['live/yinjie_map_entry.png'], roi=(1159, 600, 120, 46), threshold=[0.91])
    返回 = JTemplateMatch(template=['live/yinjie_map_back.png'], roi=(5, 3, 92, 75), threshold=[0.90])


LOCATORS = YinjieMapUI.locators()
LEGACY = {}
CLICK_AREAS = {'阴界之门入口': (1072, 612, 75, 74)}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
