"""御魂整理页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'soul_inventory'
SCREEN_NAME = '御魂整理页'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()


class SoulInventoryUI(UI):
    御魂清理入口 = JTemplateMatch(template=['副本/副本组队/御魂清理入口.png'], roi=(22, 123, 102, 118), threshold=[0.6])
    奉纳界面 = JTemplateMatch(template=['奉纳御魂/奉纳界面.png'], roi=(588, 366, 64, 63), threshold=[0.8])
    等级和星级 = JTemplateMatch(template=['奉纳御魂/等级和星级.png'], roi=(363, 256, 207, 109), threshold=[0.8])
    奉纳一御魂 = JTemplateMatch(template=['奉纳御魂/奉纳一御魂.png'], roi=(841, 430, 36, 45), threshold=[0.8])
    奉纳零御魂 = JTemplateMatch(template=['奉纳御魂/奉纳零御魂.png'], roi=(835, 442, 59, 54), threshold=[0.8])
    等级升序 = JTemplateMatch(template=['奉纳御魂/等级升序.png'], roi=(300, 158, 165, 82), threshold=[0.8])
    等级升序一 = JTemplateMatch(template=['奉纳御魂/等级升序一.png'], roi=(305, 166, 155, 76), threshold=[0.8])
    红叉 = JTemplateMatch(template=['奉纳御魂/红叉.png'], roi=(891, 177, 124, 96), threshold=[0.7])
    御魂清理 = JTemplateMatch(template=['奉纳御魂/御魂清理.png'], roi=(449, 380, 178, 89), threshold=[0.8])
    奉纳 = JCustomRecognition(roi=(775, 613, 201, 97), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['奉纳御魂/奉纳.png'], 'thresholds': [0.8], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    进入奉纳 = JTemplateMatch(template=['奉纳御魂/进入奉纳.png'], roi=(1139, 184, 102, 125), threshold=[0.8])
    已弃置界面 = JTemplateMatch(template=['奉纳御魂/已弃置界面.png'], roi=(15, 99, 165, 71), threshold=[0.8])

LOCATORS = SoulInventoryUI.locators()

LEGACY = {('副本组队', '御魂清理入口'): '御魂清理入口',
 ('清理御魂', '奉纳'): '奉纳',
 ('清理御魂', '奉纳一御魂'): '奉纳一御魂',
 ('清理御魂', '奉纳界面'): '奉纳界面',
 ('清理御魂', '奉纳零御魂'): '奉纳零御魂',
 ('清理御魂', '已弃置界面'): '已弃置界面',
 ('清理御魂', '御魂清理'): '御魂清理',
 ('清理御魂', '等级升序'): '等级升序',
 ('清理御魂', '等级升序一'): '等级升序一',
 ('清理御魂', '等级和星级'): '等级和星级',
 ('清理御魂', '红叉'): '红叉',
 ('清理御魂', '进入奉纳'): '进入奉纳'}

CLICK_AREAS = {}

METADATA = {'奉纳': {'colorThreshold': 5,
        'isColor': True,
        'region': [775, 613, 976, 710],
        'template': './img/奉纳御魂/奉纳.bmp',
        'threshold': 0.8},
 '奉纳一御魂': {'region': [841, 430, 877, 475], 'template': './img/奉纳御魂/奉纳一御魂.bmp', 'threshold': 0.8},
 '奉纳界面': {'region': [588, 366, 652, 429], 'template': './img/奉纳御魂/奉纳界面.bmp', 'threshold': 0.8},
 '奉纳零御魂': {'region': [835, 442, 894, 496], 'template': './img/奉纳御魂/奉纳零御魂.bmp', 'threshold': 0.8},
 '已弃置界面': {'region': [15, 99, 180, 170], 'template': './img/奉纳御魂/已弃置界面.bmp', 'threshold': 0.8},
 '御魂清理': {'region': [449, 380, 627, 469], 'template': './img/奉纳御魂/御魂清理.bmp', 'threshold': 0.8},
 '御魂清理入口': {'region': [22, 123, 124, 241], 'template': './img/副本/副本组队/御魂清理入口.bmp', 'threshold': 0.6},
 '等级升序': {'region': [300, 158, 465, 240], 'template': './img/奉纳御魂/等级升序.bmp', 'threshold': 0.8},
 '等级升序一': {'region': [305, 166, 460, 242], 'template': './img/奉纳御魂/等级升序一.bmp', 'threshold': 0.8},
 '等级和星级': {'region': [363, 256, 570, 365], 'template': './img/奉纳御魂/等级和星级.bmp', 'threshold': 0.8},
 '红叉': {'region': [891, 177, 1015, 273], 'template': './img/奉纳御魂/红叉.bmp', 'threshold': 0.7},
 '进入奉纳': {'region': [1139, 184, 1241, 309], 'template': './img/奉纳御魂/进入奉纳.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
