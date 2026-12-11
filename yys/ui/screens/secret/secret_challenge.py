"""秘闻副本挑战页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from yys.dungeon_choices import SECRET_FLOOR_PREFIXES
from ...shared_locators import MAP_RETURN_ARROW

SCREEN_ID = 'secret_challenge'
SCREEN_NAME = '秘闻副本挑战页'
SCENARIO = 'secret'
SCENARIO_NAME = '秘闻副本'
FIXTURES = ('tests/fixtures/live/secret/expected.json', 'tests/fixtures/live/secret_preset/expected.json',
            'tests/fixtures/live/secret_floor/expected.json')

class SecretChallengeUI(UI):
    秘闻解锁 = JTemplateMatch(template=['副本/秘闻副本/秘闻解锁.png'], roi=(1093, 665, 84, 50), threshold=[0.8])
    秘闻上锁 = JTemplateMatch(template=['副本/秘闻副本/秘闻上锁.png'], roi=(1093, 665, 84, 50), threshold=[0.8])
    挑战 = 秘闻上锁
    秘闻挑战 = JTemplateMatch(template=['准备和挑战/秘闻挑战.png'], roi=(992, 506, 231, 205), threshold=[0.85])
    体力挑战 = JTemplateMatch(template=['副本/秘闻副本/秘闻挑战体力.png'], roi=(1090, 540, 144, 115), threshold=[0.88])
    秘闻式神录 = JTemplateMatch(template=['公用/式神录.png'], roi=(1139, 389, 138, 141), threshold=[0.79])
    秘闻界面关闭 = 秘闻挑战
    一键返回 = MAP_RETURN_ARROW
    返回一 = JTemplateMatch(template=['副本/秘闻副本/返回_一.png'], roi=(0, 0, 160, 120), threshold=[0.8])
    返回二 = JTemplateMatch(template=['副本/秘闻副本/返回_二.png'], roi=(0, 0, 160, 120), threshold=[0.8])

LOCATORS = SecretChallengeUI.locators()

LEGACY = {('秘闻副本', '一键返回'): '一键返回',
 ('秘闻副本', '挑战'): '挑战',
 ('秘闻副本', '秘闻上锁'): '秘闻上锁',
 ('秘闻副本', '秘闻挑战'): '秘闻挑战',
 ('秘闻副本', '秘闻界面关闭'): '秘闻界面关闭',
 ('秘闻副本', '秘闻解锁'): '秘闻解锁',
 ('秘闻副本', '返回一'): '返回一',
 ('秘闻副本', '返回二'): '返回二'}

CLICK_AREAS = {'挑战': (1114, 558, 90, 88), '秘闻界面关闭': (1157, 100, 41, 36)}

# BEGIN SCREEN CUSTOMIZATIONS

FLOOR_FILL_GOLD = '#eccc87'
RACE_FILL_GOLD = '#cdb58a'

class SecretChallengeUI(SecretChallengeUI):
    百战页标记 = JOCR(roi=(464, 26, 538, 108), expected=['^(?:本期|秘闻)?百战(?:挑战)?$'], threshold=0.78)
    首通奖励 = JOCR(roi=(322, 63, 648, 302), expected=['^(?:阶段)?首通奖励$'], threshold=0.82)
    领取首奖 = JOCR(roi=(390, 367, 497, 281), expected=['^领取(?:奖励)?$'], threshold=0.84)
    普通副本标题 = JOCR(roi=(503, 56, 262, 51), expected=[r'^[一-龥]{3,8}$'], threshold=0.32)
    层标题 = JOCR(roi=(190, 119, 161, 506), expected=[f'^[{SECRET_FLOOR_PREFIXES}].+', '^番外.*'], threshold=0.30)
    层未解锁 = JOCR(roi=(188, 151, 140, 468), expected=['^未解锁$'], threshold=0.35)
    选中层底色 = JCustomRecognition(
        roi=(303, 139, 18, 480), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': FLOOR_FILL_GOLD,
            'points': [[x, y, FLOOR_FILL_GOLD] for x, y in ((12, 0), (0, 23), (12, 23), (0, 46), (12, 46))],
            'tolerance': 12, 'macMax': 2, 'maskWidth': 22, 'maskHeight': 100,
            'estimateWidth': 13, 'estimateHeight': 47,
        },
    )
    竞速页标记 = JTemplateMatch(template=['副本/秘闻副本/竞速挑战标记.png'],
                            roi=(998, 126, 132, 144), threshold=[0.86])
    竞速层边角 = JTemplateMatch(
        template=[f'副本/秘闻副本/{name}.png' for name in ('竞速已通关层角', '竞速选中层角', '竞速未解锁层角')],
        roi=(519, 138, 38, 454), threshold=[0.90, 0.90, 0.90],
    )
    竞速首奖数量 = JOCR(roi=(325, 235, 22, 18), expected=[r'^[1-9]\d{0,2}$'], only_rec=True, threshold=0.30)
    竞速层未解锁 = JOCR(roi=(438, 144, 89, 477), expected=['^未解锁$'], threshold=0.35)
    竞速选中层底色 = JCustomRecognition(
        roi=(515, 139, 16, 486), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': RACE_FILL_GOLD,
            'points': [[x, y, RACE_FILL_GOLD] for x, y in ((9, 0), (0, 24), (9, 24), (0, 48), (9, 48))],
            'tolerance': 12, 'macMax': 2, 'maskWidth': 22, 'maskHeight': 100,
            'estimateWidth': 10, 'estimateHeight': 49,
        },
    )

LOCATORS.update(SecretChallengeUI.locators())
