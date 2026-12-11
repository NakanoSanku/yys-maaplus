"""斗技名仕、晋升和胜负计数。"""
from dataclasses import dataclass, replace
import re

from ..duel_bp import tier_at
from ..presets import optional_step
from ..steps import Withdrawal, now, ocr_rows
from ..ui import locator
from ..ui.screens.duel.duel_match import DuelLobbyUI
from ..ui.screens.duel.duel_matching import DuelMatchingUI
from ..ui.screens.duel.duel_ranking_prompt import DuelRankingPromptUI
from ..ui.screens.duel.duel_result import DuelOutcomeUI
from ..ui.screens.duel.duel_win_reward import win_reward_open
from .activities import ManualHandler, Run, Screens, Spec
from .common import HandlerResult, Status


@dataclass
class DuelRun(Run):
    result: HandlerResult | None = None
    previous_reading: tuple | None = None
    score: int | None = None
    honor: tuple[int, int] | None = None
    loss_streak: int = 0
    outcome: str | None = None
    previous_outcome: str | None = None
    applied_reference: str = ''
    wanted_reference: str = ''
    tier_mode: str = ''

    def next_battle(self, current):
        super().next_battle(current)
        self.previous_reading = self.previous_outcome = self.outcome = None


def labeled_numbers(hit, pattern):
    values = {match.groups() for text, _ in ocr_rows(hit)
              if (match := re.fullmatch(pattern, ''.join(text.split())))}
    if len(values) == 1:
        return tuple(map(int, values.pop()))
    return ()


