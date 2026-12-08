"""账号异地登录提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'account_kicked_dialog'
SCREEN_NAME = '账号异地登录提示'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()

class AccountKickedDialogUI(UI):
    账号被顶 = JTemplateMatch(template=['游戏弹窗处理/账号被顶.png'], roi=(665, 287, 149, 71), threshold=[0.8])

LOCATORS = AccountKickedDialogUI.locators()

LEGACY = {('监听游戏异常', '账号被顶'): '账号被顶'}

CLICK_AREAS = {'账号被顶': (595, 383, 96, 41)}
