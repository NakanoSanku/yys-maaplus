"""创建队伍弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'team_create_dialog'
SCREEN_NAME = '创建队伍弹窗'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()


class TeamCreateDialogUI(UI):
    创建队伍 = JTemplateMatch(template=['副本/副本组队/创建队伍.png'], roi=(949, 566, 245, 134), threshold=[0.8])
    权限已勾选 = JTemplateMatch(template=['副本/副本组队/权限已勾选.png'], roi=(719, 479, 155, 60), threshold=[0.8])
    权限未勾选 = JTemplateMatch(template=['副本/副本组队/权限未勾选.png'], roi=(719, 479, 155, 60), threshold=[0.8])
    组队确认 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(391, 378, 489, 125), threshold=[0.8])

LOCATORS = TeamCreateDialogUI.locators()

LEGACY = {('副本组队', '创建队伍'): '创建队伍', ('副本组队', '权限已勾选'): '权限已勾选', ('副本组队', '权限未勾选'): '权限未勾选', ('副本组队', '组队确认'): '组队确认'}

CLICK_AREAS = {'权限已勾选': (818, 567, 115, 47)}

METADATA = {'创建队伍': {'region': [949, 566, 1194, 700], 'template': './img/副本/副本组队/创建队伍.bmp', 'threshold': 0.8},
 '权限已勾选': {'clickRegion': [818, 567, 933, 614],
           'region': [719, 479, 874, 539],
           'template': './img/副本/副本组队/权限已勾选.bmp',
           'threshold': 0.8},
 '权限未勾选': {'region': [719, 479, 874, 539], 'template': './img/副本/副本组队/权限未勾选.bmp', 'threshold': 0.8},
 '组队确认': {'region': [391, 378, 880, 503], 'template': './img/公用/通用确定按钮.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class TeamCreateLiveUI(UI):
    建房标题 = JTemplateMatch(template=['live/team_create_title.png'], roi=(538, 78, 213, 64), threshold=[0.9])
    取消建房 = JTemplateMatch(template=['live/team_create_cancel.png'], roi=(321, 546, 168, 90), threshold=[0.88])
    提交建房 = JTemplateMatch(template=['live/team_create_submit.png'], roi=(798, 546, 155, 90), threshold=[0.9])
    御魂副本 = JTemplateMatch(template=['live/team_create_soul.png'], roi=(358, 282, 100, 39), threshold=[0.9])
    拾层 = JTemplateMatch(template=['live/team_create_floor_10.png'], roi=(591, 282, 97, 39), threshold=[0.9])
    悲鸣 = JTemplateMatch(template=['live/team_create_sorrow.png'], roi=(591, 282, 97, 39), threshold=[0.9])
    神罚 = JTemplateMatch(template=['live/team_create_judgment.png'], roi=(591, 282, 97, 39), threshold=[0.9])
    虚无 = JTemplateMatch(template=['live/team_create_void.png'], roi=(591, 282, 97, 39), threshold=[0.9])


LOCATORS.update(TeamCreateLiveUI.locators())
