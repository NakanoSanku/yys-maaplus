"""Task-local policies, state and execution for foster."""
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
import re
from datetime import datetime, timezone
import time
from maaplus import CONTINUE, TaskStatus
from yys.handlers.common import Handler, HandlerRun, Status, navigate, press
from yys.navigation import Scene, scene_is
from yys.persistence import FosterDeadline
from yys.settings import FOSTER_SEARCH_SCOPES, FOSTER_STRATEGIES
from yys.ui import locator
from yys.ui.ocr import remaining_text
from yys.steps import now, ocr_rows, stable, wait_for
from yys.ui.screens.foster.foster_countdown import FosterCountdownUI
from yys.ui.screens.foster.foster_friends import FosterListUI, ROW_AREAS, ROW_CENTERS
from yys.ui.screens.foster.foster_placement import FOSTER_ENTRY_AREA, FosterPlacementUI
from .foster_policy import (
    CARDS,
    PREFERRED_TYPES as PREFERRED_TYPES,
    PRIORITY as PRIORITY,
    REQUIRED_TYPES,
    REWARDS_BY_TYPE,
    TAB_TEXT,
    Candidate,
    CandidateUnavailable,
    _remaining_parts,
    delay_seconds,
    direct,
    parse_remaining as parse_remaining,
    rank,
    where,
)


PLACEMENT_PENDING = 'placement intent: outcome unknown'


def row_text(tick, marker, slot):
    values = [text for text, (_, y, _, h) in ocr_rows(tick.match(marker)) if abs(y + h / 2 - ROW_CENTERS[slot]) <= 45]
    return values[0] if len(values) == 1 else ''


def read_foster_timer(tick):
    if not tick.match(FosterCountdownUI.剩余时间):
        raise ValueError('寄养倒计时已不可见')
    text = remaining_text(tick)
    minutes, seconds = _remaining_parts(text)
    return text, minutes, seconds


def confirm_countdown(s, initial):
    ready_at = now(s.tick) + 600
    yield CONTINUE
    if now(s.tick) < ready_at:
        try:
            text, minutes, seconds = read_foster_timer(s.tick)
        except ValueError:
            pass  # The countdown may still be redrawing.
        else:
            # A nonzero seconds field keeps the minute stable through the ordinary 600ms window.
            if minutes == initial and seconds:
                return text, minutes, seconds
        yield CONTINUE
        while now(s.tick) < ready_at:
            yield CONTINUE
    return read_foster_timer(s.tick)


SCAN_TABS = {'all': (0, 1), 'friends': (0,), 'cross_region': (1,)}
TAB_AREAS = ((224, 95, 94, 61), (341, 94, 98, 61))
TAB_MARKERS = (FosterListUI.好友选中, FosterListUI.跨区选中)
ROW_MARKERS = (FosterListUI.首行选中, FosterListUI.第二行选中, FosterListUI.第三行选中, FosterListUI.第四行选中)
ROW_CARD_TYPES = {
    kind: tuple(replace(marker, roi=(538, y - 37, 77, 72)) for y in ROW_CENTERS)
    for kind, marker in (('太鼓', FosterListUI.好友行太鼓), ('斗鱼', FosterListUI.好友行斗鱼),
                         ('伞室内', FosterListUI.好友行伞室内))
}


def ready_list(tick):
    return bool(tick.match(FosterListUI.列表已就绪) and tick.match(FosterListUI.列表标题))


def empty_foster_slot(tick):
    return bool(tick.match(FosterPlacementUI.可寄养式神) and not tick.match(FosterPlacementUI.已寄养))


def active_tab(tick, tab):
    return ready_list(tick) and bool(tick.match(TAB_MARKERS[tab]))


def list_at_top(tick):
    thumb = tick.match(FosterListUI.列表顶部滑块)
    return bool(thumb and thumb.box and abs(thumb.box[1] - 177) <= 1)


def selected_slot(tick):
    return next((slot for slot, marker in enumerate(ROW_MARKERS) if tick.match(marker)), None)


def page_signature(tick):
    # The area between rows contains the purple selection border. Sample only the name bands.
    names = b''.join((tick.image[y - 13:y + 15:2, 332:538:3, 1] < 105).tobytes() for y in ROW_CENTERS)
    scroll = (tick.image[163:592:3, 179:198:2, 1] < 104).tobytes()
    return names, scroll


