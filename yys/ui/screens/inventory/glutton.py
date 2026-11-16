"""贪吃鬼小屋。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'glutton'
SCREEN_NAME = '贪吃鬼小屋'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()


class GluttonUI(UI):
    贪吃鬼 = JCustomRecognition(roi=(1127, 596, 121, 113), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['奉纳御魂/贪吃鬼.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    进食习惯 = JTemplateMatch(template=['奉纳御魂/进食习惯.png'], roi=(789, 512, 210, 99), threshold=[0.8])
    立即进食 = JTemplateMatch(template=['奉纳御魂/立即进食.png'], roi=(872, 561, 180, 131), threshold=[0.8])
    实时进食已选中 = JTemplateMatch(template=['奉纳御魂/实时进食已选中.png'], roi=(728, 270, 54, 54), threshold=[0.85])
    实时进食未选中 = JTemplateMatch(template=['奉纳御魂/实时进食未选中.png'], roi=(728, 270, 54, 54), threshold=[0.85])
    小屋确定 = JTemplateMatch(template=['奉纳御魂/小屋确定.png'], roi=(713, 543, 200, 101), threshold=[0.8])

LOCATORS = GluttonUI.locators()

LEGACY = {('清理御魂', '实时进食已选中'): '实时进食已选中',
 ('清理御魂', '实时进食未选中'): '实时进食未选中',
 ('清理御魂', '小屋确定'): '小屋确定',
 ('清理御魂', '立即进食'): '立即进食',
 ('清理御魂', '贪吃鬼'): '贪吃鬼',
 ('清理御魂', '进食习惯'): '进食习惯'}

CLICK_AREAS = {}

METADATA = {'实时进食已选中': {'region': [728, 270, 782, 324], 'template': './img/奉纳御魂/实时进食已选中.bmp', 'threshold': 0.85},
 '实时进食未选中': {'region': [728, 270, 782, 324], 'template': './img/奉纳御魂/实时进食未选中.bmp', 'threshold': 0.85},
 '小屋确定': {'region': [713, 543, 913, 644], 'template': './img/奉纳御魂/小屋确定.bmp', 'threshold': 0.8},
 '立即进食': {'region': [872, 561, 1052, 692], 'template': './img/奉纳御魂/立即进食.bmp', 'threshold': 0.8},
 '贪吃鬼': {'colorThreshold': 30,
         'disableGesture': True,
         'isColor': True,
         'region': [1127, 596, 1248, 709],
         'silent': True,
         'template': './img/奉纳御魂/贪吃鬼.bmp',
         'threshold': 0.8},
 '进食习惯': {'region': [789, 512, 999, 611], 'template': './img/奉纳御魂/进食习惯.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
