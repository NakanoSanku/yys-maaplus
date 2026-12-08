"""探索：状态机主循环，以及章节进入、战斗、宝箱、退出、换狗粮、贪吃鬼的规则。"""

from dataclasses import dataclass, field
from enum import auto, Enum
import re
from maaplus import CONTINUE, DONE, NavigationState, point
from .. import decisions as search
from ..dungeon_choices import (
    EXPLORATION_CHAPTER_TITLES, EXPLORATION_DIFFICULTIES, EXPLORATION_FODDER_LIMIT, EXPLORATION_GAME_DIFFICULTY,
)
from ..logic import explain
from ..navigation import Scene, detect_scene_among, scene_is
from ..steps import boxes, fight, lock_team_step, now, Outcome, resumed, round_boundary, StableButton, step as settlement_step
from ..presets import EXPLORATION_PRESET_ENTRY, optional_step, panel
from ..ui import any_hit, click, locator
from ..ui.screens.exploration.explore_chapter import ExploreChapterUI


# ── 换狗粮 ──────────────────────────────────────────────────────
# The game's editor keeps fixed and reserve teams in separate selectable panes.

FODDER_EDITOR = 'explore_fodder'
ROTATION = 'explore_rotation'
FODDER_FILTERS = {'n': ('N卡', 'N已选'), 'material': ('素材', '素材已选')}
FODDER_SCROLLS = 10
FODDER_BATCH_SIZE = 10  # Game help limits a held card to ten of the same shikigami.

class Stage(Enum):
    OPEN = auto()
    READ = auto()
    FOCUS = auto()
    FILTER = auto()
    FILL = auto()
    ADD = auto()
    REOPEN = auto()
    VERIFY_SAVE = auto()
    RETURN = auto()
    ENABLE = auto()
    DONE = auto()


class Result(Enum):
    COMPLETE = auto()
    EXHAUSTED = auto()


def candidate_area(box):
    x, y = box[:2]
    left = max(0, x - 4)
    top = max(0, y - 105)
    right = min(1279, x + 85)
    bottom = min(719, y - 13)
    if right <= left or bottom <= top:
        raise ValueError('Invalid candidate card')
    return left, top, right - left, bottom - top


def fodder_count(tick):
    if not tick.match(locator(FODDER_EDITOR, '标题')):
        return None
    text = tick.match(locator(FODDER_EDITOR, '候补人数')).text or ''
    found = re.fullmatch(r'([0-9]+)\s*/\s*50', text.strip())
    if found:
        count = int(found[1])
        if count <= EXPLORATION_FODDER_LIMIT:
            return count


def rotation_enabled(tick):
    on = bool(tick.match(locator(ROTATION, '已开启自动轮换')))
    off = bool(tick.match(locator(ROTATION, '未开启自动轮换')))
    if on != off:
        return on


