"""御灵失败结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'spirit_failure'
SCREEN_NAME = '御灵失败结算页'
SCENARIO = 'spirit'
SCENARIO_NAME = '御灵'
FIXTURES = ()


class SpiritFailureUI(UI):
    御灵失败 = JTemplateMatch(template=['副本/御灵/御灵失败.png'], roi=(311, 428, 202, 181), threshold=[0.8])
    imageTemplates_御灵失败 = JTemplateMatch(template=['副本/御灵/御灵失败.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_御灵失败结算 = JTemplateMatch(template=['结算/失败结算通用.png'], roi=(311, 428, 202, 181), threshold=[0.8])

LOCATORS = SpiritFailureUI.locators()

LEGACY = {('御灵', '御灵失败'): '御灵失败',
 ('结算', 'imageTemplates/御灵失败'): 'imageTemplates_御灵失败',
 ('结算', 'settlements/御灵失败结算'): 'settlements_御灵失败结算'}

CLICK_AREAS = {'御灵失败': (952, 301, 306, 249)}

METADATA = {'imageTemplates_御灵失败': {'template': './img/副本/御灵/御灵失败.bmp'},
 'settlements_御灵失败结算': {'region': [311, 428, 513, 609], 'template': './img/结算/失败结算通用.bmp', 'threshold': 0.8},
 '御灵失败': {'clickRegion': [952, 301, 1258, 550],
          'disableGesture': True,
          'region': [311, 428, 513, 609],
          'template': './img/副本/御灵/御灵失败.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {'settlements_御灵失败结算': {'areas': [(952, 301, 306, 249)], 'method': 1}}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
