"""庭院的活动总览与本期版本入口。"""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'activity_overview'
SCREEN_NAME = '活动总览'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()


class ActivityOverviewUI(UI):
    标题 = JTemplateMatch(template=['live/activity_overview_title.png'], roi=(137, 6, 166, 60), threshold=[0.9])
    祸至无日横幅 = JTemplateMatch(template=['live/activity_overview_ultra_banner.png'], roi=(1016, 53, 170, 140),
                             threshold=[0.9])
    源氏秘造活动标签 = JTemplateMatch(template=['live/activity_overview_genji_row.png'],
                               roi=(40, 91, 170, 580), threshold=[0.91])
    源氏秘造活动 = JOCR(roi=(42, 91, 168, 580), expected=['^源氏秘造挑战$'], threshold=0.72)
    源氏秘造横幅 = JTemplateMatch(template=['live/activity_overview_genji_banner.png'],
                             roi=(761, 365, 377, 89), threshold=[0.89])
    前往活动 = JTemplateMatch(template=['live/activity_overview_enter.png'], roi=(1023, 610, 241, 95), threshold=[0.88])
    返回 = JTemplateMatch(template=['live/activity_back.png'], roi=(3, 4, 77, 67), threshold=[0.87])
    侧栏文字 = JOCR(roi=(4, 86, 206, 597), expected=['.+'], threshold=.70)


LOCATORS = ActivityOverviewUI.locators()
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
