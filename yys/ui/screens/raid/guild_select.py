"""寮突破选择阴阳寮页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'选择阴阳寮': {'region': [308, 196, 513, 311], 'template': './img/突破/寮突/选择阴阳寮.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
