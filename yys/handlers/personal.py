"""个人突破的选敌、保级和刷新策略。"""
import time

from maaplus import CONTINUE, YIELD

from ..logic import explain
from ..persistence import RefreshCooldown
from ..steps import InputGate, Outcome, Withdrawal, now, record_defeat, round_boundary, settlement_blocked
from ..presets import panel
from ..ui import any_hit, click, locator
from ..ui.screens.battle.battle_retry_dialog import RETRY_REMINDER_CHECKBOX
from ..ui.screens.raid.personal_board import PERSONAL_AREAS, PersonalBoardReadUI, opponent_name_pixels, refresh_button
from ..ui.screens.raid.raid_target_dialog import PERSONAL_ATTACK_BUTTONS
from .common import HandlerResult, Status
from .raid import Action, Cell, Decision, Phase, RaidHandler, RaidRun, Strategy, read_raid_count

# Auto.js 个突新.js levelPriority: (level, strategy) in priority order. A level
# counts only when at least four board badges match it. 57/58 keep the current
# breakthrough level, 55/56 attack normally (旧"升级策略"), 59/60 drop a level.
LEVEL_PRIORITY = (
    (57, Strategy.KEEP),
    (58, Strategy.KEEP),
    (56, Strategy.OFF),
    (55, Strategy.OFF),
    (59, Strategy.DROP),
    (60, Strategy.DROP),
)
LEVEL_MIN_COUNT = 4
REFRESH_RETRY_DELAY_MS = 3000
KEEP_WITHDRAWALS = 4
DROP_WITHDRAWALS = 9
RETRY_GROUP = 'battle_retry_dialog'
RETRY_BUTTON = '个突_再次挑战'
RETRY_RESPONSE_MS = 2500
POPUP_TICK_DELAY_MS = 150
POPUP_POLL_WINDOW_MS = 1500
DEFEAT = '失败结算通用'


def level_strategy(counts):
    """Map badge counts per opponent level to the legacy automatic strategy."""
    for level, strategy in LEVEL_PRIORITY:
        if counts.get(level, 0) >= LEVEL_MIN_COUNT:
            return strategy
    return Strategy.OFF


def personal(cells, failures, *, strategy=Strategy.OFF, deliberate=0,
             ninth_failures=0, cooldown_until=0, now=0, tickets=True):
    if len(cells) != 9 or len(failures) != 9:
        raise ValueError('Personal board must have nine cells and counters')
    if not isinstance(strategy, Strategy) or any(not isinstance(cell, Cell) for cell in cells):
        raise ValueError('Explicit cell and strategy enums required')
    if any(type(n) is not int or n < 0 for n in (*failures, deliberate, ninth_failures)):
        raise ValueError('Failure counters must be nonnegative integers')
    if not tickets:
        return Decision(Action.STOP, reason='no tickets')
    if Cell.UNKNOWN in cells:
        return Decision(Action.WAIT, reason='incomplete board')
    defeated = cells.count(Cell.DEFEATED)
    if defeated == 9:
        return Decision(Action.WAIT, reason='automatic nine-win refresh')
    remaining = [i for i, cell in enumerate(cells) if cell is not Cell.DEFEATED]
    keeping_ninth = strategy is Strategy.KEEP and defeated == 8
    refresh = (strategy is Strategy.DROP and deliberate >= DROP_WITHDRAWALS) or (keeping_ninth and ninth_failures >= 6)
    if not refresh:
        if strategy is Strategy.DROP or (keeping_ninth and deliberate < KEEP_WITHDRAWALS):
            return Decision(Action.LOSE, remaining[0])
        if keeping_ninth:
            return Decision(Action.ATTACK, remaining[0])
        available = [i for i in remaining if failures[i] < 3]
        if available:
            return Decision(Action.ATTACK, available[0])
    if now < cooldown_until:
        return Decision(Action.WAIT, reason='five-minute refresh cooldown')
    return Decision(Action.REFRESH, reason='all targets exhausted or strategy complete')


STRATEGY_TEXT = {
    Strategy.OFF: '正常进攻：按格子顺序打，同一个对手失败 3 次就跳过',
    Strategy.KEEP: '保级：前 8 个正常打；打第 9 个之前先故意输 4 次，避免升级',
    Strategy.DROP: '降级：故意输（进入后立即退出）满 9 次后刷新对手',
}


