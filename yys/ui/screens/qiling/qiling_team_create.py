"""契灵求援建房弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'qiling_team_create'
SCREEN_NAME = '契灵求援建房弹窗'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ()

class QilingTeamCreateUI(UI):
    不公开_已勾选 = JTemplateMatch(template=['副本/契灵/不公开_已勾选.png'], roi=(384, 376, 268, 97), threshold=[0.8])
    不公开_未勾选 = JTemplateMatch(template=['副本/契灵/不公开_未勾选.png'], roi=(384, 376, 268, 97), threshold=[0.8])

LOCATORS = QilingTeamCreateUI.locators()

LEGACY = {('契灵', '不公开_已勾选'): '不公开_已勾选', ('契灵', '不公开_未勾选'): '不公开_未勾选'}

CLICK_AREAS = {'不公开_已勾选': (555, 490, 174, 46)}

# BEGIN SCREEN CUSTOMIZATIONS

class QilingCreateLiveUI(UI):
    创建标题 = JOCR(roi=(558, 153, 165, 60), expected=['^创建队伍$'], threshold=0.75)

LOCATORS.update(QilingCreateLiveUI.locators())
