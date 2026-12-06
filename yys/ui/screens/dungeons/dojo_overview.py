"""道馆突破总览的标题、今日次数与返回控件。"""

from dataclasses import asdict

from maa.pipeline import JAnd, JOCR, JTemplateMatch
from maaplus import UI


SCREEN_ID = 'dojo_overview'
SCREEN_NAME = '道馆突破总览'
SCENARIO = 'dungeons'
SCENARIO_NAME = '其他挑战副本'
FIXTURES = ()

ATTEMPTS_PATTERN = r'^今日可挑战机会\s*[:：]?\s*([0-9]{1,2})\s*次$'
_COURTYARD_ICON = JTemplateMatch(template=['公用/返回庭院.png'], roi=(96, 15, 58, 48), threshold=[.7])


class DojoOverviewUI(UI):
    标题 = JOCR(roi=(143, 9, 173, 52), expected=['^道馆突破$'], threshold=.74)
    我的道馆 = JOCR(roi=(119, 662, 109, 36), expected=['^我的道馆$'], threshold=.75)
    总览标题图案 = JTemplateMatch(template=['live/dojo_overview_title.png'], roi=(143, 9, 173, 52), threshold=[.94])
    我的道馆图案 = JTemplateMatch(template=['live/dojo_overview_my_dojo.png'], roi=(119, 662, 109, 36), threshold=[.94])
    今日可挑战机会 = JOCR(roi=(482, 628, 241, 46), expected=[ATTEMPTS_PATTERN], threshold=.8)
    # 同一庭院图标也出现在庭院事务和载具库。返回控件只在道馆标题和页签均可见时成立。
    返回 = JAnd(all_of=[
        {'recognition': {'type': 'TemplateMatch', 'param': asdict(_COURTYARD_ICON)}},
        {'recognition': {'type': 'OCR', 'param': asdict(标题)}},
        {'recognition': {'type': 'OCR', 'param': asdict(我的道馆)}},
    ])


LOCATORS = DojoOverviewUI.locators()
LEGACY = {}
# 和右侧的庭院图标相邻的箭头回神社。由已确认的总览页面和导航栏定位。
CLICK_AREAS = {'返回': (27, 15, 43, 41)}
METADATA = {}
SETTLEMENTS = {}
DATA = {}


def is_overview(tick):
    return bool(tick.match(DojoOverviewUI.返回))


def overview_layout_matches(tick):
    return bool(tick.match(DojoOverviewUI.总览标题图案) and tick.match(DojoOverviewUI.我的道馆图案)
                and tick.match(_COURTYARD_ICON))
