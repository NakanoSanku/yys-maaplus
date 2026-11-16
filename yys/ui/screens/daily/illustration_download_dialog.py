"""插画下载弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'illustration_download_dialog'
SCREEN_NAME = '插画下载弹窗'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()


class IllustrationDownloadDialogUI(UI):
    分享蓝票_插画下载 = JTemplateMatch(template=['一键每日/插画下载.png'], roi=(666, 442, 239, 143), threshold=[0.8])

LOCATORS = IllustrationDownloadDialogUI.locators()

LEGACY = {('一键每日', '分享蓝票_插画下载'): '分享蓝票_插画下载'}

CLICK_AREAS = {'分享蓝票_插画下载': (537, 385, 24, 26)}

METADATA = {'分享蓝票_插画下载': {'clickRegion': [537, 385, 561, 411],
               'disableGesture': True,
               'region': [666, 442, 905, 585],
               'template': './img/一键每日/插画下载.png',
               'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class IllustrationDownloadDialogUI(IllustrationDownloadDialogUI):
    illustration_download_title = JTemplateMatch(
        template=['live/illustration_download_title.png'], roi=(560, 160, 160, 70), threshold=[0.9]
    )
    illustration_download_cancel = JTemplateMatch(
        template=['live/illustration_download_cancel.png'], roi=(400, 470, 175, 80), threshold=[0.9]
    )
    illustration_download_unchecked = JTemplateMatch(
        template=['live/illustration_download_unchecked.png'], roi=(515, 365, 65, 65), threshold=[0.9]
    )

LOCATORS = IllustrationDownloadDialogUI.locators()
