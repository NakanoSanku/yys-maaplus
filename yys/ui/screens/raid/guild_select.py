"""寮突破选择阴阳寮页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'guild_select'
SCREEN_NAME = '寮突破选择阴阳寮页'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ()

class GuildSelectUI(UI):
    选择阴阳寮 = JTemplateMatch(template=['突破/寮突/选择阴阳寮.png'], roi=(308, 196, 205, 115), threshold=[0.8])

LOCATORS = GuildSelectUI.locators()

LEGACY = {('寮突', '选择阴阳寮'): '选择阴阳寮'}