class FodderReplacement:
    def __init__(self, mode, limit=EXPLORATION_FODDER_LIMIT):
        self.mode = mode
        self.limit = limit
        self.stage = Stage.OPEN
        self.original = None
        self.count = None
        self.slides = 0
        self.next_scan = 0
        self.pending_max = 0
        self.last_added = None
        self.add_since = None
        self.skip_candidates = 0
        self.result = None

    def __call__(self, tick):
        if self.stage is Stage.DONE:
            return DONE
        if self.stage in (Stage.OPEN, Stage.REOPEN):
            if click(tick, ROTATION, '轮换设置'):
                self.stage = Stage.READ if self.stage is Stage.OPEN else Stage.VERIFY_SAVE
        elif self.stage is Stage.READ:
            self._read(tick)
        elif self.stage is Stage.FOCUS:
            if tick.match(locator(FODDER_EDITOR, '候补已选')) and click(tick, FODDER_EDITOR, '全部'):
                self.stage = Stage.FILTER
        elif self.stage is Stage.FILTER:
            if click(tick, FODDER_EDITOR, FODDER_FILTERS[self.mode][0]):
                self.stage = Stage.FILL
        elif self.stage is Stage.FILL:
            self._fill(tick)
        elif self.stage is Stage.ADD:
            self._confirm_add(tick)
        elif self.stage is Stage.VERIFY_SAVE:
            if fodder_count(tick) == self.count and click(tick, FODDER_EDITOR, '关闭'):
                self.stage = Stage.RETURN
        elif self.stage is Stage.RETURN:
            if tick.match(locator(ROTATION, '轮换设置')):
                if self.count:
                    enabled = rotation_enabled(tick)
                    if enabled is True:
                        self.result = Result.COMPLETE
                    elif enabled is False and click(tick, ROTATION, '未开启自动轮换'):
                        self.stage = Stage.ENABLE
                else:
                    self.result = Result.EXHAUSTED
                if self.result is not None:
                    self.stage = Stage.DONE
        elif self.stage is Stage.ENABLE:
            if rotation_enabled(tick) is True:
                self.result = Result.COMPLETE
                self.stage = Stage.DONE
        return CONTINUE

    def _read(self, tick):
        count = fodder_count(tick)
        if count is None:
            return
        self.original = self.count = count
        if self.mode == 'saved' or count >= self.limit:
            self._close(tick)
        elif tick.match(locator(FODDER_EDITOR, '候补已选')):
            self.stage = Stage.FOCUS
        elif tick.click_area((705, 376, 28, 17)):  # Blank lower margin inside the reserve pane.
            self.stage = Stage.FOCUS
        else:
            raise RuntimeError('探索候补区域点击失败')

    def _close(self, tick):
        edited = self.count > self.original
        if click(tick, FODDER_EDITOR, '狗粮确定' if edited else '关闭'):
            self.stage = Stage.REOPEN if edited else Stage.RETURN

    def _fill(self, tick):
        selected = FODDER_FILTERS[self.mode][1]
        if now(tick) < self.next_scan or not tick.match(locator(FODDER_EDITOR, selected)):
            return
        if not tick.match(locator(FODDER_EDITOR, '候补已选')) or fodder_count(tick) != self.count:
            return
        if self.count >= self.limit:
            self._close(tick)
            return
        candidates = boxes(tick.match(locator(FODDER_EDITOR, '狗粮未选择图色')))
        if candidates and self.skip_candidates < len(candidates):
            left, top, width, height = candidate_area(candidates[self.skip_candidates])
            point = (left + width // 2, top + height // 2)
            self.pending_max = FODDER_BATCH_SIZE if self.limit - self.count >= FODDER_BATCH_SIZE else 1
            duration = 900 if self.pending_max > 1 else None
            if not tick.click(point, duration=duration):
                raise RuntimeError('探索候补式神点击失败')
            self.last_added = None
            self.add_since = now(tick)
            self.stage = Stage.ADD
            return
        if self.slides >= FODDER_SCROLLS:
            self._close(tick)
            return
        if not tick.swipe([(1025, 584), (204, 584)], duration=520):
            raise RuntimeError('探索候补列表滑动失败')
        self.slides += 1
        self.skip_candidates = 0
        self.next_scan = now(tick) + 500

    def _confirm_add(self, tick):
        count = fodder_count(tick)
        if count is None or count <= self.count:
            self.last_added = None
            if self.add_since is not None and now(tick) - self.add_since >= 2500:
                self.skip_candidates += 1
                self.add_since = None
                self.stage = Stage.FILL
            return
        if count > self.count + self.pending_max:
            raise RuntimeError('探索候补人数增幅超出预期')
        if count == self.count + self.pending_max or count == self.last_added:
            self.count = count
            self.slides = 0
            self.skip_candidates = 0
            self.add_since = None
            self.stage = Stage.FILL
        self.last_added = count


# ── 章节、战斗、宝箱、退出规则 ──────────────────────────────────
# Exploration progress and chapter entry, battle, chest and exit actions.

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


class Monster(Enum):
    SMALL = 'small'
    BOSS = 'boss'


@dataclass
class BattleProgress:
    monster: Monster = Monster.SMALL
    left_map: bool = False
    off_map_frames: int = 0
    prepare_observed: bool = False
    combat_observed: bool = False
    victory_animation_observed: bool = False
    formation_since: float | None = None
    formation_last_seen: float | None = None
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)

    @property
    def confirmed(self):
        return self.prepare_observed or self.combat_observed or self.victory_animation_observed

    def observe(self, tick, wait_ms):
        if self.combat_observed:
            return
        self.combat_observed = bool(
            tick.match(locator('battle', '准备_检测在战斗场景'))
            or tick.match(locator('battle', '自动战斗_战斗界面鬼火8'))
        )
        if not self.prepare_observed:
            self.prepare_observed = any_hit(tick, '准备', ('准备', '准备一'))
        if self.combat_observed or self.prepare_observed or not tick.match(locator('battle_prepare', '探索站位蓝圈')):
            self.formation_since = self.formation_last_seen = None
            return
        current = now(tick)
        if self.formation_last_seen is None or current - self.formation_last_seen > wait_ms / 2:
            self.formation_since = current
        self.formation_last_seen = current

    def timeout_reason(self, tick, wait_ms):
        if self.victory_animation_observed:
            evidence = '已看到胜利动画，等待最终结算超时'
        elif self.combat_observed:
            evidence = '已看到战斗鬼火，等待结算超时'
        elif self.prepare_observed:
            evidence = '已看到准备按钮，等待战斗鬼火或结算超时'
        elif self.formation_since is not None and now(tick) - self.formation_since >= wait_ms:
            evidence = '已离开章节地图，持续停在站位蓝圈，未看到准备、战斗鬼火或结算。可重新进入游戏后继续剩余章节'
        elif self.left_map:
            evidence = '已离开章节地图，等待准备、战斗鬼火或结算超时'
        else:
            evidence = '点怪后章节地图仍可见，等待开战超时'
        return f'探索进攻结果未知。{evidence}'


