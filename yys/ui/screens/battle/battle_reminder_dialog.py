"""挑战提醒确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'battle_reminder_dialog'
SCREEN_NAME = '挑战提醒确认弹窗'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class BattleReminderDialogUI(UI):
    单人挑战_不再提醒1 = JTemplateMatch(template=['副本/契灵/不再提醒1.png'], roi=(500, 325, 125, 72), threshold=[0.8])
    单人挑战_不再提醒2 = JTemplateMatch(template=['副本/契灵/不再提醒2.png'], roi=(500, 325, 125, 72), threshold=[0.8])
    单人挑战_确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(415, 226, 461, 304), threshold=[0.8])
    契灵_不再提醒1 = JTemplateMatch(template=['副本/契灵/不再提醒1.png'], roi=(500, 325, 125, 72), threshold=[0.8])
    契灵_不再提醒2 = JTemplateMatch(template=['副本/契灵/不再提醒2.png'], roi=(500, 325, 125, 72), threshold=[0.8])
    契灵_确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(391, 378, 489, 125), threshold=[0.8])
    契灵_继续挑战 = JTemplateMatch(template=['副本/契灵/继续挑战.png'], roi=(644, 374, 215, 109), threshold=[0.8])
    探查_不再提醒1 = JTemplateMatch(template=['副本/契灵/不再提醒1.png'], roi=(500, 325, 125, 72), threshold=[0.8])
    探查_不再提醒2 = JTemplateMatch(template=['副本/契灵/不再提醒2.png'], roi=(500, 325, 125, 72), threshold=[0.8])
    探查_确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(391, 378, 489, 125), threshold=[0.8])
    探查_继续挑战 = JTemplateMatch(template=['副本/契灵/继续挑战.png'], roi=(644, 374, 215, 109), threshold=[0.8])

LOCATORS = BattleReminderDialogUI.locators()

LEGACY = {('单人挑战', '不再提醒1'): '单人挑战_不再提醒1',
 ('单人挑战', '不再提醒2'): '单人挑战_不再提醒2',
 ('单人挑战', '确定'): '单人挑战_确定',
 ('契灵', '不再提醒1'): '契灵_不再提醒1',
 ('契灵', '不再提醒2'): '契灵_不再提醒2',
 ('契灵', '确定'): '契灵_确定',
 ('契灵', '继续挑战'): '契灵_继续挑战',
 ('探查', '不再提醒1'): '探查_不再提醒1',
 ('探查', '不再提醒2'): '探查_不再提醒2',
 ('探查', '确定'): '探查_确定',
 ('探查', '继续挑战'): '探查_继续挑战'}

CLICK_AREAS = {'契灵_不再提醒2': (691, 419, 125, 41)}

METADATA = {'单人挑战_不再提醒1': {'region': [500, 325, 625, 397], 'template': './img/副本/契灵/不再提醒1.bmp', 'threshold': 0.8},
 '单人挑战_不再提醒2': {'region': [500, 325, 625, 397], 'template': './img/副本/契灵/不再提醒2.bmp', 'threshold': 0.8},
 '单人挑战_确定': {'region': [415, 226, 876, 530], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8},
 '契灵_不再提醒1': {'region': [500, 325, 625, 397], 'template': './img/副本/契灵/不再提醒1.bmp', 'threshold': 0.8},
 '契灵_不再提醒2': {'clickRegion': [691, 419, 816, 460],
              'region': [500, 325, 625, 397],
              'template': './img/副本/契灵/不再提醒2.bmp',
              'threshold': 0.8},
 '契灵_确定': {'region': [391, 378, 880, 503], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8},
 '契灵_继续挑战': {'region': [644, 374, 859, 483], 'template': './img/副本/契灵/继续挑战.bmp', 'threshold': 0.8},
 '探查_不再提醒1': {'region': [500, 325, 625, 397], 'template': './img/副本/契灵/不再提醒1.bmp', 'threshold': 0.8},
 '探查_不再提醒2': {'region': [500, 325, 625, 397], 'template': './img/副本/契灵/不再提醒2.bmp', 'threshold': 0.8},
 '探查_确定': {'region': [391, 378, 880, 503], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8},
 '探查_继续挑战': {'region': [644, 374, 859, 483], 'template': './img/副本/契灵/继续挑战.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

class BattleReminderDialogUI(BattleReminderDialogUI):
    契灵式盘余量提示 = JOCR(roi=(425, 246, 428, 104),
                      expected=['自动结契所需|影响契灵结契'], threshold=0.65)
    契灵_获取式盘 = JOCR(roi=(445, 415, 167, 49), expected=['^获取式盘$'], threshold=0.75)


LOCATORS.update(BattleReminderDialogUI.locators())


def qiling_stock_warning(tick):
    return bool(tick.match(BattleReminderDialogUI.契灵_继续挑战)
                and tick.match(BattleReminderDialogUI.契灵式盘余量提示))
