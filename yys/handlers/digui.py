from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from re import fullmatch
from maaplus import CONTINUE
from ..decisions import choose_digui, daily_target
from ..dungeon_choices import DIGUI_MAX_LEVEL
from ..navigation import Scene
from ..steps import boxes, Marking, now, ocr_rows, Outcome, require_transition, share, stable_reading, stable_row, wait_for
from ..presets import DIGUI_PRESET_ENTRY, apply, panel
from ..ui import any_hit, click, click_any, locator
from ..ui.digui import CARDS, marker
from ..ui.screens.digui.digui_challenge import DiguiChallengeUI
from .common import center, CountedHandler, navigate, Status
from .dungeon import BattleResult, BattleRun, Hook, Phase, challenge, fight, lock


# ── 地鬼选择 ────────────────────────────────────────────────────

def daily_slots(tick):
    if not tick.match(locator('digui_filter', '今日挑战栏已展开')):
        return None
    remaining = len(boxes(tick.match(locator('digui_filter', '未选择'))))
    locked = bool(tick.match(locator('digui_filter', '第三位需一万声望')))
    return min(3, remaining), locked


def available(s, navigator, timeout):
    next_click = 0

    def read_slots(tick):
        nonlocal next_click
        slots = daily_slots(tick)
        if slots is not None:
            return slots
        if now(tick) >= next_click:
            if click(tick, 'digui_filter', '今日挑战'):
                next_click = now(tick) + 2500
            elif outside_digui(tick):
                navigator.ensure(Scene.DIGUI, tick)

    found = yield from wait_for_selection(s, read_slots, timeout)
    if found is None:
        # A click just before the deadline can finish opening the strip on the final frame.
        found = daily_slots(s.tick)
    if found is None:
        raise TimeoutError('未确认地域鬼王今日挑战栏已展开，剩余挑战位未知')
    return found


def outside_digui(tick):
    return (tick.match(locator('加成管理', '探索主界面加成'))
            or tick.match(locator('庭院灯笼', '加成')))


def wait_for_selection(s, observe, timeout):
    started = now(s.tick)
    while True:
        current = now(s.tick)
        paused_at = s.tick.state.pop('network_resumed_from', None)
        if paused_at is not None:
            started += max(0, current - max(started, paused_at))
        if s.tick.state.pop('recovered_to_home', False):
            started = current
        if current - started > timeout:
            return None
        result = observe(s.tick)
        if result:
            return result
        yield CONTINUE


def hot_list(s, navigator, timeout):
    next_click = 0

    def open_list(tick):
        nonlocal next_click
        if tick.match(locator('digui_filter', '热门')):
            return True
        if now(tick) >= next_click:
            if click(tick, 'digui_filter', '热门一') or click(tick, 'digui_filter', '筛选'):
                next_click = now(tick) + 1500
            elif outside_digui(tick):
                navigator.ensure(Scene.DIGUI, tick)
        return False

    if not (yield from wait_for_selection(s, open_list, timeout)):
        raise TimeoutError('等待地域鬼王热门列表超时')


def page_marker(page):
    return locator('digui_hot_list', ('热门列表上半', '热门列表下半')[page])


def hot_page_box(tick, page):
    if tick.match(locator('digui_filter', '热门')):
        hit = tick.match(page_marker(page))
        if hit:
            return hit.box


def show_page(s, page):
    if not s.tick.match(locator('digui_filter', '热门')):
        return False
    if hot_page_box(s.tick, page):
        return True
    points = [(1000, 648), (1000, 211)]
    s.tick.swipe(points if page else points[::-1], duration=600)
    yield CONTINUE
    return (yield from stable_row(s, lambda tick: hot_page_box(tick, page), 1000)) is not None


class HotListUnconfirmed(RuntimeError):
    pass


