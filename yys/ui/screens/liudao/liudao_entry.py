"""月之海·试炼入口。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import SIX_PATHS_GOD_UPGRADE

SCREEN_ID = 'liudao_entry'
SCREEN_NAME = '月之海·试炼入口'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ('tests/fixtures/live/liudao_entry/expected.json',)

class LiudaoEntryUI(UI):
    椒图开启 = JTemplateMatch(template=['六道椒图/椒图开启.png'], roi=(1085, 544, 189, 171), threshold=[0.8])
    御神升级 = SIX_PATHS_GOD_UPGRADE
    椒图继续 = JTemplateMatch(template=['六道椒图/椒图继续.png'], roi=(1085, 544, 189, 171), threshold=[0.8])
    椒图开启一 = JTemplateMatch(template=['六道椒图/椒图开启一.png'], roi=(1085, 544, 189, 171), threshold=[0.8])

LOCATORS = LiudaoEntryUI.locators()

LEGACY = {('六道椒图', '御神升级'): '御神升级', ('六道椒图', '椒图开启'): '椒图开启', ('六道椒图', '椒图开启一'): '椒图开启一', ('六道椒图', '椒图继续'): '椒图继续'}

CLICK_AREAS = {'御神升级': (998, 291, 264, 249)}

# BEGIN SCREEN CUSTOMIZATIONS
FIXTURES = ('tests/fixtures/live/six_paths/expected.json', 'tests/fixtures/live/liudao_entry/expected.json')

class ObservedLiudaoEntryUI(LiudaoEntryUI):
    月之海标题 = JTemplateMatch(template=['live/six_paths_moon_lobby_title.png'], roi=(88, 13, 131, 54), threshold=[0.87])
    六道玩法详情 = JTemplateMatch(template=['live/six_paths_rules.png', 'live/six_paths_peacock_rules.png'],
                                 roi=(966, 660, 128, 52), threshold=[0.86, 0.86])

LOCATORS = ObservedLiudaoEntryUI.locators()
