"""月之海·备战技能面板。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_prepare'
SCREEN_NAME = '月之海·备战技能面板'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoPrepareUI(UI):
    备战界面 = JTemplateMatch(template=['六道椒图/备战界面.png'], roi=(44, 3, 191, 93), threshold=[0.8])
    备战按钮 = JTemplateMatch(template=['六道椒图/备战按钮.png'], roi=(5, 608, 1269, 108), threshold=[0.8])
    一级柔风 = JTemplateMatch(template=['六道椒图/一级柔风.png'], roi=(249, 85, 22, 26), threshold=[0.9])
    二级柔风 = JTemplateMatch(template=['六道椒图/二级柔风.png'], roi=(249, 85, 22, 26), threshold=[0.9])
    三级柔风 = JTemplateMatch(template=['六道椒图/三级柔风.png'], roi=(249, 85, 22, 26), threshold=[0.9])
    四级柔风 = JTemplateMatch(template=['六道椒图/四级柔风.png'], roi=(249, 85, 22, 26), threshold=[0.9])
    伍级柔风 = JTemplateMatch(template=['六道椒图/伍级柔风.png'], roi=(249, 85, 22, 26), threshold=[0.9])

LOCATORS = LiudaoPrepareUI.locators()

LEGACY = {('六道椒图', '一级柔风'): '一级柔风',
 ('六道椒图', '三级柔风'): '三级柔风',
 ('六道椒图', '二级柔风'): '二级柔风',
 ('六道椒图', '伍级柔风'): '伍级柔风',
 ('六道椒图', '四级柔风'): '四级柔风',
 ('六道椒图', '备战按钮'): '备战按钮',
 ('六道椒图', '备战界面'): '备战界面'}

CLICK_AREAS = {'备战界面': (875, 145, 38, 34)}

METADATA = {'一级柔风': {'region': [249, 85, 271, 111], 'template': './img/六道椒图/一级柔风.bmp', 'threshold': 0.9},
 '三级柔风': {'region': [249, 85, 271, 111], 'template': './img/六道椒图/三级柔风.bmp', 'threshold': 0.9},
 '二级柔风': {'region': [249, 85, 271, 111], 'template': './img/六道椒图/二级柔风.bmp', 'threshold': 0.9},
 '伍级柔风': {'region': [249, 85, 271, 111], 'template': './img/六道椒图/伍级柔风.bmp', 'threshold': 0.9},
 '四级柔风': {'region': [249, 85, 271, 111], 'template': './img/六道椒图/四级柔风.bmp', 'threshold': 0.9},
 '备战按钮': {'region': [5, 608, 1274, 716], 'template': './img/六道椒图/备战按钮.bmp', 'threshold': 0.8},
 '备战界面': {'clickRegion': [875, 145, 913, 179],
          'region': [44, 3, 235, 96],
          'template': './img/六道椒图/备战界面.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class SixPathsRosterUI(UI):
    选择试炼式神 = JTemplateMatch(template=['live/six_paths_choose_trial.png'], roi=(467, 14, 409, 53), threshold=[0.86])
    编队式神录 = JTemplateMatch(template=['live/six_paths_formation_roster.png'], roi=(1129, 430, 112, 112), threshold=[0.86])
    备战式神录 = JOCR(roi=(1126, 624, 119, 69), expected=['^式神录$'])


LOCATORS.update(SixPathsRosterUI.locators())
