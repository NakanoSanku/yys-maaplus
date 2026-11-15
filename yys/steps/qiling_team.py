from maaplus import CONTINUE
from ..ui import GROUPS, any_hit, click, locator
from .common import now
from .observed import require_transition, stable, wait_for


def team_room(tick):
    return any_hit(tick, '契灵', ('组队挑战', '点击加号'))


def teammate(tick):
    return any_hit(tick, '契灵', ('队友等级框',))


def create(s, config):
    if team_room(s.tick):
        return
    if not config.create_room:
        raise RuntimeError('Qiling room creation disabled')
    yield from require_transition(s, '契灵', '求援',
        lambda tick: any_hit(tick, '契灵', ('不公开_未勾选', '不公开_已勾选')))
    if any_hit(s.tick, '契灵', ('不公开_未勾选',)):
        yield from require_transition(s, '契灵', '不公开_未勾选',
            lambda tick: any_hit(tick, '契灵', ('不公开_已勾选',)))
    yield from require_transition(s, '契灵', '不公开_已勾选', team_room)


class Invite:
    def __init__(self):
        self.preferred = '好友'

    def wait(self, s, config):
        attempts = 0
        while attempts < 5:
            if (yield from wait_for(s, teammate, 15000)):
                return
            if not config.invite_friends:
                raise RuntimeError('Qiling teammate absent; invitations disabled')
            # Source confirms absence three times before opening the invitation UI.
            joined = False
            for _ in range(3):
                if teammate(s.tick):
                    joined = True
                    break
                yield from s.sleep(300)
            if joined:
                return
            yield from require_transition(s, '契灵', '点击加号',
                lambda tick: any_hit(tick, '契灵', ('邀请',)))
            tabs = (self.preferred, '跨区' if self.preferred == '好友' else '好友')
            sent = False
            for tab in tabs:
                if not any_hit(s.tick, '契灵', ('邀请',)):
                    break
                s.tick.click_area(GROUPS['契灵'].CLICK_AREAS[tab])
                yield from s.sleep(1000)
                if (yield from stable(s, locator('契灵', '最近组队'), 2000)) is None:
                    continue
                click(s.tick, '契灵', '最近组队')
                yield CONTINUE
                click(s.tick, '契灵', '邀请')
                yield CONTINUE
                self.preferred = tab
                sent = True
                attempts += 1
                break
            if not sent:
                # Source closes via the Invite control; no selected friend exists here.
                click(s.tick, '契灵', '邀请')
                yield CONTINUE
                raise RuntimeError('No recent teammate in either invitation tab')
        raise RuntimeError('Qiling teammate absent after five invitations')
