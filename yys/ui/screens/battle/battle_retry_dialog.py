"""战斗重试提示。"""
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

# BEGIN SCREEN CUSTOMIZATIONS

RETRY_REMINDER_CHECKBOX = (545, 350, 20, 20)

class PersonalRetryUI(UI):
    个突_再次挑战 = JTemplateMatch(template=['突破/个人突破/再次挑战文字.png'],
                              roi=(796, 535, 139, 63), threshold=[0.90])
    个突_再次挑战确认 = JTemplateMatch(template=['突破/个人突破/再次挑战确认.png'],
                                roi=(536, 250, 211, 67), threshold=[0.90])

LOCATORS.update(PersonalRetryUI.locators())
CLICK_AREAS['个突_再次挑战'] = CLICK_AREAS['再次挑战按钮']
