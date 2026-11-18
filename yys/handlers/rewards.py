"""Handlers for share, flower, bond and illustration rewards."""
from maaplus import CONTINUE
from .common import Handler, Status, navigate, press, settle
from ..navigation import Scene
from ..routes import area
from ..steps import now
from ..steps import Outcome, step
from ..ui import click, locator


class ShareHandler(Handler):
    def start(self, s, run):
        # This opens the game's QR overlay only; it never launches a recipient flow.
        yield from press(s, 'share', '分享蓝票_微信')
        yield from press(s, 'wechat_qr', '分享蓝票_微信关闭')
        return self.settlement

    def settlement(self, s, run):
        yield from settle(s, 'reward_dialog', ('一键每日_获得奖励',),
                          lambda tick: bool(tick.match(locator('share', '分享蓝票_分享返回'))))
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='QR share reward flow returned; no message sent')


class FlowerHandler(Handler):
    def start(self, s, run):
        area(s.tick, '一键每日', '花合战任务页签区域')
        yield CONTINUE
        yield from s.sleep(1500)
        return self.claim

    def claim(self, s, run):
        claimed = bool(s.tick.match(locator('flower', '全部领取')))
        if claimed:
            yield from press(s, 'flower', '全部领取')
            yield from settle(s, 'reward_dialog', ('一键每日_获得奖励',),
                              lambda tick: bool(tick.match(locator('flower', '花合战经验图色'))))
        elif not s.tick.match(locator('flower', '花合战经验图色')):
            raise RuntimeError('Flower task page not recognized')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='free tasks claimed' if claimed else 'nothing claimable')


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
            self.explain(s, '关掉「羁绊提升」弹窗')
            yield CONTINUE
        if not self.settings.blessing:
            self.explain(s, '吉闻祝福未开启（配置 [bond] blessing = false）：祝福会向好友发送文字，默认不做')
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '吉闻祝福未开启（[bond] blessing = false）')
        text = self.settings.blessing_text.strip()
        self.explain(s, f'旧版做法：庭院 → 好友 → 吉闻，有「一键祝福」就点，填入祝福语「{text}」，保存后提交；'
                        '没有可祝福的好友就直接退出')
        yield from navigate(s, self.navigator, Scene.JIWEN)
        return self.open_blessing

    def open_blessing(self, s, run):
        if not (yield from self.wait_key(s, '一键祝福', 3_000)):
            self.explain(s, '吉闻里没有「一键祝福」，说明当前没有可祝福的好友，退出')
            yield from self.leave(s)
            return self.finish(Status.SKIPPED, '没有可祝福的好友')
        click(s.tick, 'jiwen', '一键祝福')
        yield CONTINUE
        if not (yield from self.wait_key(s, '祝福按钮', 10_000)):
            self.explain(s, '点了「一键祝福」但祝福框没出现，退出')
            yield from self.leave(s)
            return self.finish(Status.SKIPPED, '祝福框未出现')
        return self.edit_blessing

    def edit_blessing(self, s, run):
        text = self.settings.blessing_text.strip()
        self.explain(s, f'点输入框，填入「{text}」，点保存')
        area(s.tick, '一键每日', '吉闻祝福输入框区域')
        yield CONTINUE
        yield from s.sleep(800)
        if not input_text(s.tick, text):
            self.explain(s, '输入文字失败（设备不支持文字输入），不提交，退出')
            yield from self.leave(s)
            return self.finish(Status.FAILED, '祝福语输入失败')
        yield from s.sleep(1000)
        area(s.tick, '一键每日', '吉闻祝福编辑保存区域')
        yield CONTINUE
        yield from s.sleep(1000)
        return self.submit_blessing

    def submit_blessing(self, s, run):
        if not (yield from self.wait_key(s, '祝福按钮', 8_000)):
            self.explain(s, '保存后没看到「祝福」按钮，不提交，退出')
            yield from self.leave(s)
            return self.finish(Status.SKIPPED, '未能提交祝福')
        self.explain(s, '点「祝福」提交，等奖励')
        click(s.tick, 'blessing_dialog', '祝福按钮')
        yield CONTINUE
        return self.settlement

    def settlement(self, s, run):
        rewarded = yield from self.wait_reward(s)
        self.explain(s, '祝福已提交' + ('，领到奖励' if rewarded else '（没看到奖励弹窗，也按完成处理）'))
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
        self.explain(s, '关闭吉闻和好友界面，回庭院')
        yield from navigate(s, self.navigator, Scene.COURTYARD)


class IllustrationHandler(Handler):
    def start(self, s, run):
        if s.tick.match(locator('illustration_enable', '确定启用')):
            if not self.settings.confirm_enable:
                self.explain(s, '出现「确定启用」新插画，但未开启（配置 [illustration] confirm_enable = false），不动')
                return self.finish(Status.SKIPPED, 'illustration activation changes settings; left untouched')
            self.explain(s, '旧版做法：出现「确定启用」新插画就点确认，再关掉分享和奖励界面')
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
