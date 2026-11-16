"""通用确认弹窗。只包含此画面的识别数据。"""
from maa.pipeline import JTemplateMatch, JOCR
from maaplus import UI

SCREEN_ID = 'confirmation_dialog'
SCREEN_NAME = '通用确认弹窗'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()
class ConfirmationDialogUI(UI):
    pass

LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
LOCATORS = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class ConfirmationDialogUI(ConfirmationDialogUI):
    cancel = JOCR(roi=(300, 300, 650, 350), expected=['^取消$'], threshold=0.9)

LOCATORS = ConfirmationDialogUI.locators()
