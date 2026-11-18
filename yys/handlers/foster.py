"""Task-local policies, state and execution for foster."""
from contextlib import contextmanager
from dataclasses import dataclass, field
import re
from datetime import datetime, timezone
import time
from maaplus import CONTINUE, TaskStatus
from yys.handlers.common import Handler, HandlerRun, Status, navigate, press
from yys.navigation import Scene
from yys.persistence import FosterDeadline
from yys.ui import locator
from yys.ui.ocr import remaining_text
from yys.steps import now, stable, wait_for
from yys.ui.screens.foster.foster_friends import FosterListUI, ROW_AREAS, ROW_CENTERS


PRIORITY = ('太鼓76', '太鼓67', '斗鱼151', '太鼓59', '斗鱼143', '斗鱼134',
            '太鼓50', '斗鱼126', '斗鱼118', '斗鱼109', '斗鱼101', '斗鱼84', '斗鱼67', '太鼓42')
CARDS = PRIORITY + ('斗鱼92',)
REWARDS_BY_TYPE = {prefix: tuple(reward for reward in CARDS if reward.startswith(prefix))
                   for prefix in ('太鼓', '斗鱼')}


@dataclass(frozen=True)
class Candidate:
    reward: str
    tab: int
    page: int
    slot: int


def rank(candidates, strategy='all_cards'):
    if strategy not in ('all_cards', 'taiko_only', 'douyu_only'):
        raise ValueError('Unknown foster strategy')
    candidates = [card for card in candidates if card.reward in CARDS]
    prefix = {'taiko_only': '太鼓', 'douyu_only': '斗鱼'}.get(strategy)
    preferred = [card for card in candidates if card.reward.startswith(prefix)] if prefix else candidates
    # Old source falls back to the combined ranking; 斗鱼92 is recognized but
    # omitted from its priority table, so remains last (stable discovery order).
    selected = preferred or candidates
    return sorted(selected, key=lambda card: PRIORITY.index(card.reward) if card.reward in PRIORITY else 999)


def direct(card, strategy):
    rewards = ('斗鱼151', '斗鱼143') if strategy == 'douyu_only' else ('太鼓76', '太鼓67')
    return card.reward in rewards


def _remaining_parts(text):
    text = re.sub(r'\s+', '', text).replace('：', ':')
    # Live 2026-11-14 OCR: '剩余时间:5小时54分钟28秒999999' — seconds, then the shikigami card's
    # 999999 star label inside the OCR region. Ignore characters after the countdown.
    match = re.match(r'(?:剩余时间:?)?(\d{1,2})小时(\d{1,2})分(?:钟)?(?:(\d{1,2})秒)?', text)
    if match is None:
        match = re.fullmatch(r'(?:剩余时间[:：]?)?(\d{1,2}):(\d{2})(?::([0-5]\d))?', text)
    if match is None:
        raise ValueError(f'Unreadable foster countdown: {text!r}')
    hours, minutes = map(int, match.group(1, 2))
    if hours > 6 or minutes > 59 or hours * 60 + minutes > 360:
        raise ValueError('Foster countdown outside 0..6 hours')
    seconds = int(match[3]) if match[3] is not None else None
    return hours * 60 + minutes, seconds if seconds is not None and seconds < 60 else None


def parse_remaining(text):
    return _remaining_parts(text)[0]


def delay_seconds(readings):
    if len(readings) != 2 or any(type(v) is not int or not 0 <= v <= 360 for v in readings):
        raise ValueError('Two valid countdown readings required')
    if abs(readings[0] - readings[1]) > 3:
        raise ValueError('Foster countdown readings disagree by more than three minutes')
    return min(360, min(readings) + 1) * 60


