"""Exploration progress and chapter entry, battle, chest and exit actions."""
from yys.ui import click, locator
from dataclasses import dataclass, field
from enum import Enum, auto
from yys.steps.common import StableButton, now
from yys.steps.raid_battle import fight
from yys.steps.settlement import Outcome, step as settlement_step
from maaplus import NavigationState
from yys.exploration.fodder import FodderReplacement


class ChapterEntry:
    def __init__(self, chapter):
        self.chapter = chapter
        self.swipes = 0

    def __call__(self, tick):
        if click(tick, 'explore', '玩法界面'):
            return True
        key = '第一章' if self.chapter == 1 else '第二十八章'
        if click(tick, '探索', key):
            self.swipes = 0
            return True
        if click(tick, 'explore_chapter', '探索章节展开'):
            return True
        if self.swipes >= 12:
            raise RuntimeError('Chapter not found after twelve list swipes')
        points = [(1168, 227), (1181, 624)] if self.chapter == 1 else [(1157, 458), (1176, 215)]
        self.swipes += 1
        return tick.swipe(points, duration=300)


class Monster(Enum):
    SMALL = 'small'
    BOSS = 'boss'


@dataclass
class BattleProgress:
    monster: Monster = Monster.SMALL
    entered: bool = False  # map left after the click: the battle has started
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)


def counts(monster, victory):
    if not victory:
        return (0, 0)
    return (1, 1 if monster is Monster.BOSS else 0)


def battle_step(tick, progress, stable_ms):
    fight(tick, progress, stable_ms)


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
    from yys.navigation import Scene
    scene = navigator.detect(tick)
    action = exit_action(scene.name if scene else None)
    if action is ExitAction.DONE:
        return NavigationState.READY
    if action is ExitAction.WAIT:
        return None
    return navigator.ensure(Scene.EXPLORE, tick)


class Phase(Enum):
    LOCK = auto()
    FODDER = auto()
    SEARCH = auto()
    BATTLE = auto()
    RESULT = auto()
    CHEST = auto()
    EXIT = auto()
    LIST_CHEST = auto()
    ENTER = auto()
    FINISHED = auto()


class ExitReason(Enum):
    BOSS = auto()
    LIMIT = auto()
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
    small_boxes: tuple = ()
    unsteady: int = 0
    entries: int = 1
    since: float = 0
    stable_since: float | None = None
    outcome: Outcome = Outcome.NONE
    exit_reason: ExitReason = ExitReason.LIMIT
    chest_state: ChestState = ChestState.FIND
    chest_return: Phase = Phase.SEARCH
    progress: BattleProgress = field(default_factory=BattleProgress)
    fodder: FodderReplacement | None = None
    yielded: bool = False
    reason: str = ''          # why the run stopped short of `times`, in words for the user

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)
        self.stable_since = None