class PersonalHandler(RaidHandler):
    board_areas = PERSONAL_AREAS
    attack_key = '个突_进攻'
    input_post_delay_ms = 100

    def __init__(self, spec, settings, cooldown=None):
        super().__init__(spec, settings)
        self.cooldown = cooldown or RefreshCooldown()

    def _new_run(self, tick):
        deadline = self.cooldown.read()
        return RaidRun(since=now(tick), cooldown_until=deadline)

    def _finish(self, run, reason):
        if reason == 'five-minute refresh cooldown':
            status = Status.COMPLETED if run.attacks or run.completed else Status.SKIPPED
            run.result = HandlerResult(status, reason, {'personal_renewal': 'cooldown', 'next_due': run.cooldown_until,
                                                        'completed': run.completed, 'target': self.settings.times})
        return super()._finish(run, reason)

    def _tick(self, tick):
        result = super()._tick(tick)
        run = self.last_run
        if result is YIELD and run.phase is Phase.BOARD:
            run.popup_poll_until = 0
            tick.expedite_next_tick()
        elif result is CONTINUE and now(tick) < run.popup_poll_until:
            tick.expedite_next_tick(POPUP_TICK_DELAY_MS)
        return result

    def _check_quota(self, tick, run):
        tickets = read_raid_count(tick, PersonalBoardReadUI.突破券数量)
        if ((tickets is not None and tickets[0] == 0)
                or tick.match(locator('personal_no_ticket_dialog', '突破无票'))):
            reason = '个人突破次数不足，突破券已用完，补充后可再次挑战'
            status = Status.COMPLETED if run.attacks or run.completed else Status.SKIPPED
            run.result = HandlerResult(status, reason, {'personal_renewal': 'no_tickets'})
            return self._finish(run, reason)
        return None

    def _board(self, tick, run):
        result = super()._board(tick, run)
        if run.phase is Phase.SELECT:
            tick.state['personal_selection_retry'] = InputGate(next_at=now(tick) + 3000)
            run.popup_poll_until = now(tick) + POPUP_POLL_WINDOW_MS
        return result

    def _select(self, tick, run):
        gate = tick.state.get('personal_selection_retry')
        if panel(tick) or any_hit(tick, '结算', ('settlements/个突达摩结算', 'settlements/个突加成结算')):
            if gate is not None:
                gate.previous = None
            return CONTINUE
        result = super()._select(tick, run)
        if run.phase is not Phase.SELECT:
            run.popup_poll_until = 0
            return result  # The opponent popup accepted the one attack for this selection.
        # Collect the preceding board frame before the retry cooldown expires.
        if gate is None or now(tick) < gate.next_at - 1000:
            return CONTINUE
        if not self.spec.on_page(tick) or not refresh_button(tick):
            gate.previous = None
            return CONTINUE
        cells, _ = self._read_board(tick)
        decision = self._decide(tick, run, cells)
        lock = self.spec.unlocked if run.intent is Action.LOSE else self.spec.locked
        lock_ok = (run.intent is not Action.LOSE and not self.settings.lock_team) or any_hit(tick, self.spec.group, lock)
        if (decision.action, decision.target) != (run.intent, run.target) or not lock_ok:
            run.target = None
            run.enter(Phase.BOARD, tick)
            return CONTINUE
        if gate.serial >= 2:
            run.reason = f'第 {run.target + 1} 格重选两次，仍未打开对手详情，未发起进攻'
            return CONTINUE
        area = self.board_areas[run.target]
        if gate.target(tick, (run.target, cells), area):
            run.popup_poll_until = now(tick) + POPUP_POLL_WINDOW_MS
            explain(tick, f'选中第 {run.target + 1} 格后仍是棋盘，重新选择对手', retry=gate.serial)
        return CONTINUE

    def _click_attack(self, tick, run):
        attack = tick.match(PERSONAL_ATTACK_BUTTONS[run.target])
        if not attack:
            return super()._click_attack(tick, run)
        if not attack.click(post_delay=self.input_post_delay_ms):
            raise RuntimeError('点击失败: 个人突破/个突_进攻')
        return True

    def _battle(self, tick, run):
        withdrawal = run.withdrawal
        result = super()._battle(tick, run)
        if run.withdrawal is not withdrawal:
            run.popup_poll_until = now(tick) + POPUP_POLL_WINDOW_MS
        return result

    def _decide(self, tick, run, cells):
        defeated = cells.count(Cell.DEFEATED)
        if run.previous_defeated >= 8 and defeated == 0:
            if not run.awaiting_empty_board:
                run.awaiting_empty_board = True
                return Decision(Action.WAIT, reason='等待第二帧确认九胜自动刷新')
            self._reset_board(run)
        run.awaiting_empty_board = False
        run.previous_defeated = defeated
        for index, cell in enumerate(cells):
            if cell is Cell.FAILED:
                run.failures[index] = max(1, run.failures[index])
        if run.strategy is None:
            run.strategy = self._board_strategy(tick)
            if self.settings.strategy != 'auto':
                explain(tick, f'策略（配置 strategy = {self.settings.strategy}）：{STRATEGY_TEXT[run.strategy]}')
        return personal(cells, run.failures, strategy=run.strategy,
                        deliberate=run.deliberate, ninth_failures=run.ninth_failures,
                        cooldown_until=run.cooldown_until, now=time.time())

    def _handle_board_action(self, tick, run):
        if click(tick, 'personal_board', '刷新'):
            gate = InputGate(next_at=now(tick) + REFRESH_RETRY_DELAY_MS)
            tick.state['personal_refresh_retry'] = (opponent_name_pixels(tick), gate)
            run.reason = '点击刷新后未出现确认弹窗'
            run.enter(Phase.REFRESH, tick)
        return CONTINUE

    def _advance(self, tick, run):
        if run.phase is Phase.RETRY_BATTLE:
            return self._retry_battle(tick, run)
        if run.phase is Phase.REFRESH:
            return self._refresh(tick, run)
        if run.phase is Phase.REFRESH_RETURN:
            return self._refresh_return(tick, run)
        return super()._advance(tick, run)

    def _can_retry_withdrawal(self, run):
        if (run.phase is not Phase.BATTLE or run.target is None or run.intent is not Action.LOSE
                or run.withdrawal is not Withdrawal.RESULT or run.completed >= self.settings.times
                or (self.settings.attack_limit and run.attacks >= self.settings.attack_limit)):
            return False
        if run.strategy is Strategy.DROP:
            return run.deliberate + 1 < DROP_WITHDRAWALS
        return (run.strategy is Strategy.KEEP and run.previous_defeated == 8 and run.ninth_failures < 6
                and run.deliberate + 1 < KEEP_WITHDRAWALS)

    def _handle_result_screen(self, tick, run):
        if self._can_retry_withdrawal(run):
            defeat = tick.match(locator('结算', 'settlements/' + DEFEAT))
            if defeat and tick.match(locator(RETRY_GROUP, RETRY_BUTTON)):
                if settlement_blocked(tick):
                    return True
                record_defeat(tick, DEFEAT, defeat)
                click(tick, RETRY_GROUP, RETRY_BUTTON, post_delay=self.input_post_delay_ms)
                run.deliberate += 1
                run.outcome = Outcome.NONE
                run.withdrawal = Withdrawal.RETURN
                run.retry_confirmation_sent = False
                run.retry_reminder_clicked = False
                run.retry_can_resend = True
                run.reason = f'第 {run.target + 1} 格已点击再次挑战，尚未确认入战'
                run.enter(Phase.RETRY_BATTLE, tick)
                run.popup_poll_until = now(tick) + POPUP_POLL_WINDOW_MS
                explain(tick, f'已确认第 {run.deliberate} 次主动退战，点击再次挑战第 {run.target + 1} 格',
                        target=run.target + 1, deliberate=run.deliberate)
                return True
        return super()._handle_result_screen(tick, run)

    def _retry_battle(self, tick, run):
        if settlement_blocked(tick):
            return CONTINUE
        unchecked = tick.match(locator(RETRY_GROUP, '不再提醒'))
        if ((unchecked or tick.match(locator(RETRY_GROUP, '个突_再次挑战确认')))
                and tick.match(locator(RETRY_GROUP, '确定按钮'))):
            if run.retry_confirmation_sent:
                return CONTINUE
            if unchecked and not run.retry_reminder_clicked:
                if not tick.click_area(RETRY_REMINDER_CHECKBOX, post_delay=self.input_post_delay_ms):
                    raise RuntimeError('点击失败: 个人突破/今日不再提示')
                run.retry_reminder_clicked = True
                run.popup_poll_until = now(tick) + POPUP_POLL_WINDOW_MS
                explain(tick, '再次挑战时点击「今日不再提示」')
                return CONTINUE
            click(tick, RETRY_GROUP, '确定按钮', post_delay=self.input_post_delay_ms)
            run.retry_confirmation_sent = True
            run.retry_can_resend = False
            run.popup_poll_until = 0
            run.enter(Phase.RETRY_BATTLE, tick)
            return CONTINUE
        defeat = tick.match(locator('结算', 'settlements/' + DEFEAT))
        button = tick.match(locator(RETRY_GROUP, RETRY_BUTTON))
        if defeat or button:
            response_ms = min(RETRY_RESPONSE_MS, self.settings.wait_timeout_ms / 2)
            if not defeat or now(tick) - run.since < response_ms:
                return CONTINUE
            if button and run.retry_can_resend:
                if not button.click(post_delay=self.input_post_delay_ms):
                    raise RuntimeError('点击失败: 个人突破/再次挑战')
                run.retry_can_resend = False
                run.enter(Phase.RETRY_BATTLE, tick)
                run.popup_poll_until = now(tick) + POPUP_POLL_WINDOW_MS
                explain(tick, f'第 {run.target + 1} 格仍在失败页，补点再次挑战文字', target=run.target + 1)
                return CONTINUE
            # This defeat was already counted when the first retry was sent.
            run.reason = f'第 {run.target + 1} 格再次挑战未响应，已点击关闭失败页，等待返回棋盘'
            run.enter(Phase.RESULT, tick)
            super()._handle_result_screen(tick, run)
            explain(tick, run.reason, level='WARNING', target=run.target + 1)
            return CONTINUE
        run.retry_can_resend = False
        if self.spec.on_page(tick):
            run.reason = ''
            run.enter(Phase.BOARD, tick)
            return round_boundary(run, self.spec)
        if self._battle_entered(tick):
            run.reason = ''
            return self._enter_battle(tick, run)
        return CONTINUE

    def _result(self, tick, run):
        # The retry can enter battle while the already-counted defeat is being dismissed.
        if run.outcome is Outcome.NONE and not self.spec.on_page(tick) and self._battle_entered(tick):
            run.reason = ''
            return self._enter_battle(tick, run)
        return super()._result(tick, run)

    def _board_strategy(self, tick):
        if self.settings.strategy != 'auto':
            return Strategy(self.settings.strategy)
        counts = {}

        def has_level(strategy):
            for level, preference in LEVEL_PRIORITY:
                if preference is strategy:
                    counts[level] = len(tick.match(locator('个人突破', f'jb{level}')).boxes)
                    if counts[level] >= LEVEL_MIN_COUNT:
                        return True
            return False

        # Normal-level badges affect the decision only when they take precedence over a drop.
        if not has_level(Strategy.KEEP) and has_level(Strategy.DROP):
            has_level(Strategy.OFF)
        counts = {level: counts[level] for level, _ in LEVEL_PRIORITY if level in counts}
        strategy = level_strategy(counts)
        seen = '、'.join(f'{level}级 {n} 个' for level, n in counts.items() if n) or '未识别到保级或降级等级'
        board = tick.state.get('personal_strategy_board', 0) + 1
        tick.state['personal_strategy_board'] = board
        explain(tick, f'第 {board} 盘对手等级 {seen}，策略 {strategy.value}',
                board=board, levels=counts, strategy=strategy.value)
        return strategy

    def _refresh(self, tick, run):
        # Write ahead of confirmation: a crash may impose extra waiting, never
        # permit a second refresh inside five minutes.
        if tick.match(locator('personal_refresh_dialog', '刷新确认')):
            run.cooldown_until = self.cooldown.start(time.time())
            click(tick, 'personal_refresh_dialog', '刷新确认')
            tick.state.pop('personal_refresh_retry', None)
            run.reason = '已点击刷新确认，等待棋盘返回'
            run.enter(Phase.REFRESH_RETURN, tick)
            return CONTINUE

        retry = tick.state.get('personal_refresh_retry')
        if retry is None:
            return CONTINUE
        opponents, gate = retry
        if opponents is None or gate.serial or now(tick) < gate.next_at:
            return CONTINUE
        if not self.spec.on_page(tick) or panel(tick) or opponent_name_pixels(tick) != opponents:
            gate.previous = None
        elif gate.click(tick, 'personal_board', '刷新', limit=1):
            run.reason = '重试刷新后未出现确认弹窗'
            explain(tick, '点击刷新后仍是原棋盘，重新点击刷新')
        return CONTINUE

    def _refresh_return(self, tick, run):
        if self.spec.on_page(tick) and not tick.match(locator('personal_refresh_dialog', '刷新确认')):
            self._reset_board(run)
            run.reason = ''
            run.enter(Phase.BOARD, tick)
        return CONTINUE

    def _reset_board(self, run):
        # Opponent levels can change after either kind of refresh. A configured strategy lasts the whole run.
        if self.settings.strategy == 'auto':
            run.strategy = None
        run.failures = [0] * 9
        run.deliberate = 0
        run.ninth_failures = 0
        run.previous_defeated = 0
        run.awaiting_empty_board = False
