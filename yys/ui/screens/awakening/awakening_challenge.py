"""觉醒副本挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ....dungeon_choices import AWAKENING_KIRINS
from ...challenge_tabs import CHALLENGE_TAB_AREAS, selected_challenge_row_params, selected_challenge_tab_params

SCREEN_ID = 'awakening_challenge'
SCREEN_NAME = '觉醒副本挑战页'
SCENARIO = 'awakening'
SCENARIO_NAME = '觉醒副本'
FIXTURES = ('tests/fixtures/live/awakening/expected.json',)


KIRIN_TABS = dict(zip(AWAKENING_KIRINS, CHALLENGE_TAB_AREAS, strict=True))


class AwakeningChallengeUI(UI):
    觉醒挑战界面 = JTemplateMatch(template=['副本/觉醒副本/觉醒挑战界面.png'], roi=(120, 0, 300, 90), threshold=[0.8])
    觉醒挑战按钮 = JTemplateMatch(template=['副本/觉醒副本/觉醒挑战按钮.png'], roi=(1080, 520, 200, 200), threshold=[0.8])
    觉醒阵容解锁 = JTemplateMatch(template=['副本/觉醒副本/觉醒阵容解锁.png'], roi=(665, 620, 95, 100), threshold=[0.8])
    觉醒阵容上锁 = JTemplateMatch(template=['副本/觉醒副本/觉醒阵容上锁.png'], roi=(665, 620, 95, 100), threshold=[0.8])
    觉醒界面返回 = JTemplateMatch(template=['副本/觉醒副本/觉醒界面返回.png'], roi=(0, 0, 100, 85), threshold=[0.8])
    火麒麟已选 = JCustomRecognition(**selected_challenge_tab_params(0))
    风麒麟已选 = JCustomRecognition(**selected_challenge_tab_params(1))
    水麒麟已选 = JCustomRecognition(**selected_challenge_tab_params(2))
    雷麒麟已选 = JCustomRecognition(**selected_challenge_tab_params(3))
    层数列表 = JOCR(roi=(127, 90, 78, 600), expected=['^[壹贰叁肆伍陆柒捌玖拾]层$'], threshold=0.3)
    选中层数色带 = JCustomRecognition(**selected_challenge_row_params())

LOCATORS = AwakeningChallengeUI.locators()

LEGACY = {('觉醒副本', '觉醒挑战按钮'): '觉醒挑战按钮',
 ('觉醒副本', '觉醒挑战界面'): '觉醒挑战界面',
 ('觉醒副本', '觉醒界面返回'): '觉醒界面返回',
 ('觉醒副本', '觉醒阵容上锁'): '觉醒阵容上锁',
 ('觉醒副本', '觉醒阵容解锁'): '觉醒阵容解锁'}

CLICK_AREAS = {}

METADATA = {'觉醒挑战按钮': {'disableGesture': True,
            'region': [1080, 520, 1280, 720],
            'template': './img/副本/觉醒副本/觉醒挑战按钮.bmp',
            'threshold': 0.8},
 '觉醒挑战界面': {'region': [120, 0, 420, 90], 'template': './img/副本/觉醒副本/觉醒挑战界面.bmp', 'threshold': 0.8},
 '觉醒界面返回': {'disableGesture': True,
            'region': [0, 0, 100, 85],
            'template': './img/副本/觉醒副本/觉醒界面返回.bmp',
            'threshold': 0.8},
 '觉醒阵容上锁': {'region': [665, 620, 760, 720], 'template': './img/副本/觉醒副本/觉醒阵容上锁.bmp', 'threshold': 0.8},
 '觉醒阵容解锁': {'disableGesture': True,
            'region': [665, 620, 760, 720],
            'template': './img/副本/觉醒副本/觉醒阵容解锁.bmp',
            'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('觉醒副本', '层数列表上拉'): [160, 650, 160, 185, 450],
 ('觉醒副本', '层数列表下拉'): [160, 185, 160, 650, 450],
 ('觉醒副本', '层数底部点击区域'): {'10': [88, 619, 225, 686],
                        '5': [88, 94, 225, 151],
                        '6': [88, 199, 225, 256],
                        '7': [88, 304, 225, 361],
                        '8': [88, 409, 225, 466],
                        '9': [88, 514, 225, 571]},
 ('觉醒副本', '层数顶部点击区域'): {'1': [88, 94, 225, 151],
                        '2': [88, 199, 225, 256],
                        '3': [88, 304, 225, 361],
                        '4': [88, 409, 225, 466],
                        '5': [88, 514, 225, 571],
                        '6': [88, 619, 225, 686]}}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/awakening_title/expected.json',)

# BEGIN WORKBENCH CONFIGURATION
WORKBENCH_CONFIG = {'觉醒挑战界面': {'click_area': None,
            'kind': 'template',
            'params': {'green_mask': False,
                       'index': 0,
                       'method': 5,
                       'order_by': 'Horizontal',
                       'roi': [223, 12, 87, 61],
                       'roi_offset': [0, 0, 0, 0],
                       'template': ['副本/觉醒副本/觉醒挑战界面.png'],
                       'threshold': [0.8]}}}
from yys.ui.configuration import apply_configuration as _apply_workbench_configuration
_apply_workbench_configuration(globals(), WORKBENCH_CONFIG)
# END WORKBENCH CONFIGURATION
