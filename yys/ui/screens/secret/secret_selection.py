"""秘闻副本选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'secret_selection'
SCREEN_NAME = '秘闻副本选择页'
SCENARIO = 'secret'
SCENARIO_NAME = '秘闻副本'
FIXTURES = ()


class SecretSelectionUI(UI):
    选择秘闻 = JTemplateMatch(template=['副本/秘闻副本/进入秘闻.png'], roi=(1101, 570, 165, 139), threshold=[0.8])
    进入秘闻 = JTemplateMatch(template=['副本/秘闻副本/进入秘闻.png'], roi=(1101, 570, 165, 139), threshold=[0.8])

LOCATORS = SecretSelectionUI.locators()

LEGACY = {('秘闻副本', '进入秘闻'): '进入秘闻', ('秘闻副本', '选择秘闻'): '选择秘闻'}

CLICK_AREAS = {'选择秘闻': (176, 166, 260, 71)}

METADATA = {'进入秘闻': {'disableGesture': True,
          'region': [1101, 570, 1266, 709],
          'template': './img/副本/秘闻副本/进入秘闻.bmp',
          'threshold': 0.8},
 '选择秘闻': {'clickRegion': [176, 166, 436, 237],
          'disableGesture': True,
          'region': [1101, 570, 1266, 709],
          'template': './img/副本/秘闻副本/进入秘闻.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
