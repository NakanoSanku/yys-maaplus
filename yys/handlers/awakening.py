"""确认觉醒副本的麒麟种类和层数。"""
from dataclasses import dataclass

from maaplus import CONTINUE

from ..decisions import steady_box
from ..dungeon_choices import AWAKENING_CURRENT_FLOOR
from ..logic import explain
from ..steps import challenge_row_selected, ocr_rows, only_selected, select_challenge_tab, stable_row, unique_text_row, wait_for
from ..ui import GROUPS
from ..ui.screens.awakening.awakening_challenge import AwakeningChallengeUI, KIRIN_TABS
from .battle import BattleHandler, BattleRun, Phase


FLOORS = tuple(f'{number}层' for number in '壹贰叁肆伍陆柒捌玖拾')
KIRIN_MARKERS = {kirin: getattr(AwakeningChallengeUI, kirin + '已选') for kirin in KIRIN_TABS}


def floor_box(tick, label):
    return unique_text_row(ocr_rows(tick.match(AwakeningChallengeUI.层数列表)), label)


def selected_floor(tick, label):
    return challenge_row_selected(tick, floor_box(tick, label), AwakeningChallengeUI.选中层数色带)


def read_selected_floor(tick):
    marker = AwakeningChallengeUI.选中层数色带
    if not tick.match(marker).box:
        return None
    rows = ocr_rows(tick.match(AwakeningChallengeUI.层数列表))
    selected = [label for label, row in rows if label in FLOORS and challenge_row_selected(tick, row, marker)]
    if len(selected) == 1 and unique_text_row(rows, selected[0]) is not None:
        return FLOORS.index(selected[0]) + 1
    return None


def kirin_selected(tick, kirin):
    return only_selected(tick, KIRIN_MARKERS, kirin)


def scroll_floors(tick, *, toward_top):
    data = GROUPS['觉醒副本'].DATA
    swipe = data['层数列表下拉' if toward_top else '层数列表上拉']
    if not tick.swipe([tuple(swipe[:2]), tuple(swipe[2:4])], duration=swipe[4]):
        raise RuntimeError('觉醒层数列表滑动失败')


def _visible_floor_edge(tick):
    rows = ocr_rows(tick.match(AwakeningChallengeUI.层数列表))
    first = unique_text_row(rows, FLOORS[0])
    last = unique_text_row(rows, FLOORS[-1])
    if first and not last and unique_text_row(rows, FLOORS[1]):
        return False, first
    if last and not first and unique_text_row(rows, FLOORS[-2]):
        return True, last
    return None


def confirm_current_floor(session, active_tab, kirin):
    marker = AwakeningChallengeUI.选中层数色带
    previous_floor = None
    previous_edge = None
    toward_top_first = None

    def observe(tick, *, seek_edge=False):
        nonlocal previous_floor, previous_edge, toward_top_first
        if not active_tab(tick):
            previous_floor = previous_edge = None
            return False
        if tick.match(marker):
            previous_edge = None
            floor = read_selected_floor(tick)
            confirmed = floor is not None and floor == previous_floor
            previous_floor = floor
            return confirmed
        previous_floor = None
        if not seek_edge:
            return False
        edge = _visible_floor_edge(tick)
        if edge and previous_edge and edge[0] == previous_edge[0] and steady_box((previous_edge[1],), (edge[1],)):
            toward_top_first = edge[0]
            return True
        previous_edge = edge
        return False

    if (yield from wait_for(session, lambda tick: observe(tick, seek_edge=True), 4_000)) and previous_floor is not None:
        return previous_floor
    # The selected row can scroll out of view without changing the game's selection.
    if active_tab(session.tick) and not session.tick.match(marker):
        if toward_top_first is None:
            toward_top_first = floor_box(session.tick, FLOORS[0]) is None
        for toward_top in (toward_top_first, not toward_top_first):
            if not active_tab(session.tick) or session.tick.match(marker):
                break
            previous_floor = None
            scroll_floors(session.tick, toward_top=toward_top)
            yield CONTINUE
            if (yield from wait_for(session, observe, 4_000)):
                return previous_floor
    raise TimeoutError(f'未确认「{kirin}」当前选中的层数')


