"""游戏登录页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'login'
SCREEN_NAME = '游戏登录页'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()

class LoginUI(UI):
    探索_游戏登录界面 = JTemplateMatch(template=['公用/游戏登录界面.png'], roi=(1180, 207, 86, 293), threshold=[0.8])
    监听游戏异常_游戏登录界面 = JTemplateMatch(template=['游戏弹窗处理/游戏登录界面.png'], roi=(1180, 207, 86, 293), threshold=[0.8])

LOCATORS = LoginUI.locators()

LEGACY = {('探索', '游戏登录界面'): '探索_游戏登录界面', ('监听游戏异常', '游戏登录界面'): '监听游戏异常_游戏登录界面', ('监听游戏异常', '登录后进入游戏'): '登录后进入游戏'}

CLICK_AREAS = {'登录后进入游戏': (540, 515, 214, 92), '监听游戏异常_游戏登录界面': (563, 578, 145, 34)}
