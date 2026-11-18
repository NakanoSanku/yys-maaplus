"""Task-local policies, state and execution for foster."""
from dataclasses import dataclass
import re
from datetime import datetime, timezone
import time
from maaplus import CONTINUE, TaskStatus
from yys.handlers.common import Handler, HandlerRun, Status, navigate, press
from yys.navigation import Scene
from yys.persistence import FosterDeadline
from yys.ui import GROUPS, locator
from yys.ui.ocr import remaining_text
from yys.steps import stable, wait_for


PRIORITY = ('太鼓76', '太鼓67', '斗鱼151', '太鼓59', '斗鱼143', '斗鱼134',
            '太鼓50', '斗鱼126', '斗鱼118', '斗鱼109', '斗鱼101', '斗鱼84', '斗鱼67', '太鼓42')
CARDS = PRIORITY + ('斗鱼92',)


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


def parse_remaining(text):
    text = re.sub(r'\s+', '', text).replace('：', ':')
    # Live 2026-11-14 OCR: '剩余时间:5小时54分钟28秒999999' — seconds, then the shikigami card's
    # 999999 star label inside the OCR region. Take the first 小时/分 group and ignore the rest.
    match = re.match(r'(?:剩余时间:?)?(\d{1,2})小时(\d{1,2})分(?:钟)?(?:\d{1,2}秒)?', text)
    if match is None:
        match = re.fullmatch(r'(?:剩余时间[:：]?)?(\d{1,2}):(\d{2})(?::[0-5]\d)?', text)
    if match is None:
        raise ValueError(f'Unreadable foster countdown: {text!r}')
    hours, minutes = map(int, match.groups())
    if hours > 6 or minutes > 59 or hours * 60 + minutes > 360:
        raise ValueError('Foster countdown outside 0..6 hours')
    return hours * 60 + minutes


def delay_seconds(readings):
    if len(readings) != 2 or any(type(v) is not int or not 0 <= v <= 360 for v in readings):
        raise ValueError('Two valid countdown readings required')
    if abs(readings[0] - readings[1]) > 3:
        raise ValueError('Foster countdown readings disagree by more than three minutes')
    return min(360, min(readings) + 1) * 60


STRATEGY_TEXT = {'all_cards': '全部结界卡按收益排序', 'taiko_only': '优先太鼓', 'douyu_only': '优先斗鱼'}
TAB_TEXT = ('好友', '跨区好友')


def where(card):
    return f'{TAB_TEXT[card.tab]}第 {card.page + 1} 页第 {card.slot + 1} 个'


