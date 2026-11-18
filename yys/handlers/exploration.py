"""探索：状态机主循环，以及章节进入、战斗、宝箱、退出、换狗粮、贪吃鬼的规则。"""

from dataclasses import dataclass, field
from enum import auto, Enum
from maaplus import CONTINUE, DONE, NavigationState
from .. import decisions as search
from ..logic import explain, PhaseTeller
from ..navigation import Scene
from ..steps import (
    fight,
    lock_team_step,
    now,
    Outcome,
    resumed,
    round_boundary,
    StableButton,
    step as settlement_step,
)
from ..ui import any_hit, click, locator


# ── 换狗粮 ──────────────────────────────────────────────────────
# Opt-in legacy candidate replacement. Never used by safe live verification.

class Stage(Enum):
    OPEN = auto()
    CANDIDATES = auto()
    FILTER = auto()
    MATERIAL = auto()
    FILL = auto()
    CONFIRM = auto()
    CLOSE = auto()
    DONE = auto()


class Choice(Enum):
    PRESS = auto()
    SWIPE = auto()
    CONFIRM = auto()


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


def choose_candidate(count, full, attempts, slides):
    if min(count, attempts, slides) < 0:
        raise ValueError('Candidate counts cannot be negative')
    if full or attempts >= 10 or slides >= 10:
        return Choice.CONFIRM
    return Choice.PRESS if count else Choice.SWIPE


