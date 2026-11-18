"""阵容预设更换确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'preset_confirm'
SCREEN_NAME = '阵容预设更换确认弹窗'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class PresetConfirmUI(UI):
    更换确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    更换预设御魂 = JOCR(roi=(419, 276, 442, 78), expected=['即将更换式神|的预设御魂|即将为全队式神更换预设御魂'])
    契灵替换 = JOCR(roi=(429, 281, 423, 67), expected=['^当前契灵已装配于其他阴阳师'])
    契灵替换确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(652, 398, 203, 77), threshold=[0.8])

LOCATORS = PresetConfirmUI.locators()

LEGACY = {('预设阵容', '更换确定'): '更换确定'}

CLICK_AREAS = {}

METADATA = {'更换确定': {'disableGesture': True, 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/preset_switch/expected.json',
             'tests/fixtures/live/exploration_preset/expected.json',
             'tests/fixtures/live/sougenbi_preset/expected.json')
