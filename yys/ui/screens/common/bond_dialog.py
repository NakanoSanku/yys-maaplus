"""羁绊提升弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bond_dialog'
SCREEN_NAME = '羁绊提升弹窗'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()

class BondDialogUI(UI):
    羁绊提升 = JTemplateMatch(template=['一键每日/羁绊提升.png'], roi=(1014, 521, 155, 101), threshold=[0.8])

LOCATORS = BondDialogUI.locators()

LEGACY = {('一键每日', '羁绊提升'): '羁绊提升'}

CLICK_AREAS = {'羁绊提升': (1143, 77, 35, 34)}
