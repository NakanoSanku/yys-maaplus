"""式神录。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import UPPER_RIGHT_RED_CLOSE

SCREEN_ID = 'shikigami_list'
SCREEN_NAME = '式神录'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ('tests/fixtures/live/shikigami_return/expected.json',)

class ShikigamiListUI(UI):
    式神录 = JTemplateMatch(template=['奉纳御魂/式神录.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    活动式神录 = JTemplateMatch(template=['活动/活动式神录.png'], roi=(630, 280, 637, 433), threshold=[0.8])
    活动式神录一 = JTemplateMatch(template=['活动/活动式神录一.png'], roi=(630, 280, 637, 433), threshold=[0.8])
    大红叉 = UPPER_RIGHT_RED_CLOSE
    式神上锁 = JTemplateMatch(template=['奉纳御魂/式神上锁.png'], roi=(560, 74, 82, 601), threshold=[0.8])
    式神解锁 = JTemplateMatch(template=['奉纳御魂/式神解锁.png'], roi=(560, 74, 82, 601), threshold=[0.8])

LOCATORS = ShikigamiListUI.locators()

LEGACY = {('清理御魂', '大红叉'): '大红叉',
 ('清理御魂', '式神上锁'): '式神上锁',
 ('清理御魂', '式神录'): '式神录',
 ('清理御魂', '式神解锁'): '式神解锁',
 ('清理御魂', '活动式神录'): '活动式神录',
 ('清理御魂', '活动式神录一'): '活动式神录一'}
