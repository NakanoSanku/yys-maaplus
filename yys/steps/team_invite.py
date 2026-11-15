"""Only explicit room/invite settings may reach these social actions."""
from maaplus import CONTINUE
from ..ui import GROUPS, click, locator, any_hit
from .observed import boxes, stable, require_transition, wait_for


def invite_recent(s, config):
    if not config.invite_friends or config.role != 'leader':
        return False
    # Source uses the right-hand empty slot even for a two-player team.
    if not (yield from stable(s, locator('副本组队', '第二队友空位'), 2000)):
        return False
    yield from require_transition(s, '副本组队', '第二队友空位',
        lambda tick: any_hit(tick, '副本组队', ('组队最近', '组队邀请')))
    click(s.tick, '副本组队', '组队最近')
    yield from s.sleep(1000)
    for index in range(1, config.size):
        if not (yield from stable(s, locator('副本组队', '组队邀请'))):
            raise RuntimeError('Invitation panel did not stabilize')
        s.tick.click_area(GROUPS['副本组队'].CLICK_AREAS[f'最近好友位{index}'])
        yield CONTINUE
        if not (yield from wait_for(s, lambda tick: len(boxes(tick.match(
                locator('副本组队', '组队对勾')))) >= index, 2500)):
            s.tick.click_area((438, 543, 134, 67))
            yield CONTINUE
            return False
    click(s.tick, '副本组队', '组队邀请')
    yield from s.sleep(1000)
    return True
