"""Screen-owned UI resources, with legacy task-name lookup compatibility."""
from .screens import SCREENS
from .legacy import GROUPS, owning_screen

# UNVERIFIED LIVE: Round 4 consumes previously generated assets, not new gold
# fixtures. Every marker in these groups needs live positive confirmation;
# existing curated screenshots provide cross-scene negatives only.
UNVERIFIED_LIVE_GROUPS = ('副本组队', '地域鬼王', '秘闻副本', '契灵',
                            '英杰经验本', '英杰技能本', '预设阵容')
# 个人突破/血条 and the derived BloodUI are also unverified positives.

def locator(group, key):
    return namespace(group).LOCATORS[key]


def namespace(name):
    """Screen IDs are the primary API; Chinese task groups remain legacy aliases."""
    return SCREENS[name] if name in SCREENS else GROUPS[name]


def screen_locator(screen, key):
    """Resolve a page-local name, e.g. screen_locator('mail', '一键领取')."""
    return SCREENS[screen].LOCATORS[key]


def click(tick, group, key, *, post_delay=None):
    """One observation and at most one input; clickRegion takes precedence."""
    hit = tick.match(locator(group, key))
    if not hit:
        return False
    area = namespace(group).CLICK_AREAS.get(key)
    timing = {} if post_delay is None else {'post_delay': post_delay}
    ok = tick.click_area(area, **timing) if area else hit.click(**timing)
    if not ok:
        raise RuntimeError(f'点击失败: {group}/{key}')
    return True


def any_hit(tick, group, keys):
    return any(tick.match(locator(group, key)) for key in keys)


def click_any(tick, group, keys, *, post_delay=None):
    return any(click(tick, group, key, post_delay=post_delay) for key in keys)
