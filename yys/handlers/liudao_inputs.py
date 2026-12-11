"""Shared Moon trial UI input and recognition helpers."""

from ..steps import region_box
from ..ui import click, locator


GROUP = '六道椒图'
LEVEL_KEYS = ('一级柔风', '二级柔风', '三级柔风', '四级柔风', '伍级柔风')
TRANSITION_CLICK_POST_MS = 100


def hit(tick, key):
    return tick.match(locator(GROUP, key))


def press(tick, key, *, post_delay=None):
    return click(tick, GROUP, key, post_delay=post_delay)


def area(tick, region, *, post_delay=None):
    return bool(tick.click_area(region_box(region), post_delay=post_delay))
