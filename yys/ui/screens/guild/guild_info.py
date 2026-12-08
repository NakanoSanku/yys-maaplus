"""阴阳寮信息页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'guild_info'
SCREEN_NAME = '阴阳寮信息页'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()

class GuildInfoUI(UI):
    神社 = JTemplateMatch(template=['一键每日/每周商店/神社.png'], roi=(1132, 336, 131, 143), threshold=[0.8])

LOCATORS = GuildInfoUI.locators()

LEGACY = {('每周商店', '神社'): '神社'}
