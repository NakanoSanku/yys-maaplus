"""斗技名仕、晋升和胜负计数。"""
from dataclasses import dataclass

from ..steps import now
from ..ui.screens.duel.duel_matching import DuelMatchingUI
from ..ui.screens.duel.duel_ranking_prompt import DuelRankingPromptUI
from ..ui.screens.duel.duel_win_reward import win_reward_open
from .activities import ManualHandler, Run, Screens, Spec
from .common import HandlerResult, Status


@dataclass
class DuelRun(Run):
    result: HandlerResult | None = None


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
        if self.tick.match(DuelMatchingUI.匹配成功):
            self.phase('MATCHED')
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
        return True

    def unconfirmed_match(self, reason):
        self.r.result = HandlerResult(Status.FAILED, reason, {
            'completed': self.r.completed, 'attacks': self.r.attacks,
            'target': self.settings.times, 'match_unconfirmed': True,
        })
        self.stop(reason)

    def count_result(self):
        return self.r.result_seen or self.r.victory_seen


class DuelHandler(ManualHandler):
    policy = Spec('斗技', ('斗技挑战', '斗技挑战一'), ('斗技专用结算',), attempts=4, label='斗技',
                  failure=(), deploy_key='斗技自动上阵', force_auto=True)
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
        if run.phase == 'ENTER' and self.settings.start_wait_seconds:
            return None  # Let the admission check inspect the deadline frame.
        return super().phase_timeout(run)
