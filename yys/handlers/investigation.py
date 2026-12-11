"""探查入口、提醒确认与返回探索。"""
from dataclasses import dataclass, field

from maaplus import CONTINUE, DONE

from ..decisions import qiling_map
from ..contract_regions import ContractRegion
from ..dungeon_choices import INVESTIGATION_MODES, INVESTIGATION_NO_TARGET
from ..logic import explain
from ..steps import InputGate, now
from ..ui.screens.qiling.qiling_map import (
    QilingMapUI, confirmed_target_count, dismiss_search_card_prompt, map_overlay_open,
)
from ..ui.screens.qiling.qiling_search_settings import search_settings_open
from .activities import ManualHandler, Run, Screens, Spec
from .common import HandlerResult, Status


SEARCH_CARDS_EXHAUSTED = '强力探查符已用完，无法开始五倍探查'


def observed_search_mode(tick):
    checked = tick.match(QilingMapUI.五倍已选)
    unchecked = tick.match(QilingMapUI.五倍未选)
    if checked and not unchecked:
        return 'fivefold', checked.box
    if unchecked and not checked:
        return 'normal', unchecked.box
    return None, None


@dataclass
class InvestigationRun(Run):
    region: ContractRegion = field(default_factory=ContractRegion)
    mode_gate: InputGate = field(default_factory=InputGate)
    observed_mode: str | None = None
    no_search_cards: bool = False
    target_count: int | None = None
    found_count: int = 0
    pending_mode: str | None = None
    confirmed_challenge: dict[str, str] | None = None
    reminder_submitted: bool = False
    map_return_seen: bool = False


class InvestigationScreens(Screens):
    def label(self):
        return self.tick.match(QilingMapUI.qiling_title)

    def advance(self):
        r = self.r
        target = self.settings.stop_target
        if target != INVESTIGATION_NO_TARGET and self.tick.match(QilingMapUI.地域页标题):
            r.region.select(self.tick, '平安京' if qiling_map(target)[0] else '逢魔之原', map_visible=False)
            return CONTINUE
        self.previous_target_count, r.target_count = r.target_count, None
        self.previous_map_return, r.map_return_seen = r.map_return_seen, False
        seconds = self.settings.start_wait_seconds
        if seconds and r.phase == 'REMINDER':
            self.phase('ENTER')
        if seconds and r.phase == 'ENTER':
            if self.results() or self.battle():
                return CONTINUE
            if self.page() and self.tick.state.pop('battle_ended_offline', False):
                raise RuntimeError('探查断线期间战斗已结束，返回地图后未见结算')
            if now(self.tick) - r.since >= seconds * 1000:
                raise TimeoutError(f'提交探查后 {seconds} 秒内未确认入战')
            return CONTINUE
        return super().advance()

    def overlays(self):
        r = self.r
        if r.phase in ('PAGE', 'TARGET_CHECK', 'SEARCH_MODE', 'ENTER', 'REMINDER') and self.tick.match(QilingMapUI.强力探查符标题):
            self.stop_for_search_cards()
            return True
        if r.active:
            confirm = next((k for k in ('确定', '继续挑战') if self.hit(k)), None)
            if confirm and (self.hit('不再提醒1') or self.hit('不再提醒2') or r.reminder_ticked):
                waiting_for_entry = self.settings.start_wait_seconds and r.phase in ('ENTER', 'REMINDER')
                if waiting_for_entry and r.reminder_submitted:
                    return False
                if waiting_for_entry:
                    self.phase('REMINDER')
                r.target_count = None
                r.map_return_seen = False
                if not r.reminder_ticked and self.hit('不再提醒1'):
                    if self.press('不再提醒1'):
                        r.reminder_ticked = True
                elif self.press(confirm):
                    r.reminder_ticked = False
                    if waiting_for_entry:
                        r.reminder_submitted = True
                        self.phase('ENTER')
                return True
        return False

    def stop_for_search_cards(self):
        self.r.no_search_cards = True
        self.stop(SEARCH_CARDS_EXHAUSTED)

    def stop_at_win_count(self):
        # Read the map after settlement before reporting the outcome at the win cap.
        return self.settings.stop_target == INVESTIGATION_NO_TARGET and super().stop_at_win_count()

    def target_allows_search(self):
        target = self.settings.stop_target
        if target == INVESTIGATION_NO_TARGET:
            return True
        r = self.r
        in_heian, index = qiling_map(target)
        if ((not in_heian or r.region.current or r.region.submitted or r.region.observed(self.tick))
                and not r.region.select(self.tick, '平安京' if in_heian else '逢魔之原', map_visible=True)):
            return False
        count = r.target_count = confirmed_target_count(self.tick, index)
        previous = self.previous_target_count
        if count == 0 and r.completed < self.settings.times:
            if previous != 0:
                # The existing input gate can use the same two empty map frames.
                r.gate.previous = r.mode_gate.previous = None
            return True
        r.gate.previous = r.mode_gate.previous = None
        if r.active:
            return False  # Wait for a submitted challenge to enter or settle.
        if r.phase == 'PAGE':
            self.phase('TARGET_CHECK')
        if count is not None and count == previous:
            r.found_count = count
            self.stop(f'已发现「{target}」×{count}' if count else f'已达目标胜场，尚未发现「{target}」')
        return False

    def before_challenge(self):
        r = self.r
        if map_overlay_open(self.tick) or search_settings_open(self.tick):
            r.gate.previous = r.mode_gate.previous = None
            return False
        if r.entered or (r.active and self.settings.start_wait_seconds):
            if self.previous_map_return:
                reason = '探查已返回地图，未确认上一场结算' if r.entered else '探查备战后返回地图，未确认入战'
                raise RuntimeError(reason)
            r.map_return_seen = True
            return False
        if r.challenge_attempts >= self.spec.attempts:
            raise TimeoutError('探查挑战重试用尽，未确认入战')
        if not self.target_allows_search():
            return False
        mode, box = observed_search_mode(self.tick)
        requested = self.settings.search_mode
        effective = mode if requested == 'current' else requested
        if effective == 'fivefold' and self.tick.match(QilingMapUI.强力探查符为零):
            if not r.active:
                self.stop_for_search_cards()
            r.gate.previous = None
            return False
        if requested != 'current' and mode != requested:
            r.gate.previous = None
            if box is None or r.active:
                r.mode_gate.previous = None
            else:
                r.mode_gate.target(self.tick, ('探查倍率', mode), box, limit=2)
            if not r.active:
                self.phase('SEARCH_MODE')
            return False
        r.mode_gate.reset()
        if r.phase == 'SEARCH_MODE':
            self.phase('PAGE')
        if mode is not None and mode != r.observed_mode:
            r.observed_mode = mode
            explain(self.tick, f'已确认{INVESTIGATION_MODES[mode]}探查', search_mode=mode)
        self.submission_mode = mode
        return True

    def challenge(self):
        attempts = self.r.challenge_attempts
        handled = super().challenge()
        if self.r.challenge_attempts > attempts:
            self.r.pending_mode = self.submission_mode
            self.r.reminder_submitted = False
        return handled

    def entry(self):
        if self.r.active or self.page():
            return False
        if self.hit('契灵之境入口') and self.hit('探索主界面加成'):
            self.press('契灵之境入口')
            return True
        return False

    def leave(self):
        if self.tick.match(QilingMapUI.强力探查符标题):
            dismiss_search_card_prompt(self.tick)
        elif self.hit('探索主界面加成') and self.hit('契灵之境入口'):
            return True
        elif self.label():
            self.press('契灵返回')
        return False