def wait_for_scrolled_floor(session, read_row, label):
    if not (yield from wait_for(session, read_row, 1000)) and read_row(session.tick) is None:
        return False
    # Start stabilizing on the first frame where the row is visible.
    if (yield from stable_row(session, read_row, 2500)) is None:
        raise TimeoutError(f'觉醒列表「{label}」位置未稳定')
    return True


@dataclass
class AwakeningRun(BattleRun):
    current_floor: int | None = None


class AwakeningHandler(BattleHandler):
    run_type = AwakeningRun

    def _start(self, tick, run):
        if not tick.match(AwakeningChallengeUI.觉醒挑战界面):
            return CONTINUE
        kirin = self.settings.kirin
        difficulty = self.settings.difficulty or run.current_floor
        if difficulty is None:
            run.enter(Phase.CONFIGURE, tick)
            return CONTINUE
        label = FLOORS[difficulty - 1]
        if not kirin_selected(tick, kirin) or not selected_floor(tick, label):
            return self._retry_challenge_selection(tick, run, f'{kirin} · {difficulty} 层',
                                                   kirin=kirin, difficulty=difficulty)
        outcome = super()._start(tick, run, kirin=kirin, difficulty=difficulty)
        if run.phase is Phase.STARTING and not run.completed:
            explain(tick, f'已确认「{kirin} · {difficulty} 层」', kirin=kirin, difficulty=difficulty)
        return outcome

    def configure_challenge(self, session):
        settings = self.settings
        page = AwakeningChallengeUI.觉醒挑战界面
        kirin = settings.kirin

        def active_tab(tick):
            return bool(tick.match(page)) and kirin_selected(tick, kirin)

        yield from select_challenge_tab(session, lambda tick: tick.match(page), lambda tick: kirin_selected(tick, kirin),
                                        KIRIN_TABS[kirin], kirin, page_timeout=settings.wait_timeout_ms)
        difficulty = settings.difficulty
        if difficulty == AWAKENING_CURRENT_FLOOR:
            run = session.tick.state['battle']
            if run.current_floor is None:
                run.current_floor = yield from confirm_current_floor(session, active_tab, kirin)
                return
            difficulty = run.current_floor

        label = FLOORS[difficulty - 1]

        def read_floor(tick):
            return floor_box(tick, label) if active_tab(tick) else None

        def floor_is_selected(tick):
            return challenge_row_selected(tick, read_floor(tick), AwakeningChallengeUI.选中层数色带)

        if floor_is_selected(session.tick):
            return
        if read_floor(session.tick) is None:
            for attempt in range(2):
                if not active_tab(session.tick):
                    raise RuntimeError(f'滑动前未确认觉醒「{kirin}」选中')
                rows = ocr_rows(session.tick.match(AwakeningChallengeUI.层数列表))
                visible = sorted(FLOORS.index(text) + 1 for text, _ in rows if text in FLOORS)
                if visible:
                    toward_top = difficulty < visible[len(visible) // 2]
                else:
                    # Probe in both directions when OCR has no usable floor numbers.
                    toward_top = attempt == 0
                scroll_floors(session.tick, toward_top=toward_top)
                yield CONTINUE
                if (yield from wait_for_scrolled_floor(session, read_floor, label)):
                    break
        for _ in range(2):
            row = read_floor(session.tick)
            if row is None:
                raise RuntimeError(f'觉醒「{kirin}」列表未确认「{label}」')
            if challenge_row_selected(session.tick, row, AwakeningChallengeUI.选中层数色带):
                return
            if not session.tick.click_area(row):
                raise RuntimeError(f'觉醒「{label}」点击失败')
            yield CONTINUE
            if (yield from wait_for(session, floor_is_selected, 2500)):
                return
        raise TimeoutError(f'觉醒「{label}」未出现选中标记')
