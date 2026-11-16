"""个人突破刷新确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'personal_refresh_dialog'
SCREEN_NAME = '个人突破刷新确认弹窗'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ()


class PersonalRefreshDialogUI(UI):
    刷新确认 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(415, 226, 461, 304), threshold=[0.8])

LOCATORS = PersonalRefreshDialogUI.locators()

LEGACY = {('个人突破', '刷新确认'): '刷新确认'}

CLICK_AREAS = {}

METADATA = {'刷新确认': {'region': [415, 226, 876, 530], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
