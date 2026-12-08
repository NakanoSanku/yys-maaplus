"""退出队伍确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'team_exit_dialog'
SCREEN_NAME = '退出队伍确认弹窗'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()

class TeamExitDialogUI(UI):
    退出组队确定 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(397, 388, 474, 111), threshold=[0.8])
    确认退出 = JTemplateMatch(template=['副本/副本组队/确认退出.png'], roi=(485, 277, 172, 72), threshold=[0.8])

LOCATORS = TeamExitDialogUI.locators()

LEGACY = {('副本组队', '确认退出'): '确认退出', ('副本组队', '退出组队确定'): '退出组队确定'}
