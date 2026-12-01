"""寮突的选敌和翻页策略。"""
from maaplus import CONTINUE

from ..logic import explain
from ..steps import InputGate, now, panel
from ..ui import any_hit, locator, namespace
from ..ui.screens.raid.raid_target_dialog import guild_solo_attack
from .raid import Action, Cell, Decision, Phase, RaidHandler, read_guild_board


def guild(cells, *, attempts=True, selected=True):
    if any(not isinstance(cell, Cell) for cell in cells):
        raise ValueError('Explicit cell enums required')
    if not selected:
        return Decision(Action.STOP, reason='no guild selected')
    if not attempts:
        return Decision(Action.STOP, reason='no guild attempts')
    if not cells or Cell.UNKNOWN in cells:
        return Decision(Action.WAIT, reason='incomplete guild viewport')
    # Legacy scans in row order: a defeated target stops this pass; failed rows
    # are skipped immediately, unlike personal retries. No personal refresh.
    for index, cell in enumerate(cells):
        if cell is Cell.FAILED:
            continue
        if cell is Cell.DEFEATED:
            return Decision(Action.STOP, reason='guild target already defeated')
        return Decision(Action.ATTACK, index)
    return Decision(Action.SCROLL)


class GuildHandler(RaidHandler):
    attack_key = '进攻'

    def _board(self, tick, run):
        result = super()._board(tick, run)
        if run.phase is Phase.SELECT:
            tick.state['guild_selection_retry'] = InputGate(next_at=now(tick) + 3000)
        return result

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
        if decision.action is Action.WAIT:
            gate.previous = None
        elif ((decision.action, decision.target) != (Action.ATTACK, run.target)
                or not any_hit(tick, self.spec.group, self.spec.locked)):
            run.target = None
            run.enter(Phase.BOARD, tick)
        elif gate.serial >= 2:
            run.reason = f'第 {run.target + 1} 格重选两次，仍未打开对手详情，未发起进攻'
        elif gate.target(tick, (run.target, cells), areas[run.target], limit=2):
            explain(tick, f'选中第 {run.target + 1} 格后仍是寮突棋盘，重新选择对手', retry=gate.serial)
        return CONTINUE

    def _read_board(self, tick):
        if tick.match(locator('guild_select', '选择阴阳寮')) or tick.match(locator('guild_board', '击败无次数')):
            return (), ()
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
        return guild(cells, attempts=not tick.match(locator('guild_board', '击败无次数')),
                     selected=not tick.match(locator('guild_select', '选择阴阳寮')))

    def _handle_board_action(self, tick, run):
        limit = self.settings.max_scrolls
        if run.scrolls >= limit:
            return self._finish(run, f'已达到 {limit} 次寮突破翻页上限' if limit else '已检查当前寮突破棋盘')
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
        area = namespace(self.spec.group).CLICK_AREAS.get(self.attack_key)
        ok = tick.click_area(area) if area else attack.click()
        if not ok:
            raise RuntimeError('点击失败: 寮突/进攻')
        return True
