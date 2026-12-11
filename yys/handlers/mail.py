"""根据确认框、奖励和邮箱画面推进领取状态。"""
from dataclasses import dataclass
from enum import Enum, auto

from maaplus import CONTINUE, DONE, NavigationState

from ..logic import explain
from ..navigation import Scene
from ..steps import now, resumed
from ..ui import any_hit, click, locator
from ..ui.screens.mail.chat_ornament_reward import CLOSE_ENTRY as CHAT_ORNAMENT_CLOSE, chat_ornament_visible
from .common import HandlerResult, REWARD_OVERLAY, Status


CLAIM_BUTTON = ('mail', '一键领取')
CONFIRM_BUTTON = ('mail_claim_confirm', '全部领取确定')
MAIL_CLOSE = ('mail', '红叉')
MAIL_MARKERS = ('一键已读', '删除已读', '无邮件')
LOADED_MAILBOX = ('一键已读', '删除已读', '列表信封')
MAIL_STABLE_MS = 500
REWARD_GRACE_MS = 2_000


def visible_mail_reward(tick):
    if tick.match(locator(*REWARD_OVERLAY)):
        return REWARD_OVERLAY
    if chat_ornament_visible(tick):
        return CHAT_ORNAMENT_CLOSE
    return None


def mail_confirmation_open(tick):
    return (tick.match(locator(*MAIL_CLOSE)) and tick.match(locator(*CONFIRM_BUTTON))
            and any_hit(tick, 'mail', ('一键领取', *MAIL_MARKERS)))


def mailbox_without_attachments(tick):
    if not tick.match(locator(*MAIL_CLOSE)):
        return None
    if tick.match(locator('mail', '无邮件')):
        return 'empty'
    if all(tick.match(locator('mail', key)) for key in LOADED_MAILBOX):
        return 'no_attachments'
    return None


