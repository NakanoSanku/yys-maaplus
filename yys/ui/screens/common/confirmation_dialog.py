"""通用确认弹窗。只包含此画面的识别数据。"""
from dataclasses import asdict

from maa.pipeline import JOCR, JOr, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'confirmation_dialog'
SCREEN_NAME = '通用确认弹窗'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ('tests/fixtures/live/qiling_search_settings/expected.json',)
class ConfirmationDialogUI(UI):
    pass

LEGACY = {}
LOCATORS = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class ConfirmationDialogUI(ConfirmationDialogUI):
    取消按钮外观 = JTemplateMatch(
        template=['live/qiling_search_settings_cancel.png', '公用/通用取消按钮.png'],
        roi=(300, 300, 650, 350), threshold=[.91, .92],
    )
    cancel = JOr(any_of=[
        {'recognition': {'type': 'TemplateMatch', 'param': asdict(取消按钮外观)}},
        {'recognition': {'type': 'OCR', 'param': asdict(
            JOCR(roi=(300, 300, 650, 350), expected=['^取消$'], threshold=.90))}},
    ])

LOCATORS = ConfirmationDialogUI.locators()
