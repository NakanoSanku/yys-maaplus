"""式神录。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'shikigami_list'
SCREEN_NAME = '式神录'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()


class ShikigamiListUI(UI):
    式神录 = JTemplateMatch(template=['奉纳御魂/式神录.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    活动式神录 = JTemplateMatch(template=['活动/活动式神录.png'], roi=(630, 280, 637, 433), threshold=[0.8])
    活动式神录一 = JTemplateMatch(template=['活动/活动式神录一.png'], roi=(630, 280, 637, 433), threshold=[0.8])
    大红叉 = JTemplateMatch(template=['奉纳御魂/大红叉.png'], roi=(1135, 75, 130, 115), threshold=[0.6])
    式神上锁 = JTemplateMatch(template=['奉纳御魂/式神上锁.png'], roi=(560, 74, 82, 601), threshold=[0.8])
    式神解锁 = JTemplateMatch(template=['奉纳御魂/式神解锁.png'], roi=(560, 74, 82, 601), threshold=[0.8])

LOCATORS = ShikigamiListUI.locators()

LEGACY = {('清理御魂', '大红叉'): '大红叉',
 ('清理御魂', '式神上锁'): '式神上锁',
 ('清理御魂', '式神录'): '式神录',
 ('清理御魂', '式神解锁'): '式神解锁',
 ('清理御魂', '活动式神录'): '活动式神录',
 ('清理御魂', '活动式神录一'): '活动式神录一'}

CLICK_AREAS = {}

METADATA = {'大红叉': {'region': [1135, 75, 1265, 190], 'template': './img/奉纳御魂/大红叉.bmp', 'threshold': 0.6},
 '式神上锁': {'region': [560, 74, 642, 675], 'template': './img/奉纳御魂/式神上锁.bmp', 'threshold': 0.8},
 '式神录': {'template': './img/奉纳御魂/式神录.bmp', 'threshold': 0.8},
 '式神解锁': {'region': [560, 74, 642, 675], 'template': './img/奉纳御魂/式神解锁.bmp', 'threshold': 0.8},
 '活动式神录': {'region': [630, 280, 1267, 713], 'template': './img/活动/活动式神录.bmp', 'threshold': 0.8},
 '活动式神录一': {'region': [630, 280, 1267, 713], 'template': './img/活动/活动式神录一.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