def first_card_match(tick, keys, label):
    markers = tuple(locator('foster_card', key) for key in keys)
    batch = getattr(tick.runtime, 'first_template_match', None)
    if batch is not None:
        winner = batch(tick.image, markers, label=label)
        if winner is not NotImplemented:
            return keys[winner] if winner is not None else None
    return next((key for key, marker in zip(keys, markers) if tick.match(marker)), None)


def read_reward(tick):
    card_type = first_card_match(tick, ('未配置', '太鼓', '斗鱼', '伞室内'), '寄养卡种')
    if card_type in ('未配置', '伞室内'):
        return card_type
    keys = REWARDS_BY_TYPE.get(card_type, CARDS)
    if card_type == '斗鱼':
        keys += ('斗鱼67现版',)
    reward = first_card_match(tick, keys, '寄养收益')
    return '斗鱼67' if reward == '斗鱼67现版' else reward


def row_shows_card_type(tick, slot, kind):
    markers = ROW_CARD_TYPES.get(kind)
    return slot is not None and markers is not None and bool(tick.match(markers[slot]))


def row_shows_other_type(tick, tab, slot, required):
    # Keep reading the available detail for the row that's already selected.
    if not active_tab(tick, tab) or selected_slot(tick) == slot:
        return False
    if row_shows_card_type(tick, slot, '伞室内'):
        return not any(row_shows_card_type(tick, slot, kind) for kind in REWARDS_BY_TYPE)
    if required is None:
        return False
    other = '斗鱼' if required == '太鼓' else '太鼓'
    return row_shows_card_type(tick, slot, other) and not row_shows_card_type(tick, slot, required)


@dataclass
class FosterRun(HandlerRun):
    chosen: Candidate | None = None
    alternates: list[Candidate] = field(default_factory=list)
    friend_names: dict[Candidate, str] = field(default_factory=dict)
    tab: int | None = None
    page: int = 0
    rejected: set[Candidate] = field(default_factory=set)
    candidate_pages: dict[tuple[int, int], tuple[bytes, bytes]] = field(default_factory=dict)
    scanned_rows: int = 0
    filtered_rows: int = 0
    reconciling: bool = False
    reused_list: bool = False
    scan_ms: dict[str, float] = field(default_factory=dict)

    def scan_counts(self):
        return {'scanned_rows': self.scanned_rows, 'filtered_rows': self.filtered_rows}

    @contextmanager
    def measure(self, phase):
        started = time.perf_counter()
        try:
            yield
        finally:
            self.scan_ms[phase] = self.scan_ms.get(phase, 0) + (time.perf_counter() - started) * 1000


