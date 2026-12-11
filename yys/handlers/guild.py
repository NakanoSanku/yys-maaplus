"""寮突的选敌和翻页策略。"""
from dataclasses import dataclass
from datetime import datetime, timedelta
import re

from maaplus import CONTINUE

from ..decisions import GUILD_TZ, guild_evening, next_guild_noon
from ..logic import explain
from ..steps import InputGate, now
from ..presets import panel
from ..ui import any_hit, locator, namespace
from ..ui.screens.raid.guild_board import RECOVERY_DISMISS, RECOVERY_INFO, RECOVERY_POPUP
from ..ui.screens.raid.raid_target_dialog import guild_solo_attack
from .common import HandlerResult, Status
from .raid import Action, Cell, Decision, Phase, RaidHandler, RaidRun, read_guild_board, read_raid_count


GUILD_ALREADY_BEATEN = 'guild target already defeated'


def guild(cells, *, attempts=True, selected=True):
    if any(not isinstance(cell, Cell) for cell in cells):
        raise ValueError('Explicit cell enums required')
    if not selected:
        return Decision(Action.STOP, reason='no guild selected')
    if not attempts:
        return Decision(Action.STOP, reason='no guild attempts')
    if not cells:
        return Decision(Action.WAIT, reason='未确认寮突棋盘上的完整对手卡片')
    for index, cell in enumerate(cells):
        if cell is Cell.AVAILABLE:
            return Decision(Action.ATTACK, index)
    if Cell.UNKNOWN in cells:
        return Decision(Action.WAIT, reason='部分寮突对手卡片识别不完整，未确认可进攻对手')
    return Decision(Action.SCROLL)


def recovery_reading(tick):
    hit = tick.match(locator('guild_board', '下一次数恢复'))
    text = hit.text if hit else ''
    if match := re.fullmatch(r'下一次数恢复\s*(\d{2})[:：]([0-5]\d)[:：]([0-5]\d)', text or ''):
        hours, minutes, seconds = map(int, match.groups())
        remaining = hours * 3600 + minutes * 60 + seconds
        if 0 < remaining <= 3600:
            return remaining, text
    return None


@dataclass
class RecoveryObservation:
    since: float
    opened: bool = False
    dismissed_target: bool = False
    previous: tuple[int, str] | None = None


@dataclass
class GuildRun(RaidRun):
    progress_target: int | None = None


