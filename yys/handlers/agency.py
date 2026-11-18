"""庭院事务. With `one_click` on, Auto.js 庭院事务.js: 日常页签 → 「完成」标记 → 一键完成 → 处理结果.

Off (the default), only an already shown reward summary is dismissed: 一键完成 also runs
每日首抽免费 (summon), 宠物喂养 (gold/sushi) and 寮集体任务 (materials).
"""
from dataclasses import dataclass

from maaplus import CONTINUE
from .common import Handler, HandlerRun, Status, navigate
from ..navigation import Scene
from ..routes import close_agency_reward
from ..steps import now
from ..steps import step, Outcome
from ..ui import click, click_any, locator

MAX_CANCELS = 2   # Auto.js config.取消弹窗最大次数


@dataclass
class AgencyRun(HandlerRun):
    awaiting_reward: bool = False


class AgencyHandler(Handler):
    run_type = AgencyRun

    def start(self, s, run):
        pending = bool(s.tick.match(locator('reward_dialog', '领取成功界面')))
        if not pending and not self.settings.one_click:
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '一键完成未开启（[agency] one_click = false）')
        return self.settlement if pending else self.claim

    def claim(self, s, run):
        if not (yield from self.daily_tab(s)):
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '未识别到日常页签')
        if not (yield from self.wait_for(s, ('庭院事务完成', '领取成功界面'), 5_000)):
            yield from navigate(s, self.navigator, Scene.COURTYARD)
            return self.finish(Status.SKIPPED, '没有可完成的事务')
        if not s.tick.match(locator('reward_dialog', '领取成功界面')):
            if not (s.tick.match(locator('agency', '日常已点击')) and click(s.tick, 'agency', '一键完成')):
                raise RuntimeError('未能点击庭院事务的一键完成按钮')
            run.awaiting_reward = True
            yield CONTINUE
        return self.settlement

    def settlement(self, s, run):
        started = now(s.tick)
        cancels = 0
        reward = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if close_agency_reward(s.tick):
                if not reward:
                    self.explain(s, '已确认庭院事务领取成功')
                reward = True
                run.awaiting_reward = False
                yield CONTINUE
                continue
            if cancels < MAX_CANCELS and click(s.tick, 'agency_confirm', '一键完成取消'):
                cancels += 1
                started = now(s.tick)
                if cancels == 1:
                    self.explain(s, '已取消一键完成确认框')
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
            for key in ('庭院事务欧皇红叉', '签到界面红叉', '签到界面红叉一'):
                if click(s.tick, '庭院事务', key):
                    handled = True
                    break
            if handled:
                yield CONTINUE
                continue
            if not run.awaiting_reward and self.navigator.detect(s.tick) in (
                    Scene.COURTYARD_AGENCY, Scene.COURTYARD):
                break
            yield CONTINUE
        else:
            raise TimeoutError('庭院事务处理后未确认领取结果')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        if self.settings.one_click:
            return self.finish(Status.COMPLETED, '一键完成已执行' + (f'，确认框取消 {cancels} 次' if cancels else ''),
                               reward_seen=reward, cancels=cancels)
        return self.finish(Status.SKIPPED if cancels else Status.COMPLETED,
                           'experience extraction cancelled' if cancels else 'existing reward summary dismissed',
                           reward_seen=reward)

    def daily_tab(self, s):
        started = now(s.tick)
        next_action = started
        daily = locator('agency', '日常已点击')
        complete = locator('agency', '一键完成')
        reward = locator('reward_dialog', '领取成功界面')
        actions = ('庭院事务欧皇红叉', '签到界面红叉', '签到界面红叉一', '日常未点击')
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if s.tick.match(reward) or (s.tick.match(daily) and s.tick.match(complete)):
                return True
            if now(s.tick) >= next_action and click_any(s.tick, '庭院事务', actions):
                next_action = now(s.tick) + 800
            yield CONTINUE
        return False

    def wait_for(self, s, keys, timeout):
        started = now(s.tick)
        while now(s.tick) - started <= timeout:
            if any(s.tick.match(locator('庭院事务', key)) for key in keys):
                return True
            yield CONTINUE
        return False