def counts(monster, victory):
    if not victory:
        return (0, 0)
    return (1, 1 if monster is Monster.BOSS else 0)


class ChestState(Enum):
    FIND = auto()
    REWARD = auto()
    RETURN = auto()
    DONE = auto()


def chest_action(state, visible):
    if state is ChestState.FIND:
        return ChestState.REWARD if 'chest' in visible else ChestState.DONE
    if state is ChestState.REWARD and 'reward' in visible:
        return ChestState.RETURN
    if state is ChestState.RETURN and 'page' in visible:
        return ChestState.DONE
    return state


def reward_step(tick):
    return settlement_step(tick, success=('宝箱奖励',), failure=(), intermediate=())


def pickup_chest(tick, in_map):
    return click(tick, '探索', '局内宝箱' if in_map else '宝箱')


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


def exit_step(tick, navigator):
    """Only ask the graph to exit a recognized exploration page."""
    scene = detect_scene_among(navigator, tick, (Scene.EXPLORE_MAP, Scene.EXPLORE_EXIT_CONFIRM,
                                               Scene.EXPLORE_CHAPTER, Scene.EXPLORE))
    action = exit_action(scene.name if scene else None)
    if action is ExitAction.DONE:
        return NavigationState.READY
    if action is ExitAction.WAIT:
        return None
    return navigator.ensure(Scene.EXPLORE, tick)


class Phase(Enum):
    PRESET = auto()
    LOCK = auto()
    FODDER = auto()
    SEARCH = auto()
    STARTING = auto()
    BATTLE = auto()
    RESULT = auto()
    CHEST = auto()
    EXIT = auto()
    LIST_CHEST = auto()
    ENTER = auto()
    FINISHED = auto()


ACTIVE_BATTLE_PHASES = (Phase.STARTING, Phase.BATTLE)


class ExitReason(Enum):
    BOSS = auto()
    TICKETS_FULL = auto()
    SEARCH_EXHAUSTED = auto()
    FAILURE = auto()
    START_NOT_CONFIRMED = auto()


@dataclass
class ExploreRun:
    phase: Phase = Phase.LOCK
    completed: int = 0
    attacks: int = 0
    victories: int = 0
    swipes: int = 0
    misses: int = 0
    entries: int = 1
    chapter_phase: ChapterPhase = ChapterPhase.LOCATE
    chapter_observation: dict[str, str | int] | None = None
    confirmed_challenge: dict[str, str | int] | None = None
    since: float = 0
    stable_since: float | None = None
    outcome: Outcome = Outcome.NONE
    exit_reason: ExitReason | None = None
    chest_state: ChestState = ChestState.FIND
    chest_return: Phase = Phase.SEARCH
    list_chest_boxes: tuple = ()
    list_chest_scan_at: float = 0
    progress: BattleProgress = field(default_factory=BattleProgress)
    fodder: FodderReplacement | None = None
    disabling_rotation: bool = False
    yielded: bool = False
    # Scheduler suspension time at the last verified deployment. A cut-in can change the party.
    suspended_seconds_at_preset: float | None = None
    reason: str = ''          # why the run stopped short of `times`, in words for the user

    def enter(self, phase, tick, *, reset_clock=True):
        self.phase = phase
        if reset_clock:
            self.since = now(tick)
        self.stable_since = None
        if phase is Phase.LOCK:
            self.disabling_rotation = False
        if phase is Phase.LIST_CHEST:
            self.list_chest_boxes = ()


# ── 贪吃鬼 ──────────────────────────────────────────────────────
# Offline-only port of 探索贪吃鬼's feeding workflow.
#
# This helper starts/ends on the soul page. It has no registered live task or
# automatic inventory-full trigger: the caller must provide verified graph routes
# to that page first. Normal exploration still aborts on a full inventory.

class GluttonStage(Enum):
    OPEN = auto()
    HABITS = auto()
    REALTIME = auto()
    REALTIME_CONFIRM = auto()
    FEED = auto()
    CONFIRM = auto()
    SAVE = auto()
    CLOSE = auto()
    RETURN = auto()
    DONE = auto()


@dataclass(frozen=True)
class Decision:
    stage: GluttonStage
    button: str | None = None


