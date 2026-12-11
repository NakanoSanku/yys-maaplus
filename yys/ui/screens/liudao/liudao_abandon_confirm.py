"""月之海·放弃试炼确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    SIX_PATHS_ABANDON_CONFIRM,
    SIX_PATHS_ABANDON_DIALOG,
)

SCREEN_ID = 'liudao_abandon_confirm'
SCREEN_NAME = '月之海·放弃试炼确认弹窗'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class LiudaoAbandonConfirmUI(UI):
    放弃弹窗 = SIX_PATHS_ABANDON_DIALOG
    放弃前行确认 = SIX_PATHS_ABANDON_CONFIRM
    试炼确认标题 = JTemplateMatch(template=['live/liudao_trial_abandon_title.png'],
                              roi=(458, 253, 367, 112), threshold=[0.88])

LOCATORS = LiudaoAbandonConfirmUI.locators()

LEGACY = {('六道椒图', '放弃前行确认'): '放弃前行确认', ('六道椒图', '放弃弹窗'): '放弃弹窗'}