class FosterHandler(Handler):
    run_type = FosterRun

    def __init__(self, settings, navigator, deadline=None, clock=time.time):
        super().__init__(settings, navigator)
        self.deadline = deadline or FosterDeadline()
        self.clock = clock

    @property
    def current_phase(self):
        phase = self.last_run.phase if self.last_run else None
        return f'FOSTER_{phase.__name__.upper()}' if phase else None

    def ready_to_reuse_list(self, tick, run):
        return ready_list(tick) and empty_foster_slot(tick) and (run.reconciling or list_at_top(tick))

    def start(self, s, run):
        run.reconciling = self.deadline.read().get('reason') == PLACEMENT_PENDING
        if s.tick.match(FosterCountdownUI.剩余时间) and scene_is(self.navigator, Scene.FOSTER_TIME, s.tick):
            return self.read_countdown
        if self.ready_to_reuse_list(s.tick, run):
            yield CONTINUE
            if self.ready_to_reuse_list(s.tick, run):
                if run.reconciling:
                    return self.record_empty
                run.reused_list = True
                return self.select_card
        yield from navigate(s, self.navigator, Scene.FOSTER, self.settings.wait_timeout_ms)
        return self.inspect_slot if run.reconciling else self.open_status

    def inspect_slot(self, s, run):
        if empty_foster_slot(s.tick):
            yield CONTINUE
            if scene_is(self.navigator, Scene.FOSTER, s.tick) and empty_foster_slot(s.tick):
                return self.record_empty
            yield from navigate(s, self.navigator, Scene.FOSTER, self.settings.wait_timeout_ms)
        return self.open_status

    def open_status(self, s, run):
        # No 智能放入: changing the account team is outside this flow's scope.
        if not s.tick.click_area(FOSTER_ENTRY_AREA):
            raise RuntimeError('未能打开寄养入口')
        yield CONTINUE
        yield from s.wait_any(FosterCountdownUI.剩余时间, FosterListUI.列表标题, locator('guild', '进入结界2'),
                              timeout=self.settings.wait_timeout_ms)
        if s.tick.match(FosterCountdownUI.剩余时间):
            return self.read_countdown
        return self.confirm_empty_list if run.reconciling else self.select_card

    def confirm_empty_list(self, s, run):
        empty_seen = False

        def checked(tick):
            nonlocal empty_seen
            if tick.match(FosterCountdownUI.剩余时间):
                return True
            # The timer may expire between checking the own panel and opening its entry.
            empty = ready_list(tick) and empty_foster_slot(tick)
            confirmed = empty and empty_seen
            empty_seen = empty
            return confirmed

        if not (yield from wait_for(s, checked, self.settings.wait_timeout_ms)):
            raise TimeoutError('寄养未确认倒计时或可寄养空位')
        return self.read_countdown if s.tick.match(FosterCountdownUI.剩余时间) else self.record_empty

    def record_empty(self, s, run):
        self.deadline.save(0, 'no active foster observed')
        self.explain(s, '已核对可寄养空位', reconciled_previous=run.reconciling)
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        return self.finish(reason='no active foster observed', reconciled_previous=run.reconciling)

    def read_countdown(self, s, run):
        started = now(s.tick)
        timeout = min(self.settings.wait_timeout_ms, 5_000)
        last_error = None
        while now(s.tick) - started <= timeout:
            try:
                first, initial, initial_seconds = read_foster_timer(s.tick)
                second, confirmed, seconds = yield from confirm_countdown(s, initial)
                if abs(initial - confirmed) > 1:
                    raise ValueError('寄养倒计时分钟读数不一致')
                delay = delay_seconds([initial, confirmed])
                if initial_seconds is not None and seconds is not None:
                    measured = confirmed * 60 + seconds
                    if abs(initial * 60 + initial_seconds - measured) <= 3:
                        delay = measured + 1  # Wait through the last displayed second.
                    elif initial != confirmed:
                        raise ValueError('寄养倒计时跨分钟读数不一致')
            except ValueError as error:
                last_error = error
                yield CONTINUE
            else:
                break
        else:
            raise RuntimeError('寄养倒计时读数未能核对') from last_error

        due = self.clock() + delay
        readings = [first, second]
        at = datetime.fromtimestamp(due).strftime('%m-%d %H:%M:%S')
        if run.chosen is not None:
            candidate = run.chosen.__dict__
            self.deadline.save(due, 'placement confirmed', readings=readings, candidate=candidate)
            result = self.finish(reason='placement confirmed', candidate=candidate, next_due=due, readings=readings,
                                 search_scope=self.settings.search_scope, **run.scan_counts())
            message = f'寄养成功，到期 {at}'
        else:
            self.deadline.save(due, 'already fostering', readings=readings)
            result = self.finish(reason='existing foster countdown read', next_due=due, readings=readings,
                                 reconciled_previous=run.reconciling)
            message = f'已在寄养，到期 {at}'
        self.explain(s, message, readings=readings, next_due=due, reconciled_previous=run.reconciling)
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        return result

    def select_card(self, s, run):
        strategy = FOSTER_STRATEGIES[self.settings.strategy]
        scope = self.settings.search_scope
        run.alternates = []
        try:
            candidates = yield from self.scan(s, run)
        finally:
            tab_ms, row_ms, page_ms = (round(run.scan_ms.get(phase, 0)) for phase in ('tab', 'row', 'page'))
            rows = f'扫描 {run.scanned_rows} 行'
            if run.filtered_rows:
                rows += f'，按卡种跳过 {run.filtered_rows} 行'
            self.explain(s, f'{FOSTER_SEARCH_SCOPES[scope]} · {rows} · 页签 {tab_ms}ms · 详情 {row_ms}ms · 翻页 {page_ms}ms',
                         search_scope=scope, rows=run.scanned_rows, filtered_rows=run.filtered_rows,
                         tab_ms=tab_ms, row_ms=row_ms, page_ms=page_ms)
        remaining = 3600 - self.clock() % 3600
        relaxed = remaining <= self.settings.relax_before_hour_seconds
        minimum = self.settings.relaxed_min_reward if relaxed else self.settings.min_reward
        ordered = rank([c for c in candidates if int(re.search(r'\d+$', c.reward).group()) >= minimum],
                       self.settings.strategy)
        priority = self.settings.trusted_friends
        if priority:
            ordered.sort(key=lambda c: priority.index(run.friend_names[c]) if run.friend_names.get(c) in priority else len(priority))
        if not ordered:
            card_type = REQUIRED_TYPES.get(self.settings.strategy, '可确认的')
            self.explain(s, f'未找到{card_type}结界卡，{self.settings.retry_seconds // 60} 分钟后再试')
            due = self.clock() + self.settings.retry_seconds
            if self.settings.relax_before_hour_seconds and not relaxed:
                due = min(due, self.clock() + remaining - self.settings.relax_before_hour_seconds)
            self.deadline.save(due, 'no usable cards')
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
            return self.finish(Status.SKIPPED, 'no usable friend barriers', next_due=due,
                               retry_source='no_usable_cards', search_scope=scope, **run.scan_counts())
        run.chosen = chosen = ordered[0]
        run.alternates = (ordered[1:] + run.alternates)[:self.settings.candidate_limit - 1]
        self.explain(s, f'选中 {chosen.reward}（{where(chosen)}）', strategy=strategy, candidates=len(candidates))
        return self.verify_candidate

    def verify_candidate(self, s, run):
        try:
            yield from self.select(s, run, run.chosen)
        except CandidateUnavailable as problem:
            self.explain(s, str(problem), candidate=run.chosen.reward)
            return self.next_candidate(run)
        yield from navigate(s, self.navigator, Scene.FOSTER_FRIEND, self.settings.wait_timeout_ms)
        return self.confirm_placement

    def next_candidate(self, run):
        run.rejected.add(run.chosen)
        run.tab = None  # Reestablish the saved list position before inspecting another row.
        if run.alternates:
            run.chosen = run.alternates.pop(0)
            return self.verify_candidate
        run.chosen = None
        return self.select_card

    def confirm_placement(self, s, run):
        chosen = run.chosen
        yield from self.open_confirmation(s)
        self.deadline.save(self.clock() + 6 * 3600, PLACEMENT_PENDING, candidate=chosen.__dict__)
        self.explain(s, '寄养已记录待确认', candidate=chosen.reward)
        yield from press(s, 'foster_placement', '结界卡确认', timeout=self.settings.wait_timeout_ms)
        return self.settlement

    def settlement(self, s, run):
        wait_confirm = locator('foster_wait_confirm', '候补确定')
        success = locator('foster_success', '寄养成功_友')
        empty_seen = False
        confirmed = False
        deadline = now(s.tick) + self.settings.wait_timeout_ms
        while now(s.tick) <= deadline:
            if s.tick.match(success):
                break
            if not confirmed and s.tick.match(wait_confirm):
                yield from press(s, 'foster_wait_confirm', '候补确定', self.settings.wait_timeout_ms)
                confirmed = True
                continue
            empty = ready_list(s.tick) and empty_foster_slot(s.tick)
            if empty and empty_seen:
                # Only a confirmed empty own slot permits another placement after an intent.
                run.reused_list = True
                self.deadline.save(0, 'placement unavailable')
                self.explain(s, '本次寄养未占到位置，继续选择其他候选')
                return self.next_candidate(run)
            empty_seen = empty
            yield CONTINUE
        else:
            raise TimeoutError('未确认寄养成功或自己的空位，保留待核对记录')
        # Keep the intent until the actual timer is read, so a retry only checks the slot.
        self.deadline.save(0, PLACEMENT_PENDING, candidate=run.chosen.__dict__)
        yield from navigate(s, self.navigator, Scene.FOSTER, self.settings.wait_timeout_ms)
        if not s.tick.click_area(FOSTER_ENTRY_AREA):
            raise RuntimeError('寄养成功后未能打开倒计时')
        yield CONTINUE
        yield from s.wait(FosterCountdownUI.剩余时间, timeout=self.settings.wait_timeout_ms)
        return self.read_countdown

    def open_confirmation(self, s):
        # Live 2026-11-14: the friend foster page slides in (结界好友位 at x=1143, later 974);
        # a slot tap during the slide landed on the barrier behind it. Tap only once the page
        # has stopped moving, and retry a missed tap a bounded number of times.
        for _ in range(3):
            if (yield from stable(s, locator('foster_friends', '结界好友位'), 5000)) is not None:
                s.tick.click_area((174, 525, 79, 111))
                yield CONTINUE
                if (yield from wait_for(s, lambda tick: bool(tick.match(locator('foster_placement', '结界卡确认'))), 5000)):
                    return
                if s.tick.match(locator('foster_friends', '结界好友位')):
                    continue
            # Live 2026-11-16: the panel closed and the friend's barrier main page stayed. Reopen
            # the panel from there only: going round through the friend list would enter a
            # barrier whose reward was not checked again.
            if self.navigator.detect(s.tick) not in (Scene.FRIEND_BARRIER, Scene.FOSTER_FRIEND):
                self.explain(s, '寄养位面板不见了，也不在这位好友的结界里；为免进错结界，停止')
                raise RuntimeError('Friend foster page did not settle')
            self.explain(s, '寄养位面板被关掉了，停在好友结界主页：点「式神育成」重新打开（不回好友列表）')
            yield from navigate(s, self.navigator, Scene.FOSTER_FRIEND, timeout=10_000)
        raise TimeoutError('Foster confirmation did not open after three slot taps')

    def tab(self, s, tab, *, attempts=2):
        for _ in range(attempts):
            if not (yield from wait_for(s, ready_list, 4_000)):
                break
            if active_tab(s.tick, tab):
                return
            if not s.tick.click_area(TAB_AREAS[tab]):
                raise RuntimeError('寄养列表页签点击失败')
            yield CONTINUE
            if (yield from wait_for(s, lambda tick: active_tab(tick, tab), 2_500)):
                yield from self.settled_page(s, tab)
                return
        raise TimeoutError(f'未确认寄养列表切换到「{TAB_TEXT[tab]}」')

    def row(self, s, tab, slot, *, expected_reward=None):
        if not (yield from wait_for(s, lambda tick: active_tab(tick, tab), 4_000)):
            raise TimeoutError(f'未确认「{TAB_TEXT[tab]}」列表')
        selected = selected_slot(s.tick)
        if selected == slot:
            return read_reward(s.tick)
        before = read_reward(s.tick)
        if selected is None and before == '未配置':
            return before

        before_type = (before or '').rstrip('0123456789')
        if not before_type or not row_shows_card_type(s.tick, selected, before_type):
            before_type = None
        saw_loading = False
        previous = None

        def refreshed(tick):
            nonlocal saw_loading, previous
            if not active_tab(tick, tab):
                if tick.match(FosterListUI.列表标题) and not tick.match(FosterListUI.列表已就绪):
                    saw_loading = True
                previous = None
                return False
            # Equal rewards need a loading/ready round trip to prove the details were replaced.
            reward = read_reward(tick) if selected_slot(tick) == slot else None
            if not saw_loading and reward == before and reward != expected_reward:
                reward = None
            # Don't fast-confirm if the previous detail was still lagging behind
            # its row. Both rows must agree with their detail's card type.
            confirmed = reward is not None and (
                reward == previous or (
                    before_type is not None and reward.rstrip('0123456789') != before_type
                    and row_shows_card_type(tick, slot, reward.rstrip('0123456789'))
                )
            )
            previous = reward
            return confirmed

        for _ in range(2):
            if not (yield from wait_for(s, lambda tick: active_tab(tick, tab), 4_000)):
                break
            left, _, right, _ = ROW_AREAS[slot]
            if not s.tick.click_area((left, ROW_CENTERS[slot] - 8, right - left, 16)):
                raise RuntimeError('寄养列表好友点击失败')
            yield CONTINUE
            if (yield from wait_for(s, refreshed, 2_500)):
                return previous
            if active_tab(s.tick, tab) and selected_slot(s.tick) == slot:
                # wait_for has not read the frame that crossed the deadline.
                if refreshed(s.tick):
                    return previous
                if previous is not None:
                    yield CONTINUE
                    if refreshed(s.tick):
                        return previous
                return None
        raise TimeoutError(f'未确认「{TAB_TEXT[tab]}」第 {slot + 1} 行结界卡')

    @staticmethod
    def settled_page(s, tab):
        previous = None
        started = now(s.tick)
        while now(s.tick) - started <= 4_000:
            content = page_signature(s.tick) if active_tab(s.tick, tab) else None
            if content is not None and content == previous:
                return content
            previous = content
            yield CONTINUE
        raise TimeoutError(f'「{TAB_TEXT[tab]}」列表未停稳')

    def next_page(self, s, tab):
        before = page_signature(s.tick)
        for _ in range(2):
            if not active_tab(s.tick, tab):
                raise RuntimeError('寄养翻页前页签已变化')
            # Keep the existing four-row gesture so momentum cannot skip rows.
            if not s.tick.swipe([(440, 560), (432, 143)], duration=2200):
                raise RuntimeError('寄养列表滑动失败')
            yield CONTINUE
            if (yield from self.settled_page(s, tab)) != before:
                return True
        return False

    def scan(self, s, run):
        candidates = []
        required = REQUIRED_TYPES.get(self.settings.strategy)
        for tab in SCAN_TABS[self.settings.search_scope]:
            with run.measure('tab'):
                yield from self.tab(s, tab)
                if run.reused_list and not list_at_top(s.tick):
                    # Switching tabs can restore an earlier scroll position.
                    yield from navigate(s, self.navigator, Scene.FOSTER, self.settings.wait_timeout_ms)
                    yield from navigate(s, self.navigator, Scene.FOSTER_LIST, self.settings.wait_timeout_ms)
                    yield from self.tab(s, tab)
                    run.reused_list = False
            run.tab = tab
            for page in range(self.settings.max_pages):
                run.page = page
                end = False
                for slot in range(len(ROW_AREAS)):
                    run.scanned_rows += 1
                    with run.measure('row'):
                        if row_shows_other_type(s.tick, tab, slot, required):
                            run.filtered_rows += 1
                            continue
                        if self.settings.min_reward and row_text(s.tick, FosterListUI.列表卡星级, slot) in ('1星', '一星', '2星', '二星'):
                            run.filtered_rows += 1
                            continue
                        reward = yield from self.row(s, tab, slot)
                    if reward == '未配置':
                        end = True
                        break
                    if reward in CARDS:
                        card = Candidate(reward, tab, page, slot)
                        if card in run.rejected:
                            continue
                        candidates.append(card)
                        if self.settings.trusted_friends:
                            run.friend_names[card] = row_text(s.tick, FosterListUI.好友昵称, slot)
                        if not self.settings.trusted_friends and not self.settings.min_reward and direct(card, self.settings.strategy):
                            run.alternates = rank(candidates[:-1], self.settings.strategy)[:self.settings.candidate_limit - 1]
                            return [card]
                        if (tab, page) not in run.candidate_pages:
                            run.candidate_pages[tab, page] = page_signature(s.tick)
                if end or page + 1 == self.settings.max_pages:
                    break
                with run.measure('page'):
                    if not (yield from self.next_page(s, tab)):
                        break
        return candidates

    def select(self, s, run, card):
        if (run.tab, run.page) != (card.tab, card.page):
            reused_page = False
            scanned_page = run.candidate_pages.get((card.tab, card.page))
            if run.tab != card.tab and scanned_page is not None and ready_list(s.tick):
                # A tab may remember its scroll position. Check the observed list before selecting a row.
                try:
                    yield from self.tab(s, card.tab, attempts=1)
                except TimeoutError:
                    pass
                else:
                    reused_page = page_signature(s.tick) == scanned_page
            if not reused_page:
                yield from navigate(s, self.navigator, Scene.FOSTER, self.settings.wait_timeout_ms)
                yield from navigate(s, self.navigator, Scene.FOSTER_LIST, self.settings.wait_timeout_ms)
                yield from self.tab(s, card.tab)
                for _ in range(card.page):
                    if not (yield from self.next_page(s, card.tab)):
                        raise CandidateUnavailable('寄养好友列表在到达目标前结束')
        scanned = run.candidate_pages.get((card.tab, card.page))
        expected = card.reward if scanned is not None and scanned == page_signature(s.tick) else None
        if (yield from self.row(s, card.tab, card.slot, expected_reward=expected)) != card.reward:
            raise CandidateUnavailable('Selected friend reward changed; placement refused')
        name = run.friend_names.get(card)
        if name and row_text(s.tick, FosterListUI.好友昵称, card.slot) != name:
            raise CandidateUnavailable('寄养名单发生变化，重新核对下一候选')


def schedule(app, handle, handler, *, interval=300, max_duration=None):
    """Public at()/after() timers; no Android timer or monitor thread."""
    started = time.monotonic()
    while True:
        due = handler.deadline.due()
        if due > time.time():
            handle.at(datetime.fromtimestamp(due, timezone.utc))
        else:
            handle.after(0)
        remaining = None
        if max_duration is not None:
            remaining = max_duration - int((time.monotonic() - started) * 1000)
            if remaining <= 0:
                handle.cancel()
                return
        app.run(interval=interval, max_duration=remaining, raise_on_failure=True)
        if handle.status is not TaskStatus.DONE:
            handle.cancel()
            return
