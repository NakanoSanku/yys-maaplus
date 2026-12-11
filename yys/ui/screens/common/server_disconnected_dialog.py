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


class MaintenanceDialogUI(UI):
    维护提示 = JOCR(roi=(250, 170, 790, 235), expected=['服务器.*维护|游戏.*维护|全服.*维护|本服.*维护|正在进行.*维护|停服维护中'], threshold=.87)
    开服时间 = JOCR(roi=(250, 170, 790, 255), expected=['预计|延长至|延迟至|延至|开服时间'], threshold=.88)


LOCATORS.update(MaintenanceDialogUI.locators())
