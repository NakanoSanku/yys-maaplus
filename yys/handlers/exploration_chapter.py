"""探索章节定位、难度选择与章节地图进出。"""

from dataclasses import dataclass
from enum import Enum, auto
import re

from maaplus import NavigationState

from .. import decisions as search
from ..dungeon_choices import EXPLORATION_CHAPTER_TITLES, EXPLORATION_DIFFICULTIES, EXPLORATION_GAME_DIFFICULTY
from ..navigation import Scene, detect_scene_among
from ..steps import now
from ..ui import any_hit, click, locator
from ..ui.screens.courtyard.explore import ExploreUI, amount_after_wallet_icon
from ..ui.screens.exploration.explore_chapter import ExploreChapterUI


CHAPTER_NUMBERS = {title: number for number, title in enumerate(EXPLORATION_CHAPTER_TITLES, 1)}
CHAPTER_LOAD_MS = 5000
DIFFICULTY_SWITCH_MS = 1500
DIFFICULTY_TABS = {'normal': '普通页签', 'hard': '困难页签'}


def chapter_number(text):
    return CHAPTER_NUMBERS.get((text or '').strip().rstrip('!！'))


class ChapterPhase(Enum):
    LOCATE = auto()
    DIFFICULTY = auto()
    LOADING = auto()


@dataclass
class ChapterNavigation:
    request: tuple[int, str]
    phase: ChapterPhase = ChapterPhase.LOCATE
    difficulty_input: tuple[float, int] | None = None
    entry_input: tuple[float, int] | None = None
    observed_difficulty: str | None = None

    def reset(self):
        self.phase = ChapterPhase.LOCATE
        self.difficulty_input = self.entry_input = None
        self.observed_difficulty = None


class ChapterEntry:
    def __init__(self, chapter):
        self.chapter = chapter

    def __call__(self, tick):
        if click(tick, 'explore', '玩法界面'):
            return True
        route = tick.state.get('exploration_chapter_navigation')
        chapter = route.request[0] if route else self.chapter
        result = tick.match(locator('explore', '主线章节列表'))
        rows = list(zip(result.texts, result.boxes))
        if not rows and result.text and result.box:
            rows = [(result.text, result.box)]
        observed = [(number, box) for text, box in rows if (number := chapter_number(text)) is not None]
        if not observed:
            return click(tick, 'explore_chapter', '探索章节展开')
        swipes = tick.state.get('exploration_chapter_swipes', 0)
        targets = [box for number, box in observed if number == chapter]
        if len(targets) == 1:
            target = targets[0]
            previous = tick.state.get('exploration_chapter_row')
            if swipes or previous is not None:
                tick.state['exploration_chapter_row'] = target
                if search.steady_box((previous,) if previous else (), (target,)) is None:
                    return False
            tick.state.pop('exploration_chapter_swipes', None)
            return tick.click_area(target)
        tick.state.pop('exploration_chapter_row', None)
        lower = min(number for number, _ in observed)
        upper = max(number for number, _ in observed)
        if lower <= chapter <= upper:
            # Wait for an unambiguous row when the desired chapter is in view.
            return False

        if swipes >= 12:
            raise RuntimeError(f'探索列表未找到第{chapter}章，请检查解锁进度')
        earlier = chapter < lower
        distance = lower - chapter if earlier else chapter - upper
        if distance >= 8 or chapter in (1, len(EXPLORATION_CHAPTER_TITLES)):
            # Long on-panel drags can end outside the list after the pointer is captured.
            start, end = (219, 630) if earlier else (530, 119)
            duration = 135
        else:
            top, bottom = 294, 294 + min(225, 64 + 41 * distance)
            start, end = (top, bottom) if earlier else (bottom, top)
            duration = 410
        points = [(1168, start), (1168, end)]
        if not tick.swipe(points, duration=duration):
            raise RuntimeError('探索章节列表滑动失败')
        tick.state['exploration_chapter_swipes'] = swipes + 1
        return True


def chapter_difficulty(tick):
    normal = bool(tick.match(ExploreChapterUI.普通已选中))
    hard = bool(tick.match(ExploreChapterUI.困难已选中))
    if normal != hard:
        return 'normal' if normal else 'hard'
    return None


def switch_chapter_difficulty(tick, route):
    chapter, difficulty = route.request
    attempts = 0
    if route.difficulty_input is not None:
        since, attempts = route.difficulty_input
        if now(tick) - since < DIFFICULTY_SWITCH_MS:
            return False
        if attempts >= 2:
            raise TimeoutError(f'探索第{chapter}章未确认切换到{EXPLORATION_DIFFICULTIES[difficulty]}，请检查解锁状态')
    if not click(tick, 'explore_chapter', DIFFICULTY_TABS[difficulty]):
        return False
    route.difficulty_input = (now(tick), attempts + 1)
    return True


