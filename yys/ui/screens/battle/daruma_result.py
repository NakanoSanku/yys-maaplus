"""通用达摩奖励页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'daruma_result'
SCREEN_NAME = '通用达摩奖励页'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class DarumaResultUI(UI):
    imageTemplates_通用达摩奖励 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    imageTemplates_达摩奖励 = JTemplateMatch(template=['结算/达摩奖励.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_经验本达摩奖励 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(478, 540, 126, 111), threshold=[0.8])
    settlements_通用达摩奖励 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(478, 540, 126, 111), threshold=[0.8])
    settlements_寮突达摩结算 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(461, 521, 151, 146), threshold=[0.8])
    settlements_个突达摩结算 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(472, 554, 145, 101), threshold=[0.8])
    settlements_契灵达摩结算 = JTemplateMatch(template=['结算/通用达摩奖励.png'], roi=(472, 554, 145, 101), threshold=[0.8])
    settlements_单人副本结算 = JTemplateMatch(template=['结算/数据统计.png'], roi=(20, 21, 435, 646), threshold=[0.8])
    settlements_settleReward = JTemplateMatch(template=['结算/达摩奖励.png'], roi=(389, 335, 481, 355), threshold=[0.8])

LOCATORS = DarumaResultUI.locators()

LEGACY = {('结算', 'imageTemplates/达摩奖励'): 'imageTemplates_达摩奖励',
 ('结算', 'imageTemplates/通用达摩奖励'): 'imageTemplates_通用达摩奖励',
 ('结算', 'settlements/settleReward'): 'settlements_settleReward',
 ('结算', 'settlements/个突达摩结算'): 'settlements_个突达摩结算',
 ('结算', 'settlements/单人副本结算'): 'settlements_单人副本结算',
 ('结算', 'settlements/契灵达摩结算'): 'settlements_契灵达摩结算',
 ('结算', 'settlements/寮突达摩结算'): 'settlements_寮突达摩结算',
 ('结算', 'settlements/经验本达摩奖励'): 'settlements_经验本达摩奖励',
 ('结算', 'settlements/通用达摩奖励'): 'settlements_通用达摩奖励'}

CLICK_AREAS = {}

METADATA = {'imageTemplates_达摩奖励': {'template': './img/结算/达摩奖励.bmp'},
 'imageTemplates_通用达摩奖励': {'template': './img/结算/通用达摩奖励.bmp'},
 'settlements_settleReward': {'region': [389, 335, 870, 690],
                              'template': './img/结算/达摩奖励.bmp',
                              'threshold': 0.8},
 'settlements_个突达摩结算': {'region': [472, 554, 617, 655], 'template': './img/结算/通用达摩奖励.bmp', 'threshold': 0.8},
 'settlements_单人副本结算': {'region': [20, 21, 455, 667], 'template': './img/结算/数据统计.bmp', 'threshold': 0.8},
 'settlements_契灵达摩结算': {'region': [472, 554, 617, 655], 'template': './img/结算/通用达摩奖励.bmp', 'threshold': 0.8},
 'settlements_寮突达摩结算': {'region': [461, 521, 612, 667], 'template': './img/结算/通用达摩奖励.bmp', 'threshold': 0.8},
 'settlements_经验本达摩奖励': {'region': [478, 540, 604, 651], 'template': './img/结算/通用达摩奖励.bmp', 'threshold': 0.8},
 'settlements_通用达摩奖励': {'region': [478, 540, 604, 651], 'template': './img/结算/通用达摩奖励.bmp', 'threshold': 0.8}}

SETTLEMENTS = {'settlements_settleReward': {'areas': [(1009, 517, 264, 195), (1149, 395, 113, 300)], 'method': 1},
 'settlements_个突达摩结算': {'areas': [(1136, 280, 52, 260), (55, 430, 84, 164), (114, 34, 353, 97)], 'method': 1},
 'settlements_单人副本结算': {'areas': [(1093, 390, 174, 319)], 'method': 1},
 'settlements_契灵达摩结算': {'areas': [(1143, 72, 121, 332), (776, 330, 326, 204)], 'method': 1},
 'settlements_寮突达摩结算': {'areas': [(1087, 151, 102, 506), (109, 127, 123, 421)], 'method': 1},
 'settlements_经验本达摩奖励': {'areas': [(884, 94, 382, 436), (298, 567, 478, 146)], 'method': 1},
 'settlements_通用达摩奖励': {'areas': [(1054, 177, 201, 404)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
