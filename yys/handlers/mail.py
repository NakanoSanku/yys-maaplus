"""根据确认框、奖励和邮箱画面推进领取状态。"""
from dataclasses import dataclass
from enum import Enum, auto

from maaplus import CONTINUE, DONE, NavigationState

from ..logic import explain
from ..navigation import Scene
from ..steps import now
from ..ui import any_hit, click, locator
from .common import HandlerResult, REWARD_OVERLAY, Status


CLAIM_BUTTON = ('mail', '一键领取')
CONFIRM_BUTTON = ('mail_claim_confirm', '全部领取确定')
MAIL_MARKERS = ('一键已读', '删除已读', '无邮件')
MAIL_STABLE_MS = 500
REWARD_GRACE_MS = 2_000


class Phase(Enum):
    CHECK_MAIL = auto()
    WAIT_CONFIRM = auto()
    WAIT_REWARD = auto()
    RETURN_HOME = auto()
    CLEAR_LATE_REWARD = auto()
    FINISHED = auto()


TIMEOUT_TEXT = {
    Phase.CHECK_MAIL: '未能确认邮箱状态',
    Phase.WAIT_CONFIRM: '点击一键领取后未出现确认框',
    Phase.WAIT_REWARD: '领取结果未知，未看到奖励，也未确认领取按钮消失',
    Phase.RETURN_HOME: '未能返回庭院',
    Phase.CLEAR_LATE_REWARD: '返回庭院后奖励画面未恢复稳定',
}


@dataclass
class MailRun:
    phase: Phase = Phase.CHECK_MAIL
    since: float = 0
    evidence_since: float | None = None
    claimed: bool | None = False
    result: HandlerResult | None = None

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)
        self.evidence_since = None

    def stable(self, observed, tick, duration_ms):
        if not observed:
            self.evidence_since = None
            return False
        current = now(tick)
        if self.evidence_since is None:
            self.evidence_since = current
        return current - self.evidence_since >= duration_ms


class MailHandler:
    def __init__(self, settings, navigator):
        self.settings = settings
        self.navigator = navigator
        self.last_run = None

    @property
    def result(self):
        return self.last_run.result if self.last_run else None

    @property
    def completed(self):
        return int(self.result is not None and self.result.status is Status.COMPLETED)

    def __call__(self, tick):
        run = tick.state.get('mail')
        if run is None:
            run = tick.state['mail'] = MailRun(since=now(tick))
        self.last_run = run
        if run.phase is Phase.FINISHED:
            return DONE
        timeout = self.settings.wait_timeout_ms
        if run.phase is Phase.CLEAR_LATE_REWARD:
            timeout += REWARD_GRACE_MS
        if now(tick) - run.since > timeout:
            reason = TIMEOUT_TEXT[run.phase]
            run.result = HandlerResult(Status.FAILED, reason, {'claimed': run.claimed})
            raise TimeoutError(reason)
        advance = {
            Phase.CHECK_MAIL: self._check_mail,
            Phase.WAIT_CONFIRM: self._wait_confirm,
            Phase.WAIT_REWARD: self._wait_reward,
            Phase.RETURN_HOME: self._return_home,
            Phase.CLEAR_LATE_REWARD: self._clear_late_reward,
        }[run.phase]
        return advance(tick, run)

    def _check_mail(self, tick, run):
        if click(tick, *REWARD_OVERLAY):
            run.evidence_since = None
        elif tick.match(locator(*CONFIRM_BUTTON)):
            # A confirm dialog already open at entry has no claim action from this run.
            run.evidence_since = None
        elif click(tick, *CLAIM_BUTTON):
            run.enter(Phase.WAIT_CONFIRM, tick)
        elif run.stable(any_hit(tick, 'mail', MAIL_MARKERS), tick, MAIL_STABLE_MS):
            run.enter(Phase.RETURN_HOME, tick)
        return CONTINUE

    def _wait_confirm(self, tick, run):
        if tick.match(locator(*CONFIRM_BUTTON)):
            # The click can reach the game even if the controller reports an error.
            run.claimed = None
            run.enter(Phase.WAIT_REWARD, tick)
            click(tick, *CONFIRM_BUTTON)
        return CONTINUE

    def _wait_reward(self, tick, run):
        if tick.match(locator(*REWARD_OVERLAY)):
            explain(tick, '已识别邮箱奖励', evidence='reward')
            run.claimed = True
            run.enter(Phase.RETURN_HOME, tick)
            click(tick, *REWARD_OVERLAY)
            return CONTINUE
        no_claim = (not tick.match(locator(*CONFIRM_BUTTON))
                    and not tick.match(locator(*CLAIM_BUTTON))
                    and any_hit(tick, 'mail', MAIL_MARKERS))
        if run.stable(no_claim, tick, MAIL_STABLE_MS):
            explain(tick, '领取按钮已消失', evidence='mailbox', stable_ms=MAIL_STABLE_MS)
            run.claimed = True
            run.enter(Phase.RETURN_HOME, tick)
        return CONTINUE

    def _courtyard_ready(self, tick):
        return (not click(tick, *REWARD_OVERLAY)
                and self.navigator.ensure(Scene.COURTYARD, tick) is NavigationState.READY)

    def _return_home(self, tick, run):
        if self._courtyard_ready(tick):
            if not run.claimed:
                return self._finish(tick, run)
            run.enter(Phase.CLEAR_LATE_REWARD, tick)
            run.evidence_since = run.since
        return CONTINUE

    def _clear_late_reward(self, tick, run):
        if run.stable(self._courtyard_ready(tick), tick, REWARD_GRACE_MS):
            return self._finish(tick, run)
        return CONTINUE

    @staticmethod
    def _finish(tick, run):
        reason = 'claimed' if run.claimed else 'no claimable mail'
        run.result = HandlerResult(Status.COMPLETED, reason, {'claimed': run.claimed})
        run.enter(Phase.FINISHED, tick)
        return DONE
