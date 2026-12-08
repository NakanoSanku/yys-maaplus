"""探索退出确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'explore_exit_dialog'
SCREEN_NAME = '探索退出确认弹窗'
SCENARIO = 'exploration'
SCENARIO_NAME = '探索'
FIXTURES = ('tests/fixtures/live/exploration_exit/expected.json',)

class ExploreExitDialogUI(UI):
    探索退出按钮 = JTemplateMatch(template=['探索/探索退出按钮.png'], roi=(3, 3, 225, 82), threshold=[0.8])
    探索_退出确认 = JTemplateMatch(template=['探索/确认.png'], roi=(639, 327, 268, 184), threshold=[0.8])
    探索退出战斗 = JTemplateMatch(template=['探索/探索退出战斗.png'], roi=(513, 289, 237, 63), threshold=[0.8])

LOCATORS = ExploreExitDialogUI.locators()

LEGACY = {('探索', '探索_退出确认'): '探索_退出确认', ('探索', '探索退出战斗'): '探索退出战斗', ('探索', '探索退出按钮'): '探索退出按钮'}
