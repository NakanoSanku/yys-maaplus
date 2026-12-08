"""网络连接提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'network_dialog'
SCREEN_NAME = '网络连接提示'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()

class NetworkDialogUI(UI):
    悬赏协作_正在连接 = JTemplateMatch(template=['公用/正在连接.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    监听游戏异常_正在连接 = JTemplateMatch(template=['游戏弹窗处理/正在连接.png'], roi=(0, 0, 1280, 720), threshold=[0.9])

LOCATORS = NetworkDialogUI.locators()

LEGACY = {('悬赏协作', '正在连接'): '悬赏协作_正在连接', ('监听游戏异常', '正在连接'): '监听游戏异常_正在连接'}

# BEGIN SCREEN CUSTOMIZATIONS

class NetworkDialogUI(NetworkDialogUI):
    # The loading notice stays in the center even over battle settlement.
    监听游戏异常_正在连接 = JTemplateMatch(template=['游戏弹窗处理/正在连接.png'],
                                       roi=(478, 296, 348, 128), threshold=[0.9])

LOCATORS = NetworkDialogUI.locators()
