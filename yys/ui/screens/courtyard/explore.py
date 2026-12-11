"""探索主界面。"""
from functools import lru_cache

from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    EXPLORATION_CHAPTER_MARKER,
    EXPLORATION_MAP_CHEST,
    EXPLORE_CHAPTER_BUTTON,
    MAP_RETURN_ARROW,
)

SCREEN_ID = 'explore'
SCREEN_NAME = '探索主界面'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/explore/expected.json', 'tests/fixtures/live/delegation/expected.json')

# Four exploration fields move the first icon to x≈296.
WALLET_ROI = (280, 0, 860, 65)
# OCR can see the old skin's diamond-shaped recharge button as ".+".
WALLET_AMOUNT = r'^\s*[0-9]+(?:[,，][0-9]{3})*(?:\.[0-9]+)?\s*(?:[万亿]|[/／]\s*[0-9]+)?\s*(?:\.?\+)?\s*$'


@lru_cache(maxsize=128)
def amount_after_wallet_icon(box, right_edge=1280):
    x, y, w, h = box
    left = x + w
    right = min(left + 130, right_edge, 1280)
    top, bottom = max(0, y - 4), min(65, y + h + 4)
    if x < 0 or y < 0 or w <= 0 or h <= 0 or right - left < 30 or bottom <= top:
        return None
    return JOCR(roi=(left, top, right - left, bottom - top), only_rec=True,
                expected=[WALLET_AMOUNT], threshold=.76)


