"""Screen-owned UI resources, with legacy task-name lookup compatibility."""
from .screens import SCREENS
from .legacy import GROUPS, owning_screen


def locator(group, key):
    return namespace(group).LOCATORS[key]


def namespace(name):
    """Screen IDs are the primary API; Chinese task groups remain legacy aliases."""
    return SCREENS[name] if name in SCREENS else GROUPS[name]


def click(tick, group, key, *, post_delay=None):
    """One observation and at most one input; clickRegion takes precedence."""
    hit = tick.match(locator(group, key))
    if not hit:
        return False
    area = getattr(namespace(group), 'CLICK_AREAS', {}).get(key)
    timing = {} if post_delay is None else {'post_delay': post_delay}
    ok = tick.click_area(area, **timing) if area else hit.click(**timing)
    if not ok:
        raise RuntimeError(f'点击失败: {group}/{key}')
    return True


def any_hit(tick, group, keys):
    return any(tick.match(locator(group, key)) for key in keys)


def click_any(tick, group, keys, *, post_delay=None):
    return any(click(tick, group, key, post_delay=post_delay) for key in keys)
