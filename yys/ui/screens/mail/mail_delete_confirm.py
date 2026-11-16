"""邮箱删除已读确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'mail_delete_confirm'
SCREEN_NAME = '邮箱删除已读确认弹窗'
SCENARIO = 'mail'
SCENARIO_NAME = '邮箱'
FIXTURES = ()


class MailDeleteConfirmUI(UI):
    不再提醒 = JTemplateMatch(template=['公用/通用不再提醒未勾选.png'], roi=(525, 344, 73, 56), threshold=[0.8])
    不再提醒已勾选 = JTemplateMatch(template=['公用/通用不再提醒已勾选.png'], roi=(525, 344, 73, 56), threshold=[0.8])

LOCATORS = MailDeleteConfirmUI.locators()

LEGACY = {('领取邮箱', '不再提醒'): '不再提醒', ('领取邮箱', '不再提醒已勾选'): '不再提醒已勾选'}

CLICK_AREAS = {'不再提醒已勾选': (677, 416, 151, 43)}

METADATA = {'不再提醒': {'region': [525, 344, 598, 400], 'template': './img/公用/通用不再提醒未勾选.bmp', 'threshold': 0.8},
 '不再提醒已勾选': {'clickRegion': [677, 416, 828, 459],
             'region': [525, 344, 598, 400],
             'template': './img/公用/通用不再提醒已勾选.bmp',
             'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
