"""源氏秘造挑战的大厅标题、首领状态和返回按钮。"""
from copy import deepcopy

from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

from yys.dungeon_choices import GENJI_BOSS_SLOTS


SCREEN_ID = 'monthly_genji'
SCREEN_NAME = '源氏秘造挑战'
SCENARIO = 'activities'
SCENARIO_NAME = '活动与竞猜'
FIXTURES = ()

GENJI_BOSS_COLUMNS = (0, 436, 869, 1280)
GENJI_BOSS_NAME_AREAS = ((79, 206, 47, 151), (472, 166, 51, 153), (906, 209, 54, 151))
GENJI_UNLOCK_TEXT_AREAS = {2: (579, 448, 139, 42), 3: (1017, 496, 127, 40)}
COUNTDOWN = r'(?:\d+\s*[天时分秒]\s*){1,4}'
PERIOD_PATTERN = r'^第[一二三四五六七八九十百零0-9]+期\s*[:：·]\s*[\u4e00-\u9fff]{2,14}$'
END_PATTERN = rf'^{COUNTDOWN}后结束$'
UNLOCK_PATTERN = rf'^{COUNTDOWN}后解锁$'


class MonthlyGenjiUI(UI):
    标题 = JTemplateMatch(template=['live/monthly_genji_title.png'], roi=(413, 2, 463, 109), threshold=[0.91])
    返回 = JTemplateMatch(template=['live/activity_back.png'], roi=(3, 4, 77, 67), threshold=[0.87])
    首领锁定 = JTemplateMatch(template=['live/monthly_genji_locked.png'],
                            roi=(95, 352, 1138, 169), threshold=[0.88])
    首领挑战 = JTemplateMatch(template=['live/monthly_genji_challenge.png'],
                            roi=(105, 550, 1127, 144), threshold=[0.91])
    解锁提示 = JOCR(roi=(137, 425, 1067, 120), expected=[UNLOCK_PATTERN], threshold=0.69)
    活动期数与结束 = JOCR(roi=(454, 93, 383, 89), expected=['.+'], threshold=0.65)


def boss_column(marker, slot):
    left, right = GENJI_BOSS_COLUMNS[slot - 1:slot + 1]
    x, y, width, height = marker.roi
    start = max(left, x)
    narrowed = deepcopy(marker)
    narrowed.roi = (start, y, min(right, x + width) - start, height)
    return narrowed


GenjiBossUI = type('GenjiBossUI', (UI,), {
    **{f'boss_{slot}_{kind}': boss_column(marker, slot)
       for slot in GENJI_BOSS_SLOTS
       for kind, marker in (('challenge', MonthlyGenjiUI.首领挑战), ('locked', MonthlyGenjiUI.首领锁定),
                            ('unlock', MonthlyGenjiUI.解锁提示))},
    **{f'boss_{slot}_name': JOCR(roi=area, expected=['.+'], threshold=0.58)
       for slot, area in zip(GENJI_BOSS_SLOTS, GENJI_BOSS_NAME_AREAS)},
    **{f'boss_{slot}_unlock_text': JOCR(roi=area, expected=[UNLOCK_PATTERN], threshold=0.69, only_rec=True)
       for slot, area in GENJI_UNLOCK_TEXT_AREAS.items()},
})
GENJI_BOSS_MARKERS = {
    slot: {kind: getattr(GenjiBossUI, f'boss_{slot}_{kind}') for kind in ('challenge', 'locked', 'unlock', 'name')}
    for slot in GENJI_BOSS_SLOTS
}
GENJI_UNLOCK_TEXT = {
    slot: getattr(GenjiBossUI, f'boss_{slot}_unlock_text') for slot in GENJI_UNLOCK_TEXT_AREAS
}


LOCATORS = MonthlyGenjiUI.locators() | GenjiBossUI.locators()
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
