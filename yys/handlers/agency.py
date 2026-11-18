"""庭院事务. With `one_click` on, Auto.js 庭院事务.js: 日常页签 → 「完成」标记 → 一键完成 → 处理结果.

Off (the default), only an already shown reward summary is dismissed: 一键完成 also runs
每日首抽免费 (summon), 宠物喂养 (gold/sushi) and 寮集体任务 (materials).
"""
from maaplus import CONTINUE
from .common import Handler, Status, navigate
from ..navigation import Scene
from ..steps import now
from ..steps import step, Outcome
from ..ui import click, locator

MAX_CANCELS = 2   # Auto.js config.取消弹窗最大次数


class AgencyHandler(Handler):
    def start(self, s, run):
        pending = bool(s.tick.match(locator('reward_dialog', '领取成功界面')))
        if not pending and not self.settings.one_click:
            self.explain(s, '一键完成未开启（配置 [agency] one_click = false）：一键完成会一起做每日首抽免费、'
                            '宠物喂养、寮集体任务，默认不点；直接返回庭院')
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '一键完成未开启（[agency] one_click = false）')
        return self.settlement if pending else self.claim

    def claim(self, s, run):
        self.explain(s, '旧版做法：进入「日常」页签，看到「完成」标记就点「一键完成」；之后确认框点取消'
                        f'（最多 {MAX_CANCELS} 次），关掉签到卡片、欧皇、领取成功界面，再回庭院')
        if not (yield from self.daily_tab(s)):
            self.explain(s, '一直没认出「日常」页签或「一键完成」按钮，不点，返回庭院')
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '未识别到日常页签')
        if not (yield from self.wait_for(s, ('庭院事务完成', '领取成功界面'), 5_000)):
            self.explain(s, '日常页签里没看到「完成」标记（今天的事务可能都做完了），不点一键完成')
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '没有可完成的事务')
        if not s.tick.match(locator('reward_dialog', '领取成功界面')):
            self.explain(s, '看到「完成」标记，点「一键完成」')
            click(s.tick, 'agency', '一键完成')
            yield CONTINUE
            yield from s.sleep(5000)   # Auto.js waits 5 s for the claim result
        return self.settlement

    def settlement(self, s, run):
        started = now(s.tick)
        cancels = 0
        reward = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if cancels < MAX_CANCELS and click(s.tick, 'agency_confirm', '一键完成取消'):
                cancels += 1
                self.explain(s, f'弹出确认框，按旧版点「取消」（第 {cancels}/{MAX_CANCELS} 次）')
                yield CONTINUE
                continue
            if step(s.tick, success=('通用达摩奖励',), failure=()) is not Outcome.NONE:
                reward = True
                yield CONTINUE
                continue
            if click(s.tick, 'reward_dialog', '一键每日_获得奖励'):
                reward = True
                yield CONTINUE
                continue
            if click(s.tick, 'share', '截图分享'):
                yield CONTINUE
                continue
            handled = False
            for key in ('庭院事务欧皇红叉', '签到界面红叉', '签到界面红叉一', '领取成功界面'):
                if click(s.tick, '庭院事务', key):
                    reward |= key == '领取成功界面'
                    handled = True
                    break
            if handled:
                yield CONTINUE
                continue
            if self.navigator.detect(s.tick) in (Scene.COURTYARD_AGENCY, Scene.COURTYARD) and now(s.tick) - started >= 5000:
                break
            yield CONTINUE
        else:
            raise TimeoutError('Agency result unknown')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        if self.settings.one_click:
            return self.finish(Status.COMPLETED, '一键完成已执行' + (f'，确认框取消 {cancels} 次' if cancels else ''),
                               reward_seen=reward, cancels=cancels)
        return self.finish(Status.SKIPPED if cancels else Status.COMPLETED,
                           'experience extraction cancelled' if cancels else 'existing reward summary dismissed',
                           reward_seen=reward)

    def daily_tab(self, s):
        """Auto.js selectDailyPage: click 日常未点击 until 一键完成 shows."""
        started = now(s.tick)
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if s.tick.match(locator('agency', '一键完成')) or s.tick.match(locator('reward_dialog', '领取成功界面')):
                return True
            for key in ('庭院事务欧皇红叉', '签到界面红叉', '签到界面红叉一', '日常未点击'):
                if click(s.tick, '庭院事务', key):
                    break
            yield CONTINUE
            yield from s.sleep(500)
        return False

    def wait_for(self, s, keys, timeout):
        started = now(s.tick)
        while now(s.tick) - started <= timeout:
            if any(s.tick.match(locator('庭院事务', key)) for key in keys):
                return True
            yield CONTINUE
        return False
