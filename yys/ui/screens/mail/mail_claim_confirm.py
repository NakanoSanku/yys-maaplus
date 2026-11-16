"""邮箱全部领取确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'mail_claim_confirm'
SCREEN_NAME = '邮箱全部领取确认弹窗'
SCENARIO = 'mail'
SCENARIO_NAME = '邮箱'
FIXTURES = ()


class MailClaimConfirmUI(UI):
    全部领取确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(632, 110, 255, 574), threshold=[0.8])

LOCATORS = MailClaimConfirmUI.locators()

LEGACY = {('领取邮箱', '全部领取确定'): '全部领取确定'}

CLICK_AREAS = {}

METADATA = {'全部领取确定': {'region': [632, 110, 887, 684], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