class DuelScreens(Screens):
    continue_on_failure = True

    def page(self):
        return bool(self.label() and any(self.hit(key) for key in self.spec.challenge))

    def overlays(self):
        if (not self.r.active and self.tick.match(DuelRankingPromptUI.排名展示提示)
                and self.label()):
            self.r.gate.click(self.tick, 'duel_ranking_prompt', '取消')
            return True
        if (not self.r.active or self.r.phase == 'RESULT') and win_reward_open(self.tick):
            self.r.gate.click(self.tick, 'duel_win_reward', '点击屏幕继续')
            return True
        if self.hit('名仕五角星') and self.label():
            self.stop('已达到名仕，停止匹配')
            return True
        if self.hit('斗技练习') and self.label():
            self.stop('斗技当前未开放，已停止')
            return True
        if self.hit('恭喜晋升') and self.label():
            self.press('红叉')
            return True
        return False

    def entry(self):
        if self.r.phase not in ('ENTER', 'MATCHED'):
            return False
        matched = self.tick.match(DuelMatchingUI.匹配成功)
        if matched:
            self.phase('MATCHED')
        if self.r.phase == 'MATCHED':
            if not matched and self.page():
                return False
            if now(self.tick) - self.r.since >= self.settings.wait_timeout_ms:
                self.unconfirmed_match('已确认斗技匹配，后续备战或结算无法核对，请在游戏内处理', manual_input_required=True)
            return True
        seconds = self.settings.start_wait_seconds
        if self.r.phase != 'ENTER' or not seconds:
            return False
        if now(self.tick) - self.r.since >= seconds * 1000:
            self.unconfirmed_match(f'提交后 {seconds} 秒内未确认斗技匹配或入战')
        return True

    def before_challenge(self):
        if self.r.phase in ('MATCHED', 'BATTLE'):
            self.r.terminal_loss = True
            self.stop('已匹配斗技，返回后未确认结算')
            return False
        if self.r.challenge_attempts >= self.spec.attempts:
            self.unconfirmed_match('匹配提交已达重试上限，仍未确认斗技匹配或入战')
            return False
        r = self.r
        config = self.settings
        want_score = bool(config.target_score or config.low_rank_preset or config.score_tiers)
        if want_score or config.stop_on_honor_full:
            score = labeled_numbers(self.tick.match(DuelLobbyUI.积分), r'(?:斗技|当前|我的)?积分[:：]?([0-9]{1,4})') if want_score else ()
            honor = labeled_numbers(self.tick.match(DuelLobbyUI.本周荣誉), r'(?:本周|周)荣誉[:：]?([0-9]{1,5})[/／]([0-9]{1,5})') if config.stop_on_honor_full else ()
            observed = (score, honor)
            stable = observed == r.previous_reading
            r.previous_reading = observed
            if (want_score and not score) or (config.stop_on_honor_full and (not honor or not 0 <= honor[0] <= honor[1] or not honor[1])):
                if now(self.tick) - r.since >= min(4500, config.wait_timeout_ms):
                    self.stop_rule('大厅未能确认斗技积分或本周荣誉，已停止匹配')
                return False
            if not stable:
                return False
            r.score, r.honor = score[0] if score else None, honor or None
            if config.target_score and r.score >= config.target_score:
                self.stop_rule(f'斗技积分 {r.score} 已达到目标 {config.target_score}')
                return False
            if honor and honor[0] >= honor[1]:
                self.stop_rule(f'本周荣誉已满（{honor[0]}/{honor[1]}）')
                return False
        ref = config.low_rank_preset if config.low_rank_preset and r.score <= config.low_rank_max_score else ''
        if config.score_tiers:
            ref, r.tier_mode = tier_at(r.score, config.score_tiers)
        ref = ref or (config.preset if config.preset_enabled else '')
        if ref and (ref != r.applied_reference or not r.preset_applied):
            r.wanted_reference = ref
            self.tick.state.pop('preset_application', None)
            self.phase('PRESET')
            return False
        return True

    def preset(self):
        reference = self.r.wanted_reference or self.settings.preset
        if optional_step(self.tick, replace(self.settings, preset_enabled=True, preset=reference),
                         entry=('duel_match', '阵容预设')) and self.page():
            self.r.applied_reference = reference
            self.r.preset_applied = True
            self.phase('PAGE')

    def stop_rule(self, reason):
        r = self.r
        r.result = HandlerResult(Status.COMPLETED if r.completed else Status.SKIPPED, reason, {
            'completed': r.completed, 'attacks': r.attacks, 'target': self.settings.times,
            'score': r.score, 'honor': r.honor, 'loss_streak': r.loss_streak})
        self.stop(reason)

    def battle(self):
        r = self.r
        if ((r.tier_mode or self.settings.mode) == 'quick_retreat' and r.active and not r.timed_exit
                and self.tick.match(locator('battle', '准备_检测在战斗场景'))):
            if not r.entered:
                r.entered = True
                r.attacks += 1
            self.phase('BATTLE')
            r.timed_exit = True
        return super().battle()

    def observe_settlement(self):
        if self.settings.max_loss_streak and self.tick.match(locator('结算', 'settlements/斗技专用结算')):
            outcomes = {text for text, _ in ocr_rows(self.tick.match(DuelOutcomeUI.判定))}
            observed = None
            if outcomes and outcomes <= {'失败', '战斗失败', '败北'}:
                observed = 'lost'
            elif outcomes and outcomes <= {'胜利', '战斗胜利'}:
                observed = 'won'
            if observed and observed == self.r.previous_outcome:
                self.r.outcome = observed
            self.r.previous_outcome = observed
        return super().observe_settlement()

    def results(self):
        r = self.r
        if not self.settings.max_loss_streak or not r.active:
            return super().results()
        active = r.active
        outcome = r.outcome
        if r.failed or (r.timed_exit and r.withdrawal is Withdrawal.RESULT):
            outcome = 'lost'
        elif r.victory_seen and not r.result_seen:
            outcome = 'won'
            r.outcome = outcome
        advanced = super().results()
        if self.settings.max_loss_streak and active and not r.active:
            if outcome == 'lost':
                r.loss_streak += 1
            elif outcome == 'won':
                r.loss_streak = 0
            else:
                self.stop_rule('斗技结算未能确认胜负，已停止匹配')
            if r.loss_streak >= self.settings.max_loss_streak:
                self.stop_rule(f'已连续败北 {r.loss_streak} 场，达到连败上限')
        return advanced

    def unconfirmed_match(self, reason, *, manual_input_required=False):
        details = {
            'completed': self.r.completed, 'attacks': self.r.attacks,
            'target': self.settings.times, 'match_unconfirmed': True,
        }
        if manual_input_required:
            details['manual_input_required'] = True
        self.r.result = HandlerResult(Status.FAILED, reason, details)
        self.stop(reason)

    def count_result(self):
        return self.r.result_seen or self.r.victory_seen or (self.r.timed_exit and self.r.withdrawal is Withdrawal.RESULT)

    def result_return(self):
        if win_reward_open(self.tick):
            self.r.outcome = 'won'
            return False, False
        lobby = self.page() or (self.label() and (self.hit('名仕五角星') or self.hit('斗技练习')))
        return lobby, self.count_result()


class DuelHandler(ManualHandler):
    policy = Spec('斗技', ('斗技挑战', '斗技挑战一'), ('斗技专用结算',), attempts=4, label='斗技',
                  failure=('失败结算通用',), deploy_key='斗技自动上阵', force_auto=True)
    screens_type = DuelScreens
    run_type = DuelRun

    @property
    def result(self):
        return self.last_run.result if self.last_run else None

    @property
    def current_phase(self):
        run = self.last_run
        if run is not None and run.phase != 'LEAVE':
            return f'DUEL_{run.phase}'
        return None

    def phase_timeout(self, run):
        if run.phase == 'MATCHED' or (run.phase == 'ENTER' and self.settings.start_wait_seconds):
            return None  # Let the admission check inspect the deadline frame.
        return super().phase_timeout(run)
