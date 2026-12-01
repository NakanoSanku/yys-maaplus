"""组队邀请弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'team_invitation_dialog'
SCREEN_NAME = '组队邀请弹窗'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()


class TeamInvitationDialogUI(UI):
    个人突破_御魂邀请 = JTemplateMatch(template=['副本/副本组队/御魂邀请.png'], roi=(184, 138, 233, 462), threshold=[0.9])
    接受邀请1 = JTemplateMatch(template=['副本/副本组队/接受邀请1.png'], roi=(3, 91, 394, 479), threshold=[0.8])
    接受邀请2 = JTemplateMatch(template=['副本/副本组队/接受邀请2.png'], roi=(3, 91, 394, 479), threshold=[0.8])
    自动接受邀请 = JTemplateMatch(template=['副本/副本组队/自动接受邀请.png'], roi=(3, 91, 394, 479), threshold=[0.8])
    自动接受邀请1 = JTemplateMatch(template=['副本/副本组队/自动接受邀请1.png'], roi=(3, 91, 394, 479), threshold=[0.8])
    副本组队_御魂邀请 = JTemplateMatch(template=['副本/副本组队/御魂邀请.png'], roi=(184, 138, 233, 462), threshold=[0.9])
    御魂邀请1 = JTemplateMatch(template=['副本/副本组队/御魂邀请1.png'], roi=(172, 102, 267, 467), threshold=[0.8])
    日轮邀请 = JTemplateMatch(template=['副本/副本组队/日轮邀请.png'], roi=(184, 138, 233, 462), threshold=[0.9])
    永生之海邀请 = JTemplateMatch(template=['副本/副本组队/永生之海邀请.png'], roi=(184, 138, 233, 462), threshold=[0.9])
    觉醒邀请 = JTemplateMatch(template=['副本/副本组队/觉醒邀请.png'], roi=(184, 138, 233, 462), threshold=[0.9])

LOCATORS = TeamInvitationDialogUI.locators()

LEGACY = {('个人突破', '御魂邀请'): '个人突破_御魂邀请',
 ('副本组队', '御魂邀请'): '副本组队_御魂邀请',
 ('副本组队', '御魂邀请1'): '御魂邀请1',
 ('副本组队', '接受邀请1'): '接受邀请1',
 ('副本组队', '接受邀请2'): '接受邀请2',
 ('副本组队', '日轮邀请'): '日轮邀请',
 ('副本组队', '永生之海邀请'): '永生之海邀请',
 ('副本组队', '自动接受邀请'): '自动接受邀请',
 ('副本组队', '自动接受邀请1'): '自动接受邀请1',
 ('副本组队', '觉醒邀请'): '觉醒邀请'}

CLICK_AREAS = {}

METADATA = {'个人突破_御魂邀请': {'region': [184, 138, 417, 600], 'template': './img/副本/副本组队/御魂邀请.bmp', 'threshold': 0.9},
 '副本组队_御魂邀请': {'region': [184, 138, 417, 600], 'template': './img/副本/副本组队/御魂邀请.bmp', 'threshold': 0.9},
 '御魂邀请1': {'region': [172, 102, 439, 569], 'template': './img/副本/副本组队/御魂邀请1.bmp', 'threshold': 0.8},
 '接受邀请1': {'region': [3, 91, 397, 570], 'template': './img/副本/副本组队/接受邀请1.bmp', 'threshold': 0.8},
 '接受邀请2': {'region': [3, 91, 397, 570], 'template': './img/副本/副本组队/接受邀请2.bmp', 'threshold': 0.8},
 '日轮邀请': {'region': [184, 138, 417, 600], 'template': './img/副本/副本组队/日轮邀请.bmp', 'threshold': 0.9},
 '永生之海邀请': {'region': [184, 138, 417, 600], 'template': './img/副本/副本组队/永生之海邀请.bmp', 'threshold': 0.9},
 '自动接受邀请': {'region': [3, 91, 397, 570], 'template': './img/副本/副本组队/自动接受邀请.bmp', 'threshold': 0.8},
 '自动接受邀请1': {'region': [3, 91, 397, 570], 'template': './img/副本/副本组队/自动接受邀请1.bmp', 'threshold': 0.8},
 '觉醒邀请': {'region': [184, 138, 417, 600], 'template': './img/副本/副本组队/觉醒邀请.bmp', 'threshold': 0.9}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

TEAM_INVITATION_KEYS = ('御魂邀请', '御魂邀请1', '觉醒邀请', '日轮邀请', '永生之海邀请')
