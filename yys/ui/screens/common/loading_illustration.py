"""过场插画。"""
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
