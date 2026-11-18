"""首领绘卷的微信分享反馈与奖励。"""
from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import now
from ..ui import click, locator
from .common import Handler, Status, navigate, press


class ShareHandler(Handler):
    def start(self, s, run):
        yield from press(s, 'share', '绘卷微信按钮')
        return self.wait_feedback

    def wait_feedback(self, s, run):
        started = now(s.tick)
        wait = self.settings.wait_timeout_ms
        returned_at = None
        while now(s.tick) - started <= wait:
            if s.tick.match(locator('share', '分享客户端未安装')):
                return (yield from self.return_home(s, Status.SKIPPED, '游戏提示未安装微信客户端'))
            if click(s.tick, 'wechat_qr', '分享蓝票_微信关闭'):
                returned_at = None
                yield CONTINUE
                continue
            if click(s.tick, 'reward_dialog', '一键每日_获得奖励'):
                yield CONTINUE
                return (yield from self.return_home(s, Status.COMPLETED, '已确认绘卷分享奖励'))
            if self.navigator.detect(s.tick) in (Scene.SHARE, Scene.PAINTING):
                if returned_at is None:
                    returned_at = now(s.tick)
                elif now(s.tick) - returned_at >= 3_000:
                    return (yield from self.return_home(s, Status.SKIPPED, '未收到绘卷分享奖励'))
            else:
                returned_at = None
            yield CONTINUE
        raise TimeoutError('未识别微信分享结果')

    def return_home(self, s, status, reason):
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(status, reason, rewarded=status is Status.COMPLETED)
