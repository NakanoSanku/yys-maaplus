"""契灵求援建房弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

METADATA = {'不公开_已勾选': {'clickRegion': [555, 490, 729, 536],
             'region': [384, 376, 652, 473],
             'template': './img/副本/契灵/不公开_已勾选.bmp',
             'threshold': 0.8},
 '不公开_未勾选': {'region': [384, 376, 652, 473], 'template': './img/副本/契灵/不公开_未勾选.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class QilingCreateLiveUI(UI):
    创建标题 = JOCR(roi=(558, 153, 165, 60), expected=['^创建队伍$'], threshold=0.75)


LOCATORS.update(QilingCreateLiveUI.locators())
