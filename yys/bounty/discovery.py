from ..decisions.bounty import discover, location
from ..ui import GROUPS, locator


def boxes(tick, key):
    hit = tick.match(locator('悬赏封印', key))
    return hit.boxes or ((hit.box,) if hit.box else ())


def cards(tick):
    config = GROUPS['悬赏封印'].DATA
    return discover(boxes(tick, '勾协图色'), boxes(tick, '悬赏_自己进度已满'),
                    offset=config['勾协图色']['cardOffset'], x_range=config['勾玉奖励完整卡片X范围'])


def destination(tick):
    return location(boxes(tick, '前往'), boxes(tick, '式神碎片'), boxes(tick, '秘闻挑战地点'))
