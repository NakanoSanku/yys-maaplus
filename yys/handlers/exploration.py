"""Small exploration lifecycle; search, fight, rewards and routing are separate."""
from maaplus import CONTINUE, DONE, NavigationState
from ..exploration import battle, chest, exit, search_flow
from ..exploration.fodder import FodderReplacement, Result as FodderResult
from ..navigation import Scene
from ..steps.common import lock_team_step, now, resumed, round_boundary
from ..steps.settlement import Outcome, step as settlement_step
from ..ui import click, locator, any_hit
from ..logic import PhaseTeller, explain


# Auto.js 探索核心.js: a monster click that leaves the map unchanged for 2 s
# (small) is treated as not effective and searching resumes; a boss is clicked
# again every 5 s. Monsters walk, so a miss is normal. Consecutive misses are
# bounded here so a broken click target cannot loop forever.
SMALL_MISS_MS = 2000
BOSS_RETRY_MS = 5000
MAX_CONSECUTIVE_MISSES = 5


from ..exploration.state import Phase, ExitReason, ExploreRun

MONSTER_NAMES = {battle.Monster.SMALL: '小怪', battle.Monster.BOSS: '首领'}


class ExplorationHandler:
    def __init__(self, spec, settings, navigator):
        self.spec = spec
        self.settings = settings
        # context= owns initial entry. Gameplay can end/re-enter a chapter, so
        # those transitions use the very same App graph, never a private graph.
        self.navigator = navigator
        self.last_run = None
        self._tell = PhaseTeller(self._describe)

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        result = self._tick(tick)
        self._tell(tick, tick.state['battle'])
        return result

    def exit_text(self, run):
        if run.exit_reason is ExitReason.BOSS:
            return '首领已击败，本章完成'
        if run.exit_reason is ExitReason.SEARCH_EXHAUSTED:
            return '向右滑了 4 次仍没找到怪，本章没有可打的了'
        if run.exit_reason is ExitReason.FAILURE:
            return '战斗失败，停止探索'
        if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
            return f'连续 {MAX_CONSECUTIVE_MISSES} 次点怪都没进入战斗'
        if run.attacks >= self.settings.max_battles:
            return f'已打满单次战斗上限 max_battles = {self.settings.max_battles} 场'
        return '突破券已满，按设置停止探索'

    def _describe(self, run, phase):
        s = self.settings
        # Each rule is spelled out the first time; later rounds only give the progress.
        told = run.__dict__.setdefault('rules_told', set())
        first = phase not in told
        told.add(phase)
        if phase is Phase.LOCK:
            return '检查探索阵容：未上锁先锁上（防止误换式神），再开始找怪' if first else ''
        if phase is Phase.FODDER:
            return f'狗粮需要更换（fodder = {s.fodder}）：先换狗粮再继续'
        if phase is Phase.SEARCH:
            if first:
                return (f'在地图上找怪（已打 {run.attacks}/{s.max_battles} 场）：优先宝箱，其次首领，再次小怪；'
                        '都没有就向右滑动，滑 4 次仍没有则退出本章')
            return f'继续找怪（已打 {run.attacks}/{s.max_battles} 场）'
        if phase is Phase.BATTLE:
            monster = MONSTER_NAMES.get(run.progress.monster, '怪')
            if first:
                return f'点了{monster}，等进入战斗（第 {run.attacks} 场）；地图 2 秒没变说明没点中（怪会走动）'
            return f'点了{monster}，开始第 {run.attacks} 场'
        if phase is Phase.RESULT:
            return '战斗结算中，等回到地图后计数' if first else ''
        if phase is Phase.CHEST:
            return '看到宝箱，先去拾取'
        if phase is Phase.EXIT:
            return f'退出本章：{self.exit_text(run)}'
        if phase is Phase.LIST_CHEST:
            return (f'回到章节列表：有章节宝箱先领；再判断是否继续（通关 {run.completed}/{s.times} 章，'
                    f'进入 {run.entries}/{s.max_entries} 次）')
        if phase is Phase.ENTER:
            return f'进入第 {s.chapter} 章（第 {run.entries + 1}/{s.max_entries} 次进入）'
        if phase is Phase.FINISHED:
            tail = f'；没达到目标的原因：{run.reason}' if run.reason else ''
            return f'探索结束：通关 {run.completed}/{s.times} 章，共战斗 {run.attacks} 场{tail}'
        return ''

    def _tick(self, tick):
        if 'battle' not in tick.state:
            tick.state['battle'] = ExploreRun(since=now(tick))
        run = tick.state['battle']
        self.last_run = run
        resumed(run, tick)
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
        explain(tick, f'点了怪但没进入战斗（第 {run.misses}/{MAX_CONSECUTIVE_MISSES} 次没点中），回地图重新找；'
                      '这次不计入战斗场数')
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
        monster = MONSTER_NAMES.get(run.progress.monster, '怪')
        won = '胜利' if run.outcome is Outcome.SUCCESS else '失败'
        explain(tick, f'第 {run.attacks} 场（{monster}）{won}；累计胜 {run.victories} 场，'
                      f'通关 {run.completed}/{self.settings.times} 章（只有打赢首领才算通关一章）')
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
        tickets_full = self.settings.stop_when_tickets_full and any_hit(tick, '探索', ('突破满票', '结界挑战券满'))
        if tickets_full:
            run.exit_reason = ExitReason.LIMIT
        if run.exit_reason in (ExitReason.LIMIT, ExitReason.FAILURE, ExitReason.START_NOT_CONFIRMED) or run.completed >= self.settings.times or run.entries >= self.settings.max_entries:
            run.reason = self._stop_reason(run, tickets_full)
            run.enter(Phase.FINISHED, tick)
            if run.exit_reason is ExitReason.FAILURE:
                raise RuntimeError('Exploration lost; returned to chapter list')
            if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
                raise RuntimeError('Exploration attack did not start; budget retained; returned to chapter list')
            return DONE
        run.enter(Phase.ENTER, tick)
        # A chapter is finished and the chapter list is settled: the one safe place to hand over.
        return round_boundary(run, self.spec)

    def _stop_reason(self, run, tickets_full):
        """Live 2026-11-16: 探索 ×30 ended after three battles as "done, 0 completed" with no word
        why (the config capped it at max_battles = 3). Say which limit ended the run."""
        if run.completed >= self.settings.times:
            return ''
        if tickets_full:
            return '突破券已满，按设置停止探索'
        if run.exit_reason is ExitReason.LIMIT and run.attacks >= self.settings.max_battles:
            return f'已打满配置里的单次战斗上限 max_battles = {self.settings.max_battles} 场'
        if run.entries >= self.settings.max_entries:
            return f'已达到配置里的进入章节上限 max_entries = {self.settings.max_entries} 次'
        return ''

    def _enter(self, tick, run):
        if self.navigator.ensure(Scene.EXPLORE_MAP, tick) is NavigationState.READY:
            run.entries += 1
            run.swipes = 0
            run.enter(Phase.LOCK, tick)
        return CONTINUE