class GuildHandler(RaidHandler):
    attack_key = '进攻'
    automatic = False

    def __init__(self, spec, settings, *, clock=None):
        super().__init__(spec, settings)
        self.clock = clock or (lambda: datetime.now(GUILD_TZ))

    def _tick(self, tick):
        if tick.state.get('recovered_to_home') or 'network_resumed_from' in tick.state:
            tick.state.pop('guild_scroll', None)
            if (run := tick.state.get('battle')) is not None and tick.state.get('recovered_to_home'):
                run.scrolls = 0
        return super()._tick(tick)

    def _result(self, tick, run):
        result = super()._result(tick, run)
        if run.phase is Phase.BOARD:
            run.scrolls = 0
            tick.state.pop('guild_scroll', None)
        return result

    def _enter_battle(self, tick, run):
        result = super()._enter_battle(tick, run)
        if (run.phase is Phase.ENTER_BATTLE and now(tick) - run.since >= 3500
                and self.spec.on_page(tick) and not panel(tick)
                and not tick.match(locator(self.spec.group, self.attack_key))):
            cells, _ = self._read_board(tick)
            if (run.target is not None and run.target < len(cells)
                    and cells[run.target] in (Cell.DEFEATED, Cell.FAILED, Cell.UNAVAILABLE)):
                explain(tick, f'寮突第 {run.target + 1} 格已被击破或不可进攻，重新选敌', target=run.target + 1)
                run.target = None
                run.reason = ''
                run.enter(Phase.BOARD, tick)
        return result

    def _new_run(self, tick):
        current = self.clock()
        target = None if self.automatic and current >= guild_evening(current) else self.settings.times
        return GuildRun(since=now(tick), progress_target=target)

    def _limit_reason(self, run):
        current = self.clock()
        if self.automatic and current >= guild_evening(current):
            run.progress_target = None
            return ''
        run.progress_target = self.settings.times
        return super()._limit_reason(run)

    def _board(self, tick, run):
        if (self.spec.on_page(tick) and not tick.match(locator(self.spec.group, self.attack_key))
                and not panel(tick)):
            # 「已攻破」 is stamped once the breakthrough progress passes the game's threshold
            # (seen at 90.62%); undefeated cards stay attackable. The board scan decides,
            # and only an exhausted scan under this stamp ends the run (_handle_board_action).
            if tick.match(locator('guild_select', '选择阴阳寮')):
                return self._finish_with_schedule(tick, run, 'no guild selected',
                                                  'no_targets', next_guild_noon(self.clock()))
        result = super()._board(tick, run)
        if run.phase is Phase.SELECT:
            tick.state['guild_selection_retry'] = InputGate(next_at=now(tick) + 3000)
        return result

    def _finish_with_schedule(self, tick, run, reason, renewal_reason, due, *, readings=()):
        details = {'guild_renewal': renewal_reason, 'next_due': due.timestamp()}
        if readings:
            details['readings'] = list(readings)
        status = Status.COMPLETED if run.attacks or run.completed else Status.SKIPPED
        if status is Status.COMPLETED:
            details['goal_met'] = True
        run.result = HandlerResult(status, reason, details)
        explain(tick, f'寮突可在 {due:%m-%d %H:%M:%S} 后再次检查', reason=reason, **details)
        return super()._finish(run, reason)

    def _finish(self, run, reason):
        current = self.clock()
        evening = guild_evening(current)
        if self.automatic and current < evening:
            run.result = HandlerResult(Status.COMPLETED, reason, {
                'guild_renewal': 'evening', 'next_due': evening.timestamp(),
            })
        return super()._finish(run, reason)

    def _check_quota(self, tick, run):
        quota = read_raid_count(tick, locator('guild_board', '击败次数'))
        if quota is not None:
            if quota[0] == 0:
                return self._recover(tick, run)
            tick.state.pop('guild_recovery', None)
        elif 'guild_recovery' in tick.state or tick.match(locator('guild_board', '击败无次数')):
            return self._recover(tick, run)
        return None

    def _recover(self, tick, run):
        age = now(tick)
        observation = tick.state.setdefault('guild_recovery', RecoveryObservation(age))
        reading = recovery_reading(tick)
        previous, observation.previous = observation.previous, reading
        confirmed = reading and previous and 0 <= previous[0] - reading[0] <= 3
        expired = age - observation.since >= min(5000, self.settings.wait_timeout_ms / 2)
        popup = tick.match(locator(*RECOVERY_POPUP))
        if confirmed or expired:
            if popup:
                tick.click_area(RECOVERY_DISMISS)
            if confirmed:
                return self._finish_recovery(tick, run, reading[0] + 1, 'cooldown', (previous[1], reading[1]))
            return self._finish_recovery(tick, run, 300, 'cooldown_unread')
        if not reading and not observation.opened and not popup:
            if tick.match(locator(self.spec.group, self.attack_key)):
                if not observation.dismissed_target:
                    observation.dismissed_target = True
                    tick.click_area(RECOVERY_DISMISS)
            elif tick.match(locator('guild_board', '击败次数说明')):
                observation.opened = True
                tick.click_area(RECOVERY_INFO)
        return CONTINUE

    def _finish_recovery(self, tick, run, delay, renewal_reason, readings=()):
        current = self.clock()
        recovery = due = current + timedelta(seconds=delay)
        evening = guild_evening(current)
        if current < evening < due:
            due = evening
        reason = (f'寮突挑战次数不足，下一次约在 {recovery:%m-%d %H:%M:%S} 恢复' if readings
                  else f'寮突挑战次数不足，恢复倒计时未确认，{due:%m-%d %H:%M:%S} 后可重新检查')
        return self._finish_with_schedule(tick, run, reason, renewal_reason, due, readings=readings)

    def _select(self, tick, run):
        result = super()._select(tick, run)
        if run.phase is not Phase.SELECT:
            tick.state.pop('guild_selection_retry', None)
            return result
        gate = tick.state.get('guild_selection_retry')
        if gate is None or now(tick) < gate.next_at - 1000:
            return CONTINUE
        if (not self.spec.on_page(tick) or panel(tick)
                or tick.match(locator(self.spec.group, self.attack_key))):
            gate.previous = None
            return CONTINUE
        cells, areas = self._read_board(tick)
        decision = self._decide(tick, run, cells)
        lock_ok = (not self.settings.lock_team) or any_hit(tick, self.spec.group, self.spec.locked)
        if decision.action is Action.WAIT:
            gate.previous = None
        elif (decision.action, decision.target) != (Action.ATTACK, run.target) or not lock_ok:
            run.target = None
            run.enter(Phase.BOARD, tick)
        elif gate.serial >= 2:
            run.reason = f'第 {run.target + 1} 格重选两次，仍未打开对手详情，未发起进攻'
        elif gate.target(tick, (run.target, cells), areas[run.target], limit=2):
            explain(tick, f'选中第 {run.target + 1} 格后仍是寮突棋盘，重新选择对手', retry=gate.serial)
        return CONTINUE

    def _read_board(self, tick):
        board = read_guild_board(tick)
        if 'guild_scroll' in tick.state:
            previous, since = tick.state['guild_scroll']
            if board != previous:
                tick.state['guild_scroll'] = (board, now(tick))
                return (), ()
            if not board[0] or now(tick) - since < 500:
                return (), ()
            del tick.state['guild_scroll']
        return board

    def _decide(self, tick, run, cells):
        return guild(cells)

    def _handle_board_action(self, tick, run):
        limit = self.settings.max_scrolls
        if run.scrolls >= limit:
            current = self.clock()
            if tick.match(locator('guild_board', '已攻破')):
                return self._finish_with_schedule(tick, run, GUILD_ALREADY_BEATEN,
                                                  'no_targets', next_guild_noon(current))
            reason = f'已达到 {limit} 次寮突破翻页上限' if limit else '已检查当前寮突破棋盘'
            if self.automatic and current >= guild_evening(current):
                return self._finish_with_schedule(tick, run, reason, 'scan_limit', next_guild_noon(current))
            return self._finish(run, reason)
        # Leave an overlap so a row clipped at the bottom is seen whole on the next scan.
        tick.swipe([(564, 520), (576, 280)], duration=1000)
        tick.state['guild_scroll'] = (None, now(tick))
        run.scrolls += 1
        return CONTINUE

    def _click_attack(self, tick, run):
        attack = guild_solo_attack(tick, run.target % 2, locator(self.spec.group, self.attack_key))
        if not attack:
            run.reason = '未确认所选列对手的单人进攻按钮'
            return False
        area = getattr(namespace(self.spec.group), 'CLICK_AREAS', {}).get(self.attack_key)
        ok = tick.click_area(area) if area else attack.click()
        if not ok:
            raise RuntimeError('点击失败: 寮突/进攻')
        return True
