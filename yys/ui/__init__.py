"""Screen-owned UI resources, with legacy task-name lookup compatibility."""
from itertools import groupby

from maa.pipeline import JTemplateMatch
from maaplus import UI, locator_name
from .screens import SCREENS
from .legacy import GROUPS, owning_screen


def locator(group, key):
    return namespace(group).LOCATORS[key]


def locator_symbols():
    """Resolve recorded class-field names, including references to a shared marker."""
    symbols = {}
    for screen in SCREENS.values():
        exposed = {id(marker): marker for marker in screen.LOCATORS.values()}
        symbols.update((name, marker) for marker in exposed.values() if (name := locator_name(marker)))
        for cls in vars(screen).values():
            if not isinstance(cls, type) or not issubclass(cls, UI) or cls.__module__ != screen.__name__:
                continue
            for field, marker in cls.locators().items():
                if id(marker) in exposed:
                    symbols.setdefault(f'{cls.__name__}.{field}', marker)
    return symbols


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


def matching_keys(tick, group, keys):
    """Yield matches in legacy order, combining consecutive native templates."""
    batch = getattr(getattr(tick, 'runtime', None), 'first_template_match', None)
    for plain, entries in groupby(keys, key=lambda key: type(locator(group, key)) is JTemplateMatch):
        pending = tuple(entries)
        while batch is not None and plain and len(pending) > 1:
            winner = batch(tick.image, tuple(locator(group, key) for key in pending), label=group)
            if winner is NotImplemented:
                break
            if winner is None:
                pending = ()
                break
            yield pending[winner]
            pending = pending[winner + 1:]
        for key in pending:
            if tick.match(locator(group, key)):
                yield key


def any_hit(tick, group, keys):
    return next(matching_keys(tick, group, keys), None) is not None


def click_any(tick, group, keys, *, post_delay=None):
    if getattr(getattr(tick, 'runtime', None), 'first_template_match', None) is None:
        return any(click(tick, group, key, post_delay=post_delay) for key in keys)
    key = next(matching_keys(tick, group, keys), None)
    return key is not None and click(tick, group, key, post_delay=post_delay)
