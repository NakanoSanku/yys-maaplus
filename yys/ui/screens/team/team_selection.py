"""组队副本选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'team_selection'
SCREEN_NAME = '组队副本选择页'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()


class TeamSelectionUI(UI):
    御魂选择 = JCustomRecognition(roi=(91, 84, 311, 620), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/副本组队/御魂选择.png'], 'thresholds': [0.8], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    御魂选择一 = JTemplateMatch(template=['副本/副本组队/御魂选择一.png'], roi=(91, 84, 311, 620), threshold=[0.8])
    层 = JTemplateMatch(template=['副本/副本组队/层.png'], roi=(386, 175, 203, 397), threshold=[0.8])
    御魂 = JTemplateMatch(template=['副本/副本组队/御魂列表标识.png'], roi=(400, 113, 178, 87), threshold=[0.8])
    组队选择界面 = JTemplateMatch(template=['副本/副本组队/组队选择界面.png'], roi=(10, 4, 233, 89), threshold=[0.8])
    魂十 = JTemplateMatch(template=['副本/副本组队/魂十.png'], roi=(380, 166, 214, 412), threshold=[0.8])
    魂十层 = JCustomRecognition(roi=(380, 166, 214, 412), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/副本组队/魂十层.png'], 'thresholds': [0.9], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    魂土 = JTemplateMatch(template=['副本/副本组队/魂土.png'], roi=(380, 166, 214, 412), threshold=[0.8])
    魂土一 = JCustomRecognition(roi=(380, 166, 214, 412), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/副本组队/魂土一.png'], 'thresholds': [0.9], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    魂王 = JTemplateMatch(template=['副本/副本组队/魂王.png'], roi=(380, 166, 214, 412), threshold=[0.8])
    魂王一 = JCustomRecognition(roi=(380, 166, 214, 412), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/副本组队/魂王一.png'], 'thresholds': [0.9], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    御魂虚无 = JTemplateMatch(template=['副本/副本组队/御魂虚无.png'], roi=(380, 166, 214, 412), threshold=[0.8])
    御魂虚无1 = JCustomRecognition(roi=(380, 166, 214, 412), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/副本组队/御魂虚无1.png'], 'thresholds': [0.9], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    组队入口 = JTemplateMatch(template=['副本/副本组队/组队入口.png'], roi=(404, 575, 127, 138), threshold=[0.8])
    返回 = JTemplateMatch(template=['副本/副本组队/返回.png'], roi=(4, 3, 137, 93), threshold=[0.8])

LOCATORS = TeamSelectionUI.locators()

LEGACY = {('副本组队', '层'): '层',
 ('副本组队', '御魂'): '御魂',
 ('副本组队', '御魂虚无'): '御魂虚无',
 ('副本组队', '御魂虚无1'): '御魂虚无1',
 ('副本组队', '御魂选择'): '御魂选择',
 ('副本组队', '御魂选择一'): '御魂选择一',
 ('副本组队', '组队入口'): '组队入口',
 ('副本组队', '组队选择界面'): '组队选择界面',
 ('副本组队', '返回'): '返回',
 ('副本组队', '魂十'): '魂十',
 ('副本组队', '魂十层'): '魂十层',
 ('副本组队', '魂土'): '魂土',
 ('副本组队', '魂土一'): '魂土一',
 ('副本组队', '魂王'): '魂王',
 ('副本组队', '魂王一'): '魂王一'}

CLICK_AREAS = {}

METADATA = {'层': {'region': [386, 175, 589, 572], 'template': './img/副本/副本组队/层.bmp', 'threshold': 0.8},
 '御魂': {'region': [400, 113, 578, 200], 'template': './img/副本/副本组队/御魂列表标识.bmp', 'threshold': 0.8},
 '御魂虚无': {'region': [380, 166, 594, 578], 'template': './img/副本/副本组队/御魂虚无.bmp', 'threshold': 0.8},
 '御魂虚无1': {'colorThreshold': 5,
           'isColor': True,
           'region': [380, 166, 594, 578],
           'template': './img/副本/副本组队/御魂虚无1.bmp',
           'threshold': 0.9},
 '御魂选择': {'colorThreshold': 5,
          'isColor': True,
          'region': [91, 84, 402, 704],
          'template': './img/副本/副本组队/御魂选择.bmp',
          'threshold': 0.8},
 '御魂选择一': {'region': [91, 84, 402, 704], 'template': './img/副本/副本组队/御魂选择一.bmp', 'threshold': 0.8},
 '组队入口': {'region': [404, 575, 531, 713], 'template': './img/副本/副本组队/组队入口.bmp', 'threshold': 0.8},
 '组队选择界面': {'region': [10, 4, 243, 93], 'template': './img/副本/副本组队/组队选择界面.bmp', 'threshold': 0.8},
 '返回': {'region': [4, 3, 141, 96], 'template': './img/副本/副本组队/返回.bmp', 'threshold': 0.8},
 '魂十': {'region': [380, 166, 594, 578], 'template': './img/副本/副本组队/魂十.bmp', 'threshold': 0.8},
 '魂十层': {'colorThreshold': 5,
         'isColor': True,
         'region': [380, 166, 594, 578],
         'template': './img/副本/副本组队/魂十层.bmp',
         'threshold': 0.9},
 '魂土': {'region': [380, 166, 594, 578], 'template': './img/副本/副本组队/魂土.bmp', 'threshold': 0.8},
 '魂土一': {'colorThreshold': 5,
         'isColor': True,
         'region': [380, 166, 594, 578],
         'template': './img/副本/副本组队/魂土一.bmp',
         'threshold': 0.9},
 '魂王': {'region': [380, 166, 594, 578], 'template': './img/副本/副本组队/魂王.bmp', 'threshold': 0.8},
 '魂王一': {'colorThreshold': 5,
         'isColor': True,
         'region': [380, 166, 594, 578],
         'template': './img/副本/副本组队/魂王一.bmp',
         'threshold': 0.9}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
