"""过场插画。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'loading_illustration'
SCREEN_NAME = '过场插画'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()


class LoadingIllustrationUI(UI):
    过场插画 = JTemplateMatch(template=['游戏弹窗处理/过场插画.png'], roi=(523, 678, 260, 42), threshold=[0.8])

LOCATORS = LoadingIllustrationUI.locators()

LEGACY = {('监听游戏异常', '过场插画'): '过场插画'}

CLICK_AREAS = {}

METADATA = {'过场插画': {'region': [523, 678, 783, 720], 'template': './img/游戏弹窗处理/过场插画.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
