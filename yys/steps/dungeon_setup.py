from maaplus import CONTINUE
from .common import lock_team_step, now
from .observed import stable
from ..ui import click_any, locator, any_hit


def lock(s, group, unlocked, locked, timeout, *, allow_missing=False):
    started = now(s.tick)
    while True:
        if allow_missing and not any_hit(s.tick, group, unlocked + locked):
            return
        if not lock_team_step(s.tick, group, unlocked, locked):
            return
        if now(s.tick) - started > timeout:
            raise TimeoutError(f'{group}: could not confirm locked formation')
        yield CONTINUE


def challenge(s, group, keys):
    key = next((key for key in keys if s.tick.match(locator(group, key))), None)
    if key is None:
        return False
    target = yield from stable(s, locator(group, key), 3000)
    if target:
        return click_any(s.tick, group, keys)
    return False
