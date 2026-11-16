"""阴阳寮信息页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'神社': {'disableGesture': True,
        'region': [1132, 336, 1263, 479],
        'template': './img/一键每日/每周商店/神社.bmp',
        'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
