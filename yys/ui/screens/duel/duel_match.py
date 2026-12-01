"""斗技匹配页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'duel_match'
SCREEN_NAME = '斗技匹配页'
SCENARIO = 'duel'
SCENARIO_NAME = '斗技'
FIXTURES = ()


class DuelMatchUI(UI):
    斗技挑战 = JTemplateMatch(template=['斗技/斗技战斗.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    斗技挑战一 = JTemplateMatch(template=['斗技/斗技战斗一.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    斗技练习 = JTemplateMatch(template=['斗技/斗技练习.png'], roi=(1097, 533, 174, 179), threshold=[0.8])
    名仕五角星 = JTemplateMatch(template=['斗技/名仕五角星.png'], roi=(516, 417, 281, 96), threshold=[0.8])

LOCATORS = DuelMatchUI.locators()

LEGACY = {('斗技', '名仕五角星'): '名仕五角星', ('斗技', '斗技挑战'): '斗技挑战', ('斗技', '斗技挑战一'): '斗技挑战一', ('斗技', '斗技练习'): '斗技练习'}

CLICK_AREAS = {}

METADATA = {'名仕五角星': {'region': [516, 417, 797, 513], 'template': './img/斗技/名仕五角星.bmp', 'threshold': 0.8},
 '斗技挑战': {'template': './img/斗技/斗技战斗.bmp', 'threshold': 0.8},
 '斗技挑战一': {'template': './img/斗技/斗技战斗一.bmp', 'threshold': 0.8},
 '斗技练习': {'region': [1097, 533, 1271, 712], 'template': './img/斗技/斗技练习.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


class DuelLobbyUI(UI):
    斗技标题 = JTemplateMatch(template=['live/duel_title.png'], roi=(125, 5, 115, 66), threshold=[0.89])
    斗技返回 = JTemplateMatch(template=['live/duel_back.png'], roi=(4, 5, 82, 71), threshold=[0.88])


LOCATORS.update(DuelLobbyUI.locators())


def is_lobby(tick):
    return bool(tick.match(DuelLobbyUI.斗技标题) and any(
        tick.match(marker) for marker in (
            DuelMatchUI.斗技挑战, DuelMatchUI.斗技挑战一, DuelMatchUI.斗技练习, DuelMatchUI.名仕五角星,
        )
    ))


def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    if label == '斗技':
        return DuelLobbyUI.斗技标题
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title