class Selection:
    def __init__(self, extreme, hot_rank=0):
        self.hot_rank = hot_rank
        self.bounty_checked = not extreme or hot_rank != 0
        self.selected = set()
        self.rejected = set()
        self.bounties = set()

    def indices(self, page):
        return [card['index'] for card in CARDS[page]
                if self.hot_rank == 0 or card['index'] + 1 == self.hot_rank]

    def visible(self, tick, page, bounty_only):
        indices = self.indices(page)
        bounties = self.bounties
        if bounty_only:
            # Remember every visible bounty even when the first one is selected.
            bounties = {index for index in indices if tick.match(marker('bounty', page, index))}
            self.bounties.update(bounties)
        return choose_digui(indices, lambda index: tick.match(marker('challenge', page, index)),
                            self.selected, self.rejected, bounties, bounty_only=bounty_only)

    def find(self, s):
        if not self.bounty_checked:
            for page in (0, 1):
                if not (yield from show_page(s, page)):
                    raise HotListUnconfirmed
                index = self.visible(s.tick, page, True)
                if index is not None:
                    return page, index
            self.bounty_checked = True

        excluded = self.selected | self.rejected | self.bounties
        pages = (1, 0) if self.hot_rank and hot_page_box(s.tick, 1) else (0, 1)
        for page in pages:
            if all(index in excluded for index in self.indices(page)):
                continue
            if not (yield from show_page(s, page)):
                raise HotListUnconfirmed

            def loaded_card(tick):
                if not hot_page_box(tick, page):
                    raise HotListUnconfirmed
                if (index := self.visible(tick, page, False)) is not None:
                    return page, index

            found = (yield from wait_for_selection(s, loaded_card, 1000)) or loaded_card(s.tick)
            if found is not None:
                return found
        return None


SLIDER_FIRST_X = 186
SLIDER_LAST_X = 532


def level_x(level):
    return SLIDER_FIRST_X + round((level - 1) * (SLIDER_LAST_X - SLIDER_FIRST_X) / (DIGUI_MAX_LEVEL - 1))


def normal_level(tick):
    if tick.match(DiguiChallengeUI.普):
        return None
    knob = tick.match(DiguiChallengeUI.滑块)
    if not knob:
        return None
    x, _ = center(knob.box)
    if abs(x - SLIDER_FIRST_X) <= 3 and tick.match(DiguiChallengeUI.一级):
        return 1
    text = tick.match(DiguiChallengeUI.难度等级).text
    if not text:
        return None
    level = int(text)
    if 1 <= level <= DIGUI_MAX_LEVEL and abs(x - level_x(level)) <= 3:
        return level
    return None


def wait_for_level(s, timeout, *, different_from=None):
    previous = None

    def read(tick):
        nonlocal previous
        level = normal_level(tick)
        confirmed = level if level == previous and level != different_from else None
        previous = level
        return confirmed

    return (yield from wait_for_selection(s, read, timeout))


def move_level(tick, current, target):
    change = target - current
    if abs(change) <= 2 and 1 < target < DIGUI_MAX_LEVEL:
        if click(tick, 'digui_challenge', '难度加号' if change > 0 else '难度减号'):
            return True
    knob = tick.match(DiguiChallengeUI.滑块)
    if not knob:
        return False
    x, y = center(knob.box)
    destination = {1: SLIDER_FIRST_X - 14, DIGUI_MAX_LEVEL: SLIDER_LAST_X + 14}.get(target, level_x(target))
    return tick.swipe([(int(x), int(y)), (destination, int(y))], duration=300)


class ExtremeUnavailable(RuntimeError):
    """The current boss is on its ordinary page and has no extreme entry."""


def challenge_modifiers(tick):
    lines = tuple(text for text, _ in ocr_rows(tick.match(DiguiChallengeUI.挑战词条))
                  if text.strip(' ：:') not in ('挑战条件', '条件'))
    return lines or None


def allowed_modifiers(lines, excluded):
    return bool(lines and not any(word in text for word in excluded for text in lines))


def mode_switch(tick, extreme):
    entry, other = (DiguiChallengeUI.极, DiguiChallengeUI.普) if extreme else (DiguiChallengeUI.普, DiguiChallengeUI.极)
    return bool(tick.match(entry)) and not tick.match(other)


def mode_selected(tick, extreme):
    # The switch names the destination. An ordinary-only page instead has the level slider.
    return mode_switch(tick, not extreme) or (not extreme and normal_level(tick) is not None)


