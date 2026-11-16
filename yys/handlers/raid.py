"""Bounded raid executor. Guards own interruptions; GraphNavigator owns entry."""
import logging
import time
from maaplus import CONTINUE, DONE
from ..decisions.raid import LEVEL_PRIORITY, Action, Cell, Strategy, guild, level_strategy, personal
from ..state import RefreshCooldown
from ..steps.common import StableButton, lock_team_step, now, resumed, round_boundary
from ..steps.raid_battle import Withdrawal, fight, withdraw
from ..steps.settlement import Outcome, step as settlement_step
from ..ui import click, locator
from ..ui.raid import GUILD_AREAS, PERSONAL_AREAS, read_cells
from ..steps.marking import Marking
from ..steps.preset import optional_step
from ..logic import PhaseTeller, explain

STRATEGY_TEXT = {
    Strategy.OFF: '正常进攻：按格子顺序打，同一个对手失败 3 次就跳过',
    Strategy.KEEP: '保级：前 8 个正常打；打第 9 个之前先故意输 4 次，避免升级',
    Strategy.DROP: '降级：故意输（进入后立即退出）满 9 次后刷新对手',
}
REASON_TEXT = {
    'no tickets': '没有突破券了，停止',
    'incomplete board': '九宫格还没全部认出来，等待',
    'automatic nine-win refresh': '九个都已击败，等游戏自动刷新对手',
    'five-minute refresh cooldown': '需要刷新对手，但离上次刷新不足 5 分钟，本次结束',
    'all targets exhausted or strategy complete': '可打的对手都已打过（或策略完成），刷新对手',
    'no guild selected': '还没选要突破的寮，停止',
    'no guild attempts': '寮突次数已用完，停止',
    'incomplete guild viewport': '寮突列表还没全部认出来，等待',
    'guild target already defeated': '按顺序遇到已击败的目标，今天这轮寮突结束',
    'requested victories or attack budget reached': '已达到目标胜场或进攻次数上限',
    'four guild viewports exhausted': '向下翻了 4 屏都没有可打的目标',
}
CELL_TEXT = {Cell.DEFEATED: '已击败', Cell.FAILED: '失败过', Cell.AVAILABLE: '可打', Cell.UNKNOWN: '未认出'}


def reason_text(reason):
    return REASON_TEXT.get(reason, reason)


def board_text(cells):
    counts = {}
    for cell in cells:
        counts[CELL_TEXT[cell]] = counts.get(CELL_TEXT[cell], 0) + 1
    return '、'.join(f'{name} {n}' for name, n in counts.items())

logger = logging.getLogger(__name__)


from ..raid_state import Phase, RaidRun


class RaidHandler:
    def __init__(self, spec, settings, cooldown=None):
        self.spec = spec
        self.settings = settings
        self.cooldown = cooldown or RefreshCooldown()
        self.last_run = None
        self._tell = PhaseTeller(self._describe)

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        result = self._tick(tick)
        self._tell(tick, tick.state['battle'])
        return result

    def _describe(self, run, phase):
        s = self.settings
        if phase is Phase.BOARD:
            return (f'在{self.spec.name}界面读取对手格子，决定下一步（胜 {run.completed}/{s.times}，'
                    f'已进攻 {run.attacks}/{s.max_attacks} 次）')
        if phase is Phase.SELECT:
            return f'选中第 {run.target + 1} 格对手，点「进攻」'
        if phase is Phase.BATTLE:
            if run.intent is Action.LOSE:
                return '故意输：进入战斗后立即退出（用于保级/降级）'
            return '进入战斗，自动战斗'
        if phase is Phase.RESULT:
            return '战斗结算中，等回到突破界面后计数'
        if phase is Phase.REFRESH:
            return '刷新对手：点「刷新」并确认（之后 5 分钟内不再刷新）'
        if phase is Phase.REFRESH_RETURN:
            return '等刷新完成、回到突破界面'
        if phase is Phase.FINISHED:
            return (f'{self.spec.name}结束：胜 {run.completed}/{s.times}，共进攻 {run.attacks} 次。'
                    f'原因：{reason_text(run.reason)}')
        return ''

    def _tick(self, tick):
        if 'battle' not in tick.state:
            deadline = self.cooldown.read() if self.spec.key == 'personal' else 0
            tick.state['battle'] = RaidRun(since=now(tick), cooldown_until=deadline)
        run = tick.state['battle']
        self.last_run = run
        resumed(run, tick)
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
        seen = '、'.join(f'{level}级 {n} 个' for level, n in counts.items() if n) or '未认出等级'
        explain(tick, f'识别对手等级：{seen} → 策略：{STRATEGY_TEXT[strategy]}')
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
                if self.settings.strategy != 'auto':
                    explain(tick, f'策略（配置 strategy = {self.settings.strategy}）：{STRATEGY_TEXT[run.strategy]}')
            decision = personal(cells, run.failures, strategy=run.strategy,
                                deliberate=run.deliberate, ninth_failures=run.ninth_failures,
                                cooldown_until=run.cooldown_until, now=time.time(),
                                tickets=not tick.match(locator('个人突破', '突破无票')))
        self._explain_decision(tick, run, cells, decision)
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

    def _explain_decision(self, tick, run, cells, decision):
        board = board_text(cells)
        if decision.action in (Action.ATTACK, Action.LOSE):
            what = '故意输' if decision.action is Action.LOSE else '进攻'
            why = ''
            if self.spec.key == 'personal' and decision.action is Action.ATTACK:
                fails = run.failures[decision.target]
                why = f'（这个对手已失败 {fails} 次，3 次后跳过）' if fails else ''
            text = f'格子：{board} → {what}第 {decision.target + 1} 格{why}'
        elif decision.action is Action.SCROLL:
            text = f'这一屏：{board} → 都失败过，向下翻页'
        else:
            text = f'格子：{board} → {reason_text(decision.reason)}'
        explain(tick, text)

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
            explain(tick, f'第 {run.target + 1} 格胜利，胜 {run.completed}/{self.settings.times}')
        elif run.intent is Action.LOSE:
            run.deliberate += 1
            explain(tick, f'按策略故意输了第 {run.target + 1} 格（累计故意输 {run.deliberate} 次）')
        else:
            run.failures[run.target] += 1
            rule = ('寮突里失败过的目标之后会跳过' if self.spec.key == 'guild'
                    else f'这个对手已失败 {run.failures[run.target]} 次，3 次后跳过')
            explain(tick, f'第 {run.target + 1} 格失败（{rule}）')
            if run.previous_defeated == 8 and run.strategy is Strategy.KEEP:
                run.ninth_failures += 1
        run.enter(Phase.BOARD, tick)
        # One attack is settled and the board is showing: safe to hand the screen over.
        return round_boundary(run, self.spec)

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