class InvestigationHandler(ManualHandler):
    policy = Spec('探查', ('探查按钮',), ('探查结算',), ('探查上锁',), ('探查解锁',), 4, '契灵之境')
    screens_type = InvestigationScreens
    run_type = InvestigationRun
    result: HandlerResult | None = None

    @property
    def current_phase(self):
        if self.last_run:
            return 'INVESTIGATION_REVIEW_RESULT' if self.last_run.map_return_seen else f'INVESTIGATION_{self.last_run.phase}'

    def phase_timeout(self, run):
        if run.phase == 'ENTER' and self.settings.start_wait_seconds:
            return None  # The entry phase checks for admission on the deadline frame.
        return super().phase_timeout(run)

    def __call__(self, tick):
        self.result = None
        run = tick.state.get(self.spec.key)
        previous_attacks = run.attacks if run else 0
        if run and 'network_resumed_from' in tick.state:
            run.target_count = None
            run.map_return_seen = False
        outcome = super().__call__(tick)
        run = self.last_run
        if run.attacks > previous_attacks:
            run.confirmed_challenge = {'search_mode': run.pending_mode} if run.pending_mode else None
        if outcome is DONE:
            details = {'completed': run.completed, 'attacks': run.attacks, 'target': self.settings.times}
            if run.no_search_cards:
                self.result = HandlerResult(Status.SKIPPED, run.reason, details)
            elif self.settings.stop_target != INVESTIGATION_NO_TARGET:
                self.result = HandlerResult(Status.COMPLETED, run.reason, {
                    **details, 'stop_target': self.settings.stop_target, 'available': run.found_count,
                    'goal_met': run.found_count > 0,
                })
            else:
                self.result = HandlerResult(Status.COMPLETED, '已达到目标探查胜场', details)
        return outcome
