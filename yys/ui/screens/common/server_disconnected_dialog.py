"""服务器断开提示。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'server_disconnected_dialog'
SCREEN_NAME = '服务器断开提示'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()

class ServerDisconnectedDialogUI(UI):
    断开游戏服务器 = JTemplateMatch(template=['游戏弹窗处理/断开游戏服务器.png'], roi=(439, 296, 404, 149), threshold=[0.85])

LOCATORS = ServerDisconnectedDialogUI.locators()

LEGACY = {('监听游戏异常', '断开游戏服务器'): '断开游戏服务器'}

# BEGIN SCREEN CUSTOMIZATIONS

CLICK_AREAS = {'断开游戏服务器': (595, 383, 96, 41)}
