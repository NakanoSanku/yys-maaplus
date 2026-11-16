"""御灵胜利结算页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'spirit_result'
SCREEN_NAME = '御灵胜利结算页'
SCENARIO = 'spirit'
SCENARIO_NAME = '御灵'
FIXTURES = ('tests/fixtures/live/spirit_result_御灵胜利结算/expected.json',)


class SpiritResultUI(UI):
    御灵结算 = JTemplateMatch(template=['副本/御灵/御灵结算.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    imageTemplates_御灵结算 = JTemplateMatch(template=['副本/御灵/御灵结算.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    settlements_御灵胜利结算 = JTemplateMatch(template=['副本/御灵/御灵结算.png'], roi=(67, 537, 204, 93), threshold=[0.8])

LOCATORS = SpiritResultUI.locators()

LEGACY = {('御灵', '御灵结算'): '御灵结算',
 ('结算', 'imageTemplates/御灵结算'): 'imageTemplates_御灵结算',
 ('结算', 'settlements/御灵胜利结算'): 'settlements_御灵胜利结算'}

CLICK_AREAS = {'御灵结算': (952, 301, 306, 249)}

METADATA = {'imageTemplates_御灵结算': {'template': './img/副本/御灵/御灵结算.bmp'},
 'settlements_御灵胜利结算': {'region': [67, 537, 271, 630], 'template': './img/副本/御灵/御灵结算.bmp', 'threshold': 0.8},
 '御灵结算': {'clickRegion': [952, 301, 1258, 550],
          'disableGesture': True,
          'region': [0, 0, 1280, 720],
          'template': './img/副本/御灵/御灵结算.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {'settlements_御灵胜利结算': {'areas': [(952, 301, 306, 249)], 'method': 1}}

DATA = {('御灵', '结算点击区域'): [952, 301, 1258, 550]}

# BEGIN SCREEN CUSTOMIZATIONS
