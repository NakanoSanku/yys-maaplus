"""One bounded attack, sharing preparation/auto/settlement with prior rounds."""
from maaplus import CONTINUE
from ..flows.common import press
from ..navigation import Scene
from ..steps.common import StableButton, auto_battle_step, now, prepare_step
from ..steps.settlement import Outcome, step


def fight(s, kind, settings, navigator):
    group, key = ('悬赏封印', '式神碎片挑战') if kind == 'fragment' else ('秘闻副本', '挑战')
    yield from press(s, group, key)
    prepare = StableButton()
    automatic = StableButton()
    started = now(s.tick)
    outcome = Outcome.NONE
    while now(s.tick) - started <= settings.battle_timeout_ms:
        result = step(s.tick, success=('胜利结算', '通用达摩奖励'), failure=('失败结算通用',))
        if result is not Outcome.NONE:
            if result in (Outcome.SUCCESS, Outcome.FAILURE):
                outcome = result
            yield CONTINUE
            continue
        scene = navigator.detect(s.tick)
        if scene in (Scene.BOUNTY_FRAGMENT, Scene.SECRET, Scene.EXPLORE, Scene.COURTYARD):
            if outcome is not Outcome.NONE:
                return outcome
            if now(s.tick) - started > settings.wait_timeout_ms:
                raise RuntimeError('Bounty returned without settlement; attack budget retained')
        if prepare_step(s.tick, prepare, settings.prepare_stable_ms):
            yield CONTINUE
            continue
        auto_battle_step(s.tick, automatic)
        yield CONTINUE
    raise TimeoutError('Bounty battle timed out')
