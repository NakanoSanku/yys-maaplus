"""Individually selected free daily rows. Bulk actions are never used."""
from maaplus import CONTINUE
from .common import Flow, Status, navigate
from ..decisions.claims import FREE_ROWS, claim_row
from ..navigation import Scene
from ..steps.common import now
from ..steps.settlement import step, Outcome
from ..ui import click, locator
from ..ui.ocr import OCR


class FreeRowFlow(Flow):
    def __init__(self, settings, navigator, key):
        super().__init__(settings, navigator)
        self.key = key

    def run(self, s):
        if click(s.tick, '庭院事务', '日常未点击'):
            yield CONTINUE
        # Initial agency page can be an empty loading shell; wait for content.
        yield from s.sleep(3000)
        for _ in range(10):
            if self.navigator.detect(s.tick) is not Scene.COURTYARD_AGENCY:
                raise RuntimeError('Agency page disappeared while selecting a free row')
            result = s.tick.match(OCR.agency_rows)
            observations = list(zip(result.texts, result.boxes))
            target = claim_row(observations, observations, FREE_ROWS[self.key])
            if target:
                s.tick.click_area(target)
                yield CONTINUE
                yield from self.reward(s)
                yield from navigate(s, self.navigator, Scene.COURTYARD)
                self.finish(reason='individual free row reward observed', flow=self.key)
                return
            s.tick.swipe([(900, 580), (900, 220)], duration=650)
            yield CONTINUE
            yield from s.sleep(1000)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(Status.SKIPPED, 'no individually recognized free row', flow=self.key)

    def reward(self, s):
        started = now(s.tick)
        observed = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if step(s.tick, success=('通用达摩奖励',), failure=(), intermediate=()) is not Outcome.NONE:
                observed = True
                yield CONTINUE
                continue
            if click(s.tick, '一键每日', '获得奖励'):
                observed = True
                yield CONTINUE
                continue
            if click(s.tick, '一键每日', '截图分享'):
                yield CONTINUE
                continue
            handled = False
            for key in ('签到界面红叉', '签到界面红叉一'):
                if click(s.tick, '庭院事务', key):
                    handled = True
                    break
            if handled:
                yield CONTINUE
                continue
            if observed and self.navigator.detect(s.tick) is Scene.COURTYARD_AGENCY:
                return
            yield CONTINUE
        raise TimeoutError('Individual daily claim reward unconfirmed; no repeat click')
