"""孔雀国·试炼入口。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_entry'
SCREEN_NAME = '孔雀国·试炼入口'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueEntryUI(UI):
    开启 = JTemplateMatch(template=['六道觉/开启.png'], roi=(1053, 529, 220, 186), threshold=[0.8])
    二次开启 = JTemplateMatch(template=['六道觉/二次开启.png'], roi=(1053, 529, 220, 186), threshold=[0.8])
    继续 = JTemplateMatch(template=['六道觉/继续.png'], roi=(1053, 529, 220, 186), threshold=[0.8])
    御神升级 = JTemplateMatch(template=['六道觉/御神升级.png'], roi=(355, 539, 185, 102), threshold=[0.8])

LOCATORS = JueEntryUI.locators()

LEGACY = {('六道觉', '二次开启'): '二次开启', ('六道觉', '开启'): '开启', ('六道觉', '御神升级'): '御神升级', ('六道觉', '继续'): '继续'}

CLICK_AREAS = {'御神升级': (998, 291, 264, 249)}

METADATA = {'二次开启': {'region': [1053, 529, 1273, 715], 'template': './img/六道觉/二次开启.bmp', 'threshold': 0.8},
 '开启': {'region': [1053, 529, 1273, 715], 'template': './img/六道觉/开启.bmp', 'threshold': 0.8},
 '御神升级': {'clickRegion': [998, 291, 1262, 540],
          'region': [355, 539, 540, 641],
          'template': './img/六道觉/御神升级.bmp',
          'threshold': 0.8},
 '继续': {'region': [1053, 529, 1273, 715], 'template': './img/六道觉/继续.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
FIXTURES = ('tests/fixtures/live/six_paths/expected.json',)


class ObservedJueEntryUI(JueEntryUI):
    孔雀国标题 = JTemplateMatch(template=['live/six_paths_peacock_lobby_title.png'], roi=(83, 12, 132, 57), threshold=[0.87])
    上阵提示 = JTemplateMatch(template=['六道觉/上阵提示.png'], roi=(505, 16, 335, 46), threshold=[0.90])
    开启灰色 = JCustomRecognition(
        roi=(1179, 607, 31, 25), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#d5d5d5', 'points': [[3, 11, '#d7d7d7'], [16, 15, '#d3d3d3'], [23, 2, '#d8d8d8']],
            'tolerance': 4, 'macMax': 1, 'estimateWidth': 24, 'estimateHeight': 16,
        },
    )
    御魂不全提示 = JOCR(roi=(433, 280, 416, 41), expected=[r'^队伍中存在御魂装配不全的式神[，,]?$'], threshold=0.35)


LOCATORS = ObservedJueEntryUI.locators()
