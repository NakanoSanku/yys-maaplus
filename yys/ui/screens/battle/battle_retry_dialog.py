"""战斗重试提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'battle_retry_dialog'
SCREEN_NAME = '战斗重试提示'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class BattleRetryDialogUI(UI):
    突破卡住 = JTemplateMatch(template=['突破/突破卡住.png'], roi=(1064, 484, 100, 69), threshold=[0.9])
    不再提醒 = JTemplateMatch(template=['突破/不再提醒.png'], roi=(511, 318, 94, 76), threshold=[0.8])
    确定按钮 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(415, 226, 461, 304), threshold=[0.8])
    再次挑战按钮 = JTemplateMatch(template=['突破/再次挑战按钮.png'], roi=(330, 430, 180, 170), threshold=[0.8])

LOCATORS = BattleRetryDialogUI.locators()

LEGACY = {('个人突破', '不再提醒'): '不再提醒', ('个人突破', '再次挑战按钮'): '再次挑战按钮', ('个人突破', '确定按钮'): '确定按钮', ('个人突破', '突破卡住'): '突破卡住'}

CLICK_AREAS = {'再次挑战按钮': (826, 489, 68, 65)}

METADATA = {'不再提醒': {'region': [511, 318, 605, 394], 'template': './img/突破/不再提醒.bmp', 'threshold': 0.8},
 '再次挑战按钮': {'clickRegion': [826, 489, 894, 554],
            'disableGesture': True,
            'region': [330, 430, 510, 600],
            'template': './img/突破/再次挑战按钮.bmp',
            'threshold': 0.8},
 '确定按钮': {'region': [415, 226, 876, 530], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8},
 '突破卡住': {'region': [1064, 484, 1164, 553], 'template': './img/突破/突破卡住.bmp', 'threshold': 0.9}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

RETRY_REMINDER_CHECKBOX = (545, 350, 20, 20)


class PersonalRetryUI(UI):
    个突_再次挑战 = JTemplateMatch(template=['突破/个人突破/再次挑战文字.png'],
                              roi=(796, 535, 139, 63), threshold=[0.90])
    个突_再次挑战确认 = JTemplateMatch(template=['突破/个人突破/再次挑战确认.png'],
                                roi=(536, 250, 211, 67), threshold=[0.90])


LOCATORS.update(PersonalRetryUI.locators())
CLICK_AREAS['个突_再次挑战'] = CLICK_AREAS['再次挑战按钮']