def decide(stage, visible):
    transitions = {
        GluttonStage.OPEN: ('进入奉纳', '贪吃鬼', GluttonStage.HABITS),
        GluttonStage.HABITS: ('进食习惯', '进食习惯', GluttonStage.REALTIME),
        GluttonStage.FEED: ('小屋确定', '立即进食', GluttonStage.CONFIRM),
        GluttonStage.CONFIRM: ('弃置确定', '弃置确定', GluttonStage.SAVE),
        GluttonStage.SAVE: ('小屋确定', '小屋确定', GluttonStage.CLOSE),
        GluttonStage.CLOSE: ('进食习惯', '红叉', GluttonStage.RETURN),
    }
    if stage in transitions:
        required, button, destination = transitions[stage]
        if required in visible and button in visible:
            return Decision(destination, button)
    elif stage in (GluttonStage.REALTIME, GluttonStage.REALTIME_CONFIRM):
        if '实时进食已选中' in visible:
            return Decision(GluttonStage.FEED)
        if stage is GluttonStage.REALTIME and '实时进食未选中' in visible:
            return Decision(GluttonStage.REALTIME_CONFIRM, '实时进食未选中')
    elif stage is GluttonStage.RETURN:
        if '进入奉纳' in visible and not {'进食习惯', '红叉'} & visible:
            return Decision(GluttonStage.DONE)
    return Decision(stage)


class GluttonFeed:
    """Not wired into the live registry; executable with offline fake ticks."""
    keys = ('进入奉纳', '贪吃鬼', '进食习惯', '实时进食已选中', '实时进食未选中',
            '小屋确定', '立即进食', '弃置确定', '红叉')

    def __init__(self, timeout_ms=8000):
        self.stage = GluttonStage.OPEN
        self.since = None
        self.timeout_ms = timeout_ms

    def __call__(self, tick):
        if self.since is None:
            self.since = now(tick)
        if now(tick) - self.since > self.timeout_ms:
            raise TimeoutError(f'Glutton {self.stage.name} timed out')
        visible = {key for key in self.keys if tick.match(locator('清理御魂', key))}
        decision = decide(self.stage, visible)
        if decision.button:
            click(tick, '清理御魂', decision.button)
        if decision.stage is not self.stage:
            self.stage = decision.stage
            self.since = now(tick)
        return DONE if self.stage is GluttonStage.DONE else CONTINUE


# ── 找怪流程 ────────────────────────────────────────────────────
# Exploration search execution.

MAP_EMPTY_WAIT_MS = 750
LIST_CHEST_SETTLE_MS = 2000
TICKETS_FULL_REASON = '突破券已满，按设置停止探索'


def tickets_full(tick, settings):
    return settings.stop_when_tickets_full and any_hit(tick, 'raid_ticket_full_dialog', ('突破满票', '结界挑战券满'))


def step(tick, run, settings):
    """Select an action on the current, verified chapter map."""
    if tickets_full(tick, settings):
        run.exit_reason = ExitReason.TICKETS_FULL
        run.enter(Phase.EXIT, tick)
        return CONTINUE
    markers = {'chest': '局内宝箱', 'boss': '大怪', 'small': '小怪'}

    def visible(name):
        marker = locator('explore_map', markers[name])
        if name == 'boss':
            prefilter = getattr(getattr(tick, 'runtime', None), 'template_miss', None)
            if prefilter is not None and prefilter(marker, tick.image):
                return False
        return bool(tick.match(marker))

    action = search.choose(visible, run.swipes)
    if action in (search.SearchAction.SWIPE, search.SearchAction.EXIT):
        # A freshly entered or panned map can temporarily have no targets.
        current = now(tick)
        if run.stable_since is None:
            run.stable_since = current
        if current - run.stable_since < MAP_EMPTY_WAIT_MS:
            return CONTINUE
    else:
        run.stable_since = None

    if action is search.SearchAction.CHEST:
        run.chest_return = Phase.SEARCH
        run.chest_state = ChestState.FIND
        run.enter(Phase.CHEST, tick)
    elif action is search.SearchAction.EXIT:
        run.exit_reason = ExitReason.SEARCH_EXHAUSTED
        run.enter(Phase.EXIT, tick)
    elif action is search.SearchAction.SWIPE:
        search.swipe(tick)
        run.swipes += 1
        run.stable_since = None
    elif action is search.SearchAction.BOSS:
        if click(tick, 'explore_map', '大怪'):
            start_battle(tick, run, Monster.BOSS, count_attempt=not settings.start_wait_seconds)
    elif action is search.SearchAction.SMALL:
        if tick.match(locator('explore_map', '小怪')).click(resolver=point.center):
            start_battle(tick, run, Monster.SMALL, count_attempt=not settings.start_wait_seconds)
    return CONTINUE

def start_battle(tick, run, monster, *, count_attempt):
    run.progress = BattleProgress(monster=monster)
    run.attacks += int(count_attempt)
    run.swipes = 0
    run.enter(Phase.STARTING, tick)


# ── 主循环 ──────────────────────────────────────────────────────

