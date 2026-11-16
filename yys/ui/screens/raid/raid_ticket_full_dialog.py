"""突破券已满提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'raid_ticket_full_dialog'
SCREEN_NAME = '突破券已满提示'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ()


class RaidTicketFullDialogUI(UI):
    结界挑战券满 = JTemplateMatch(template=['探索/结界挑战券满.png'], roi=(492, 9, 356, 41), threshold=[0.9])
    突破满票 = JTemplateMatch(template=['探索/突破满票.png'], roi=(888, 11, 73, 36), threshold=[0.9])

LOCATORS = RaidTicketFullDialogUI.locators()

LEGACY = {('探索', '突破满票'): '突破满票', ('探索', '结界挑战券满'): '结界挑战券满'}

CLICK_AREAS = {}

METADATA = {'突破满票': {'region': [888, 11, 961, 47], 'template': './img/探索/突破满票.bmp', 'threshold': 0.9},
 '结界挑战券满': {'region': [492, 9, 848, 50], 'template': './img/探索/结界挑战券满.bmp', 'threshold': 0.9}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
