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


class FosterFlow(Flow):
    def __init__(self, settings, navigator, deadline=None, clock=time.time):
        super().__init__(settings, navigator)
        self.deadline = deadline or FosterDeadline()
        self.clock = clock

    def run(self, s):
        if self.deadline.read().get('reason') == 'placement intent: outcome unknown':
            raise RuntimeError('Previous foster placement outcome unknown; inspect before resuming')
        # No 智能放入: changing the account team is outside this flow's scope.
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
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            self.finish(Status.READ_ONLY if self.settings.read_only else Status.COMPLETED,
                        'existing foster countdown read', next_due=due, readings=texts)
            return
        candidates = yield from self.scan(s)
        ordered = rank(candidates, self.settings.strategy)
        if not ordered:
            self.deadline.save(self.clock() + self.settings.retry_seconds, 'no usable cards')
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            self.finish(Status.SKIPPED, 'no usable friend barriers')
            return
        chosen = ordered[0]
        yield from self.select(s, chosen)
        yield from navigate(s, self.navigator, Scene.FOSTER_FRIEND)
        yield from self.open_confirmation(s)
        if self.settings.read_only:
            # Only a recognized cancel in this specific confirmation may dismiss it.
            yield from s.click(OCR.cancel)
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            self.finish(Status.READ_ONLY, 'candidate selected; placement cancelled', candidate=chosen.__dict__)
            return
        self.deadline.save(self.clock() + 6 * 3600, 'placement intent: outcome unknown', candidate=chosen.__dict__)
        yield from press(s, '寄养', '结界卡确认')
        yield from s.wait_any(locator('寄养', '候补确定'), locator('寄养', '寄养成功_友'))
        if s.tick.match(locator('寄养', '候补确定')):
            yield from press(s, '寄养', '候补确定')
        yield from s.wait(locator('寄养', '寄养成功_友'))
        due = self.clock() + 6 * 3600
        self.deadline.save(due, 'placement confirmed', candidate=chosen.__dict__)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(reason='placement confirmed', next_due=due, candidate=chosen.__dict__)

    def open_confirmation(self, s):
        # Live 2026-11-14: the friend foster page slides in (结界好友位 at x=1143, later 974);
        # a slot tap during the slide landed on the barrier behind it. Tap only once the page
        # has stopped moving, and retry a missed tap a bounded number of times.
        for _ in range(3):
            if (yield from stable(s, locator('寄养', '结界好友位'), 5000)) is None:
                raise RuntimeError('Friend foster page did not settle')
            s.tick.click_area((174, 525, 79, 111))
            yield CONTINUE
            if (yield from wait_for(s, lambda tick: bool(tick.match(locator('寄养', '结界卡确认'))), 5000)):
                return
            if not s.tick.match(locator('寄养', '结界好友位')):
                yield from navigate(s, self.navigator, Scene.FOSTER_FRIEND)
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
            yield from self.tab(s, tab)
            for page in range(self.settings.max_pages):
                end = False
                for slot in range(4):
                    yield from self.row(s, slot)
                    if s.tick.match(locator('寄养', '未配置')):
                        end = True
                        break
                    reward = next((key for key in CARDS if s.tick.match(locator('寄养', key))), None)
                    if reward:
                        card = Candidate(reward, tab, page, slot)
                        candidates.append(card)
                        if direct(card, self.settings.strategy):
                            return [card]
                if end or page + 1 == self.settings.max_pages:
                    break
                s.tick.swipe([(440, 560), (432, 143)], duration=2200)
                yield CONTINUE
                yield from s.sleep(1200)
        return candidates

    def select(self, s, card):
        # Reset the list by closing/reopening, then replay only the chosen tab/page.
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
