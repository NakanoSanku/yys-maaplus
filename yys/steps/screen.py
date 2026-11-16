"""Per-tick input gate: two equal observations, >=3s between inputs, bounded retries.

Only call from the owning screen. A generic button is never evidence of a page.
The return value means input was sent; callers still own their screen while waiting.
"""
from dataclasses import dataclass, field
from ..ui import locator, namespace
from .common import now


@dataclass
class InputGate:
    previous: tuple | None = None
    next_at: float = 0
    attempts: dict = field(default_factory=dict)
    serial: int = 0

    def reset(self):
        self.previous = None
        self.attempts.clear()

    def click(self, tick, group, key, *, area=None, limit=6):
        hit = tick.match(locator(group, key))
        if not hit or not hit.box:
            self.previous = None
            return False
        return self.target(tick, (group, key), tuple(hit.box),
                           area or namespace(group).CLICK_AREAS.get(key) or hit.box, limit)

    def target(self, tick, identity, box, area=None, limit=6):
        observation = (identity, tuple(box))
        ready = self.previous == observation
        self.previous = observation
        if not ready or now(tick) < self.next_at:
            return False
        count = self.attempts.get(identity, 0)
        if count >= limit:
            raise TimeoutError(f'{identity}: click did not advance after {limit} attempts')
        sent = tick.click_area(area or box)
        self.attempts[identity] = count + 1
        self.previous = None
        self.next_at = now(tick) + 3000
        self.serial += 1
        return bool(sent)


def settlement(tick, gate, *, success, failure=('失败结算通用',), intermediate=('胜利结算',)):
    """The existing settlement profiles with stable observation before input."""
    from .settlement import SOURCE, Outcome, expand
    for names, outcome in ((failure, Outcome.FAILURE), (success, Outcome.SUCCESS), (intermediate, Outcome.INTERMEDIATE)):
        for name in names:
            for variant in expand(name):
                key = 'settlements/' + variant
                hit = tick.match(locator('结算', key))
                if not hit:
                    continue
                if any(tick.match(locator('结算', 'guards/' + k)) for k in SOURCE.DATA['exitGuards']):
                    return Outcome.BLOCKED
                action = SOURCE.SETTLEMENTS[variant]
                area = action['areas'][0]
                if action['method'] != 1:
                    area = (*area, 1, 1)
                gate.click(tick, '结算', key, area=area)
                return outcome
    return Outcome.NONE


def prepare(tick, gate):
    for key in ('准备', '准备一'):
        if tick.match(locator('准备', key)):
            gate.click(tick, '准备', key)
            return True
    return False


def withdraw(tick, state, gate):
    """Shared withdrawal policy, with stable boxes and cooldown for Round 5 callers."""
    from .raid_battle import Withdrawal, RETURNS
    if state is Withdrawal.RETURN:
        if not (tick.match(locator('battle_prepare', '个人突破_配置队伍')) or tick.match(locator('battle', '准备_检测在战斗场景'))):
            return state
        for key in RETURNS:
            if tick.match(locator('返回', key)):
                if gate.click(tick, '返回', key):
                    return Withdrawal.CONFIRM
                return state
    elif state is Withdrawal.CONFIRM:
        if gate.click(tick, 'battle_exit_dialog', '退出确认'):
            return Withdrawal.RESULT
    return state
