"""Weekly ten-floor True Orochi, with account-scoped reservations before the first challenge."""
from dataclasses import dataclass, field
from datetime import timedelta
import re

from ..navigation import Scene
from ..persistence import Journal
from ..steps import Outcome, now, settlement
from ..telemetry import game_day
from ..ui import locator
from .advanced_battle import AdvancedHandler, AdvancedRun
from .common import Status


TITLES = ('真·八岐大蛇', '真八岐大蛇', '大蛇之怒')
FLOORS = ('一', '二', '三', '四', '五', '六', '七', '八', '九', '十')
FINANCIAL_FLOORS = str.maketrans('壹贰叁肆伍陆柒捌玖拾', ''.join(FLOORS))


def floor_number(rows):
    values = set()
    for text, _ in rows:
        match = re.fullmatch(r'第?(10|[1-9一二三四五六七八九十])层', text.translate(FINANCIAL_FLOORS))
        if match:
            label = match[1]
            values.add(int(label) if label.isdigit() else FLOORS.index(label) + 1)
    return values.pop() if len(values) == 1 else None


class WeeklyAttempts:
    def __init__(self):
        self.journal = Journal('true_orochi')
        today = game_day()
        self.week = (today - timedelta(days=today.weekday())).isoformat()

    def read(self):
        value = self.journal.read()
        if not value:
            return 0, 0
        used, floor = value.get('used'), value.get('active_floor')
        if (not isinstance(value.get('week'), str) or type(used) is not int or not 0 <= used <= 2
                or type(floor) is not int or not 0 <= floor <= 10 or floor and not used):
            raise ValueError('真蛇周记录无效，请核对后继续')
        return (used, floor) if value['week'] == self.week else (0, 0)

    def save(self, used, floor):
        self.journal.write({'week': self.week, 'used': used, 'active_floor': floor})


@dataclass
class OrochiRun(AdvancedRun):
    floor: int = 0
    started_floor: int = 0
    locked_floor: int = 0
    marked_floor: int = 0
    roster_ready: bool = False
    roster_confirmed: set = field(default_factory=set)
    roster_swipes: int = 0
    next_scroll: float = 0
    reserved: bool = False
    last_result: bool = False
    mode_selected: bool = False
    roster_search: str = ''
    visible_count: int | None = None
    ledger: WeeklyAttempts | None = None
    recorded: tuple | None = None


