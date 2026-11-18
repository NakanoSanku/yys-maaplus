"""庭院事务免费行的匹配、领取及奖励确认。"""
import numpy as np
from maaplus import CONTINUE

from ..navigation import Scene
from ..routes import close_agency_reward
from ..steps import boxes, now, step, Outcome
from ..ui import click
from ..ui.screens.daily.agency import AgencyUI
from .common import Handler, Status, center, navigate


def claim_row(labels, buttons, allowed):
    """OCR observations are (text, xywh); require an exact whitelisted row label."""
    for text, box in labels:
        label = text.replace(' ', '')
        if label not in allowed:
            continue
        y = center(box)[1]
        aligned = [button for label, button in buttons if label in ('完成', '领取')
                   and 970 <= button[0] <= 1130 and abs(center(button)[1] - y) <= 40]
        if len(aligned) == 1:
            return label, aligned[0]
    return None


def completed_row(labels, stamps, allowed):
    for text, box in labels:
        label = text.replace(' ', '')
        if label in allowed and any(abs(center(stamp)[1] - center(box)[1]) <= 40 for stamp in stamps):
            return label
    return None


def row_titles(tick):
    image = tick.image
    if not isinstance(image, np.ndarray):
        return None
    x, y, _, height = AgencyUI.agency_rows.roi
    # Sample the title column away from the animated rewards and counters.
    return image[y:y + height:3, x:x + 170:3, 1].astype(np.int16)


class FreeRowHandler(Handler):
    stop_when_completed = False

    def start(self, s, run):
        yield from self.wait_for_daily_tab(s)
        return self.select_row

    def wait_for_daily_tab(self, s):
        started = now(s.tick)
        next_tab_click = started
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if close_agency_reward(s.tick):
                yield CONTINUE
                continue
            if s.tick.match(AgencyUI.日常已点击):
                return
            if now(s.tick) >= next_tab_click and click(s.tick, 'agency', '日常未点击'):
                next_tab_click = now(s.tick) + 2500
            elif self.navigator.detect(s.tick) is Scene.COURTYARD:
                self.navigator.ensure(Scene.COURTYARD_AGENCY, s.tick)
            yield CONTINUE
        raise TimeoutError('未确认庭院事务的日常页签已加载')

    def scroll_rows(self, s):
        before = row_titles(s.tick)
        s.tick.swipe([(900, 580), (900, 220)], duration=650)
        yield CONTINUE
        deadline = now(s.tick) + 1000
        previous = None
        while now(s.tick) < deadline:
            current = row_titles(s.tick) if before is not None and s.tick.match(AgencyUI.日常已点击) else None
            if (current is not None and previous is not None
                    and np.abs(previous - current).mean() <= 1
                    and np.abs(before - current).mean() >= 8):
                break
            previous = current
            yield CONTINUE
        yield from self.wait_for_daily_tab(s)

    def select_row(self, s, run):
        for page in range(10):
            if page:
                yield from self.scroll_rows(s)
            result = s.tick.match(AgencyUI.agency_rows)
            observations = list(zip(result.texts, result.boxes))
            if claim := claim_row(observations, observations, self.allowed_rows):
                label, target = claim
                self.explain(s, f'已识别可领取的免费项目「{label}」', row=label, page=page + 1)
                s.tick.click_area(target)
                yield CONTINUE
                return self.confirm_claim
            if self.stop_when_completed:
                stamps = boxes(s.tick.match(AgencyUI.事务已完成))
                if label := completed_row(observations, stamps, self.allowed_rows):
                    yield from navigate(s, self.navigator, Scene.COURTYARD)
                    return self.finish(Status.SKIPPED, f'「{label}」已完成', flow=self.key)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(Status.SKIPPED, 'no individually recognized free row', flow=self.key)

    def confirm_claim(self, s, run):
        yield from self.reward(s)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        return self.finish(reason='individual free row reward observed', flow=self.key)

    def reward(self, s):
        started = now(s.tick)
        observed = False
        while now(s.tick) - started <= self.settings.wait_timeout_ms:
            if step(s.tick, success=('通用达摩奖励',), failure=(), intermediate=()) is not Outcome.NONE:
                observed = True
                yield CONTINUE
                continue
            if click(s.tick, 'reward_dialog', '一键每日_获得奖励'):
                if not observed:
                    self.explain(s, '已识别领取奖励弹窗')
                observed = True
                yield CONTINUE
                continue
            if click(s.tick, 'share', '截图分享'):
                yield CONTINUE
                continue
            handled = False
            for key in ('签到界面红叉', '签到界面红叉一'):
                if click(s.tick, '庭院事务', key):
                    handled = True
                    break
            if handled:
                # Live 2026-11-16: claiming 每日一签 shows only the sign-in card (no 获得奖励
                # popup); the card appears only after the row was claimed, so closing it confirms.
                if not observed:
                    self.explain(s, '已识别签到卡片，确认领取')
                observed = True
                yield CONTINUE
                continue
            if observed and self.navigator.detect(s.tick) is Scene.COURTYARD_AGENCY:
                return
            yield CONTINUE
        raise TimeoutError('Individual daily claim reward unconfirmed; no repeat click')
