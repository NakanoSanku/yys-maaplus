"""Bounded raid executor. Guards own interruptions; GraphNavigator owns entry."""
import logging
import time
from maaplus import CONTINUE, DONE
from ..decisions.raid import LEVEL_PRIORITY, Action, Cell, Strategy, guild, level_strategy, personal
from ..state import RefreshCooldown
from ..steps.common import StableButton, lock_team_step, now
from ..steps.raid_battle import Withdrawal, fight, withdraw
from ..steps.settlement import Outcome, step as settlement_step
from ..ui import click, locator
from ..ui.raid import GUILD_AREAS, PERSONAL_AREAS, read_cells
from ..steps.marking import Marking
from ..steps.preset import optional_step

logger = logging.getLogger(__name__)


from ..raid_state import Phase, RaidRun


class RaidHandler:
    def __init__(self, spec, settings, cooldown=None):
        self.spec = spec
        self.settings = settings
        self.cooldown = cooldown or RefreshCooldown()
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        if 'battle' not in tick.state:
            deadline = self.cooldown.read() if self.spec.key == 'personal' else 0
            tick.state['battle'] = RaidRun(since=now(tick), cooldown_until=deadline)
        run = tick.state['battle']
        self.last_run = run
        if not optional_step(tick, self.settings):
            run.since = now(tick)
            return CONTINUE
        if tick.state.pop('recovered_to_home', False):
            raise RuntimeError('Raid interrupted by recovery; target result is unknown')
        if run.phase is Phase.FINISHED:
            return DONE
        limit = self.settings.battle_timeout_ms if run.phase is Phase.BATTLE else self.settings.wait_timeout_ms
        if now(tick) - run.since > limit:
            raise TimeoutError(f'{self.spec.name}: {run.phase.name} timed out; no repeated attack')
        if run.phase in (Phase.BATTLE, Phase.RESULT):
            outcome = settlement_step(tick, success=self.spec.success, failure=self.spec.failure)
            if outcome in (Outcome.SUCCESS, Outcome.FAILURE) and run.phase is Phase.BATTLE:
                run.outcome = outcome
                run.enter(Phase.RESULT, tick)
            if outcome is not Outcome.NONE:
                return CONTINUE
        return {
            Phase.BOARD: self._board,
            Phase.SELECT: self._select,
            Phase.BATTLE: self._battle,
            Phase.RESULT: self._result,
            Phase.REFRESH: self._refresh,
            Phase.REFRESH_RETURN: self._refresh_return,
        }[run.phase](tick, run)

    def _board_strategy(self, tick):
        if self.settings.strategy != 'auto':
            return Strategy(self.settings.strategy)
        counts = {}
        for level, _ in LEVEL_PRIORITY:
            counts[level] = len(tick.match(locator('个人突破', f'jb{level}')).boxes)
        strategy = level_strategy(counts)
        logger.info('个人突破等级识别 %s -> %s', counts, strategy.value)
        return strategy

    def _finish(self, run, reason):
        run.reason = reason
        run.phase = Phase.FINISHED
        return DONE

    def _board(self, tick, run):
        if not self.spec.on_page(tick):
            return CONTINUE
        if run.completed >= self.settings.times or run.attacks >= self.settings.max_attacks:
            return self._finish(run, 'requested victories or attack budget reached')
        is_guild = self.spec.key == 'guild'
        cells = read_cells(tick, guild=is_guild)
        if is_guild:
            decision = guild(cells, attempts=not tick.match(locator('寮突', '击败无次数')),
                             selected=not tick.match(locator('寮突', '选择阴阳寮')))
        else:
            defeated = cells.count(Cell.DEFEATED)
            if run.previous_defeated >= 8 and defeated == 0:
                self._reset_board(run)
            run.previous_defeated = defeated
            for index, cell in enumerate(cells):
                if cell is Cell.FAILED:
                    run.failures[index] = max(1, run.failures[index])
            if run.strategy is None:
                run.strategy = self._board_strategy(tick)
            decision = personal(cells, run.failures, strategy=run.strategy,
                                deliberate=run.deliberate, ninth_failures=run.ninth_failures,
                                cooldown_until=run.cooldown_until, now=time.time(),
                                tickets=not tick.match(locator('个人突破', '突破无票')))
        if decision.action is Action.STOP:
            return self._finish(run, decision.reason)
        if decision.action is Action.WAIT:
            if decision.reason == 'five-minute refresh cooldown':
                return self._finish(run, decision.reason)
            return CONTINUE
        if decision.action is Action.REFRESH:
            if click(tick, '个人突破', '刷新'):
                run.enter(Phase.REFRESH, tick)
            return CONTINUE
        if decision.action is Action.SCROLL:
            if run.scrolls >= 4:
                return self._finish(run, 'four guild viewports exhausted')
            tick.swipe([(564, 630), (576, 90)], duration=1000)
            run.scrolls += 1
            return CONTINUE
        unlocked, locked = self.spec.unlocked, self.spec.locked
        if decision.action is Action.LOSE:
            unlocked, locked = locked, unlocked
        if lock_team_step(tick, self.spec.group, unlocked, locked):
            return CONTINUE
        run.target = decision.target
        run.intent = decision.action
        run.withdrawal = Withdrawal.RETURN
        area = (GUILD_AREAS if is_guild else PERSONAL_AREAS)[run.target]
        tick.click_area(area)
        run.enter(Phase.SELECT, tick)
        return CONTINUE

    def _select(self, tick, run):
        key = '进攻' if self.spec.key == 'guild' else '个突_进攻'
        # The selected opponent popup dims/occludes the board marker. SELECT
        # was entered only from a recognized board with an explicit target.
        if click(tick, self.spec.group, key):
            run.marking = Marking(self.settings.mark, self.settings.mark_position)
            run.attacks += 1
            run.outcome = Outcome.NONE
            run.enter(Phase.BATTLE, tick)
        return CONTINUE

    def _battle(self, tick, run):
        if run.intent is Action.LOSE:
            run.withdrawal = withdraw(tick, run.withdrawal)
        else:
            fight(tick, run, self.settings.prepare_stable_ms, run.marking)
        return CONTINUE

    def _result(self, tick, run):
        if not self.spec.on_page(tick):
            return CONTINUE
        if run.outcome is Outcome.SUCCESS:
            run.completed += 1
            if run.strategy in (None, Strategy.OFF):
                run.failures[run.target] = 0
        elif run.intent is Action.LOSE:
            run.deliberate += 1
        else:
            run.failures[run.target] += 1
            if run.previous_defeated == 8 and run.strategy is Strategy.KEEP:
                run.ninth_failures += 1
        run.enter(Phase.BOARD, tick)
        return CONTINUE

    def _refresh(self, tick, run):
        # Write ahead of confirmation: a crash may impose extra waiting, never
        # permit a second refresh inside five minutes.
        if tick.match(locator('个人突破', '刷新确认')):
            run.cooldown_until = self.cooldown.start(time.time())
            click(tick, '个人突破', '刷新确认')
            run.enter(Phase.REFRESH_RETURN, tick)
        return CONTINUE

    def _refresh_return(self, tick, run):
        if self.spec.on_page(tick) and not tick.match(locator('个人突破', '刷新确认')):
            self._reset_board(run)
            run.enter(Phase.BOARD, tick)
        return CONTINUE

    @staticmethod
    def _reset_board(run):
        # Legacy re-detects levels after a manual refresh. Doing it after the
        # automatic nine-win refresh too is deliberate: winning all nine can
        # change the opponents' level band.
        run.strategy = None
        run.failures = [0] * 9
        run.deliberate = 0
        run.ninth_failures = 0
        run.previous_defeated = 0
