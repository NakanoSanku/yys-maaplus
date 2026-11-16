"""Exploration search execution; preserves the 2026-11-13 retry/stability policy."""
from maaplus import CONTINUE
from . import battle, chest, search
from .state import Phase, ExitReason
from ..navigation import Scene
from ..steps.common import now
from ..ui import any_hit, click, locator
from ..logic import explain


def step(tick, run, settings, navigator):
    if navigator.detect(tick) is not Scene.EXPLORE_MAP:
        run.stable_since = None
        return CONTINUE
    if run.attacks >= settings.max_battles:
        run.exit_reason = ExitReason.LIMIT
        run.enter(Phase.EXIT, tick)
        return CONTINUE
    if settings.stop_when_tickets_full and any_hit(tick, '探索', ('突破满票', '结界挑战券满')):
        run.exit_reason = ExitReason.LIMIT
        run.enter(Phase.EXIT, tick)
        return CONTINUE
    if run.stable_since is None:
        run.stable_since = now(tick)
        return CONTINUE
    if now(tick) - run.stable_since < 750:
        return CONTINUE
    markers = {'chest': '局内宝箱', 'boss': '大怪', 'small': '小怪'}
    visible = {name for name, key in markers.items() if tick.match(locator('探索', key))}
    action = search.choose(visible, run.swipes)
    if action is search.SearchAction.CHEST:
        run.chest_return = Phase.SEARCH
        run.chest_state = chest.ChestState.FIND
        run.enter(Phase.CHEST, tick)
    elif action is search.SearchAction.EXIT:
        run.exit_reason = ExitReason.SEARCH_EXHAUSTED
        run.enter(Phase.EXIT, tick)
    elif action is search.SearchAction.SWIPE:
        search.swipe(tick)
        run.swipes += 1
        explain(tick, f'画面里没有怪，向右滑动继续找（第 {run.swipes}/4 次）')
        run.stable_since = None
    elif action is search.SearchAction.BOSS:
        click(tick, '探索', '大怪')
        start_battle(tick, run, battle.Monster.BOSS)
    elif action is search.SearchAction.SMALL:
        hit = tick.match(locator('探索', '小怪'))
        boxes = hit.boxes or (hit.box,)
        target = search.steady_box(run.small_boxes, boxes)
        run.small_boxes = boxes
        if target is None and run.unsteady < search.MAX_UNSTEADY_CHECKS:
            run.unsteady += 1
            # Bounded by MAX_UNSTEADY_CHECKS, so waiting does not use up the phase timeout.
            run.since = now(tick)
            return CONTINUE
        tick.click_area(target or boxes[0])
        start_battle(tick, run, battle.Monster.SMALL)
    return CONTINUE

def start_battle(tick, run, monster):
    run.progress = battle.BattleProgress(monster=monster)
    run.small_boxes = ()
    run.unsteady = 0
    run.attacks += 1
    run.swipes = 0
    run.enter(Phase.BATTLE, tick)

