"""Game QR reward only; no external application/contact is opened. UNVERIFIED."""
from maaplus import CONTINUE
from ..ui import any_hit, click
from .common import now


def share(s, group, entry, timeout=30000):
    started = now(s.tick)
    opened = False
    claimed = False
    attempts = 0
    while now(s.tick) - started < timeout:
        if not opened:
            if not click(s.tick, group, entry):
                return False
            opened = True
            yield CONTINUE
            continue
        if click(s.tick, group, '获得奖励'):
            claimed = True
            yield CONTINUE
            continue
        if click(s.tick, group, '分享二维码'):
            yield CONTINUE
            continue
        if any_hit(s.tick, group, ('分享微信', '分享微信页')):
            if claimed or not any_hit(s.tick, group, ('分享首次',)) or attempts >= 3:
                click(s.tick, group, '分享微信页')
                yield CONTINUE
                if not any_hit(s.tick, group, ('分享微信', '分享微信页')):
                    return claimed
            elif click(s.tick, group, '分享微信'):
                attempts += 1
                yield from s.sleep(1000)
        yield CONTINUE
    raise TimeoutError(f'{group}: share did not return')
