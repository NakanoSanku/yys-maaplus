"""悬赏发现地点页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'bounty_locations'
SCREEN_NAME = '悬赏发现地点页'
SCENARIO = 'bounty'
SCENARIO_NAME = '悬赏封印'
FIXTURES = ()


class BountyLocationsUI(UI):
    发现地点 = JTemplateMatch(template=['悬赏/发现地点.png'], roi=(488, 169, 236, 70), threshold=[0.8])
    前往 = JTemplateMatch(template=['悬赏/前往.png'], roi=(1030, 254, 138, 343), threshold=[0.85])
    秘闻挑战地点 = JTemplateMatch(template=['悬赏/秘闻.png'], roi=(616, 264, 149, 290), threshold=[0.85])
    式神碎片 = JTemplateMatch(template=['悬赏/式神碎片.png'], roi=(616, 264, 149, 290), threshold=[0.85])
    发现地点关闭 = JTemplateMatch(template=['悬赏/前往.png'], roi=(1031, 264, 141, 299), threshold=[0.85])
    现世 = JTemplateMatch(template=['悬赏/现世.png'], roi=(250, 180, 71, 86), threshold=[0.8])

LOCATORS = BountyLocationsUI.locators()

LEGACY = {('悬赏封印', '前往'): '前往',
 ('悬赏封印', '发现地点'): '发现地点',
 ('悬赏封印', '发现地点关闭'): '发现地点关闭',
 ('悬赏封印', '式神碎片'): '式神碎片',
 ('悬赏封印', '现世'): '现世',
 ('悬赏封印', '秘闻挑战地点'): '秘闻挑战地点'}

CLICK_AREAS = {'发现地点': (472, 587, 408, 108), '发现地点关闭': (1192, 60, 76, 77), '现世': (1183, 112, 37, 35)}

METADATA = {'前往': {'macMax': 4, 'region': [1030, 254, 1168, 597], 'template': './img/悬赏/前往.bmp', 'threshold': 0.85},
 '发现地点': {'clickRegion': [472, 587, 880, 695],
          'region': [488, 169, 724, 239],
          'template': './img/悬赏/发现地点.bmp',
          'threshold': 0.8},
 '发现地点关闭': {'clickRegion': [1192, 60, 1268, 137],
            'region': [1031, 264, 1172, 563],
            'template': './img/悬赏/前往.bmp',
            'threshold': 0.85},
 '式神碎片': {'region': [616, 264, 765, 554], 'template': './img/悬赏/式神碎片.bmp', 'threshold': 0.85},
 '现世': {'clickRegion': [1183, 112, 1220, 147],
        'region': [250, 180, 321, 266],
        'template': './img/悬赏/现世.bmp',
        'threshold': 0.8},
 '秘闻挑战地点': {'region': [616, 264, 765, 554], 'template': './img/悬赏/秘闻.bmp', 'threshold': 0.85}}

SETTLEMENTS = {}

DATA = {('悬赏封印', '地点列表滑动区域'): [556, 229, 906, 525]}

# BEGIN SCREEN CUSTOMIZATIONS

from dataclasses import replace


_LOCATION_TAGS = (616, 254, 149, 343)
LOCATION_ROW_LABELS = (634, 254, 1020, 597)


class BountyTargetUI(UI):
    悬赏目标 = JTemplateMatch(template=['live/bounty_target_title.png'], roi=(610, 138, 169, 81), threshold=[0.87])
    关闭目标 = JTemplateMatch(template=['live/bounty_target_close.png'], roi=(1170, 95, 74, 75), threshold=[0.82])
    式神碎片地点 = replace(BountyLocationsUI.式神碎片, roi=_LOCATION_TAGS)
    秘闻地点 = replace(BountyLocationsUI.秘闻挑战地点, roi=_LOCATION_TAGS)


LOCATORS.update(BountyTargetUI.locators())

def is_location(tick):
    return bool(tick.match(BountyTargetUI.悬赏目标) or tick.match(BountyLocationsUI.发现地点))
