"""Generated evidence plus handwritten groupings; every lookup is a native named locator."""
from .generated import GROUPS
from .live import LiveUI
from copy import deepcopy
from maaplus import UI

# UNVERIFIED LIVE: Round 4 consumes previously generated assets, not new gold
# fixtures. Every marker in these groups needs live positive confirmation;
# existing curated screenshots provide cross-scene negatives only.
UNVERIFIED_LIVE_GROUPS = ('副本组队', '地域鬼王', '秘闻副本', '契灵',
                            '英杰经验本', '英杰技能本', '预设阵容')
# 个人突破/血条 and the derived BloodUI are also unverified positives.

# The legacy return template matches the adjacent map-switch icon in this client.
GROUPS['进入突破界面'].LOCATORS['返回庭院'] = LiveUI.explore_back
GROUPS['御灵'].LOCATORS['御灵三层_已选择'] = LiveUI.spirit_three_selected
SOUGENBI_KEYS = ('业原火式神录', '选择贪之阵', '选择嗔之阵', '选择痴之阵', '业原火挑战')
SougenbiLiveUI = type('SougenbiLiveUI', (UI,), {
    key: deepcopy(LiveUI.sougenbi_title) for key in SOUGENBI_KEYS
})
for key in SOUGENBI_KEYS:
    # Shared shikigami icon is not unique and can be obscured by the privilege tooltip.
    GROUPS['业原火'].LOCATORS[key] = getattr(SougenbiLiveUI, key)


from .round3 import Round3UI
GROUPS['领取邮箱'].LOCATORS['红叉'] = Round3UI.mail_close


def locator(group, key):
    return GROUPS[group].LOCATORS[key]


def click(tick, group, key):
    """One observation and at most one input; clickRegion takes precedence."""
    hit = tick.match(locator(group, key))
    if not hit:
        return False
    area = GROUPS[group].CLICK_AREAS.get(key)
    ok = tick.click_area(area) if area else hit.click()
    if not ok:
        raise RuntimeError(f'点击失败: {group}/{key}')
    return True


def any_hit(tick, group, keys):
    return any(tick.match(locator(group, key)) for key in keys)


def click_any(tick, group, keys):
    return any(click(tick, group, key) for key in keys)