def start_exploration_chapter(tick):
    tick.state.pop('exploration_chapter_row', None)
    route = tick.state.get('exploration_chapter_navigation')
    if route is None:
        return click(tick, '探索', '探索按钮')
    chapter, difficulty = route.request
    visible = chapter_number(tick.match(ExploreChapterUI.章节标题).text)
    if visible is None:
        return False
    if visible != chapter:
        route.reset()
        return click(tick, '探索', '探索退出按钮')
    attempts = 0
    if route.entry_input is not None:
        since, attempts = route.entry_input
        if now(tick) - since < CHAPTER_LOAD_MS:
            return False
        if attempts >= 2:
            raise TimeoutError(f'第{chapter}章探索入口连续两次点击后未进入地图')
    observed = chapter_difficulty(tick)
    if difficulty != EXPLORATION_GAME_DIFFICULTY and observed != difficulty:
        route.phase = ChapterPhase.DIFFICULTY
        # A fading or covered tab can still contain the target text.
        if observed is None:
            return False
        return switch_chapter_difficulty(tick, route)
    route.difficulty_input = None
    if not click(tick, '探索', '探索按钮'):
        return False
    route.phase = ChapterPhase.LOADING
    route.entry_input = (now(tick), attempts + 1)
    route.observed_difficulty = observed
    return True


def ensure_exploration_map(tick, navigator, chapter, difficulty=EXPLORATION_GAME_DIFFICULTY):
    request = (chapter, difficulty)
    route = tick.state.get('exploration_chapter_navigation')
    if route is None or route.request != request:
        route = tick.state['exploration_chapter_navigation'] = ChapterNavigation(request)
    entry_input = route.entry_input if route.phase is ChapterPhase.LOADING else None
    switching = route.difficulty_input is not None and now(tick) - route.difficulty_input[0] < DIFFICULTY_SWITCH_MS
    if entry_input is not None:
        current = detect_scene_among(navigator, tick, (Scene.EXPLORE_MAP, Scene.EXPLORE_CHAPTER))
    elif switching:
        if not detect_scene_among(navigator, tick, (Scene.EXPLORE_CHAPTER,)):
            return NavigationState.WAITING
        current = Scene.EXPLORE_CHAPTER
    else:
        current = navigator.detect(tick)
    if current is Scene.EXPLORE_MAP:
        if entry_input is not None:
            route.phase = ChapterPhase.LOCATE
            route.entry_input = None
            return NavigationState.READY
        # The map has no chapter title. Return to the detail page to verify it.
        route.reset()
        return navigator.ensure(Scene.EXPLORE_CHAPTER, tick)
    # The list can flash on screen during entry. Keep waiting for the map.
    if entry_input is not None and now(tick) - entry_input[0] < CHAPTER_LOAD_MS:
        return NavigationState.WAITING
    if current is not Scene.EXPLORE_CHAPTER:
        route.reset()
    return navigator.ensure(Scene.EXPLORE_MAP, tick)


class ExitAction(Enum):
    MAP_BACK = 'map_back'
    CONFIRM = 'confirm'
    CHAPTER_BACK = 'chapter_back'
    DONE = 'done'
    WAIT = 'wait'


def exit_action(scene):
    return {
        'EXPLORE_MAP': ExitAction.MAP_BACK,
        'EXPLORE_EXIT_CONFIRM': ExitAction.CONFIRM,
        'EXPLORE_CHAPTER': ExitAction.CHAPTER_BACK,
        'EXPLORE': ExitAction.DONE,
    }.get(scene, ExitAction.WAIT)


TICKETS_FULL_REASON = '突破券已满，按设置停止探索'


def tickets_full(tick, settings):
    if not settings.stop_when_tickets_full:
        return False
    if any_hit(tick, 'raid_ticket_full_dialog', ('突破满票', '结界挑战券满')):
        return True
    icon = tick.match(ExploreUI.顶栏突破券图标)
    marker = amount_after_wallet_icon(icon.box) if icon and icon.box else None
    if marker is None:
        tick.state.pop('explore_ticket_reading', None)
        return False
    hit = tick.match(marker)
    count = re.fullmatch(r'([0-9]{1,2})\s*[/／]\s*30', (hit.text or '').strip()) if hit else None
    if not count or not settings.ticket_trigger_threshold <= (value := int(count[1])) <= 30:
        tick.state.pop('explore_ticket_reading', None)
        return False
    previous = tick.state.get('explore_ticket_reading')
    tick.state['explore_ticket_reading'] = value, hit
    return bool(previous and previous[0] == value and previous[1] is not hit)
