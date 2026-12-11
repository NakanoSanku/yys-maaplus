"""妖气探索大厅与旧版组队列表。"""
from dataclasses import asdict, dataclass
from re import fullmatch

from maa.pipeline import JOCR, JAnd, JCustomRecognition, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'yokai_seal'
SCREEN_NAME = '妖气探索大厅与组队列表'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ('tests/fixtures/live/yokai_seal/expected.json',)

COUNTER = r'^(?:剩余挑战次数\s*[:：]?\s*)?([0-2])\s*[/／]\s*2$'
UNAVAILABLE = r'^(?:周六\s*[~～—-]\s*周日开放|暂无守护关系|暂未发现式神碎片)$'


def _title(asset, roi):
    return JTemplateMatch(template=[f'live/wave5_yokai_{asset}.png'], roi=roi, threshold=[.85])


def _status(roi):
    return JOCR(roi=roi, expected=[COUNTER, UNAVAILABLE], threshold=.68, only_rec=True)


class YokaiSealUI(UI):
    探索_妖气封印红叉 = JTemplateMatch(template=['公用/妖气封印红叉.png'], roi=(1071, 48, 151, 114), threshold=[0.8])
    进入突破界面_妖气封印红叉 = 探索_妖气封印红叉
    妖气探索标题 = JCustomRecognition(
        roi=(133, 8, 162, 62), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/wave5_yokai_exploration_title.png'],
                                  'thresholds': [.9], 'tolerance': 28, 'samples': 25, 'ratio': .65},
    )
    返回 = JTemplateMatch(template=['live/wave5_yokai_exploration_back.png'],
                        roi=(7, 5, 75, 71), threshold=[.9])
    规则面板 = JTemplateMatch(template=['live/wave5_yokai_rules_corner.png'],
                          roi=(83, 166, 75, 76), threshold=[.92])
    经验妖怪 = _title('exp_title', (166, 180, 197, 76))
    金币妖怪 = _title('gold_title', (167, 456, 196, 78))
    石距副本 = JTemplateMatch(
        template=['live/wave5_yokai_kraken_title.png', 'live/wave5_yokai_kraken_title_alternate.png'],
        roi=(573, 144, 207, 71), threshold=[.85, .86],
    )
    愤怒的石距 = _title('angry_kraken_title', (574, 407, 207, 72))
    守护历练 = _title('guardian_title', (991, 176, 195, 80))
    式神碎片 = _title('shard_title', (990, 444, 205, 85))
    经验妖怪余次 = _status((174, 260, 183, 38))
    金币妖怪余次 = _status((174, 535, 183, 33))
    石距副本余次 = _status((586, 219, 183, 34))
    愤怒的石距余次 = _status((586, 489, 185, 32))
    守护历练状态 = _status((996, 261, 227, 35))
    式神碎片状态 = _status((997, 537, 229, 37))

LOCATORS = YokaiSealUI.locators()

LEGACY = {('探索', '妖气封印红叉'): '探索_妖气封印红叉', ('进入突破界面', '妖气封印红叉'): '进入突破界面_妖气封印红叉'}

CARD_ALIASES = {'妖气封印': '式神碎片', '石距': '石距副本'}
CARD_STATUS_FIELDS = {
    '经验妖怪': YokaiSealUI.经验妖怪余次,
    '金币妖怪': YokaiSealUI.金币妖怪余次,
    '石距副本': YokaiSealUI.石距副本余次,
    '愤怒的石距': YokaiSealUI.愤怒的石距余次,
    '守护历练': YokaiSealUI.守护历练状态,
    '式神碎片': YokaiSealUI.式神碎片状态,
}


@dataclass(frozen=True)
class YokaiCard:
    box: tuple[int, int, int, int]
    remaining: int | None
    unavailable: bool


def lobby_open(tick):
    return bool(tick.match(YokaiSealUI.妖气探索标题) and not tick.match(YokaiSealUI.规则面板))


def read_card(tick, target):
    if target not in CARD_STATUS_FIELDS or not lobby_open(tick):
        return None
    title = tick.match(getattr(YokaiSealUI, target))
    if not title or not title.box:
        return None
    status = tick.match(CARD_STATUS_FIELDS[target]).text or ''
    counter = fullmatch(COUNTER, status)
    return YokaiCard(tuple(title.box), int(counter[1]) if counter else None, bool(fullmatch(UNAVAILABLE, status)))


def _team_list_field(roi):
    title = JOCR(roi=(0, 0, 400, 124), expected=['^(?:组队|组队大厅|妖气封印)$'], threshold=.78)
    return JAnd(all_of=[
        {'recognition': {'type': 'OCR', 'param': asdict(title)}},
        {'recognition': {'type': 'OCR', 'param': asdict(JOCR(roi=roi, threshold=.78))}},
    ], box_index=1)


class YokaiMatchUI(UI):
    标题 = JOCR(roi=(0, 0, 400, 124), threshold=.78)
    类别 = _team_list_field((45, 72, 345, 615))
    队伍列表 = _team_list_field((380, 90, 870, 480))
    操作 = JOCR(roi=(365, 280, 915, 430), threshold=.78, expected=[(
        '^(?:自动匹配|开始匹配|匹配|准备|接受匹配|返回列表|领取|继续|刷新|刷新列表|'
        '返回庭院|返回探索|退出|返回|冷却中|次数已用完)$')])
    房间目标 = JOCR(roi=(740, 565, 525, 140), threshold=.78)


LOCATORS.update(YokaiMatchUI.locators())