def mailbox_handoff_reason(tick):
    if visible_mail_reward(tick):
        return '当前有待处理的奖励回执，请在游戏内处理后再继续'
    if mail_confirmation_open(tick):
        return '邮箱已有确认框，请在游戏内核对后再继续'
    return ''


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
    evidence: str | bool | None = None
    claimed: bool | None = False
    mailbox: str | None = None
    receipt: str | None = None
    reopen_mail: bool = False
    confirm_attempts: int = 0
    retry_confirm_at: float = 0
    result: HandlerResult | None = None

    def enter(self, phase, tick):
        self.phase = phase
        self.since = now(tick)
        self.clear_evidence()

    def clear_evidence(self):
        self.evidence = self.evidence_since = None

    def stable(self, observed, tick, duration_ms):
        if not observed:
            self.clear_evidence()
            return False
        current = now(tick)
        if self.evidence_since is None or self.evidence != observed:
            self.evidence = observed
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

    @property
    def current_phase(self):
        if self.last_run is None or self.last_run.phase is Phase.FINISHED:
            return None
        return f'MAIL_{self.last_run.phase.name}'

    def __call__(self, tick):
        run = tick.state.get('mail')
        if run is None:
            run = tick.state['mail'] = MailRun(phase=Phase.CHECK_MAIL, since=now(tick))
        self.last_run = run
        if run.phase is Phase.FINISHED:
            return DONE
        if tick.state.pop('recovered_to_home', False):
            run.confirm_attempts = 0
            run.enter(Phase.RETURN_HOME if run.claimed else Phase.CHECK_MAIL, tick)
            run.reopen_mail = not run.claimed
        if run.reopen_mail:
            if self.navigator.ensure(Scene.MAIL, tick) is not NavigationState.READY:
                if now(tick) - run.since >= self.settings.wait_timeout_ms:
                    raise TimeoutError('重登后未能重新打开邮箱')
                return CONTINUE
            run.reopen_mail = False
            if run.claimed is None:
                # The previous claim may already have landed. Check its receipt in the reopened inbox.
                run.enter(Phase.WAIT_REWARD, tick)
                if tick.match(locator(*CLAIM_BUTTON)) and not tick.match(locator(*CONFIRM_BUTTON)) and not visible_mail_reward(tick):
                    run.enter(Phase.CHECK_MAIL, tick)
        if 'network_resumed_from' in tick.state:
            run.clear_evidence()
            resumed(run, tick)
        timeout = self.settings.wait_timeout_ms
        if run.phase is Phase.CLEAR_LATE_REWARD:
            timeout += REWARD_GRACE_MS
        elif run.phase is Phase.WAIT_CONFIRM and self.settings.confirm_wait_seconds:
            timeout = self.settings.confirm_wait_seconds * 1000
        if now(tick) - run.since > timeout:
            reason = TIMEOUT_TEXT[run.phase]
            if run.phase is Phase.WAIT_CONFIRM and self.settings.confirm_wait_seconds:
                reason = f'点击一键领取后 {self.settings.confirm_wait_seconds} 秒内未确认领取对话框'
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
        if reward := visible_mail_reward(tick):
            click(tick, *reward)
            run.clear_evidence()
        elif tick.match(locator(*CONFIRM_BUTTON)):
            if mail_confirmation_open(tick):
                return self._hand_off(tick, run, '邮箱已有确认框，请在游戏内核对后再继续')
            run.clear_evidence()
        elif tick.match(locator(*CLAIM_BUTTON)):
            if click(tick, *CLAIM_BUTTON):
                run.enter(Phase.WAIT_CONFIRM, tick)
        else:
            mailbox = mailbox_without_attachments(tick)
            if mailbox == 'no_attachments' or run.stable(mailbox, tick, MAIL_STABLE_MS):
                return self._leave_mail(tick, run, mailbox)
        return CONTINUE

    def _wait_confirm(self, tick, run):
        if tick.match(locator(*CONFIRM_BUTTON)):
            # The click can reach the game even if the controller reports an error.
            run.claimed = None
            run.enter(Phase.WAIT_REWARD, tick)
            click(tick, *CONFIRM_BUTTON)
            run.confirm_attempts = 1
            run.retry_confirm_at = now(tick) + 1500
        return CONTINUE

    def _wait_reward(self, tick, run):
        if reward := visible_mail_reward(tick):
            run.receipt = 'reward' if reward == REWARD_OVERLAY else 'chat_ornament_reward'
            explain(tick, '已识别邮箱奖励', evidence=run.receipt)
            run.claimed = True
            run.enter(Phase.RETURN_HOME, tick)
            click(tick, *reward)
            return CONTINUE
        if mail_confirmation_open(tick):
            if run.confirm_attempts < 3 and now(tick) >= run.retry_confirm_at:
                click(tick, *CONFIRM_BUTTON)
                run.retry_confirm_at = now(tick) + 2000
                run.confirm_attempts += 1
            return CONTINUE
        mailbox = (mailbox_without_attachments(tick) if not tick.match(locator(*CONFIRM_BUTTON))
                   and not tick.match(locator(*CLAIM_BUTTON)) else None)
        if run.stable(mailbox, tick, MAIL_STABLE_MS):
            explain(tick, '领取按钮已消失', evidence='mailbox', stable_ms=MAIL_STABLE_MS)
            run.claimed = True
            run.receipt = 'mailbox'
            return self._leave_mail(tick, run, mailbox)
        return CONTINUE

    def _leave_mail(self, tick, run, mailbox):
        run.mailbox = mailbox
        run.enter(Phase.RETURN_HOME, tick)
        return self._return_home(tick, run)

    @staticmethod
    def _hand_off(tick, run, reason):
        run.result = HandlerResult(Status.SKIPPED, reason, {'claimed': False, 'manual_input_required': True})
        run.enter(Phase.FINISHED, tick)
        return DONE

    def _courtyard_ready(self, tick):
        if reward := visible_mail_reward(tick):
            click(tick, *reward)
            return False
        return self.navigator.ensure(Scene.COURTYARD, tick) is NavigationState.READY

    def _return_home(self, tick, run):
        if self._courtyard_ready(tick):
            if not run.claimed:
                return self._finish(tick, run)
            run.enter(Phase.CLEAR_LATE_REWARD, tick)
            run.evidence = True
            run.evidence_since = run.since
        return CONTINUE

    def _clear_late_reward(self, tick, run):
        if run.stable(self._courtyard_ready(tick), tick, REWARD_GRACE_MS):
            return self._finish(tick, run)
        return CONTINUE

    def _finish(self, tick, run):
        details = {'claimed': run.claimed}
        reason = 'claimed' if run.claimed else 'no claimable mail'
        if run.receipt:
            details['receipt'] = run.receipt
        run.result = HandlerResult(Status.COMPLETED, reason, details)
        run.enter(Phase.FINISHED, tick)
        return DONE
