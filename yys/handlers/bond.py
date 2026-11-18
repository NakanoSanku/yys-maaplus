"""羁绊与吉闻祝福。"""
from maaplus import CONTINUE

from ..navigation import Scene
from ..routes import area
from ..steps import now, Outcome, step
from ..ui import click, locator
from .common import Handler, Status, navigate


def input_text(tick, text):
    """Type into the focused field through the device controller (MaaFramework post_input_text)."""
    controller = getattr(getattr(tick, 'runtime', None), 'controller', None)
    if controller is None or not hasattr(controller, 'post_input_text'):
        return False
    job = controller.post_input_text(text).wait()
    return bool(getattr(job, 'succeeded', True))


class BondHandler(Handler):
    """Auto.js 一键每日.js 吉闻祝福 when `blessing` is on: 好友 → 吉闻 → 一键祝福 → 填写 → 保存 → 提交."""

    def start(self, s, run):
        if click(s.tick, 'bond_dialog', '羁绊提升'):
            yield CONTINUE
        if not self.settings.blessing:
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '吉闻祝福未开启（[bond] blessing = false）')
        yield from navigate(s, self.navigator, Scene.JIWEN)
        return self.open_blessing

    def open_blessing(self, s, run):
        if not (yield from self.wait_key(s, '一键祝福', 3_000)):
            yield from self.leave(s)
            return self.finish(Status.SKIPPED, '没有可祝福的好友')
        click(s.tick, 'jiwen', '一键祝福')
        yield CONTINUE
        if not (yield from self.wait_key(s, '祝福按钮', 10_000)):
            yield from self.leave(s)
            return self.finish(Status.SKIPPED, '祝福框未出现')
        return self.edit_blessing

    def edit_blessing(self, s, run):
        text = self.settings.blessing_text.strip()
        area(s.tick, '一键每日', '吉闻祝福输入框区域')
        yield CONTINUE
        yield from s.sleep(800)
        if not input_text(s.tick, text):
            yield from self.leave(s)
            return self.finish(Status.FAILED, '祝福语输入失败')
        yield from s.sleep(1000)
        area(s.tick, '一键每日', '吉闻祝福编辑保存区域')
        yield CONTINUE
        yield from s.sleep(1000)
        return self.submit_blessing

    def submit_blessing(self, s, run):
        if not (yield from self.wait_key(s, '祝福按钮', 8_000)):
            yield from self.leave(s)
            return self.finish(Status.SKIPPED, '未能提交祝福')
        click(s.tick, 'blessing_dialog', '祝福按钮')
        yield CONTINUE
        return self.settlement

    def settlement(self, s, run):
        rewarded = yield from self.wait_reward(s)
        self.explain(s, '已识别祝福奖励' if rewarded else '祝福已提交，未观察到奖励', rewarded=rewarded)
        yield from self.leave(s)
        return self.finish(reason='吉闻祝福已提交', rewarded=rewarded)

    def popups(self, s):
        for group, key in (('一键每日', '羁绊提升'), ('一键每日', '获得奖励'), ('一键每日', '截图分享')):
            if click(s.tick, group, key):
                return True
        return False

    def wait_key(self, s, key, timeout):
        started = now(s.tick)
        while now(s.tick) - started <= timeout:
            if s.tick.match(locator('一键每日', key)):
                return True
            if self.popups(s):
                yield CONTINUE
                continue
            yield CONTINUE
        return False

    def wait_reward(self, s):
        started = now(s.tick)
        rewarded = False
        while now(s.tick) - started <= 12_000:
            if step(s.tick, success=('通用达摩奖励',), failure=()) is not Outcome.NONE:
                rewarded = True
                yield CONTINUE
                continue
            if self.popups(s):
                rewarded = True
                yield CONTINUE
                continue
            if now(s.tick) - started >= 2_000 and s.tick.match(locator('jiwen', '吉闻界面')):
                return rewarded
            yield CONTINUE
        return rewarded

    def leave(self, s):
        yield from navigate(s, self.navigator, Scene.COURTYARD)
