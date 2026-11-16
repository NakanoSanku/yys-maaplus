"""业原火失败页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'sougenbi_failure'
SCREEN_NAME = '业原火失败页'
SCENARIO = 'soul'
SCENARIO_NAME = '御魂与业原火'
FIXTURES = ()


class SougenbiFailureUI(UI):
    imageTemplates_业原火失败 = JTemplateMatch(template=['副本/业原火/业原火失败.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_业原火失败结算 = JTemplateMatch(template=['结算/失败结算通用.png'], roi=(311, 428, 202, 181), threshold=[0.8])

LOCATORS = SougenbiFailureUI.locators()

LEGACY = {('结算', 'imageTemplates/业原火失败'): 'imageTemplates_业原火失败', ('结算', 'settlements/业原火失败结算'): 'settlements_业原火失败结算'}

CLICK_AREAS = {}

METADATA = {'imageTemplates_业原火失败': {'template': './img/副本/业原火/业原火失败.bmp'},
 'settlements_业原火失败结算': {'region': [311, 428, 513, 609], 'template': './img/结算/失败结算通用.bmp', 'threshold': 0.8}}

SETTLEMENTS = {'settlements_业原火失败结算': {'areas': [(921, 355, 340, 190)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