# Auto.js 探索核心.js: a monster click that leaves the map unchanged for 2 s
# (small) is treated as not effective and searching resumes; a boss is clicked
# again every 5 s. Monsters walk, so a miss is normal. Consecutive misses are
# bounded here so a broken click target cannot loop forever.
SMALL_MISS_MS = 2000
BOSS_RETRY_MS = 5000
MAX_CONSECUTIVE_MISSES = 5



class ExplorationHandler:
    def __init__(self, spec, settings, navigator):
        self.spec = spec
        self.settings = settings
        # Initial entry and later rounds verify the chosen chapter through the App graph.
        self.navigator = navigator
        self.last_run = None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    @property
    def current_phase(self):
        run = self.last_run
        if run is None or run.phase is Phase.FINISHED:
            return None
        if run.phase is Phase.RESULT:
            return 'FAILED_SETTLEMENT' if run.outcome is Outcome.FAILURE else 'SETTLEMENT'
        if run.phase is Phase.ENTER:
            return {
                ChapterPhase.LOCATE: 'CONFIGURE',
                ChapterPhase.DIFFICULTY: 'EXPLORATION_DIFFICULTY',
                ChapterPhase.LOADING: 'EXPLORATION_MAP_LOADING',
            }[run.chapter_phase]
        return run.phase.name

    def __call__(self, tick):
        previous = getattr(tick.state.get('battle'), 'phase', None)
        outcome = self._tick(tick)
        run = tick.state['battle']
        if run.phase is Phase.EXIT and previous is not Phase.EXIT and run.exit_reason not in (None, ExitReason.BOSS):
            explain(tick, self.exit_text(run), reason=run.exit_reason.name, completed=run.completed)
        return outcome

    def exit_text(self, run):
        if run.exit_reason is ExitReason.SEARCH_EXHAUSTED:
            return '向右滑了 4 次仍没找到怪，本章没有可打的了'
        if run.exit_reason is ExitReason.FAILURE:
            return '战斗失败，停止探索'
        if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
            return f'连续 {MAX_CONSECUTIVE_MISSES} 次点怪都没进入战斗'
        return TICKETS_FULL_REASON

    def _tick(self, tick):
        if 'battle' not in tick.state:
            tick.state['battle'] = ExploreRun(phase=Phase.ENTER, entries=0, since=now(tick))
        run = tick.state['battle']
        self.last_run = run
        if 'network_resumed_from' in tick.state:
            run.suspended_seconds_at_preset = None
            run.progress.formation_since = run.progress.formation_last_seen = None
            run.stable_since = None
            run.list_chest_boxes = ()
        resumed(run, tick)
        if tick.state.pop('recovered_to_home', False):
            if run.phase not in (Phase.PRESET, Phase.LOCK, Phase.FODDER, Phase.SEARCH, Phase.ENTER):
                raise RuntimeError('Exploration interrupted; battle result unknown')
            run.suspended_seconds_at_preset = None
            tick.state.pop('exploration_chapter_navigation', None)
            run.chapter_phase = ChapterPhase.LOCATE
            run.enter(Phase.ENTER, tick)
        if run.phase is Phase.FINISHED:
            tick.state.pop('battle_ended_offline', None)
            return DONE
        if tick.state.get('battle_ended_offline'):
            if run.phase not in ACTIVE_BATTLE_PHASES:
                tick.state.pop('battle_ended_offline')
            elif (run.progress.left_map or run.progress.confirmed) and detect_scene_among(
                    self.navigator, tick, (Scene.EXPLORE_MAP, Scene.EXPLORE_CHAPTER, Scene.EXPLORE)) is not None:
                tick.state.pop('battle_ended_offline')
                run.reason = '探索断线期间战斗已结束，返回探索画面后未见结算'
                raise RuntimeError(run.reason)
        since = run.since
        if run.phase is Phase.PRESET:
            since = max(since, tick.state.get('preset_application', {}).get('last_confirmed_at', since))
        elapsed = now(tick) - since
        active_battle = run.phase in ACTIVE_BATTLE_PHASES
        if not active_battle and elapsed > self.settings.wait_timeout_ms:
            if run.phase is Phase.ENTER:
                if run.chapter_phase is ChapterPhase.DIFFICULTY:
                    difficulty = EXPLORATION_DIFFICULTIES[self.settings.difficulty_mode]
                    raise TimeoutError(f'探索第{self.settings.chapter}章未确认{difficulty}高亮，请检查难度页签和解锁状态')
                if run.chapter_phase is ChapterPhase.LOADING:
                    raise TimeoutError(f'探索第{self.settings.chapter}章未确认进入章节地图')
                raise TimeoutError(f'等待确认探索第{self.settings.chapter}章超时，请检查该章是否解锁')
            if run.phase is Phase.FODDER:
                raise TimeoutError(f'探索自动轮换等待确认超时（{run.fodder.stage.name}）')
            raise TimeoutError(f'Exploration {run.phase.name} timed out; inspect screen before continuing')
        if run.phase in (Phase.LOCK, Phase.SEARCH, Phase.EXIT):
            if settlement_step(tick, success=self.spec.success, failure=(), intermediate=()) is not Outcome.NONE:
                return CONTINUE
        if active_battle or run.phase is Phase.RESULT:
            entry_wait = self.settings.start_wait_seconds if run.phase is Phase.STARTING else 0
            entry_expired = 0 < entry_wait * 1000 < elapsed
            expired = active_battle and not entry_wait and elapsed > self.settings.battle_timeout_ms
            result = settlement_step(tick, success=self.spec.success, failure=self.spec.failure,
                                     intermediate=() if expired else ('胜利结算',))
            if result in (Outcome.SUCCESS, Outcome.FAILURE) and active_battle:
                self._confirm_battle(tick, run)
                run.outcome = result
                run.enter(Phase.RESULT, tick)
            elif result is Outcome.BLOCKED and (expired or entry_expired):
                run.reason = '探索进攻结果未知。结算界面被弹窗遮挡，等待确认结果超时'
                raise TimeoutError(run.reason)
            elif result is Outcome.INTERMEDIATE:
                run.progress.victory_animation_observed = True
                self._confirm_battle(tick, run)
            if result is not Outcome.NONE:
                return CONTINUE
            if active_battle:
                return self._battle(tick, run, expired=expired, entry_expired=entry_expired)
        return {
            Phase.PRESET: self._preset,
            Phase.LOCK: self._map,
            Phase.FODDER: self._fodder,
            Phase.SEARCH: self._map,
            Phase.RESULT: self._result,
            Phase.CHEST: self._chest,
            Phase.EXIT: self._exit,
            Phase.LIST_CHEST: self._list_chest,
            Phase.ENTER: self._enter,
        }[run.phase](tick, run)

    def _preset(self, tick, run):
        if optional_step(tick, self.settings, entry=EXPLORATION_PRESET_ENTRY):
            run.suspended_seconds_at_preset = tick.context.excluded_seconds
            run.enter(Phase.LOCK, tick)
            return self._map(tick, run)
        return CONTINUE

    def _map(self, tick, run):
        if not scene_is(self.navigator, Scene.EXPLORE_MAP, tick):
            run.stable_since = None
            return CONTINUE
        if self.settings.preset_enabled and run.suspended_seconds_at_preset != tick.context.excluded_seconds:
            tick.state.pop('preset_application', None)
            run.enter(Phase.PRESET, tick)
            return self._preset(tick, run)
        if panel(tick) or tick.match(locator(FODDER_EDITOR, '标题')):
            run.stable_since = None
            return CONTINUE
        rotation = False
        if self.settings.fodder != 'off':
            if run.fodder is None:
                run.fodder = FodderReplacement(self.settings.fodder, self.settings.fodder_limit)
                run.enter(Phase.FODDER, tick)
                return self._fodder(tick, run)
            if run.fodder.result is Result.COMPLETE:
                rotation = rotation_enabled(tick)
                if rotation is None:
                    run.stable_since = None
                    return CONTINUE
                if rotation is False:
                    run.fodder = FodderReplacement(self.settings.fodder, self.settings.fodder_limit)
                    run.enter(Phase.FODDER, tick)
                    return self._fodder(tick, run)
        if not rotation and self.settings.lock_team and not tick.match(locator('探索', '探索阵容上锁')):
            if run.phase is Phase.SEARCH:
                run.enter(Phase.LOCK, tick)
            enabled = rotation_enabled(tick)
            if enabled is True:
                if not run.disabling_rotation:
                    run.disabling_rotation = click(tick, ROTATION, '已开启自动轮换')
                return CONTINUE
            if run.disabling_rotation and enabled is None:
                return CONTINUE
            if lock_team_step(tick, '探索', ('阵容未上锁',), ('探索阵容上锁',)):
                return CONTINUE
        if run.phase is Phase.LOCK:
            run.enter(Phase.SEARCH, tick)
        result = step(tick, run, self.settings)
        if run.phase is Phase.CHEST:
            return self._chest(tick, run)
        return result

    def _fodder(self, tick, run):
        editor = run.fodder
        previous = editor.stage, editor.count
        if editor(tick) is DONE:
            if editor.result is Result.COMPLETE:
                explain(tick, f'已确认探索自动轮换，候补 {editor.count} 位',
                        reserves=editor.count, added=editor.count - editor.original)
            else:
                explain(tick, '轮换名单没有候补，继续使用固定阵容')
            run.enter(Phase.LOCK, tick)
            return self._map(tick, run)
        elif previous != (editor.stage, editor.count):
            run.since = now(tick)
        return CONTINUE

    def _confirm_battle(self, tick, run):
        if run.phase is Phase.STARTING:
            custom_wait = bool(self.settings.start_wait_seconds)
            run.attacks += int(custom_wait)
            run.progress.left_map = True
            run.misses = 0
            run.confirmed_challenge = run.chapter_observation
            run.enter(Phase.BATTLE, tick, reset_clock=custom_wait)

    def _battle(self, tick, run, *, expired, entry_expired):
        on_map = scene_is(self.navigator, Scene.EXPLORE_MAP, tick)
        if not run.progress.left_map:
            if on_map:
                run.progress.off_map_frames = 0
            else:
                run.progress.observe(tick, self.settings.wait_timeout_ms)
                run.progress.off_map_frames += 1
                if (run.progress.confirmed or run.progress.formation_since is not None
                        or run.progress.off_map_frames >= 2):
                    run.progress.left_map = True
                    run.misses = 0
        else:
            run.progress.observe(tick, self.settings.wait_timeout_ms)
            # If we never observed any combat/formation evidence and returned to map, undo the transient latch.
            if on_map and not run.progress.confirmed and run.progress.formation_since is None:
                run.progress.left_map = False
                run.progress.off_map_frames = 0
        if expired:
            run.reason = run.progress.timeout_reason(tick, self.settings.wait_timeout_ms)
            raise TimeoutError(run.reason)
        if run.phase is Phase.STARTING:
            if run.progress.confirmed:
                self._confirm_battle(tick, run)
            elif limit := self.settings.start_wait_seconds:
                if entry_expired:
                    target = '首领' if run.progress.monster is Monster.BOSS else '小怪'
                    run.reason = f'探索点击{target}后 {limit} 秒内未确认入战'
                    raise TimeoutError(run.reason)
                return CONTINUE
        if run.progress.left_map:
            fight(tick, run.progress, self.settings.prepare_stable_ms)
            return CONTINUE
        if not on_map:
            return CONTINUE
        if run.stable_since is None:
            run.stable_since = now(tick)
            return CONTINUE
        is_boss = run.progress.monster is Monster.BOSS
        if now(tick) - run.stable_since < (BOSS_RETRY_MS if is_boss else SMALL_MISS_MS):
            return CONTINUE
        run.misses += 1
        if run.misses == 1:
            explain(tick, '点怪后仍停在地图', level='WARNING', monster=run.progress.monster.value)
        if run.misses >= MAX_CONSECUTIVE_MISSES:
            if not self.settings.start_wait_seconds:
                run.attacks = max(0, run.attacks - 1)
            run.exit_reason = ExitReason.START_NOT_CONFIRMED
            run.enter(Phase.EXIT, tick)
            return CONTINUE
        if is_boss and click(tick, 'explore_map', '大怪'):
            run.stable_since = None
            return CONTINUE
        # No battle started, so the click does not count as a battle.
        map_since = run.stable_since
        run.attacks -= 1
        run.enter(Phase.SEARCH, tick)
        # The miss was confirmed by the map staying visible through the start timeout.
        run.stable_since = map_since
        return CONTINUE

    def _result(self, tick, run):
        scene = detect_scene_among(self.navigator, tick, (Scene.EXPLORE_MAP, Scene.EXPLORE_CHAPTER, Scene.EXPLORE))
        if scene is None:
            return CONTINUE
        victories, chapters = counts(run.progress.monster, run.outcome is Outcome.SUCCESS)
        run.victories += victories
        run.completed += chapters
        if run.outcome is Outcome.FAILURE:
            run.exit_reason = ExitReason.FAILURE
        elif tickets_full(tick, self.settings):
            run.exit_reason = ExitReason.TICKETS_FULL
        elif run.progress.monster is Monster.BOSS:
            run.exit_reason = ExitReason.BOSS
        else:
            run.enter(Phase.LOCK, tick)
            return self._map(tick, run)
        run.enter(Phase.EXIT, tick)
        if scene is Scene.EXPLORE_MAP:
            return self._exit(tick, run)
        return CONTINUE

    def _chest(self, tick, run):
        returned = None
        if run.chest_state is ChestState.FIND:
            scene = detect_scene_among(self.navigator, tick, (Scene.EXPLORE_MAP, Scene.EXPLORE))
            if scene is None:
                return CONTINUE
            found = pickup_chest(tick, scene is Scene.EXPLORE_MAP)
            run.chest_state = chest_action(run.chest_state, {'chest'} if found else set())
        elif run.chest_state is ChestState.REWARD:
            if reward_step(tick) is Outcome.SUCCESS:
                run.chest_state = chest_action(run.chest_state, {'reward'})
            elif now(tick) - run.since >= 3000:
                scene = detect_scene_among(self.navigator, tick, (Scene.EXPLORE_MAP, Scene.EXPLORE))
                if scene is not None:
                    if pickup_chest(tick, scene is Scene.EXPLORE_MAP):
                        run.since = now(tick)
                    else:
                        run.chest_state = ChestState.DONE
        elif run.chest_state is ChestState.RETURN:
            if reward_step(tick) is not Outcome.NONE:
                return CONTINUE
            returned = detect_scene_among(self.navigator, tick, (Scene.EXPLORE_MAP, Scene.EXPLORE))
            if returned is not None:
                run.chest_state = chest_action(run.chest_state, {'page'})
        if run.chest_state is ChestState.DONE:
            run.enter(run.chest_return, tick)
            if returned is Scene.EXPLORE and run.phase is Phase.LIST_CHEST:
                self._record_ticket_limit(tick, run)
                # The claimed chest can still be fading out behind its receipt.
                run.stable_since = now(tick)
                run.list_chest_scan_at = run.stable_since + LIST_CHEST_SETTLE_MS
        return CONTINUE

    def _exit(self, tick, run):
        if exit_step(tick, self.navigator) is NavigationState.READY:
            run.enter(Phase.LIST_CHEST, tick)
            return self._observe_list_chest(tick, run)
        return CONTINUE

    def _list_chest(self, tick, run):
        # The exit animation can expose the map marker before the chapter page finishes loading.
        # Keep routing to the map within the same deadline and wait for it to stay visible.
        if exit_step(tick, self.navigator) is not NavigationState.READY:
            run.stable_since = None
            run.list_chest_boxes = ()
            return CONTINUE
        return self._observe_list_chest(tick, run)

    def _record_ticket_limit(self, tick, run):
        if run.exit_reason not in (ExitReason.TICKETS_FULL, ExitReason.FAILURE, ExitReason.START_NOT_CONFIRMED):
            if tickets_full(tick, self.settings):
                run.exit_reason = ExitReason.TICKETS_FULL

    def _observe_list_chest(self, tick, run):
        self._record_ticket_limit(tick, run)
        current = now(tick)
        previous = run.list_chest_boxes
        if run.stable_since is None:
            run.stable_since = current
            run.list_chest_scan_at = current
        if current < run.list_chest_scan_at:
            return CONTINUE
        settled_at = run.stable_since + LIST_CHEST_SETTLE_MS
        run.list_chest_boxes = boxes(tick.match(locator('explore', '宝箱')))
        if chest := search.steady_box(previous, run.list_chest_boxes):
            if not tick.click_area(chest):
                raise RuntimeError('探索地图宝箱点击失败')
            run.chest_return = Phase.LIST_CHEST
            run.chest_state = ChestState.REWARD
            run.enter(Phase.CHEST, tick)
            return CONTINUE
        if run.list_chest_boxes:
            return CONTINUE
        if current < settled_at:
            # Check the middle of the wait for a chest that appears after the return animation.
            midpoint = run.stable_since + LIST_CHEST_SETTLE_MS / 2
            run.list_chest_scan_at = midpoint if current < midpoint else settled_at
            return CONTINUE
        if run.exit_reason in (ExitReason.TICKETS_FULL, ExitReason.FAILURE, ExitReason.START_NOT_CONFIRMED) or run.completed >= self.settings.times:
            if run.exit_reason is ExitReason.TICKETS_FULL and run.completed < self.settings.times:
                run.reason = TICKETS_FULL_REASON
            run.enter(Phase.FINISHED, tick)
            if run.exit_reason is ExitReason.FAILURE:
                raise RuntimeError('Exploration lost; returned to chapter list')
            if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
                raise RuntimeError('Exploration attack did not start; returned to chapter list')
            return DONE
        run.enter(Phase.ENTER, tick)
        # A chapter is finished and the chapter list is settled: the one safe place to hand over.
        return round_boundary(run, self.spec)

    def _enter(self, tick, run):
        chapter, difficulty = self.settings.chapter, self.settings.difficulty_mode
        state = ensure_exploration_map(tick, self.navigator, chapter, difficulty)
        route = tick.state['exploration_chapter_navigation']
        run.chapter_phase = route.phase
        if state is NavigationState.FAILED:
            raise RuntimeError(f'无法从当前画面进入探索第{chapter}章')
        if state is NavigationState.READY:
            run.entries += 1
            run.chapter_observation = {'chapter': chapter}
            observed = route.observed_difficulty
            if observed is not None:
                run.chapter_observation['difficulty_mode'] = observed
            if run.entries == 1:
                detail = '' if observed is None else f'（{EXPLORATION_DIFFICULTIES[observed]}）'
                explain(tick, f'已确认进入探索第{chapter}章{detail}', chapter=chapter, difficulty=observed or difficulty)
            tick.state.pop('exploration_chapter_navigation')
            run.swipes = 0
            run.misses = 0
            run.fodder = None
            run.enter(Phase.LOCK, tick)
            return self._map(tick, run)
        return CONTINUE
