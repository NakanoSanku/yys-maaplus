"""花合战的任务经验、等级奖励和花札礼盒。"""
from dataclasses import dataclass, field
import re

from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import now, ocr_rows, stable_reading, wait_for
from ..ui import click, locator
from ..ui.screens.daily.flower import FlowerRewardUI, FlowerUI, REWARDS_TAB_AREA
from .common import Handler, HandlerRun, Status, navigate


PERIODS = ('今日', '本周', '本月')
TASKS_TAB_AREA = (1194, 309, 45, 106)
RECEIPT = locator('reward_dialog', '一键每日_获得奖励')


@dataclass
class FlowerRun(HandlerRun):
    period_index: int = 0
    claims: list = field(default_factory=list)
    boxes: int = 0
    level_checked: bool = False


def active_period(tick, period):
    if not tick.match(FlowerUI.任务页签已选):
        return False
    if period == '今日' and tick.match(FlowerUI.今日任务进度栏):
        return True
    heading = tick.match(FlowerRewardUI.当前周期)
    return bool(heading and (heading.text or '').startswith(period))


def period_tab(tick, period):
    rows = ocr_rows(tick.match(FlowerUI.任务周期页签))
    found = [box for text, box in rows if text.startswith(period)]
    return tuple(found[0]) if len(found) == 1 else None


def gift_option(tick, choice):
    cards = (FlowerUI.左侧礼盒选项, FlowerUI.中间礼盒选项, FlowerUI.右侧礼盒选项)
    found = [box for marker in cards for name, box in ocr_rows(tick.match(marker)) if name == choice]
    if not found and choice == '御魂养成' and (left := tick.match(FlowerUI.遮挡礼盒左侧标签)):
        found = [left.box]
    return tuple(found[0]) if len(found) == 1 else None


