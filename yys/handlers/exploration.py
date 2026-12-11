"""探索主状态机与章节地图操作。"""

from maaplus import CONTINUE, DONE, NavigationState, point

from .. import decisions as search
from ..dungeon_choices import EXPLORATION_DIFFICULTIES
from ..logic import explain
from ..navigation import Scene, detect_scene_among, scene_is
from ..presets import EXPLORATION_PRESET_ENTRY, optional_step, panel
from ..steps import boxes, fight, lock_team_step, make_buff_script, now, Outcome, resumed, round_boundary, step as settlement_step
from ..ui import click, locator
from ..ui.screens.courtyard.explore import ExploreUI
from .common import center, HandlerResult, Status
from .exploration_chapter import (
    CHAPTER_LOAD_MS as CHAPTER_LOAD_MS, CHAPTER_NUMBERS as CHAPTER_NUMBERS,
    DIFFICULTY_SWITCH_MS as DIFFICULTY_SWITCH_MS, DIFFICULTY_TABS as DIFFICULTY_TABS,
    ChapterEntry as ChapterEntry, ChapterNavigation as ChapterNavigation, ChapterPhase, ExitAction,
    TICKETS_FULL_REASON, chapter_difficulty as chapter_difficulty, chapter_number as chapter_number,
    ensure_exploration_map, exit_action, start_exploration_chapter as start_exploration_chapter,
    switch_chapter_difficulty as switch_chapter_difficulty, tickets_full,
)
from .exploration_fodder import (
    FODDER_BATCH_SIZE as FODDER_BATCH_SIZE, FODDER_EDITOR, FODDER_FILTERS as FODDER_FILTERS,
    FODDER_SCROLLS as FODDER_SCROLLS, FodderReplacement, ROTATION, Result, Stage as Stage,
    candidate_area as candidate_area, fodder_count as fodder_count, rotation_enabled,
)
from .exploration_progress import ACTIVE_BATTLE_PHASES, BattleProgress, ChestState, ExitReason, ExploreRun, Monster, Phase, chest_action, counts
from .glutton_feed import Decision as Decision, GluttonFeed as GluttonFeed, GluttonStage as GluttonStage, decide as decide


def reward_step(tick):
    return settlement_step(tick, success=('宝箱奖励',), failure=(), intermediate=())


def pickup_chest(tick, in_map):
    return click(tick, '探索', '局内宝箱' if in_map else '宝箱')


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


MAP_EMPTY_WAIT_MS = 750
LIST_CHEST_SETTLE_MS = 2000


