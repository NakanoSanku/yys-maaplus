"""Independent share and flower reward scripts; no social message sending."""
from maaplus import CONTINUE
from .common import Flow, Status, navigate, press, settle
from ..navigation import Scene
from ..routes.daily import area
from ..ui import click, locator


class ShareFlow(Flow):
    def run(self, s):
        # This opens the game's QR overlay only; it never launches a recipient flow.
        yield from press(s, '一键每日', '分享蓝票_微信')
        yield from press(s, '一键每日', '分享蓝票_微信关闭')
        yield from settle(s, '一键每日', ('获得奖励',),
                          lambda tick: bool(tick.match(locator('一键每日', '分享蓝票_分享返回'))))
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(reason='QR share reward flow returned; no message sent')


class FlowerFlow(Flow):
    def run(self, s):
        area(s.tick, '一键每日', '花合战任务页签区域')
        yield CONTINUE
        yield from s.sleep(1500)
        claimed = bool(s.tick.match(locator('一键每日', '全部领取')))
        if claimed:
            yield from press(s, '一键每日', '全部领取')
            yield from settle(s, '一键每日', ('获得奖励',),
                              lambda tick: bool(tick.match(locator('一键每日', '花合战经验图色'))))
        elif not s.tick.match(locator('一键每日', '花合战经验图色')):
            raise RuntimeError('Flower task page not recognized')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(reason='free tasks claimed' if claimed else 'nothing claimable')


class BondFlow(Flow):
    def run(self, s):
        if click(s.tick, '一键每日', '羁绊提升'):
            yield CONTINUE
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            self.finish(reason='existing bond reward popup dismissed; no blessing sent')
            return
        # The legacy flow composes and submits a blessing to friends. No-chat
        # authorization excludes that operation, even though its currency cost is zero.
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(Status.SKIPPED, '吉闻 blessing sends text; disabled under no-chat policy')


class IllustrationFlow(Flow):
    def run(self, s):
        if s.tick.match(locator('领取邮箱', '确定启用')):
            self.finish(Status.SKIPPED, 'illustration activation changes settings; left untouched')
            return
        handled = False
        for key in ('截图分享', '获得奖励'):
            if click(s.tick, '一键每日', key):
                handled = True
                yield CONTINUE
        if handled:
            yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(Status.COMPLETED if handled else Status.SKIPPED,
                    'existing reward/share overlay dismissed' if handled else 'no illustration reward overlay')