def verify_difficulty(tick, extreme, requested):
    if extreme:
        if not mode_selected(tick, True):
            raise RuntimeError('未确认地域鬼王极境，已停止挑战')
        return
    actual = normal_level(tick)
    if actual != requested:
        raise RuntimeError(f'未确认地域鬼王普通 {requested} 级，当前识别为 {actual or "未知"}')
    return actual


def select_mode(s, extreme):
    if mode_selected(s.tick, extreme):
        return
    previous = False

    def confirmed(tick):
        nonlocal previous
        selected = mode_selected(tick, extreme)
        ready = selected and previous
        previous = selected
        return ready

    def observe(tick):
        if confirmed(tick):
            return 'selected'
        if mode_switch(tick, extreme):
            return 'switch'

    action = yield from wait_for_selection(s, observe, 1500)
    if action == 'selected':
        return
    name = '极境' if extreme else '普通'
    if action is None:
        if (extreme and normal_level(s.tick) is not None and s.tick.match(DiguiChallengeUI.地鬼挑战按钮)
                and not s.tick.match(DiguiChallengeUI.极)):
            raise ExtremeUnavailable('当前鬼王未显示极境入口')
        raise TimeoutError(f'未识别到地域鬼王「{name}」难度或切换入口')

    switch = '极' if extreme else '普'
    for _ in range(2):
        if mode_switch(s.tick, extreme) and click(s.tick, 'digui_challenge', switch):
            previous = False
            yield CONTINUE
        if (yield from wait_for_selection(s, confirmed, 2300)):
            return
    raise TimeoutError(f'地域鬼王难度切换到「{name}」后未确认生效')


def difficulty(s, extreme, requested=1):
    yield from select_mode(s, extreme)
    if extreme:
        return

    current = normal_level(s.tick) or (yield from wait_for_level(s, 3000))
    for _ in range(5):
        if current == requested:
            return
        if current is None or not move_level(s.tick, current, requested):
            break
        yield CONTINUE
        settled = yield from wait_for_level(s, 2300, different_from=current)
        if settled is not None:
            current = settled
        elif normal_level(s.tick) != current:
            break
    if current != requested:
        raise TimeoutError(f'调整地域鬼王难度后未确认普通 {requested} 级')


# ── 任务处理器 ─────────────────────────────────────────────────

def challenge_hour():
    return datetime.now(timezone(timedelta(hours=8))).hour >= 6


def preset_challenge_page(tick):
    return (not panel(tick) and tick.match(locator(*DIGUI_PRESET_ENTRY))
            and tick.match(locator('digui_challenge', '地鬼挑战按钮')))


@dataclass
class DiguiRun(BattleRun):
    remaining: int = 0
    third_slot_locked: bool = False
    progress_target: int | None = None
    selection: Selection | None = None
    card_index: int | None = None
    filtered: int = 0
    favorites_added: int = 0
    retries: int = 0
    unavailable_extreme: int = 0
    preset_done: bool = False
    shared: bool = False
    failure: str = ''


