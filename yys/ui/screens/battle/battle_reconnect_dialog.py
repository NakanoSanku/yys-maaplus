"""战斗断线恢复提示。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'battle_reconnect_dialog'
SCREEN_NAME = '战斗断线恢复提示'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class BattleReconnectDialogUI(UI):
    继续战斗 = JTemplateMatch(template=['游戏弹窗处理/继续战斗.png'], roi=(457, 259, 373, 106), threshold=[0.8])
    战斗断线 = JTemplateMatch(template=['游戏弹窗处理/战斗断线.png'], roi=(443, 256, 389, 110), threshold=[0.8])
    战斗已结束 = JOCR(roi=(443, 277, 389, 43), expected=['^在您断线期间当前战斗已经'])
    战斗已结束确认 = JOCR(roi=(571, 389, 138, 70), expected=['^确认$'])

LOCATORS = BattleReconnectDialogUI.locators()

LEGACY = {('监听游戏异常', '战斗断线'): '战斗断线', ('监听游戏异常', '继续战斗'): '继续战斗'}

CLICK_AREAS = {'继续战斗': (684, 397, 116, 51)}

METADATA = {'战斗断线': {'region': [443, 256, 832, 366], 'template': './img/游戏弹窗处理/战斗断线.bmp', 'threshold': 0.8},
 '继续战斗': {'clickRegion': [684, 397, 800, 448],
          'region': [457, 259, 830, 365],
          'template': './img/游戏弹窗处理/继续战斗.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/network_dialog/expected.json',)