@dataclass
class FosterRun(HandlerRun):
    chosen: Candidate | None = None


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
        self.explain(s, '打开式神育成：如果已在寄养会显示剩余时间，否则显示好友结界列表')
        s.tick.click_area((1151, 58, 64, 57))
        yield CONTINUE
        yield from s.wait_any(locator('foster_countdown', '剩余时间'), locator('guild', '进入结界2'))
        if s.tick.match(locator('foster_countdown', '剩余时间')):
            return self.read_countdown
        return self.select_card

    def read_countdown(self, s, run):
        readings = []
        texts = []
        for _ in range(2):
            text = remaining_text(s.tick)
            texts.append(text)
            readings.append(parse_remaining(text))
            yield from s.sleep(600)
        due = self.clock() + delay_seconds(readings)
        self.deadline.save(due, 'already fostering', readings=texts)
        at = datetime.fromtimestamp(due).strftime('%m-%d %H:%M')
        self.explain(s, f'已在寄养中，剩余时间读数 {texts}；记下到期时间 {at}，这次不做操作')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='existing foster countdown read', next_due=due, readings=texts)

    def select_card(self, s, run):
        strategy = STRATEGY_TEXT.get(self.settings.strategy, self.settings.strategy)
        self.explain(s, f'没有在寄养：扫描好友和跨区好友的结界卡（每类最多 {self.settings.max_pages} 页），'
                        f'策略「{strategy}」')
        candidates = yield from self.scan(s)
        ordered = rank(candidates, self.settings.strategy)
        if not ordered:
            self.explain(s, f'没有可用的结界卡，{self.settings.retry_seconds // 60} 分钟后再试')
            self.deadline.save(self.clock() + self.settings.retry_seconds, 'no usable cards')
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, 'no usable friend barriers')
        run.chosen = chosen = ordered[0]
        found = '、'.join(card.reward for card in candidates)
        self.explain(s, f'找到：{found}；按策略「{strategy}」选收益最高的 {chosen.reward}（{where(chosen)}）')
        yield from self.select(s, chosen)
        yield from navigate(s, self.navigator, Scene.FOSTER_FRIEND)
        return self.confirm_placement

    def confirm_placement(self, s, run):
        chosen = run.chosen
        yield from self.open_confirmation(s)
        self.deadline.save(self.clock() + 6 * 3600, 'placement intent: outcome unknown', candidate=chosen.__dict__)
        self.explain(s, f'确认寄养到 {chosen.reward}；先记下"结果未知"，确认成功后才改为已寄养')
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
        self.explain(s, f'寄养成功，6 小时后（{datetime.fromtimestamp(due).strftime("%m-%d %H:%M")}）到期')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='placement confirmed', next_due=due, candidate=chosen.__dict__)

    def open_confirmation(self, s):
        # Live 2026-11-14: the friend foster page slides in (结界好友位 at x=1143, later 974);
        # a slot tap during the slide landed on the barrier behind it. Tap only once the page
        # has stopped moving, and retry a missed tap a bounded number of times.
        self.explain(s, '进入好友结界：等寄养位面板停稳后点空位，打开确认框')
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

    def tab(self, s, tab):
        if not s.tick.match(locator('guild', '进入结界2')):
            raise RuntimeError('Friend barrier list absent')
        s.tick.click_area((224, 95, 94, 61) if tab == 0 else (341, 94, 98, 61))
        yield CONTINUE
        yield from s.sleep(1200)
        key = '结界卡好友界面' if tab == 0 else '跨区好友界面'
        yield from s.wait(locator('寄养', key))

    def row(self, s, slot):
        if not s.tick.match(locator('guild', '进入结界2')):
            raise RuntimeError('Friend barrier list absent')
        left, top, right, bottom = GROUPS['寄养'].DATA['结界卡点击矩形'][slot]
        s.tick.click_area((left, top, right - left, bottom - top))
        yield CONTINUE
        yield from s.sleep(1000)

    def scan(self, s):
        candidates = []
        for tab in range(2):
            self.explain(s, f'扫描{TAB_TEXT[tab]}的结界卡')
            yield from self.tab(s, tab)
            for page in range(self.settings.max_pages):
                end = False
                for slot in range(4):
                    yield from self.row(s, slot)
                    if s.tick.match(locator('foster_card', '未配置')):
                        self.explain(s, f'{TAB_TEXT[tab]}第 {page + 1} 页第 {slot + 1} 个没有结界卡，后面不用再看')
                        end = True
                        break
                    reward = next((key for key in CARDS if s.tick.match(locator('寄养', key))), None)
                    if reward:
                        card = Candidate(reward, tab, page, slot)
                        candidates.append(card)
                        if direct(card, self.settings.strategy):
                            self.explain(s, f'{where(card)}是 {reward}，已是最高档，直接选它，不再往后扫')
                            return [card]
                if end or page + 1 == self.settings.max_pages:
                    break
                s.tick.swipe([(440, 560), (432, 143)], duration=2200)
                yield CONTINUE
                yield from s.sleep(1200)
        return candidates

    def select(self, s, card):
        # Reset the list by closing/reopening, then replay only the chosen tab/page.
        self.explain(s, f'重新打开列表回到 {where(card)}，并核对奖励仍是 {card.reward}（变了就不寄养）')
        yield from navigate(s, self.navigator, Scene.FOSTER)
        yield from navigate(s, self.navigator, Scene.FOSTER_LIST)
        yield from self.tab(s, card.tab)
        for _ in range(card.page):
            s.tick.swipe([(440, 560), (432, 143)], duration=2200)
            yield CONTINUE
            yield from s.sleep(1200)
        yield from self.row(s, card.slot)
        if not s.tick.match(locator('寄养', card.reward)):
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