class TrueOrochiHandler(AdvancedHandler):
    exit_titles = TITLES + ('通关奖励', '挑战失败')
    screen = 'true_orochi'
    run_type = OrochiRun

    def roster(self, board, run, names):
        rows = board.rows('已选式神')
        visible = {text for text, _ in rows if text in names}
        counts = {int(m[1]) for text,_ in rows if (m := re.fullmatch(r'(?:已选(?:择|式神)?|出战(?:式神)?)[：:]?(10|[0-9])[/／]10', text))}
        if len(counts) > 1:
            return True
        count = next(iter(counts), None)
        if count is not None and run.visible_count is not None and count < run.visible_count:
            run.roster_confirmed.clear()
        if count is not None:
            run.visible_count = count
        run.roster_confirmed.update(visible)
        missing = next((name for name in names if name not in run.roster_confirmed), None)
        if missing:
            if missing != run.roster_search:
                run.roster_swipes = 0
                run.roster_search = missing
            if board.find('待选式神', missing):
                if board.press(run, '待选式神', missing, limit=2):
                    run.next_scroll = now(board.tick) + 2400
            elif now(board.tick) >= run.next_scroll:
                if run.roster_swipes >= 12:
                    raise RuntimeError('预设大名单未确认式神 ' + missing)
                top, bottom = ((485, 205) if run.roster_swipes < 6 else (205, 485))
                board.tick.swipe([(355, top), (355, bottom)], duration=550)
                run.roster_swipes += 1
                run.next_scroll = now(board.tick) + 1400
        elif (set(names) <= visible or count == len(names)) and board.press(run, '操作', '确认大名单', '保存大名单'):
            run.roster_ready = True
        return True

    def advance(self, board, run):
        tick = board.tick
        if run.ledger is None:
            run.ledger = WeeklyAttempts()
            run.recorded = run.ledger.read()
        ledger = run.ledger
        used, held = run.recorded
        title = bool(board.find('标题', *TITLES))
        floor = floor_number(board.rows('楼层')) if title else None
        if run.active and board.find('标题', '挑战失败'):
            ledger.save(used, 0)
            run.recorded = (used, 0)
            return run.finish('真蛇挑战失败', Status.FAILED)
        if run.active and run.floor == 10 and board.find('标题', '通关奖励', '大蛇之怒通关'):
            if board.press(run, '操作', '领取奖励', '领取'):
                run.last_result = True
                run.change('RETURN', tick)
            return
        if (run.active and run.last_result and ((title and floor in (None, 1))
                or (self.navigator and self.navigator.detect(tick) is Scene.EXPLORE))):
            ledger.save(used, 0)
            run.recorded = (used, 0)
            run.completed += 1
            if run.completed >= self.settings.times or used >= 2:
                return run.finish('已确认真蛇十层通关')
            run.active = run.reserved = run.last_result = run.roster_ready = run.mode_selected = False
            run.roster_confirmed.clear()
            run.visible_count = None
            run.roster_swipes = 0
            run.floor = run.started_floor = run.locked_floor = run.marked_floor = 0
            run.change('ENTRY', tick)
            return
        combat = (run.active or held) and tick.match(locator('battle', '准备_检测在战斗场景'))
        if held and not run.active and combat:
            run.active = run.reserved = True
            run.floor = run.started_floor = held
        if combat and run.active:
            # A chained floor can start directly in battle without another challenge submission.
            shown = floor_number(board.rows('楼层'))
            if shown and shown == run.floor + 1:
                run.floor = run.started_floor = shown
                ledger.save(used, shown)
                run.recorded = (used, shown)
        if run.active and (not title or combat):
            outcome = settlement(tick, run.gate, success=('通用达摩奖励', '通关时间结算'))
            if outcome is Outcome.FAILURE:
                ledger.save(used, 0)
                return run.finish('真蛇战斗失败', Status.FAILED)
            if outcome in (Outcome.INTERMEDIATE, Outcome.SUCCESS):
                if run.floor == 10 and outcome is Outcome.SUCCESS:
                    run.last_result = True
                return
            if self.preparing(tick, run):
                return
            if combat:
                run.change('BATTLE', tick)
                if self.settings.mark_boss and run.marked_floor != run.floor:
                    if board.press(run, '敌方', *TITLES):
                        run.marked_floor = run.floor
                return
        if not run.reserved and used >= 2 and not (held and floor and floor >= held > 0):
            return run.finish('本周两次真蛇挑战已用完', Status.SKIPPED)
        names = self.settings.duo_roster if self.settings.mode == 'duo' else self.settings.solo_roster
        if names and board.find('标题', '预设大名单', '式神大名单'):
            self.roster(board, run, names)
            return
        if not title:
            if self.navigator and self.navigator.detect(tick) is Scene.EXPLORE:
                board.press(run, '入口列表', *TITLES)
            elif not run.active:
                self.route(tick, Scene.EXPLORE)
            return
        if names and not run.roster_ready:
            board.press(run, '操作', '预设大名单', '式神大名单')
            return
        if not run.mode_selected:
            mode = '双人挑战' if self.settings.mode == 'duo' else '单人挑战'
            if board.find('操作', mode):
                if board.press(run, '操作', mode):
                    run.mode_selected = True
                return
            if self.settings.mode == 'duo' and not board.find('标题', '双人', '2/2'):
                return
        if self.settings.mode == 'duo' and not board.find('标题', '2/2', '队伍2/2', '双人已就绪'):
            return
        if not floor or floor == run.started_floor or (run.floor and floor not in (run.floor, run.floor + 1)):
            return
        if not run.reserved and held:
            if floor <= held:
                return run.finish('上次提交的真蛇挑战尚未确认，请核对当前次数和楼层', Status.SKIPPED)
            run.reserved = True
        if floor != run.floor:
            run.floor = floor
            run.change('FLOOR_' + str(floor), tick)
        if self.settings.lock_team and run.locked_floor != floor:
            if board.find('操作', '已锁定', '阵容已锁定') or tick.match(locator('单人挑战', '单人副本上锁')):
                run.locked_floor = floor
            else:
                if board.find('操作', '未锁定', '锁定阵容'):
                    board.press(run, '操作', '未锁定', '锁定阵容')
                else:
                    run.gate.click(tick, '单人挑战', '单人副本解锁')
                return
        def reserve():
            current, recorded_floor = ledger.read()
            if not run.reserved:
                if current >= 2 or recorded_floor:
                    raise RuntimeError('本周真蛇次数或上次提交状态已变化')
                current += 1
            ledger.save(current, floor)
            run.recorded = (current, floor)
            run.reserved = True
        if board.press(run, '操作', '挑战', '开始挑战', '下一层', before_click=reserve):
            run.active = True
            run.started_floor = floor
            run.change('BATTLE', tick)
