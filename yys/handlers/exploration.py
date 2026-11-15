"""Small exploration lifecycle; search, fight, rewards and routing are separate."""
from maaplus import CONTINUE, DONE, NavigationState
from ..exploration import battle, chest, exit, search_flow
from ..exploration.fodder import FodderReplacement, Result as FodderResult
from ..navigation import Scene
from ..steps.common import lock_team_step, now
from ..steps.settlement import Outcome, step as settlement_step
from ..ui import click, locator, any_hit


# Auto.js 探索核心.js: a monster click that leaves the map unchanged for 2 s
# (small) is treated as not effective and searching resumes; a boss is clicked
# again every 5 s. Monsters walk, so a miss is normal. Consecutive misses are
# bounded here so a broken click target cannot loop forever.
SMALL_MISS_MS = 2000
BOSS_RETRY_MS = 5000
MAX_CONSECUTIVE_MISSES = 5


from ..exploration.state import Phase, ExitReason, ExploreRun


class ExplorationHandler:
    def __init__(self, spec, settings, navigator):
        self.spec = spec
        self.settings = settings
        # context= owns initial entry. Gameplay can end/re-enter a chapter, so
        # those transitions use the very same App graph, never a private graph.
        self.navigator = navigator
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        if 'battle' not in tick.state:
            tick.state['battle'] = ExploreRun(since=now(tick))
        run = tick.state['battle']
        self.last_run = run
        if tick.state.pop('recovered_to_home', False):
            raise RuntimeError('Exploration interrupted; battle result unknown')
        if run.phase is Phase.FINISHED:
            return DONE
        limit = self.settings.battle_timeout_ms if run.phase is Phase.BATTLE else self.settings.wait_timeout_ms
        if now(tick) - run.since > limit:
            raise TimeoutError(f'Exploration {run.phase.name} timed out; inspect screen before continuing')
        if run.phase in (Phase.BATTLE, Phase.RESULT):
            result = settlement_step(tick, success=self.spec.success, failure=self.spec.failure)
            if result in (Outcome.SUCCESS, Outcome.FAILURE) and run.phase is Phase.BATTLE:
                run.outcome = result
                run.enter(Phase.RESULT, tick)
            if result is not Outcome.NONE:
                return CONTINUE
        return {
            Phase.LOCK: self._lock,
            Phase.FODDER: self._fodder,
            Phase.SEARCH: self._search,
            Phase.BATTLE: self._battle,
            Phase.RESULT: self._result,
            Phase.CHEST: self._chest,
            Phase.EXIT: self._exit,
            Phase.LIST_CHEST: self._list_chest,
            Phase.ENTER: self._enter,
        }[run.phase](tick, run)

    def _lock(self, tick, run):
        if self.navigator.detect(tick) is not Scene.EXPLORE_MAP:
            return CONTINUE
        if self.settings.fodder != 'off' and tick.match(locator('探索', '未开启自动轮换')):
            if run.fodder is None or run.fodder.result is not FodderResult.EXHAUSTED:
                run.fodder = FodderReplacement(self.settings.fodder)
                run.enter(Phase.FODDER, tick)
                return CONTINUE
        if lock_team_step(tick, '探索', ('阵容未上锁',), ('探索阵容上锁',)):
            return CONTINUE
        run.enter(Phase.SEARCH, tick)
        return CONTINUE

    def _fodder(self, tick, run):
        if run.fodder(tick) is DONE:
            phase = Phase.LOCK if run.fodder.result is FodderResult.EXHAUSTED else Phase.SEARCH
            run.enter(phase, tick)
        return CONTINUE

    def _search(self, tick, run):
        return search_flow.step(tick, run, self.settings, self.navigator)

    def _battle(self, tick, run):
        if run.progress.entered:
            battle.step(tick, run.progress, self.settings.prepare_stable_ms)
            return CONTINUE
        if self.navigator.detect(tick) is not Scene.EXPLORE_MAP:
            # Leaving the map is the legacy signal that the battle started.
            run.progress.entered = True
            run.misses = 0
            battle.step(tick, run.progress, self.settings.prepare_stable_ms)
            return CONTINUE
        if run.stable_since is None:
            run.stable_since = now(tick)
            return CONTINUE
        is_boss = run.progress.monster is battle.Monster.BOSS
        if now(tick) - run.stable_since < (BOSS_RETRY_MS if is_boss else SMALL_MISS_MS):
            return CONTINUE
        run.misses += 1
        if run.misses >= MAX_CONSECUTIVE_MISSES:
            run.exit_reason = ExitReason.START_NOT_CONFIRMED
            run.enter(Phase.EXIT, tick)
            return CONTINUE
        if is_boss and click(tick, '探索', '大怪'):
            run.stable_since = None
            return CONTINUE
        # No battle started, so the click does not consume the battle budget.
        run.attacks -= 1
        run.enter(Phase.SEARCH, tick)
        return CONTINUE

    def _result(self, tick, run):
        scene = self.navigator.detect(tick)
        if scene not in (Scene.EXPLORE_MAP, Scene.EXPLORE_CHAPTER, Scene.EXPLORE):
            return CONTINUE
        victories, chapters = battle.counts(run.progress.monster, run.outcome is Outcome.SUCCESS)
        run.victories += victories
        run.completed += chapters
        if run.outcome is Outcome.FAILURE:
            run.exit_reason = ExitReason.FAILURE
        elif run.attacks >= self.settings.max_battles:
            run.exit_reason = ExitReason.LIMIT
        elif run.progress.monster is battle.Monster.BOSS:
            run.exit_reason = ExitReason.BOSS
        else:
            run.enter(Phase.LOCK, tick)
            return CONTINUE
        run.enter(Phase.EXIT, tick)
        return CONTINUE

    def _chest(self, tick, run):
        if run.chest_state is chest.ChestState.FIND:
            scene = self.navigator.detect(tick)
            if scene not in (Scene.EXPLORE_MAP, Scene.EXPLORE):
                return CONTINUE
            found = chest.pickup(tick, scene is Scene.EXPLORE_MAP)
            run.chest_state = chest.decide(run.chest_state, {'chest'} if found else set())
        elif run.chest_state is chest.ChestState.REWARD:
            if chest.reward_step(tick) is Outcome.SUCCESS:
                run.chest_state = chest.decide(run.chest_state, {'reward'})
        elif run.chest_state is chest.ChestState.RETURN:
            if chest.reward_step(tick) is not Outcome.NONE:
                return CONTINUE
            if self.navigator.detect(tick) in (Scene.EXPLORE_MAP, Scene.EXPLORE):
                run.chest_state = chest.decide(run.chest_state, {'page'})
        if run.chest_state is chest.ChestState.DONE:
            run.enter(run.chest_return, tick)
        return CONTINUE

    def _exit(self, tick, run):
        if exit.step(tick, self.navigator) is NavigationState.READY:
            run.enter(Phase.LIST_CHEST, tick)
        return CONTINUE

    def _list_chest(self, tick, run):
        if self.navigator.detect(tick) is not Scene.EXPLORE:
            return CONTINUE
        if tick.match(locator('探索', '宝箱')):
            run.chest_return = Phase.LIST_CHEST
            run.chest_state = chest.ChestState.FIND
            run.enter(Phase.CHEST, tick)
            return CONTINUE
        if now(tick) - run.since < 2000:
            return CONTINUE
        if self.settings.stop_when_tickets_full and any_hit(tick, '探索', ('突破满票', '结界挑战券满')):
            run.exit_reason = ExitReason.LIMIT
        if run.exit_reason in (ExitReason.LIMIT, ExitReason.FAILURE, ExitReason.START_NOT_CONFIRMED) or run.completed >= self.settings.times or run.entries >= self.settings.max_entries:
            run.enter(Phase.FINISHED, tick)
            if run.exit_reason is ExitReason.FAILURE:
                raise RuntimeError('Exploration lost; returned to chapter list')
            if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
                raise RuntimeError('Exploration attack did not start; budget retained; returned to chapter list')
            return DONE
        run.enter(Phase.ENTER, tick)
        return CONTINUE

    def _enter(self, tick, run):
        if self.navigator.ensure(Scene.EXPLORE_MAP, tick) is NavigationState.READY:
            run.entries += 1
            run.swipes = 0
            run.enter(Phase.LOCK, tick)
        return CONTINUE
