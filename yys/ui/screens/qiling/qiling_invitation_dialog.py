"""契灵邀请弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'qiling_invitation_dialog'
SCREEN_NAME = '契灵邀请弹窗'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ()


class QilingInvitationDialogUI(UI):
    契灵邀请 = JTemplateMatch(template=['副本/契灵/契灵邀请.png'], roi=(12, 226, 486, 70), threshold=[0.8])
    契灵邀请1 = JTemplateMatch(template=['副本/契灵/契灵邀请1.png'], roi=(12, 226, 486, 70), threshold=[0.8])
    接受邀请1 = JTemplateMatch(template=['副本/副本组队/接受邀请1.png'], roi=(2, 214, 350, 83), threshold=[0.8])
    接受邀请2 = JTemplateMatch(template=['副本/副本组队/接受邀请2.png'], roi=(2, 214, 350, 83), threshold=[0.8])
    自动接受邀请 = JTemplateMatch(template=['副本/副本组队/自动接受邀请.png'], roi=(2, 214, 350, 83), threshold=[0.8])
    自动接受邀请1 = JTemplateMatch(template=['副本/副本组队/自动接受邀请1.png'], roi=(2, 214, 350, 83), threshold=[0.8])

LOCATORS = QilingInvitationDialogUI.locators()

LEGACY = {('契灵', '契灵邀请'): '契灵邀请',
 ('契灵', '契灵邀请1'): '契灵邀请1',
 ('契灵', '接受邀请1'): '接受邀请1',
 ('契灵', '接受邀请2'): '接受邀请2',
 ('契灵', '自动接受邀请'): '自动接受邀请',
 ('契灵', '自动接受邀请1'): '自动接受邀请1'}

CLICK_AREAS = {}

METADATA = {'契灵邀请': {'region': [12, 226, 498, 296], 'template': './img/副本/契灵/契灵邀请.bmp', 'threshold': 0.8},
 '契灵邀请1': {'region': [12, 226, 498, 296], 'template': './img/副本/契灵/契灵邀请1.bmp', 'threshold': 0.8},
 '接受邀请1': {'region': [2, 214, 352, 297], 'template': './img/副本/副本组队/接受邀请1.bmp', 'threshold': 0.8},
 '接受邀请2': {'region': [2, 214, 352, 297], 'template': './img/副本/副本组队/接受邀请2.bmp', 'threshold': 0.8},
 '自动接受邀请': {'region': [2, 214, 352, 297], 'template': './img/副本/副本组队/自动接受邀请.bmp', 'threshold': 0.8},
 '自动接受邀请1': {'region': [2, 214, 352, 297], 'template': './img/副本/副本组队/自动接受邀请1.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