def confirm_countdown(s, initial):
    heading = locator('foster_countdown', '剩余时间')

    def read(tick):
        if not tick.match(heading):
            raise ValueError('寄养倒计时已不可见')
        text = remaining_text(tick)
        minutes, seconds = _remaining_parts(text)
        return text, minutes, seconds

    ready_at = now(s.tick) + 600
    yield CONTINUE
    if now(s.tick) < ready_at:
        try:
            text, minutes, seconds = read(s.tick)
        except ValueError:
            pass  # The countdown may still be redrawing.
        else:
            # A nonzero seconds field keeps the minute stable through the ordinary 600ms window.
            if minutes == initial and seconds:
                return text, minutes
        yield CONTINUE
        while now(s.tick) < ready_at:
            yield CONTINUE
    text, minutes, _ = read(s.tick)
    return text, minutes


STRATEGY_TEXT = {'all_cards': '全部结界卡按收益排序', 'taiko_only': '优先太鼓', 'douyu_only': '优先斗鱼'}
TAB_TEXT = ('好友', '跨区好友')
TAB_AREAS = ((224, 95, 94, 61), (341, 94, 98, 61))
TAB_MARKERS = (FosterListUI.好友选中, FosterListUI.跨区选中)
ROW_MARKERS = (FosterListUI.首行选中, FosterListUI.第二行选中, FosterListUI.第三行选中, FosterListUI.第四行选中)


def ready_list(tick):
    return bool(tick.match(FosterListUI.列表已就绪) and tick.match(FosterListUI.列表标题))


def active_tab(tick, tab):
    return ready_list(tick) and bool(tick.match(TAB_MARKERS[tab]))


def selected_slot(tick):
    return next((slot for slot, marker in enumerate(ROW_MARKERS) if tick.match(marker)), None)


def page_signature(tick):
    # Ignore animated avatars and the selection border while checking for scroll movement.
    names = (tick.image[172:595:3, 332:471:3, 1] < 105).tobytes()
    scroll = (tick.image[163:592:3, 179:198:2, 1] < 104).tobytes()
    return names, scroll


def read_reward(tick):
    if tick.match(locator('foster_card', '未配置')):
        return '未配置'
    if tick.match(locator('foster_card', '太鼓')):
        rewards = REWARDS_BY_TYPE['太鼓']
    elif tick.match(locator('foster_card', '斗鱼')):
        rewards = REWARDS_BY_TYPE['斗鱼']
    else:
        rewards = CARDS
    markers = tuple(locator('foster_card', key) for key in rewards)
    batch = getattr(tick.runtime, 'first_template_match', None)
    if batch is not None:
        winner = batch(tick.image, markers, label='寄养收益')
        if winner is not NotImplemented:
            return rewards[winner] if winner is not None else None
    return next((key for key, marker in zip(rewards, markers) if tick.match(marker)), None)


def where(card):
    return f'{TAB_TEXT[card.tab]}第 {card.page + 1} 页第 {card.slot + 1} 个'


