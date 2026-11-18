"""月之海·试炼入口。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_entry'
SCREEN_NAME = '月之海·试炼入口'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoEntryUI(UI):
    椒图开启 = JTemplateMatch(template=['六道椒图/椒图开启.png'], roi=(1085, 544, 189, 171), threshold=[0.8])
    御神升级 = JTemplateMatch(template=['六道觉/御神升级.png'], roi=(355, 539, 185, 102), threshold=[0.8])
    椒图继续 = JTemplateMatch(template=['六道椒图/椒图继续.png'], roi=(1085, 544, 189, 171), threshold=[0.8])
    椒图开启一 = JTemplateMatch(template=['六道椒图/椒图开启一.png'], roi=(1085, 544, 189, 171), threshold=[0.8])

LOCATORS = LiudaoEntryUI.locators()

LEGACY = {('六道椒图', '御神升级'): '御神升级', ('六道椒图', '椒图开启'): '椒图开启', ('六道椒图', '椒图开启一'): '椒图开启一', ('六道椒图', '椒图继续'): '椒图继续'}

CLICK_AREAS = {'御神升级': (998, 291, 264, 249)}

METADATA = {'御神升级': {'clickRegion': [998, 291, 1262, 540],
          'region': [355, 539, 540, 641],
          'template': './img/六道觉/御神升级.bmp',
          'threshold': 0.8},
 '椒图开启': {'region': [1085, 544, 1274, 715], 'template': './img/六道椒图/椒图开启.bmp', 'threshold': 0.8},
 '椒图开启一': {'region': [1085, 544, 1274, 715], 'template': './img/六道椒图/椒图开启一.bmp', 'threshold': 0.8},
 '椒图继续': {'region': [1085, 544, 1274, 715], 'template': './img/六道椒图/椒图继续.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
FIXTURES = ('tests/fixtures/live/six_paths/expected.json',)


class ObservedLiudaoEntryUI(LiudaoEntryUI):
    月之海标题 = JTemplateMatch(template=['live/six_paths_moon_lobby_title.png'], roi=(88, 13, 131, 54), threshold=[0.87])
    六道玩法详情 = JTemplateMatch(template=['live/six_paths_rules.png', 'live/six_paths_peacock_rules.png'],
                                 roi=(966, 660, 128, 52), threshold=[0.86, 0.86])


LOCATORS = ObservedLiudaoEntryUI.locators()
