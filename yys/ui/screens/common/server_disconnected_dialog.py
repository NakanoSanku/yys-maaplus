"""服务器断开提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'断开游戏服务器': {'region': [439, 296, 843, 445], 'template': './img/游戏弹窗处理/断开游戏服务器.bmp', 'threshold': 0.85}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