@dataclass
class FosterRun(HandlerRun):
    chosen: Candidate | None = None
    tab: int | None = None
    page: int = 0
    candidate_pages: dict[tuple[int, int], tuple[bytes, bytes]] = field(default_factory=dict)
    scanned_rows: int = 0
    scan_ms: dict[str, float] = field(default_factory=dict)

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

    def start(self, s, run):
        if self.deadline.read().get('reason') == 'placement intent: outcome unknown':
            raise RuntimeError('Previous foster placement outcome unknown; inspect before resuming')
        # No 智能放入: changing the account team is outside this flow's scope.
        s.tick.click_area((1151, 58, 64, 57))
        yield CONTINUE
        yield from s.wait_any(locator('foster_countdown', '剩余时间'), FosterListUI.列表标题,
                              locator('guild', '进入结界2'))
        if s.tick.match(locator('foster_countdown', '剩余时间')):
            return self.read_countdown
        return self.select_card

    def read_countdown(self, s, run):
        first = remaining_text(s.tick)
        initial = parse_remaining(first)
        second, confirmed = yield from confirm_countdown(s, initial)
        readings = [initial, confirmed]
        texts = [first, second]
        due = self.clock() + delay_seconds(readings)
        self.deadline.save(due, 'already fostering', readings=texts)
        at = datetime.fromtimestamp(due).strftime('%m-%d %H:%M')
        self.explain(s, f'已在寄养，到期 {at}', readings=texts, next_due=due)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='existing foster countdown read', next_due=due, readings=texts)

    def select_card(self, s, run):
        strategy = STRATEGY_TEXT.get(self.settings.strategy, self.settings.strategy)
        try:
            candidates = yield from self.scan(s, run)
        finally:
            tab_ms, row_ms, page_ms = (round(run.scan_ms.get(phase, 0)) for phase in ('tab', 'row', 'page'))
            self.explain(s, f'扫描 {run.scanned_rows} 行 · 页签 {tab_ms}ms · 详情 {row_ms}ms · 翻页 {page_ms}ms',
                         rows=run.scanned_rows, tab_ms=tab_ms, row_ms=row_ms, page_ms=page_ms)
        ordered = rank(candidates, self.settings.strategy)
        if not ordered:
            self.explain(s, f'未找到可确认的结界卡，{self.settings.retry_seconds // 60} 分钟后再试')
            self.deadline.save(self.clock() + self.settings.retry_seconds, 'no usable cards')
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, 'no usable friend barriers')
        run.chosen = chosen = ordered[0]
        self.explain(s, f'选中 {chosen.reward}（{where(chosen)}）', strategy=strategy, candidates=len(candidates))
        yield from self.select(s, run, chosen)
        yield from navigate(s, self.navigator, Scene.FOSTER_FRIEND)
        return self.confirm_placement

    def confirm_placement(self, s, run):
        chosen = run.chosen
        yield from self.open_confirmation(s)
        self.deadline.save(self.clock() + 6 * 3600, 'placement intent: outcome unknown', candidate=chosen.__dict__)
        self.explain(s, '寄养已记录待确认', candidate=chosen.reward)
        yield from press(s, 'foster_placement', '结界卡确认')
        return self.settlement

    def settlement(self, s, run):
        chosen = run.chosen
        yield from s.wait_any(locator('foster_wait_confirm', '候补确定'), locator('foster_success', '寄养成功_友'))
        if s.tick.match(locator('foster_wait_confirm', '候补确定')):
            yield from press(s, 'foster_wait_confirm', '候补确定')
        yield from s.wait(locator('foster_success', '寄养成功_友'))
        due = self.clock() + 6 * 3600
        self.deadline.save(due, 'placement confirmed', candidate=chosen.__dict__)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='placement confirmed', next_due=due, candidate=chosen.__dict__)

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

    def row(self, s, tab, slot):
        if not (yield from wait_for(s, lambda tick: active_tab(tick, tab), 4_000)):
            raise TimeoutError(f'未确认「{TAB_TEXT[tab]}」列表')
        selected = selected_slot(s.tick)
        if selected == slot:
            return read_reward(s.tick)
        before = read_reward(s.tick)
        if selected is None and before == '未配置':
            return before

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
            if not saw_loading and reward == before:
                reward = None
            confirmed = reward is not None and reward == previous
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
        for tab in range(2):
            with run.measure('tab'):
                yield from self.tab(s, tab)
            run.tab = tab
            for page in range(self.settings.max_pages):
                run.page = page
                end = False
                for slot in range(len(ROW_AREAS)):
                    run.scanned_rows += 1
                    with run.measure('row'):
                        reward = yield from self.row(s, tab, slot)
                    if reward == '未配置':
                        end = True
                        break
                    if reward:
                        card = Candidate(reward, tab, page, slot)
                        candidates.append(card)
                        if direct(card, self.settings.strategy):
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
                yield from navigate(s, self.navigator, Scene.FOSTER)
                yield from navigate(s, self.navigator, Scene.FOSTER_LIST)
                yield from self.tab(s, card.tab)
                for _ in range(card.page):
                    if not (yield from self.next_page(s, card.tab)):
                        raise RuntimeError('寄养好友列表在到达目标前结束')
        if (yield from self.row(s, card.tab, card.slot)) != card.reward:
            raise RuntimeError('Selected friend reward changed; placement refused')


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
