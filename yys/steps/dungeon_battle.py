"""One battle, shared settlement de-duplication and bounded missed-start retries."""
from dataclasses import dataclass
from enum import Enum, auto
from maaplus import CONTINUE
from .common import StableButton, now, prepare_step, auto_battle_step
from .settlement import Outcome, step
from ..ui import any_hit


class Phase(Enum):
    START = auto()
    BATTLE = auto()
    RESULT = auto()


class Hook(Enum):
    NONE = auto()
    HANDLED = auto()
    STOP = auto()


@dataclass
class BattleResult:
    outcome: Outcome = Outcome.NONE
    reason: str = ''
    attempts: int = 0
    entered: bool = False


def fight(s, settings, *, page, start, success, max_misses=6,
          hook=None, intermediate=('胜利结算',), member=False):
    phase = Phase.START
    result = BattleResult()
    started = now(s.tick)
    last_click = None
    prepare = StableButton()
    automatic = StableButton()
    victory_seen = False
    while True:
        s.tick.state['battle_phase'] = phase.name
        limit = settings.wait_timeout_ms if phase is Phase.RESULT else settings.battle_timeout_ms
        if now(s.tick) - started > limit:
            raise TimeoutError(f'Battle {phase.name} timed out')
        # Settlement is phase-local: no extra world recognition on idle ticks.
        outcome = step(s.tick, success=success, intermediate=intermediate)
        if outcome is Outcome.INTERMEDIATE and phase is not Phase.RESULT:
            victory_seen = True
        if outcome is not Outcome.NONE:
            if outcome in (Outcome.SUCCESS, Outcome.FAILURE) and phase is not Phase.RESULT:
                result.entered = True
                result.outcome = outcome
                phase = Phase.RESULT
                s.tick.state['battle_phase'] = phase.name
                started = now(s.tick)
            yield CONTINUE
            continue
        if hook and result.outcome is not Outcome.FAILURE:
            action = yield from hook(s, phase)
            if action is Hook.HANDLED:
                continue
            if action is Hook.STOP:
                result.reason = 'gameplay stop condition'
                return result
        on_page = page(s.tick)
        if phase is Phase.RESULT:
            if on_page:
                return result
            yield CONTINUE
            continue
        if prepare_step(s.tick, prepare, settings.prepare_stable_ms):
            result.entered = True
            phase = Phase.BATTLE
            yield CONTINUE
            continue
        if auto_battle_step(s.tick, automatic):
            result.entered = True
            phase = Phase.BATTLE
            yield CONTINUE
            continue
        if not on_page:
            if any_hit(s.tick, 'battle', ('准备_检测在战斗场景',)) or any_hit(s.tick, 'battle', ('副本组队_检测在战斗场景',)):
                result.entered = True
                phase = Phase.BATTLE
            yield CONTINUE
            continue
        if member:
            yield CONTINUE
            continue
        if phase is Phase.BATTLE:
            if victory_seen:
                # Live 2026-11-13 秘闻 first clear: 胜利 screen, then straight back to the
                # challenge page with no 竞速结算/达摩奖励. The win was observed, so count it.
                result.entered = True
                result.outcome = Outcome.SUCCESS
                return result
            raise RuntimeError('Battle returned without a recognized settlement')
        if last_click is not None and now(s.tick) - last_click < 3000:
            yield CONTINUE
            continue
        if result.attempts >= max_misses:
            result.reason = 'challenge unchanged after bounded retries'
            return result
        if (yield from start(s)):
            result.attempts += 1
            last_click = now(s.tick)
        yield CONTINUE