class ExploreUI(UI):
    顶栏挑战券图标 = JTemplateMatch(template=['live/wave4_wallet_trial.png', 'live/wave4_wallet_trial_left.png'],
                             roi=WALLET_ROI, threshold=[.88, .88])
    顶栏突破券图标 = JTemplateMatch(
        template=['live/wallet_explore_tickets.png', 'live/wave4_wallet_tickets.png'],
        roi=WALLET_ROI, threshold=[.87, .89],
    )
    顶栏体力图标 = JTemplateMatch(template=['live/wallet_explore_stamina.png'], roi=WALLET_ROI, threshold=[.87])
    一键每日_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(217, 5, 300, 82), threshold=[0.8])
    一键每日_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(0, 0, 180, 90), threshold=[0.8])
    御魂入口 = JTemplateMatch(template=['副本/业原火/御魂入口.png'], roi=(20, 615, 1131, 99), threshold=[0.8])
    六道椒图_探索主界面加成 = 一键每日_探索主界面加成
    六道之门入口 = JTemplateMatch(
        template=['live/wave5_explore_six_paths_core.png', '六道觉/六道之门入口.png', 'live/wave4_six_paths.png'],
        roi=(890, 616, 123, 77), threshold=[.86, .8, .89],
    )
    六道觉_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(408, 44, 34, 27), threshold=[0.8])
    副本组队_结界突破 = JTemplateMatch(template=['副本/副本组队/结界突破.png'], roi=(12, 593, 1261, 123), threshold=[0.8])
    加成管理_探索主界面加成 = JTemplateMatch(template=['探索/探索主界面加成.png'], roi=(171, 2, 541, 106), threshold=[0.8])
    商店购买_返回庭院 = JCustomRecognition(roi=(0, 0, 180, 90), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['公用/返回庭院.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    地鬼入口 = JTemplateMatch(template=['副本/地域鬼王/地鬼入口.png'], roi=(35, 609, 1123, 101), threshold=[0.8])
    地域鬼王_返回庭院 = JTemplateMatch(template=['副本/地域鬼王/返回庭院.png'], roi=(21, 1, 175, 91), threshold=[0.6])
    契灵_契灵之境入口 = JTemplateMatch(
        template=['live/wave5_explore_qiling_core.png', '副本/契灵/契灵之境入口.png'],
        roi=(978, 610, 156, 102), threshold=[.86, .8],
    )
    契灵_探索主界面加成 = 一键每日_探索主界面加成
    寄养_返回庭院 = JTemplateMatch(template=['副本/地域鬼王/返回庭院.png'], roi=(6, 0, 225, 121), threshold=[0.7])
    探索界面 = EXPLORATION_CHAPTER_MARKER
    探索界面加成 = JTemplateMatch(template=['阴阳寮/寄养/探索界面加成.png'], roi=(385, 3, 125, 84), threshold=[0.8])
    探索按钮 = EXPLORE_CHAPTER_BUTTON
    寄养_结界突破 = 副本组队_结界突破
    御灵入口 = JTemplateMatch(template=['副本/御灵/御灵入口.png'], roi=(19, 614, 1146, 103), threshold=[0.8])
    悬赏封印_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(0, 0, 280, 100), threshold=[0.85])
    悬赏封印_结界突破 = JTemplateMatch(template=['副本/副本组队/结界突破.png'], roi=(12, 593, 1261, 123), threshold=[0.85])
    探查_契灵之境入口 = 契灵_契灵之境入口
    探查_探索主界面加成 = 一键每日_探索主界面加成
    第二十八章 = JTemplateMatch(template=['探索/第二十八章.png'], roi=(1065, 455, 113, 33), threshold=[0.9])
    第一章 = JTemplateMatch(template=['探索/第一章.png'], roi=(1050, 204, 218, 354), threshold=[0.95])
    玩法界面 = JTemplateMatch(template=['探索/玩法界面.png'], roi=(1059, 212, 202, 336), threshold=[0.9])
    宝箱 = JCustomRecognition(roi=(138, 95, 920, 510), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e3944a', 'points': [[35, 15, '#4d0405'], [31, 12, '#ac3017'], [10, 19, '#e3a427'], [35, 8, '#4c0305'], [31, 10, '#b03117'], [2, 11, '#ae2b19'], [11, 23, '#d28c1e'], [39, 21, '#4d0405'], [38, 1, '#891d10']], 'tolerance': 15})
    探索界面宝箱 = EXPLORATION_MAP_CHEST
    突破界面 = JTemplateMatch(template=['突破/结界突破标识.png'], roi=(513, 54, 257, 91), threshold=[0.7])
    探索_返回庭院 = MAP_RETURN_ARROW
    探索_探索主界面加成 = 一键每日_探索主界面加成
    妖气探索入口 = JTemplateMatch(template=['live/wave5_explore_yokai_core.png'],
                           roi=(718, 616, 97, 82), threshold=[.88])
    探索_妖气封印 = 妖气探索入口
    探索_结界突破 = 副本组队_结界突破
    每周商店_返回庭院 = 一键每日_返回庭院
    活动二_返回庭院 = 悬赏封印_返回庭院
    清理御魂_结界突破 = JTemplateMatch(template=['副本/副本组队/结界突破.png'], roi=(38, 601, 1078, 113), threshold=[0.8])
    秘闻副本入口 = JTemplateMatch(template=['副本/秘闻副本/秘闻副本入口.png'], roi=(26, 612, 1120, 102), threshold=[0.7])
    英杰技能本_英杰试炼入口 = JTemplateMatch(
        template=['live/wave5_explore_hero_core.png', '副本/英杰试炼/英杰试炼入口.png'],
        roi=(783, 614, 128, 92), threshold=[.86, .8],
    )
    英杰经验本_英杰试炼入口 = 英杰技能本_英杰试炼入口
    觉醒入口 = JTemplateMatch(template=['副本/觉醒副本/觉醒入口.png'], roi=(14, 608, 1210, 111), threshold=[0.8])
    进入突破界面_结界突破 = 副本组队_结界突破
    进入突破界面_妖气封印 = 探索_妖气封印
    进入突破界面_返回庭院 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(15, 3, 242, 90), threshold=[0.7])
    进入突破界面_探索主界面加成 = 一键每日_探索主界面加成

LOCATORS = ExploreUI.locators()

LEGACY = {('一键每日', '探索主界面加成'): '一键每日_探索主界面加成',
 ('一键每日', '返回庭院'): '一键每日_返回庭院',
 ('业原火', '御魂入口'): '御魂入口',
 ('六道椒图', '探索主界面加成'): '六道椒图_探索主界面加成',
 ('六道觉', '六道之门入口'): '六道之门入口',
 ('六道觉', '探索主界面加成'): '六道觉_探索主界面加成',
 ('副本组队', '结界突破'): '副本组队_结界突破',
 ('加成管理', '探索主界面加成'): '加成管理_探索主界面加成',
 ('商店购买', '返回庭院'): '商店购买_返回庭院',
 ('地域鬼王', '地鬼入口'): '地鬼入口',
 ('地域鬼王', '返回庭院'): '地域鬼王_返回庭院',
 ('契灵', '契灵之境入口'): '契灵_契灵之境入口',
 ('契灵', '探索主界面加成'): '契灵_探索主界面加成',
 ('寄养', '探索按钮'): '探索按钮',
 ('寄养', '探索界面'): '探索界面',
 ('寄养', '探索界面加成'): '探索界面加成',
 ('寄养', '结界突破'): '寄养_结界突破',
 ('寄养', '返回庭院'): '寄养_返回庭院',
 ('御灵', '御灵入口'): '御灵入口',
 ('悬赏封印', '结界突破'): '悬赏封印_结界突破',
 ('悬赏封印', '返回庭院'): '悬赏封印_返回庭院',
 ('探查', '契灵之境入口'): '探查_契灵之境入口',
 ('探查', '探索主界面加成'): '探查_探索主界面加成',
 ('探索', '妖气封印'): '探索_妖气封印',
 ('探索', '宝箱'): '宝箱',
 ('探索', '探索主界面加成'): '探索_探索主界面加成',
 ('探索', '探索界面宝箱'): '探索界面宝箱',
 ('探索', '玩法界面'): '玩法界面',
 ('探索', '突破界面'): '突破界面',
 ('探索', '第一章'): '第一章',
 ('探索', '第二十八章'): '第二十八章',
 ('探索', '结界突破'): '探索_结界突破',
 ('探索', '返回庭院'): '探索_返回庭院',
 ('每周商店', '返回庭院'): '每周商店_返回庭院',
 ('活动二', '返回庭院'): '活动二_返回庭院',
 ('清理御魂', '结界突破'): '清理御魂_结界突破',
 ('秘闻副本', '秘闻副本入口'): '秘闻副本入口',
 ('英杰技能本', '英杰试炼入口'): '英杰技能本_英杰试炼入口',
 ('英杰经验本', '英杰试炼入口'): '英杰经验本_英杰试炼入口',
 ('觉醒副本', '觉醒入口'): '觉醒入口',
 ('进入突破界面', '妖气封印'): '进入突破界面_妖气封印',
 ('进入突破界面', '探索主界面加成'): '进入突破界面_探索主界面加成',
 ('进入突破界面', '结界突破'): '进入突破界面_结界突破',
 ('进入突破界面', '返回庭院'): '进入突破界面_返回庭院'}

CLICK_AREAS = {'玩法界面': (1065, 174, 84, 24), '第二十八章': (1078, 464, 168, 76)}

# BEGIN SCREEN CUSTOMIZATIONS

from ....dungeon_choices import CHAPTER_TITLE_PATTERN

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class ExploreUI(ExploreUI):
    # The green 新 badge animates over the right corner of the button above each label.
    英杰试炼入口文字 = JOCR(roi=(795, 678, 113, 42), expected=['^英杰试炼$'], threshold=.76)
    六道之门入口文字 = JOCR(roi=(893, 678, 113, 42), expected=['^六道之门$'], threshold=.76)
    契灵之境入口文字 = JOCR(roi=(985, 678, 113, 42), expected=['^契灵之境$'], threshold=.76)
    妖气探索入口文字 = JOCR(roi=(709, 678, 105, 42), expected=['^妖气探索$'], threshold=.76)
    主线章节列表 = JOCR(roi=(1066, 204, 168, 349), threshold=0.45, expected=[CHAPTER_TITLE_PATTERN])
    explore_back = JTemplateMatch(
        template=['live/explore_back.png'], roi=(0, 0, 80, 80), threshold=[0.9]
    )
    六道快捷入口 = JTemplateMatch(template=['live/six_paths_explore_shortcut.png'],
                         roi=(891, 674, 125, 46), threshold=[0.91])
    御灵地图招牌 = JTemplateMatch(template=['副本/御灵/地图御灵招牌.png'],
                           roi=(340, 174, 476, 302), threshold=[0.91])

setattr(ExploreUI, LEGACY['进入突破界面', '返回庭院'], ExploreUI.explore_back)

LOCATORS = ExploreUI.locators()
CLICK_AREAS['六道快捷入口'] = (926, 633, 56, 48)
