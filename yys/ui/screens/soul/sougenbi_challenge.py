"""业原火挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'sougenbi_challenge'
SCREEN_NAME = '业原火挑战页'
SCENARIO = 'soul'
SCENARIO_NAME = '御魂与业原火'
FIXTURES = ('tests/fixtures/live/sougenbi/expected.json',)


class SougenbiChallengeUI(UI):
    业原火解锁 = JTemplateMatch(template=['副本/业原火/业原火解锁.png'], roi=(684, 647, 60, 69), threshold=[0.8])
    业原火上锁 = JTemplateMatch(template=['副本/业原火/业原火上锁.png'], roi=(684, 647, 60, 69), threshold=[0.8])
    业原火式神录 = JTemplateMatch(template=['副本/业原火/业原火式神录.png'], roi=(822, 557, 85, 82), threshold=[0.8])
    选择贪之阵 = JTemplateMatch(template=['副本/业原火/业原火式神录.png'], roi=(822, 557, 85, 82), threshold=[0.8])
    选择嗔之阵 = JTemplateMatch(template=['副本/业原火/业原火式神录.png'], roi=(822, 557, 85, 82), threshold=[0.8])
    选择痴之阵 = JTemplateMatch(template=['副本/业原火/业原火式神录.png'], roi=(822, 557, 85, 82), threshold=[0.8])
    业原火挑战 = JTemplateMatch(template=['副本/业原火/业原火式神录.png'], roi=(822, 557, 85, 82), threshold=[0.8])
    业原火返回 = JTemplateMatch(template=['副本/业原火/业原火返回.png'], roi=(0, 0, 233, 100), threshold=[0.8])

LOCATORS = SougenbiChallengeUI.locators()

LEGACY = {('业原火', '业原火上锁'): '业原火上锁',
 ('业原火', '业原火式神录'): '业原火式神录',
 ('业原火', '业原火挑战'): '业原火挑战',
 ('业原火', '业原火解锁'): '业原火解锁',
 ('业原火', '业原火返回'): '业原火返回',
 ('业原火', '选择嗔之阵'): '选择嗔之阵',
 ('业原火', '选择痴之阵'): '选择痴之阵',
 ('业原火', '选择贪之阵'): '选择贪之阵'}

CLICK_AREAS = {'业原火挑战': (1051, 590, 97, 83),
 '选择嗔之阵': (90, 208, 141, 39),
 '选择痴之阵': (101, 315, 127, 38),
 '选择贪之阵': (98, 115, 117, 23)}

METADATA = {'业原火上锁': {'region': [684, 647, 744, 716], 'template': './img/副本/业原火/业原火上锁.bmp', 'threshold': 0.8},
 '业原火式神录': {'region': [822, 557, 907, 639], 'template': './img/副本/业原火/业原火式神录.bmp', 'threshold': 0.8},
 '业原火挑战': {'clickRegion': [1051, 590, 1148, 673],
           'disableGesture': True,
           'region': [822, 557, 907, 639],
           'template': './img/副本/业原火/业原火式神录.bmp',
           'threshold': 0.8},
 '业原火解锁': {'disableGesture': True,
           'region': [684, 647, 744, 716],
           'template': './img/副本/业原火/业原火解锁.bmp',
           'threshold': 0.8},
 '业原火返回': {'disableGesture': True,
           'region': [0, 0, 233, 100],
           'template': './img/副本/业原火/业原火返回.bmp',
           'threshold': 0.8},
 '选择嗔之阵': {'clickRegion': [90, 208, 231, 247],
           'disableGesture': True,
           'region': [822, 557, 907, 639],
           'template': './img/副本/业原火/业原火式神录.bmp',
           'threshold': 0.8},
 '选择痴之阵': {'clickRegion': [101, 315, 228, 353],
           'disableGesture': True,
           'region': [822, 557, 907, 639],
           'template': './img/副本/业原火/业原火式神录.bmp',
           'threshold': 0.8},
 '选择贪之阵': {'clickRegion': [98, 115, 215, 138],
           'disableGesture': True,
           'region': [822, 557, 907, 639],
           'template': './img/副本/业原火/业原火式神录.bmp',
           'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class SougenbiChallengeUI(SougenbiChallengeUI):
    sougenbi_title = JTemplateMatch(
        template=['live/sougenbi_title.png'], roi=(920, 90, 210, 90), threshold=[0.9]
    )
    业原火式神录 = JTemplateMatch(
        template=['live/sougenbi_title.png'], roi=(920, 90, 210, 90), threshold=[0.9]
    )
    选择贪之阵 = JTemplateMatch(
        template=['live/sougenbi_title.png'], roi=(920, 90, 210, 90), threshold=[0.9]
    )
    选择嗔之阵 = JTemplateMatch(
        template=['live/sougenbi_title.png'], roi=(920, 90, 210, 90), threshold=[0.9]
    )
    选择痴之阵 = JTemplateMatch(
        template=['live/sougenbi_title.png'], roi=(920, 90, 210, 90), threshold=[0.9]
    )
    业原火挑战 = JTemplateMatch(
        template=['live/sougenbi_title.png'], roi=(920, 90, 210, 90), threshold=[0.9]
    )

setattr(SougenbiChallengeUI, LEGACY['业原火', '业原火式神录'], SougenbiChallengeUI.业原火式神录)

setattr(SougenbiChallengeUI, LEGACY['业原火', '选择贪之阵'], SougenbiChallengeUI.选择贪之阵)

setattr(SougenbiChallengeUI, LEGACY['业原火', '选择嗔之阵'], SougenbiChallengeUI.选择嗔之阵)

setattr(SougenbiChallengeUI, LEGACY['业原火', '选择痴之阵'], SougenbiChallengeUI.选择痴之阵)

setattr(SougenbiChallengeUI, LEGACY['业原火', '业原火挑战'], SougenbiChallengeUI.业原火挑战)

LOCATORS = SougenbiChallengeUI.locators()
