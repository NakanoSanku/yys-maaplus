"""Timed foster task. Navigation uses the App graph; ranking is pure."""
from datetime import datetime, timezone
import time
from maaplus import CONTINUE, TaskStatus
from .common import Flow, Status, navigate, press
from ..decisions.foster import CARDS, Candidate, delay_seconds, direct, parse_remaining, rank
from ..navigation import Scene
from ..persistence import FosterDeadline
from ..ui import GROUPS, locator
from ..ui.ocr import OCR, remaining_text
from ..steps.observed import stable, wait_for

STRATEGY_TEXT = {'all_cards': '全部结界卡按收益排序', 'taiko_only': '优先太鼓', 'douyu_only': '优先斗鱼'}
TAB_TEXT = ('好友', '跨区好友')


def where(card):
    return f'{TAB_TEXT[card.tab]}第 {card.page + 1} 页第 {card.slot + 1} 个'


class FosterFlow(Flow):
    def __init__(self, settings, navigator, deadline=None, clock=time.time):
        super().__init__(settings, navigator)
        self.deadline = deadline or FosterDeadline()
        self.clock = clock

    def run(self, s):
        if self.deadline.read().get('reason') == 'placement intent: outcome unknown':
            raise RuntimeError('Previous foster placement outcome unknown; inspect before resuming')
        # No 智能放入: changing the account team is outside this flow's scope.
        self.explain(s, '打开式神育成：如果已在寄养会显示剩余时间，否则显示好友结界列表')
        s.tick.click_area((1151, 58, 64, 57))
        yield CONTINUE
        yield from s.wait_any(locator('寄养', '剩余时间'), locator('寄养', '进入结界2'))
        if s.tick.match(locator('寄养', '剩余时间')):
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
            self.finish(Status.READ_ONLY if self.settings.read_only else Status.COMPLETED,
                        'existing foster countdown read', next_due=due, readings=texts)
            return
        strategy = STRATEGY_TEXT.get(self.settings.strategy, self.settings.strategy)
        self.explain(s, f'没有在寄养：扫描好友和跨区好友的结界卡（每类最多 {self.settings.max_pages} 页），'
                        f'策略「{strategy}」')
        candidates = yield from self.scan(s)
        ordered = rank(candidates, self.settings.strategy)
        if not ordered:
            self.explain(s, f'没有可用的结界卡，{self.settings.retry_seconds // 60} 分钟后再试')
            self.deadline.save(self.clock() + self.settings.retry_seconds, 'no usable cards')
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            self.finish(Status.SKIPPED, 'no usable friend barriers')
            return
        chosen = ordered[0]
        found = '、'.join(card.reward for card in candidates)
        self.explain(s, f'找到：{found}；按策略「{strategy}」选收益最高的 {chosen.reward}（{where(chosen)}）')
        yield from self.select(s, chosen)
        yield from navigate(s, self.navigator, Scene.FOSTER_FRIEND)
        yield from self.open_confirmation(s)
        if self.settings.read_only:
            self.explain(s, '只读模式（配置 [foster] read_only = true）：确认框出现后点「取消」，不实际寄养')
            # Only a recognized cancel in this specific confirmation may dismiss it.
            yield from s.click(OCR.cancel)
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            self.finish(Status.READ_ONLY, 'candidate selected; placement cancelled', candidate=chosen.__dict__)
            return
        self.deadline.save(self.clock() + 6 * 3600, 'placement intent: outcome unknown', candidate=chosen.__dict__)
        self.explain(s, f'确认寄养到 {chosen.reward}；先记下"结果未知"，确认成功后才改为已寄养')
        yield from press(s, '寄养', '结界卡确认')
        yield from s.wait_any(locator('寄养', '候补确定'), locator('寄养', '寄养成功_友'))
        if s.tick.match(locator('寄养', '候补确定')):
            yield from press(s, '寄养', '候补确定')
        yield from s.wait(locator('寄养', '寄养成功_友'))
        due = self.clock() + 6 * 3600
        self.deadline.save(due, 'placement confirmed', candidate=chosen.__dict__)
        self.explain(s, f'寄养成功，6 小时后（{datetime.fromtimestamp(due).strftime("%m-%d %H:%M")}）到期')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(reason='placement confirmed', next_due=due, candidate=chosen.__dict__)

    def open_confirmation(self, s):
        # Live 2026-11-14: the friend foster page slides in (结界好友位 at x=1143, later 974);
        # a slot tap during the slide landed on the barrier behind it. Tap only once the page
        # has stopped moving, and retry a missed tap a bounded number of times.
        self.explain(s, '进入好友结界：等寄养位面板停稳后点空位，打开确认框')
        for _ in range(3):
            if (yield from stable(s, locator('寄养', '结界好友位'), 5000)) is not None:
                s.tick.click_area((174, 525, 79, 111))
                yield CONTINUE
                if (yield from wait_for(s, lambda tick: bool(tick.match(locator('寄养', '结界卡确认'))), 5000)):
                    return
                if s.tick.match(locator('寄养', '结界好友位')):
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
        if not s.tick.match(locator('寄养', '进入结界2')):
            raise RuntimeError('Friend barrier list absent')
        s.tick.click_area((224, 95, 94, 61) if tab == 0 else (341, 94, 98, 61))
        yield CONTINUE
        yield from s.sleep(1200)
        key = '结界卡好友界面' if tab == 0 else '跨区好友界面'
        yield from s.wait(locator('寄养', key))

    def row(self, s, slot):
        if not s.tick.match(locator('寄养', '进入结界2')):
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
                    if s.tick.match(locator('寄养', '未配置')):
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
        if handler.result and handler.result.reason == 'candidate selected; placement cancelled':
            return
