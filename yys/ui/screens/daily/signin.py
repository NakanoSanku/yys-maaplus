"""每日一签页面。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'signin'
SCREEN_NAME = '每日一签页面'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ('tests/fixtures/live/signin/expected.json',)


class SigninUI(UI):
    签到界面红叉 = JCustomRecognition(roi=(684, 26, 476, 207), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#873a52', 'points': [[13, 2, '#9a3459'], [1, 19, '#e8d4cf'], [4, 11, '#d3a7ba'], [14, 11, '#ce749b'], [11, 32, '#e4b8bb'], [16, 24, '#8e2d6c'], [6, 11, '#dcc8ca'], [7, 16, '#e7d6ce'], [13, 8, '#e9c7ca']], 'tolerance': 20})
    签到界面红叉一 = JCustomRecognition(roi=(875, 24, 398, 202), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#a53550', 'points': [[0, 34, '#c777a1'], [30, 8, '#a33964'], [10, 27, '#e9cfcc'], [30, 7, '#a73e65'], [15, 2, '#8a3f58'], [14, 9, '#a24060'], [28, 28, '#bf5b7a'], [17, 15, '#e8d3cf'], [12, 7, '#883443']], 'tolerance': 20})

LOCATORS = SigninUI.locators()

LEGACY = {('庭院事务', '签到界面红叉'): '签到界面红叉', ('庭院事务', '签到界面红叉一'): '签到界面红叉一'}

CLICK_AREAS = {}

METADATA = {'签到界面红叉': {'colorS': [[13, 2, '#9a3459'],
                       [1, 19, '#e8d4cf'],
                       [4, 11, '#d3a7ba'],
                       [14, 11, '#ce749b'],
                       [11, 32, '#e4b8bb'],
                       [16, 24, '#8e2d6c'],
                       [6, 11, '#dcc8ca'],
                       [7, 16, '#e7d6ce'],
                       [13, 8, '#e9c7ca']],
            'firstColor': '#873a52',
            'region': [684, 26, 1160, 233],
            'template': '签到界面红叉',
            'threshold': 20},
 '签到界面红叉一': {'colorS': [[0, 34, '#c777a1'],
                        [30, 8, '#a33964'],
                        [10, 27, '#e9cfcc'],
                        [30, 7, '#a73e65'],
                        [15, 2, '#8a3f58'],
                        [14, 9, '#a24060'],
                        [28, 28, '#bf5b7a'],
                        [17, 15, '#e8d3cf'],
                        [12, 7, '#883443']],
             'firstColor': '#a53550',
             'region': [875, 24, 1273, 226],
             'template': '签到界面红叉一',
             'threshold': 20}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class SigninUI(SigninUI):
    signin = JOCR(roi=(0, 0, 1280, 720), expected=['每日一签|签到'], threshold=0.9)
    签文累计奖励 = JTemplateMatch(template=['live/signin_fortune_rewards.png'], roi=(426, 432, 218, 134),
                            threshold=[0.86])
    签文关闭红叉 = JTemplateMatch(template=['live/signin_fortune_close.png'], roi=(817, 59, 139, 113),
                            threshold=[0.86])

LOCATORS = SigninUI.locators()

# 资源栏下方、签文卡片上方的空白。
SIGNIN_BLANK_AREA = (625, 55, 30, 12)


def signin_card_visible(tick):
    return bool(tick.match(SigninUI.签文累计奖励))
