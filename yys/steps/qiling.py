"""Summoning/capture policy from 契灵.js. All new markers UNVERIFIED live."""
from maaplus import CONTINUE
from ..ui import any_hit, click, click_any, GROUPS
from .common import now
from .observed import region_box, wait_for, require_transition
from .dungeon_battle import Hook, Phase


def operation(tick):
    return any_hit(tick, '契灵', ('挑战', '契灵上锁', '契灵解锁', '求援', '组队挑战', '点击加号'))


def summon_page(tick):
    return any_hit(tick, '契灵', ('全部召唤', '鸣契召唤'))


def summon(s, config):
    if not config.auto_summon:
        click(s.tick, '契灵', '契灵红叉')
        yield CONTINUE
        return False
    if not any_hit(s.tick, '契灵', ('鸣契召唤',)):
        yield from require_transition(s, '契灵', '全部召唤',
                                     lambda tick: any_hit(tick, '契灵', ('鸣契召唤',)))
    yield from require_transition(s, '契灵', '鸣契召唤', lambda tick: any_hit(
        tick, '契灵', ('确定', '购买鸣契石')) or not summon_page(tick))
    if any_hit(s.tick, '契灵', ('购买鸣契石',)):
        s.tick.click_area((925, 211, 215, 271))  # source backdrop, never purchase
        yield from s.sleep(800)
        click(s.tick, '契灵', '契灵红叉')
        yield CONTINUE
        yield from wait_for(s, lambda tick: operation(tick) or any_hit(tick, '契灵', ('契灵之境',)))
        return operation(s.tick)
    click(s.tick, '契灵', '确定')
    s.tick.state['qiling_summoned_at'] = now(s.tick)
    yield from s.sleep(5000)
    return True


class CaptureHook:
    def __init__(self, config):
        self.config = config
        self.compass_since = None
        self.intermediate_used = False
        self.stop_reason = ''

    def run(self, s, phase):
        if phase is Phase.START and operation(s.tick):
            return Hook.NONE
        if any_hit(s.tick, '契灵', ('捕获成功_图色',)):
            for _ in range(3):
                # Re-detect every click; a moving animation must not authorize stale input.
                if not any_hit(s.tick, '契灵', ('捕获成功_图色',)):
                    break
                s.tick.click_area((41, 533, 516, 170))
                yield from s.sleep(1000)
            self.compass_since = None
            return Hook.HANDLED
        if click(s.tick, '契灵', '放弃结契'):
            yield CONTINUE
            return Hook.HANDLED
        if not self.intermediate_used and any_hit(s.tick, '契灵', ('中级罗盘_图色',)):
            if self.compass_since is None:
                self.compass_since = now(s.tick)
            elif now(s.tick) - self.compass_since >= 15000:
                if not self.config.intermediate_compass:
                    # 式盘 choice is left to the in-game 结契设置; the battle timeout still
                    # bounds a capture that never resolves.
                    return Hook.NONE
                s.tick.click_area(region_box(GROUPS['契灵'].DATA['中级罗盘点击区域']))
                self.intermediate_used = True
                yield CONTINUE
                return Hook.HANDLED
        return Hook.NONE
