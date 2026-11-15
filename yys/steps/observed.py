"""Small script primitives: fresh recognition, stable boxes, bounded retries."""
from maaplus import CONTINUE
from .common import now
from ..ui import click, locator
from ..exploration.search import steady_box


def boxes(hit):
    return tuple(hit.boxes or ((hit.box,) if hit.box else ()))


def stable(s, marker, timeout=5000):
    previous = ()
    started = now(s.tick)
    while now(s.tick) - started <= timeout:
        current = boxes(s.tick.match(marker))
        target = steady_box(previous, current)
        if target is not None:
            return target
        previous = current
        yield CONTINUE
    return None


def wait_for(s, predicate, timeout=5000):
    started = now(s.tick)
    while now(s.tick) - started <= timeout:
        if predicate(s.tick):
            return True
        yield CONTINUE
    return False


def transition(s, group, key, predicate, *, attempts=3, timeout=3000):
    for _ in range(attempts):
        if predicate(s.tick):
            return True
        target = yield from stable(s, locator(group, key), timeout)
        if target is None:
            continue
        click(s.tick, group, key)
        yield CONTINUE
        if (yield from wait_for(s, predicate, timeout)):
            return True
    return False


def require_transition(s, group, key, predicate, **kwargs):
    if not (yield from transition(s, group, key, predicate, **kwargs)):
        raise TimeoutError(f'{group}/{key}: transition not observed after bounded retries')


def region_box(region):
    left, top, right, bottom = region
    return left, top, right - left, bottom - top
