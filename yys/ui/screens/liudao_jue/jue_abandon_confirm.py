"""孔雀国·放弃试炼确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    SIX_PATHS_ABANDON_CONFIRM,
    SIX_PATHS_ABANDON_DIALOG,
)

SCREEN_ID = 'jue_abandon_confirm'
SCREEN_NAME = '孔雀国·放弃试炼确认弹窗'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()

class JueAbandonConfirmUI(UI):
    放弃弹窗 = SIX_PATHS_ABANDON_DIALOG
    放弃前行确认 = SIX_PATHS_ABANDON_CONFIRM

LOCATORS = JueAbandonConfirmUI.locators()

LEGACY = {('六道觉', '放弃前行确认'): '放弃前行确认', ('六道觉', '放弃弹窗'): '放弃弹窗'}
