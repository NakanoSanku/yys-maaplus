"""通用返回按钮（公共控件）。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'courtyard_return'
SCREEN_NAME = '通用返回按钮（公共控件）'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()


class CourtyardReturnUI(UI):
    藏金主题 = JTemplateMatch(template=['主题/战斗返回/藏金主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    招财主题 = JTemplateMatch(template=['主题/战斗返回/招财主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    含青主题 = JTemplateMatch(template=['主题/战斗返回/含青主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    寒雪主题 = JTemplateMatch(template=['主题/战斗返回/寒雪主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    花踪主题 = JTemplateMatch(template=['主题/战斗返回/花踪主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    金秋主题 = JTemplateMatch(template=['主题/战斗返回/金秋主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    默认返回 = JTemplateMatch(template=['主题/战斗返回/默认返回.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    茨球返回 = JTemplateMatch(template=['主题/战斗返回/茨球返回.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    幽芳主题 = JTemplateMatch(template=['主题/战斗返回/幽芳主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    之邦主题 = JTemplateMatch(template=['主题/战斗返回/之邦主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    之境主题 = JTemplateMatch(template=['主题/战斗返回/之境主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    圣域主题 = JTemplateMatch(template=['主题/战斗返回/圣域主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    蝶舞主题 = JTemplateMatch(template=['主题/战斗返回/蝶舞主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    登云主题 = JTemplateMatch(template=['主题/战斗返回/登云主题.png'], roi=(0, 0, 150, 150), threshold=[0.8])
    体力 = JTemplateMatch(template=['公用/体力.png'], roi=(0, 0, 1280, 720), threshold=[0.8])

LOCATORS = CourtyardReturnUI.locators()

LEGACY = {('返回', '之境主题'): '之境主题',
 ('返回', '之邦主题'): '之邦主题',
 ('返回', '体力'): '体力',
 ('返回', '含青主题'): '含青主题',
 ('返回', '圣域主题'): '圣域主题',
 ('返回', '寒雪主题'): '寒雪主题',
 ('返回', '幽芳主题'): '幽芳主题',
 ('返回', '招财主题'): '招财主题',
 ('返回', '登云主题'): '登云主题',
 ('返回', '花踪主题'): '花踪主题',
 ('返回', '茨球返回'): '茨球返回',
 ('返回', '藏金主题'): '藏金主题',
 ('返回', '蝶舞主题'): '蝶舞主题',
 ('返回', '金秋主题'): '金秋主题',
 ('返回', '默认返回'): '默认返回'}

CLICK_AREAS = {}

METADATA = {'之境主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/之境主题.bmp', 'threshold': 0.8},
 '之邦主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/之邦主题.bmp', 'threshold': 0.8},
 '体力': {'template': './img/公用/体力.bmp', 'threshold': 0.8},
 '含青主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/含青主题.bmp', 'threshold': 0.8},
 '圣域主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/圣域主题.bmp', 'threshold': 0.8},
 '寒雪主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/寒雪主题.bmp', 'threshold': 0.8},
 '幽芳主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/幽芳主题.bmp', 'threshold': 0.8},
 '招财主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/招财主题.bmp', 'threshold': 0.8},
 '登云主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/登云主题.bmp', 'threshold': 0.8},
 '花踪主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/花踪主题.bmp', 'threshold': 0.8},
 '茨球返回': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/茨球返回.bmp', 'threshold': 0.8},
 '藏金主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/藏金主题.bmp', 'threshold': 0.8},
 '蝶舞主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/蝶舞主题.bmp', 'threshold': 0.8},
 '金秋主题': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/金秋主题.bmp', 'threshold': 0.8},
 '默认返回': {'region': [0, 0, 150, 150], 'template': './img/主题/战斗返回/默认返回.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
