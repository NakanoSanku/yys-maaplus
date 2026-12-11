"""祸至无日活动页上的超鬼王入口及活动结束提示。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI
from ...shared_locators import ACTIVITY_BACK_ARROW

SCREEN_ID = 'ultra_campaign'
SCREEN_NAME = '祸至无日'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

class UltraCampaignUI(UI):
    标题 = JTemplateMatch(template=['live/ultra_campaign_title.png'], roi=(137, 7, 164, 62), threshold=[0.9])
    返回 = ACTIVITY_BACK_ARROW
    超鬼王入口 = JTemplateMatch(template=['live/ultra_campaign_entry.png'], roi=(985, 149, 40, 124), threshold=[0.9])
    活动已结束 = JTemplateMatch(template=['live/ultra_activity_ended.png'], roi=(541, 210, 203, 56), threshold=[0.88])

LOCATORS = UltraCampaignUI.locators()
LEGACY = {}
CLICK_AREAS = {'超鬼王入口': (914, 153, 59, 61)}