class FodderReplacement:
    def __init__(self, material):
        if material not in ('n', 'material'):
            raise ValueError('Fodder replacement requires explicit n/material')
        self.material = material
        self.stage = Stage.OPEN
        self.attempts = 0
        self.slides = 0
        self.result = Result.COMPLETE

    def __call__(self, tick):
        if self.stage is Stage.DONE:
            return DONE
        if self.stage is Stage.OPEN:
            if tick.match(locator('explore_map', '式神录')):
                tick.click_area((42, 646, 46, 50))
                self.stage = Stage.CANDIDATES
        elif self.stage is Stage.CANDIDATES:
            if tick.match(locator('explore_fodder', '一键清空')):
                tick.click_area((487, 171, 646, 211))
                self.stage = Stage.FILTER
        elif self.stage is Stage.FILTER:
            if click(tick, 'explore_fodder', '全部'):
                self.stage = Stage.MATERIAL
        elif self.stage is Stage.MATERIAL:
            if click(tick, '探索', 'N卡' if self.material == 'n' else '素材'):
                self.stage = Stage.FILL
        elif self.stage is Stage.FILL:
            self._fill(tick)
        elif self.stage is Stage.CONFIRM:
            if click(tick, 'explore_fodder', '狗粮确定'):
                self.stage = Stage.CLOSE
        elif self.stage is Stage.CLOSE:
            if tick.match(locator('explore_map', '式神录')):
                if self.result is Result.COMPLETE:
                    tick.click_area((102, 645, 52, 49))
                else:
                    tick.click_area((1158, 61, 30, 28))
                self.stage = Stage.DONE
        return CONTINUE

    def _fill(self, tick):
        full = bool(tick.match(locator('explore_fodder', '数量满')))
        candidates = tick.match(locator('explore_fodder', '狗粮未选择图色')).boxes
        action = choose_candidate(len(candidates), full, self.attempts, self.slides)
        if action is Choice.CONFIRM:
            self.result = Result.COMPLETE if full else Result.EXHAUSTED
            self.stage = Stage.CONFIRM
        elif action is Choice.SWIPE:
            tick.swipe([(1025, 584), (204, 584)], duration=1000)
            self.slides += 1
            self.attempts += 1
        else:
            left, top, width, height = candidate_area(candidates[0])
            point = (left + width // 2, top + height // 2)
            tick.click(point, duration=900)
            self.attempts += 1


# ── 章节、战斗、宝箱、退出规则 ──────────────────────────────────
# Exploration progress and chapter entry, battle, chest and exit actions.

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
# Exploration search execution; preserves the 2026-11-13 retry/stability policy.

def step(tick, run, settings, navigator):
    if navigator.detect(tick) is not Scene.EXPLORE_MAP:
        run.stable_since = None
        return CONTINUE
    if settings.stop_when_tickets_full and any_hit(tick, 'raid_ticket_full_dialog', ('突破满票', '结界挑战券满')):
        run.exit_reason = ExitReason.LIMIT
        run.enter(Phase.EXIT, tick)
        return CONTINUE
    if run.stable_since is None:
        run.stable_since = now(tick)
        return CONTINUE
    if now(tick) - run.stable_since < 750:
        return CONTINUE
    markers = {'chest': '局内宝箱', 'boss': '大怪', 'small': '小怪'}
    visible = {name for name, key in markers.items() if tick.match(locator('探索', key))}
    action = search.choose(visible, run.swipes)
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
        explain(tick, f'画面里没有怪，向右滑动继续找（第 {run.swipes}/4 次）')
        run.stable_since = None
    elif action is search.SearchAction.BOSS:
        click(tick, 'explore_map', '大怪')
        start_battle(tick, run, Monster.BOSS)
    elif action is search.SearchAction.SMALL:
        hit = tick.match(locator('explore_map', '小怪'))
        boxes = hit.boxes or (hit.box,)
        target = search.steady_box(run.small_boxes, boxes)
        run.small_boxes = boxes
        if target is None and run.unsteady < search.MAX_UNSTEADY_CHECKS:
            run.unsteady += 1
            # Bounded by MAX_UNSTEADY_CHECKS, so waiting does not use up the phase timeout.
            run.since = now(tick)
            return CONTINUE
        tick.click_area(target or boxes[0])
        start_battle(tick, run, Monster.SMALL)
    return CONTINUE

def start_battle(tick, run, monster):
    run.progress = BattleProgress(monster=monster)
    run.small_boxes = ()
    run.unsteady = 0
    run.attacks += 1
    run.swipes = 0
    run.enter(Phase.BATTLE, tick)


# ── 主循环 ──────────────────────────────────────────────────────

# Auto.js 探索核心.js: a monster click that leaves the map unchanged for 2 s
# (small) is treated as not effective and searching resumes; a boss is clicked
# again every 5 s. Monsters walk, so a miss is normal. Consecutive misses are
# bounded here so a broken click target cannot loop forever.
SMALL_MISS_MS = 2000
BOSS_RETRY_MS = 5000
MAX_CONSECUTIVE_MISSES = 5



MONSTER_NAMES = {Monster.SMALL: '小怪', Monster.BOSS: '首领'}


class ExplorationHandler:
    def __init__(self, spec, settings, navigator):
        self.spec = spec
        self.settings = settings
        # context= owns initial entry. Gameplay can end/re-enter a chapter, so
        # those transitions use the very same App graph, never a private graph.
        self.navigator = navigator
        self.last_run = None
        self._tell = PhaseTeller(self._describe)

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        result = self._tick(tick)
        self._tell(tick, tick.state['battle'])
        return result

    def exit_text(self, run):
        if run.exit_reason is ExitReason.BOSS:
            return '首领已击败，本章完成'
        if run.exit_reason is ExitReason.SEARCH_EXHAUSTED:
            return '向右滑了 4 次仍没找到怪，本章没有可打的了'
        if run.exit_reason is ExitReason.FAILURE:
            return '战斗失败，停止探索'
        if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
            return f'连续 {MAX_CONSECUTIVE_MISSES} 次点怪都没进入战斗'
        return '突破券已满，按设置停止探索'

    def _describe(self, run, phase):
        s = self.settings
        # Each rule is spelled out the first time; later rounds only give the progress.
        told = run.__dict__.setdefault('rules_told', set())
        first = phase not in told
        told.add(phase)
        if phase is Phase.LOCK:
            return '检查探索阵容：未上锁先锁上（防止误换式神），再开始找怪' if first else ''
        if phase is Phase.FODDER:
            return f'狗粮需要更换（fodder = {s.fodder}）：先换狗粮再继续'
        if phase is Phase.SEARCH:
            if first:
                return (f'在地图上找怪（已打 {run.attacks} 场）：优先宝箱，其次首领，再次小怪；'
                        '都没有就向右滑动，滑 4 次仍没有则退出本章')
            return f'继续找怪（已打 {run.attacks} 场）'
        if phase is Phase.BATTLE:
            monster = MONSTER_NAMES.get(run.progress.monster, '怪')
            if first:
                return f'点了{monster}，等进入战斗（第 {run.attacks} 场）；地图 2 秒没变说明没点中（怪会走动）'
            return f'点了{monster}，开始第 {run.attacks} 场'
        if phase is Phase.RESULT:
            return '战斗结算中，等回到地图后计数' if first else ''
        if phase is Phase.CHEST:
            return '看到宝箱，先去拾取'
        if phase is Phase.EXIT:
            return f'退出本章：{self.exit_text(run)}'
        if phase is Phase.LIST_CHEST:
            return (f'回到章节列表：有章节宝箱先领；再判断是否继续（通关 {run.completed}/{s.times} 章，'
                    f'已进入 {run.entries} 次）')
        if phase is Phase.ENTER:
            return f'进入第 {s.chapter} 章（第 {run.entries + 1} 次进入）'
        if phase is Phase.FINISHED:
            tail = f'；没达到目标的原因：{run.reason}' if run.reason else ''
            return f'探索结束：通关 {run.completed}/{s.times} 章，共战斗 {run.attacks} 场{tail}'
        return ''

    def _tick(self, tick):
        if 'battle' not in tick.state:
            tick.state['battle'] = ExploreRun(since=now(tick))
        run = tick.state['battle']
        self.last_run = run
        resumed(run, tick)
        if tick.state.pop('recovered_to_home', False):
            raise RuntimeError('Exploration interrupted; battle result unknown')
        if run.phase is Phase.FINISHED:
            return DONE
        limit = self.settings.battle_timeout_ms if run.phase is Phase.BATTLE else self.settings.wait_timeout_ms
        if now(tick) - run.since > limit:
            raise TimeoutError(f'Exploration {run.phase.name} timed out; inspect screen before continuing')
        if run.phase in (Phase.BATTLE, Phase.RESULT):
            result = settlement_step(tick, success=self.spec.success, failure=self.spec.failure)
            if result in (Outcome.SUCCESS, Outcome.FAILURE) and run.phase is Phase.BATTLE:
                run.outcome = result
                run.enter(Phase.RESULT, tick)
            if result is not Outcome.NONE:
                return CONTINUE
        return {
            Phase.LOCK: self._lock,
            Phase.FODDER: self._fodder,
            Phase.SEARCH: self._search,
            Phase.BATTLE: self._battle,
            Phase.RESULT: self._result,
            Phase.CHEST: self._chest,
            Phase.EXIT: self._exit,
            Phase.LIST_CHEST: self._list_chest,
            Phase.ENTER: self._enter,
        }[run.phase](tick, run)

    def _lock(self, tick, run):
        if self.navigator.detect(tick) is not Scene.EXPLORE_MAP:
            return CONTINUE
        if self.settings.fodder != 'off' and tick.match(locator('explore_rotation', '未开启自动轮换')):
            if run.fodder is None or run.fodder.result is not FodderResult.EXHAUSTED:
                run.fodder = FodderReplacement(self.settings.fodder)
                run.enter(Phase.FODDER, tick)
                return CONTINUE
        if lock_team_step(tick, '探索', ('阵容未上锁',), ('探索阵容上锁',)):
            return CONTINUE
        run.enter(Phase.SEARCH, tick)
        return CONTINUE

    def _fodder(self, tick, run):
        if run.fodder(tick) is DONE:
            phase = Phase.LOCK if run.fodder.result is FodderResult.EXHAUSTED else Phase.SEARCH
            run.enter(phase, tick)
        return CONTINUE

    def _search(self, tick, run):
        return step(tick, run, self.settings, self.navigator)

    def _battle(self, tick, run):
        if run.progress.entered:
            battle_step(tick, run.progress, self.settings.prepare_stable_ms)
            return CONTINUE
        if self.navigator.detect(tick) is not Scene.EXPLORE_MAP:
            # Leaving the map is the legacy signal that the battle started.
            run.progress.entered = True
            run.misses = 0
            battle_step(tick, run.progress, self.settings.prepare_stable_ms)
            return CONTINUE
        if run.stable_since is None:
            run.stable_since = now(tick)
            return CONTINUE
        is_boss = run.progress.monster is Monster.BOSS
        if now(tick) - run.stable_since < (BOSS_RETRY_MS if is_boss else SMALL_MISS_MS):
            return CONTINUE
        run.misses += 1
        explain(tick, f'点了怪但没进入战斗（第 {run.misses}/{MAX_CONSECUTIVE_MISSES} 次没点中），回地图重新找；'
                      '这次不计入战斗场数')
        if run.misses >= MAX_CONSECUTIVE_MISSES:
            run.exit_reason = ExitReason.START_NOT_CONFIRMED
            run.enter(Phase.EXIT, tick)
            return CONTINUE
        if is_boss and click(tick, 'explore_map', '大怪'):
            run.stable_since = None
            return CONTINUE
        # No battle started, so the click does not count as a battle.
        run.attacks -= 1
        run.enter(Phase.SEARCH, tick)
        return CONTINUE

    def _result(self, tick, run):
        scene = self.navigator.detect(tick)
        if scene not in (Scene.EXPLORE_MAP, Scene.EXPLORE_CHAPTER, Scene.EXPLORE):
            return CONTINUE
        victories, chapters = counts(run.progress.monster, run.outcome is Outcome.SUCCESS)
        run.victories += victories
        run.completed += chapters
        monster = MONSTER_NAMES.get(run.progress.monster, '怪')
        won = '胜利' if run.outcome is Outcome.SUCCESS else '失败'
        explain(tick, f'第 {run.attacks} 场（{monster}）{won}；累计胜 {run.victories} 场，'
                      f'通关 {run.completed}/{self.settings.times} 章（只有打赢首领才算通关一章）')
        if run.outcome is Outcome.FAILURE:
            run.exit_reason = ExitReason.FAILURE
        elif run.progress.monster is Monster.BOSS:
            run.exit_reason = ExitReason.BOSS
        else:
            run.enter(Phase.LOCK, tick)
            return CONTINUE
        run.enter(Phase.EXIT, tick)
        return CONTINUE

    def _chest(self, tick, run):
        if run.chest_state is ChestState.FIND:
            scene = self.navigator.detect(tick)
            if scene not in (Scene.EXPLORE_MAP, Scene.EXPLORE):
                return CONTINUE
            found = pickup_chest(tick, scene is Scene.EXPLORE_MAP)
            run.chest_state = chest_action(run.chest_state, {'chest'} if found else set())
        elif run.chest_state is ChestState.REWARD:
            if reward_step(tick) is Outcome.SUCCESS:
                run.chest_state = chest_action(run.chest_state, {'reward'})
        elif run.chest_state is ChestState.RETURN:
            if reward_step(tick) is not Outcome.NONE:
                return CONTINUE
            if self.navigator.detect(tick) in (Scene.EXPLORE_MAP, Scene.EXPLORE):
                run.chest_state = chest_action(run.chest_state, {'page'})
        if run.chest_state is ChestState.DONE:
            run.enter(run.chest_return, tick)
        return CONTINUE

    def _exit(self, tick, run):
        if exit_step(tick, self.navigator) is NavigationState.READY:
            run.enter(Phase.LIST_CHEST, tick)
        return CONTINUE

    def _list_chest(self, tick, run):
        if self.navigator.detect(tick) is not Scene.EXPLORE:
            return CONTINUE
        if tick.match(locator('explore', '宝箱')):
            run.chest_return = Phase.LIST_CHEST
            run.chest_state = ChestState.FIND
            run.enter(Phase.CHEST, tick)
            return CONTINUE
        if now(tick) - run.since < 2000:
            return CONTINUE
        tickets_full = self.settings.stop_when_tickets_full and any_hit(tick, 'raid_ticket_full_dialog', ('突破满票', '结界挑战券满'))
        if tickets_full:
            run.exit_reason = ExitReason.LIMIT
        if run.exit_reason in (ExitReason.LIMIT, ExitReason.FAILURE, ExitReason.START_NOT_CONFIRMED) or run.completed >= self.settings.times:
            run.reason = self._stop_reason(run, tickets_full)
            run.enter(Phase.FINISHED, tick)
            if run.exit_reason is ExitReason.FAILURE:
                raise RuntimeError('Exploration lost; returned to chapter list')
            if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
                raise RuntimeError('Exploration attack did not start; returned to chapter list')
            return DONE
        run.enter(Phase.ENTER, tick)
        # A chapter is finished and the chapter list is settled: the one safe place to hand over.
        return round_boundary(run, self.spec)

    def _stop_reason(self, run, tickets_full):
        """Explain why exploration stopped before reaching the requested chapter count."""
        if run.completed >= self.settings.times:
            return ''
        if tickets_full:
            return '突破券已满，按设置停止探索'
        return ''

    def _enter(self, tick, run):
        if self.navigator.ensure(Scene.EXPLORE_MAP, tick) is NavigationState.READY:
            run.entries += 1
            run.swipes = 0
            run.enter(Phase.LOCK, tick)
        return CONTINUE

FodderResult = Result