class FlowerHandler(Handler):
    run_type = FlowerRun

    def start(self, s, run):
        skip = locator('一键每日', '花合战跳过')
        yield from navigate(s, self.navigator, Scene.FLOWER, self.settings.wait_timeout_ms,
                            dismiss=lambda tick: tick.match(skip) and tick.match(skip).click())
        return self.period

    def period(self, s, run):
        timeout = self.settings.wait_timeout_ms
        yield from self.close_receipt(s)
        if run.period_index == len(PERIODS):
            return self.level
        if not s.tick.match(FlowerUI.任务页签已选):
            if not (s.tick.match(FlowerUI.奖励页签已选) or s.tick.match(FlowerUI.花合战问号)):
                raise RuntimeError('未确认花合战任务页签入口')
            s.tick.click_area(TASKS_TAB_AREA)
            yield CONTINUE
            yield from s.wait(FlowerUI.任务页签已选, timeout=timeout)
        period = PERIODS[run.period_index]
        if not active_period(s.tick, period):
            tab = yield from stable_reading(s, lambda tick: period_tab(tick, period), timeout)
            if tab is None:
                raise RuntimeError(f'未确认花合战「{period}」任务页签')
            s.tick.click_area(tab)
            yield CONTINUE
            if not (yield from wait_for(s, lambda tick: active_period(tick, period), timeout)):
                raise RuntimeError(f'未确认花合战「{period}」任务内容')
        yield from self.claim(s, run, period, lambda tick: active_period(tick, period))
        run.period_index += 1
        return self.period

    def level(self, s, run):
        timeout = self.settings.wait_timeout_ms
        yield from self.close_receipt(s)
        if not s.tick.match(FlowerUI.奖励页签已选):
            if not s.tick.match(FlowerUI.任务页签已选):
                raise RuntimeError('未确认花合战等级奖励入口')
            s.tick.click_area(REWARDS_TAB_AREA)
            yield CONTINUE
            yield from s.wait(FlowerUI.奖励页签已选, timeout=timeout)
        def loaded(tick):
            return tick.match(FlowerUI.奖励页签已选) and tick.match(FlowerUI.等级奖励档位)
        if not (yield from wait_for(s, loaded, timeout)):
            raise RuntimeError('花合战等级奖励尚未加载')
        yield from self.claim(s, run, '等级奖励', loaded)
        run.level_checked = True
        return self.finish_rewards

    def claim(self, s, run, source, ready):
        timeout = self.settings.wait_timeout_ms
        def state(tick):
            if ready(tick):
                return 'available' if tick.match(FlowerUI.全部领取) else 'empty'
        status = yield from stable_reading(s, state, timeout)
        if status == 'empty':
            return
        if status != 'available':
            raise RuntimeError(f'未确认花合战{source}的领取状态')
        s.tick.match(FlowerUI.全部领取).click()
        yield CONTINUE
        def response(tick):
            if tick.match(FlowerUI.花札礼盒标题):
                return 'gift'
            if tick.match(RECEIPT):
                return 'reward'
            return 'claimed' if state(tick) == 'empty' else None
        receipt = yield from stable_reading(s, response, timeout)
        if not receipt:
            raise RuntimeError(f'花合战{source}未见领取回执')
        run.claims.append(source)
        if receipt == 'reward':
            yield from self.close_receipt(s)
        if receipt == 'gift' or s.tick.match(FlowerUI.花札礼盒标题):
            yield from self.gifts(s, run)

    def close_receipt(self, s):
        if not s.tick.match(RECEIPT):
            return
        deadline = now(s.tick) + self.settings.wait_timeout_ms
        next_press = now(s.tick)
        attempts = 0
        while now(s.tick) <= deadline:
            if not s.tick.match(RECEIPT):
                if (s.tick.match(FlowerUI.任务页签已选) or s.tick.match(FlowerUI.奖励页签已选)
                        or s.tick.match(FlowerUI.花札礼盒标题)):
                    return
            elif attempts < 2 and now(s.tick) >= next_press:
                if not click(s.tick, 'reward_dialog', '一键每日_获得奖励'):
                    raise RuntimeError('未能关闭花合战奖励回执')
                attempts += 1
                next_press = now(s.tick) + 1500
            yield CONTINUE
        raise RuntimeError('花合战奖励回执尚未关闭或页签未恢复')

    def gifts(self, s, run):
        timeout = self.settings.wait_timeout_ms
        while s.tick.match(FlowerUI.花札礼盒标题):
            count = re.search(r'\d+', s.tick.match(FlowerUI.待选礼盒数量).text or '')
            box = yield from stable_reading(s, lambda tick: gift_option(tick, self.settings.gift_choice), timeout)
            if box is None or not count:
                raise RuntimeError('花札礼盒未能确认指定奖励及剩余数量')
            before = int(count[0])
            s.tick.click_area(box)
            yield CONTINUE
            def selected(tick):
                marks = ocr_rows(tick.match(FlowerRewardUI.礼盒已选))
                return len(marks) == 1 and abs(marks[0][1][0] - box[0]) <= 120
            if not (yield from wait_for(s, selected, timeout)):
                raise RuntimeError('花札礼盒未能确认所选奖励')
            yield from s.wait(FlowerRewardUI.礼盒领取, timeout=timeout)
            s.tick.match(FlowerRewardUI.礼盒领取).click()
            yield CONTINUE
            def received(tick):
                if tick.match(RECEIPT):
                    return 'reward'
                if not tick.match(FlowerUI.花札礼盒标题):
                    return 'closed' if tick.match(FlowerUI.奖励页签已选) else None
                after = re.search(r'\d+', tick.match(FlowerUI.待选礼盒数量).text or '')
                return 'next' if after and int(after[0]) == before - 1 else None
            evidence = yield from stable_reading(s, received, timeout)
            if not evidence:
                raise RuntimeError('花札礼盒提交后未确认领取结果')
            run.boxes += 1
            if evidence == 'reward':
                yield from self.close_receipt(s)
                if before > 1:
                    def next_box(tick):
                        left = re.search(r'\d+', tick.match(FlowerUI.待选礼盒数量).text or '')
                        return left and int(left[0]) == before - 1 and tick.match(FlowerUI.花札礼盒标题)
                    if not (yield from wait_for(s, next_box, timeout)):
                        raise RuntimeError('花札礼盒下一档数量未确认')

    def finish_rewards(self, s, run):
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        status = Status.COMPLETED if run.claims else Status.SKIPPED
        return self.finish(status, '已领取花合战奖励' if run.claims else '当前花合战奖励均已领取',
                           claimed=run.claims, gifts=run.boxes, checked_periods=list(PERIODS))
