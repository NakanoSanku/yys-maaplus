"""游戏登录页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

METADATA = {'探索_游戏登录界面': {'region': [1180, 207, 1266, 500], 'template': './img/公用/游戏登录界面.bmp', 'threshold': 0.8},
 '监听游戏异常_游戏登录界面': {'clickRegion': [563, 578, 708, 612],
                   'region': [1180, 207, 1266, 500],
                   'template': './img/游戏弹窗处理/游戏登录界面.bmp',
                   'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
