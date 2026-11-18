"""寮突的选敌和翻页策略。"""
from maaplus import CONTINUE

from ..ui import locator
from ..steps import now
from .raid import Action, Cell, Decision, RaidHandler, read_guild_board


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
        if run.scrolls >= 4:
            return self._finish(run, 'four guild viewports exhausted')
        # Leave an overlap so a row clipped at the bottom is seen whole on the next scan.
        tick.swipe([(564, 520), (576, 280)], duration=1000)
        tick.state['guild_scroll'] = (None, now(tick))
        run.scrolls += 1
        return CONTINUE