class DiguiHandler(CountedHandler):
    run_type = DiguiRun

    @property
    def current_phase(self):
        run = self.last_run
        if run is None or run.phase is None:
            return None
        if run.phase == self.battle:
            return run.battle_phase
        return 'CLEANUP' if run.phase == self.cleanup else 'CONFIGURE'

    def start(self, s, run):
        if not challenge_hour():
            return self.finish(Status.SKIPPED, '地域鬼王 06:00–24:00 only', completed=0)
        config = self.settings
        run.remaining, run.third_slot_locked = yield from available(s, self.navigator, config.wait_timeout_ms)
        run.progress_target = daily_target(1 if config.hot_rank else config.times, run.remaining)
        run.selection = Selection(config.extreme, config.hot_rank)
        return self.prepare_challenge

    def prepare_challenge(self, s, run):
        if run.completed >= run.progress_target or run.remaining <= 0:
            return self.cleanup
        config = self.settings
        try:
            chosen = yield from self.select(s, run.selection)
        except HotListUnconfirmed:
            run.failure = '多次尝试后未确认地域鬼王热门榜或挑战入口'
            return self.cleanup
        if chosen is None:
            if config.hot_rank:
                run.failure = f'热门榜第 {config.hot_rank} 名当前不可挑战'
            else:
                run.failure = (f'已查看 {run.unavailable_extreme} 个地域鬼王，未找到可挑战的极境入口'
                               if run.unavailable_extreme else '热门榜没有可挑战的地域鬼王')
            return self.cleanup
        _, run.card_index = chosen
        try:
            yield from difficulty(s, config.extreme, config.normal_level)
        except ExtremeUnavailable:
            if config.hot_rank:
                run.failure = f'热门榜第 {config.hot_rank} 名未显示极境入口'
                return self.cleanup
            run.unavailable_extreme += 1
            yield from navigate(s, self.navigator, Scene.DIGUI, config.wait_timeout_ms)
            return self.prepare_challenge
        if run.card_index in run.selection.bounties:
            if run.selection.bounties <= (run.selection.selected | run.selection.rejected):
                run.selection.bounty_checked = True
        if config.avoid_modifiers:
            lines = yield from stable_reading(s, challenge_modifiers, config.wait_timeout_ms)
            if not allowed_modifiers(lines, config.avoid_modifiers):
                run.filtered += 1
                yield from navigate(s, self.navigator, Scene.DIGUI, config.wait_timeout_ms)
                return self.prepare_challenge
        rank = run.card_index + 1
        if config.extreme:
            self.explain(s, f'已确认热门榜第 {rank} 名 · 极境', extreme=True, hot_rank=rank)
        else:
            self.explain(s, f'已确认热门榜第 {rank} 名 · 普通 {config.normal_level} 级',
                         normal_level=config.normal_level, hot_rank=rank)
        if config.preset_enabled and not run.preset_done:
            if not (yield from wait_for(s, preset_challenge_page, config.wait_timeout_ms)):
                raise TimeoutError('未确认地域鬼王挑战页和队伍预设入口')
            yield from apply(s, config.preset, entry=DIGUI_PRESET_ENTRY)
            if not (yield from wait_for(s, preset_challenge_page, config.wait_timeout_ms)):
                raise TimeoutError('预设出战后未确认返回地域鬼王挑战页')
            run.preset_done = True
        if config.lock_team:
            yield from lock(s, '地域鬼王', ('地鬼解锁',), ('地鬼上锁',), config.wait_timeout_ms)
        run.retries = 0
        return self.battle

    def battle(self, s, run):
        config = self.settings

        def submit(tick, group, keys):
            level = verify_difficulty(tick, config.extreme, config.normal_level)
            if config.avoid_modifiers and not allowed_modifiers(challenge_modifiers(tick), config.avoid_modifiers):
                raise RuntimeError('挑战前未能确认地域鬼王词条仍符合筛选条件')
            selected = {'hot_rank': run.card_index + 1, 'extreme': config.extreme}
            if level is not None:
                selected['normal_level'] = level
            names = ocr_rows(tick.match(DiguiChallengeUI.地点标题))
            title = names[0][0].strip().rstrip('!！') if len(names) == 1 else ''
            if fullmatch(r'[\u3400-\u9fff·]{2,18}', title):
                selected['location'] = title
            if not click_any(tick, group, keys):
                return False
            run.active_battle.selection = selected
            return True

        s.tick.state['battle_attacks'] = run.attacks
        marker = Marking(config.mark, config.mark_position)
        started = now(s.tick)

        def mark_target(session, phase):
            if (phase is Phase.BATTLE and session.tick.match(locator('battle', '准备_检测在战斗场景'))
                    and marker.step(session.tick)):
                yield CONTINUE
                return Hook.HANDLED
            return Hook.NONE

        run.active_battle = BattleResult()
        result = yield from fight(s, config,
            page=lambda tick: any_hit(tick, 'digui_challenge', ('地鬼挑战按钮', '地鬼上锁')),
            start=lambda session: challenge(session, '地域鬼王', ('地鬼挑战按钮',), submit=submit),
            success=('通用达摩奖励',), max_misses=3, hook=mark_target if config.mark else None,
            progress=run.active_battle, entry_timeout_ms=config.start_wait_seconds * 1000)
        run.record_battle(result)
        if result.outcome is Outcome.SUCCESS:
            if (config.favorite_fast and now(s.tick) - started <= 30_000 and s.tick.match(DiguiChallengeUI.地鬼挑战按钮)
                    and not s.tick.match(DiguiChallengeUI.已收藏) and s.tick.match(DiguiChallengeUI.收藏)):
                yield from require_transition(s, 'digui_challenge', '收藏', lambda tick: tick.match(DiguiChallengeUI.已收藏))
                run.favorites_added += 1
            if config.share_reward and not run.shared:
                run.shared = yield from share(s, '地域鬼王', '分享战绩', config.wait_timeout_ms)
        elif result.outcome is Outcome.FAILURE and run.retries < config.failure_retries:
            run.retries += 1
            yield from difficulty(s, config.extreme, config.normal_level)
            return self.battle
        else:
            run.failure = result.reason or 'failure retry limit reached'
            if result.entry_timed_out:
                return self.finish_run(run)
        return self.refresh_cards

    def refresh_cards(self, s, run):
        config = self.settings
        yield from navigate(s, self.navigator, Scene.DIGUI, config.wait_timeout_ms)
        if run.failure:
            return self.cleanup

        # Count the locked slot as unfilled so an unlock cannot hide a new occupied slot.
        unfilled_before = run.remaining + run.third_slot_locked
        run.remaining, run.third_slot_locked = yield from available(s, self.navigator, config.wait_timeout_ms)
        if config.hot_rank or run.remaining + run.third_slot_locked < unfilled_before:
            run.completed += 1
        elif run.remaining:
            self.explain(s, f'本场胜利未占用新的挑战位，继续选择其他鬼王（剩余 {run.remaining} 位）',
                         remaining=run.remaining)
        if not config.hot_rank:
            run.progress_target = daily_target(config.times, run.completed + run.remaining)
        return self.prepare_challenge

    def cleanup(self, s, run):
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        return self.finish_run(run)

    def finish_run(self, run):
        status = Status.FAILED if run.failure else Status.COMPLETED
        if run.progress_target == 0:
            status = Status.SKIPPED
        reason = run.failure
        if not reason:
            reason = f'今日剩余 {run.remaining} 个可挑战位' if run.remaining else '今日可用挑战位已用完'
            if run.third_slot_locked:
                reason += '，第三个挑战位需 10000 声望'
        details = {'completed': run.completed, 'attacks': run.attacks, 'remaining': run.remaining, 'target': run.progress_target}
        if self.settings.favorite_fast or self.settings.avoid_modifiers:
            details.update(filtered=run.filtered, favorites_added=run.favorites_added)
        return self.finish(status, reason, **details)

    def select(self, s, selection):
        for _ in range(5):
            yield from hot_list(s, self.navigator, self.settings.wait_timeout_ms)
            try:
                chosen = yield from selection.find(s)
            except HotListUnconfirmed:
                continue
            if chosen is None:
                return None
            page, index = chosen
            target = marker('challenge', page, index)

            def challenge_box(tick):
                if hot_page_box(tick, page):
                    hit = tick.match(target)
                    if hit:
                        return hit.box

            for _ in range(3):
                box = yield from stable_row(s, challenge_box, 3000)
                if box is None:
                    if not hot_page_box(s.tick, page):
                        break
                    continue
                s.tick.state['digui_target'] = target
                try:
                    self.navigator.ensure(Scene.DIGUI_CHALLENGE, s.tick)
                finally:
                    s.tick.state.pop('digui_target', None)
                clicked_at = now(s.tick)
                yield CONTINUE

                def response(tick):
                    if tick.match(locator('digui_challenge', '地鬼挑战按钮')):
                        return 'opened'
                    hot = tick.match(locator('digui_filter', '热门'))
                    if outside_digui(tick) or (not hot and tick.match(locator('digui_filter', '筛选'))
                                               and tick.match(locator('digui_filter', '今日挑战'))):
                        return 'outside'
                    if now(tick) - clicked_at >= 3000 and challenge_box(tick):
                        return 'unchanged'

                outcome = yield from wait_for_selection(s, response, self.settings.wait_timeout_ms)
                if outcome == 'opened':
                    selection.selected.add(index)
                    return chosen
                if outcome == 'outside':
                    break
                if outcome is None:
                    raise TimeoutError('选中地域鬼王后未确认挑战页或返回热门列表')
            else:
                selection.rejected.add(index)
        raise HotListUnconfirmed