def experience_target(swords, scrolls):
    """Associate an orbiting bonus with the sword above its monster on the 1280px map."""
    for scroll in scrolls:
        x, y = center(scroll)
        nearby = []
        for sword in swords:
            sx, sy = center(sword)
            dx, dy = abs(x - sx), y - sy
            if dx <= 100 and 70 <= dy <= 175:
                nearby.append((dx ** 2 + (dy - 125) ** 2, sword))
        # Do not guess ownership when two moving monsters overlap.
        nearby.sort()
        if nearby and (len(nearby) == 1 or nearby[1][0] - nearby[0][0] > 900):
            return nearby[0][1]
    return None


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

    target = None
    if settings.monster_filter == 'all':
        action = search.choose(visible, run.swipes)
    elif visible('chest'):
        action = search.SearchAction.CHEST
    else:
        swords = boxes(tick.match(locator('explore_map', '小怪')))
        target = experience_target(swords, boxes(tick.match(locator('explore_map', '经验UP'))))
        if target is not None:
            action = search.SearchAction.SMALL
        elif settings.monster_filter == 'exp_only':
            action = search.choose((), run.swipes)
        else:
            action = search.choose(lambda name: bool(swords) if name == 'small' else name == 'boss' and visible('boss'),
                                   run.swipes)
            if action is search.SearchAction.SMALL:
                other_bonuses = (*boxes(tick.match(locator('explore_map', '掉落UP'))),
                                 *boxes(tick.match(locator('explore_map', '金币UP'))))
                target = experience_target(swords, other_bonuses)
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
        run.exit_reason = ExitReason.EXP_EXHAUSTED if settings.monster_filter == 'exp_only' else ExitReason.SEARCH_EXHAUSTED
        run.enter(Phase.EXIT, tick)
    elif action is search.SearchAction.SWIPE:
        search.swipe(tick)
        run.swipes += 1
        run.stable_since = None
    elif action is search.SearchAction.BOSS:
        if click(tick, 'explore_map', '大怪'):
            start_battle(tick, run, Monster.BOSS, count_attempt=not settings.start_wait_seconds)
    elif action is search.SearchAction.SMALL:
        clicked = (tick.click_area(target, resolver=point.center) if target is not None else
                   tick.match(locator('explore_map', '小怪')).click(resolver=point.center))
        if clicked:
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
        self.budget_battle_limit = None
        # Initial entry and later rounds verify the chosen chapter through the App graph.
        self.navigator = navigator
        self.last_run = None
        self.result = None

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
        if run.exit_reason is ExitReason.STAMINA_BUDGET:
            return '探索已用完本次体力预算，返回章节列表'
        if run.exit_reason is ExitReason.EXP_EXHAUSTED:
            return '已完成本章经验怪搜索，返回章节列表'
        if run.exit_reason is ExitReason.SEARCH_EXHAUSTED:
            return '向右滑了 4 次仍没找到怪，本章没有可打的了'
        if run.exit_reason is ExitReason.FAILURE:
            return '战斗失败，停止探索'
        if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
            return f'连续 {MAX_CONSECUTIVE_MISSES} 次点怪都没进入战斗'
        return TICKETS_FULL_REASON

    def _tick(self, tick):
        if 'battle' not in tick.state:
            self.result = None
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
        if run.phase in (Phase.BUFF_ON, Phase.BUFF_OFF):
            if run.buff_script(tick) is DONE:
                run.buffs_active = run.phase is Phase.BUFF_ON
                run.buff_script = None
                if not run.buffs_active:
                    return self._finish(tick, run)
                run.enter(Phase.LOCK, tick)
            return CONTINUE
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
        if self.settings.buffs and not run.buffs_active:
            run.buff_script = make_buff_script(self.settings.buffs, True, self.settings.wait_timeout_ms)
            run.enter(Phase.BUFF_ON, tick)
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
            run.defeats += 1
            run.exit_reason = ExitReason.FAILURE
        elif tickets_full(tick, self.settings):
            run.exit_reason = ExitReason.TICKETS_FULL
        elif self.budget_battle_limit is not None and run.victories + run.defeats >= self.budget_battle_limit:
            run.exit_reason = ExitReason.STAMINA_BUDGET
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
        if run.exit_reason is ExitReason.EXP_EXHAUSTED:
            run.completed += 1
        if (run.exit_reason in (ExitReason.TICKETS_FULL, ExitReason.STAMINA_BUDGET, ExitReason.FAILURE, ExitReason.START_NOT_CONFIRMED)
                or run.completed >= self.settings.times):
            if run.buffs_active:
                run.buff_script = make_buff_script(self.settings.buffs, False, self.settings.wait_timeout_ms)
                run.enter(Phase.BUFF_OFF, tick)
                return CONTINUE
            return self._finish(tick, run)
        run.enter(Phase.ENTER, tick)
        # A chapter is finished and the chapter list is settled: the one safe place to hand over.
        return round_boundary(run, self.spec)

    def _finish(self, tick, run):
        run.enter(Phase.FINISHED, tick)
        if run.exit_reason is ExitReason.FAILURE:
            raise RuntimeError('Exploration lost; returned to chapter list')
        if run.exit_reason is ExitReason.START_NOT_CONFIRMED:
            raise RuntimeError('Exploration attack did not start; returned to chapter list')
        if run.exit_reason is ExitReason.TICKETS_FULL and run.completed < self.settings.times:
            run.reason = (TICKETS_FULL_REASON if self.settings.ticket_trigger_threshold == 30 else
                          f'突破券达到清票阈值 {self.settings.ticket_trigger_threshold} 张，按设置停止探索')
            self.result = HandlerResult(Status.COMPLETED if run.completed else Status.SKIPPED, run.reason,
                                        {'tickets_full': True, 'target': self.settings.times, 'completed': run.completed})
        if self.budget_battle_limit is not None:
            spent = run.victories + run.defeats
            if self.result is None:
                run.reason = self.exit_text(run) if run.exit_reason is ExitReason.STAMINA_BUDGET else ''
                self.result = HandlerResult(Status.COMPLETED, run.reason, {'stamina_battles': spent})
            else:
                self.result.details['stamina_battles'] = spent
        return DONE

    def _enter(self, tick, run):
        if self.settings.stop_when_tickets_full and tick.match(ExploreUI.顶栏突破券图标):
            if tickets_full(tick, self.settings):
                run.exit_reason = ExitReason.TICKETS_FULL
                run.enter(Phase.LIST_CHEST, tick)
                return CONTINUE
            if tick.state.get('explore_ticket_reading'):
                return CONTINUE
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
            run.exit_reason = None
            run.misses = 0
            run.fodder = None
            run.enter(Phase.LOCK, tick)
            return self._map(tick, run)
        return CONTINUE
