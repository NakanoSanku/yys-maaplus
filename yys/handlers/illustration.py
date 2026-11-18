"""插画弹窗与奖励。"""
from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import now
from ..ui import click, locator
from .common import Handler, Status, navigate


class IllustrationHandler(Handler):
    def start(self, s, run):
        if s.tick.match(locator('illustration_enable', '确定启用')):
            if not self.settings.confirm_enable:
                return self.finish(Status.SKIPPED, 'illustration activation changes settings; left untouched')
            click(s.tick, 'illustration_enable', '确定启用')
            yield CONTINUE
            return self.settlement
        handled = False
        for key in ('截图分享', '获得奖励'):
            if click(s.tick, '一键每日', key):
                handled = True
                yield CONTINUE
        if handled:
            yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(Status.COMPLETED if handled else Status.SKIPPED,
                           'existing reward/share overlay dismissed' if handled else 'no illustration reward overlay')

    def settlement(self, s, run):
        started = now(s.tick)
        while now(s.tick) - started <= 10_000:
            if any(click(s.tick, '领取邮箱', key) for key in ('获得奖励', '分享一', '分享二')):
                yield CONTINUE
                continue
            if self.navigator.detect(s.tick) is not None:
                break
            yield CONTINUE
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='新插画已启用')
