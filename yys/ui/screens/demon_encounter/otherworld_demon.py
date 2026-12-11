"""The 彼世逢魔 challenge page and its pre-battle resource checks."""
from functools import lru_cache

from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

from ..dungeons.higan_challenge import HiganChallengeUI


SCREEN_ID = 'otherworld_demon'
SCREEN_NAME = '彼世逢魔'
SCENARIO = 'demon_encounter'
SCENARIO_NAME = '逢魔之时'
FIXTURES = ('tests/fixtures/live/otherworld_demon/expected.json',)

BONUS_LABEL = r'^本周挑战奖励加成\s*([0-9]{1,2})\s*[/／]\s*60$'
COST_LABEL = r'^[×xX]?\s*([1-9][0-9]{0,2})$'
PRESET_ROI = (608, 663, 115, 44)


class OtherworldDemonUI(UI):
    标题 = JTemplateMatch(template=['live/otherworld_title.png'], roi=(141, 12, 155, 53), threshold=[.87])
    返回 = JTemplateMatch(template=['live/explore_back.png'], roi=(9, 2, 89, 77), threshold=[.91])
    挑战 = JTemplateMatch(template=['live/otherworld_challenge.png'], roi=(1119, 602, 131, 69), threshold=[.88])
    阵容解锁 = JTemplateMatch(template=HiganChallengeUI.解锁_彼世逢魔.template,
                             roi=(545, 565, 385, 155), threshold=[.91])
    阵容上锁 = JTemplateMatch(template=HiganChallengeUI.上锁_彼世逢魔.template,
                             roi=(545, 565, 385, 155), threshold=[.91])
    队伍预设 = JTemplateMatch(template=['live/otherworld_preset.png'], roi=PRESET_ROI, threshold=[.88])
    当前难度 = JOCR(roi=(1090, 502, 169, 82), expected=['^(?:普通|困难|梦魇)$'], threshold=.9)
    挑战体力图标 = JTemplateMatch(template=['公用/体力.png'], roi=(1124, 653, 111, 57), threshold=[.91])
    本周奖励加成 = JOCR(roi=(52, 603, 233, 29), expected=[BONUS_LABEL], only_rec=True, threshold=.84)
    公告标题 = JTemplateMatch(template=['live/otherworld_notice_title.png'], roi=(377, 139, 532, 96), threshold=[.88])
    公告关闭 = JTemplateMatch(template=['live/otherworld_notice_ok.png'], roi=(549, 542, 180, 59), threshold=[.87])
    规则标题 = JTemplateMatch(template=['live/otherworld_rules_title.png'], roi=(529, 48, 226, 73), threshold=[.89])
    规则关闭 = JTemplateMatch(template=['live/otherworld_rules_close.png'], roi=(1112, 45, 85, 77), threshold=[.88])
    加成说明 = JOCR(roi=(245, 325, 165, 40), expected=['^奖励加成说明$'], threshold=.86)


LOCATORS = OtherworldDemonUI.locators()
LEGACY = {}
CLICK_AREAS = {'加成说明': (1097, 434, 40, 29)}


def otherworld_visible(tick):
    return bool(tick.match(OtherworldDemonUI.标题) and tick.match(OtherworldDemonUI.返回))


def team_lock(tick):
    """Ignore legacy lock matches inside the current lobby's preset control."""
    px, py, pw, ph = PRESET_ROI
    states = []
    for key in ('阵容解锁', '阵容上锁'):
        hit = tick.match(getattr(OtherworldDemonUI, key))
        if hit.box and len(hit.boxes) <= 1:
            x, y, w, h = hit.box
            if x + w <= px or x >= px + pw or y + h <= py or y >= py + ph:
                states.append(key)
    if len(states) == 1:
        return states[0]


def overlay_control(tick):
    ui = OtherworldDemonUI
    if tick.match(ui.公告标题) and tick.match(ui.公告关闭):
        return '公告关闭'
    if tick.match(ui.规则标题) and tick.match(ui.规则关闭):
        return '规则关闭'
    if tick.match(ui.加成说明):
        return '加成说明'
    return None


@lru_cache(maxsize=24)
def cost_after_icon(box):
    x, y, w, h = box
    return JOCR(roi=(x + w, y - 3, min(48, 1280 - x - w), h + 6),
                expected=[COST_LABEL], only_rec=True, threshold=.88)
