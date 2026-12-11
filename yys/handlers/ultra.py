"""超鬼王的召唤、疲劳上限和结算。"""
from dataclasses import dataclass

from maaplus import GuardResult, NavigationState

from ..navigation import Scene
from ..ui.titles import title_marker
from ..ui.screens.activities.ultra_campaign import UltraCampaignUI
from .activities import ManualHandler, Run, Screens, Spec
from .common import HandlerResult, Status


@dataclass
class UltraRun(Run):
    campaign_attempted: bool = False
    campaign_ended: bool = False
    returned: bool = False


def observe_campaign_end(tick):
    if tick.context.task_name == '超鬼王':
        run = tick.state.get('ultra')
        if run and run.campaign_attempted and tick.match(UltraCampaignUI.活动已结束):
            run.campaign_ended = True
    return GuardResult.IGNORE


class UltraScreens(Screens):
    def __init__(self, tick, run, settings, spec, title, navigator):
        super().__init__(tick, run, settings, spec, title)
        self.navigator = navigator

    def overlays(self):
        if self.r.campaign_ended:
            self.stop('本期超鬼王已结束')
            return True
        if self.hit('疲劳满'):
            self.stop('fatigue full')
            return True
        return False

    def entry(self):
        if self.r.active:
            return False
        configured = self.settings.page_title.strip()
        campaign = Scene.ULTRA_CAMPAIGN
        if configured in ('', '超鬼王', campaign.value) and self.tick.match(UltraCampaignUI.标题):
            if not self.r.campaign_attempted and self.r.gate.click(self.tick, 'ultra_campaign', '超鬼王入口', limit=1):
                self.r.campaign_attempted = True
                self.phase('WAIT_EVENT')
            return True
        if (configured == campaign.value and self.navigator and not self.r.campaign_attempted
                and self.navigator.detect_among(self.tick, (Scene.COURTYARD, Scene.ACTIVITY_OVERVIEW))):
            self.phase('OPEN_EVENT')
            self.navigator.ensure(campaign, self.tick)
            return True
        return False

    def leave(self):
        if not self.r.campaign_ended:
            return True
        self.r.returned = (self.navigator is None
                           or self.navigator.ensure(Scene.COURTYARD, self.tick) is NavigationState.READY)
        return self.r.returned

    def observe_settlement(self):
        r = self.r
        if self.hit('超鬼王结算'):
            if not r.entered:
                r.entered = True
                r.attacks += 1
            self.press('超鬼王结算')
            r.result_seen = True
            r.result_absent = 0
            self.phase('RESULT')
            return True
        if r.result_seen:
            r.result_absent += 1
            if r.result_absent < 2:
                return True
        return False

    def result_return(self):
        summon = bool(self.hit('召唤鬼王')) and self.label()
        fatigue = self.hit('疲劳满')
        return self.page() or summon or fatigue, self.count_result(summon or fatigue)

    def count_result(self, summon=False):
        return self.r.result_seen and bool(summon)

    def lobby(self):
        r = self.r
        if not self.hit('召唤鬼王') or r.active or not self.label():
            return False
        if not self.settings.auto_summon:
            self.stop('summoning disabled; select an existing boss manually')
        elif not r.summon_intent and self.press('召唤鬼王', limit=1):
            r.waiting_summon = r.summon_intent = True
            self.phase('SUMMON')
        return True


class UltraHandler(ManualHandler):
    policy = Spec('超鬼王', ('挑战',), (), attempts=6, label='超鬼王')
    run_type = UltraRun
    screens_type = UltraScreens

    def __init__(self, spec, settings, navigator=None):
        super().__init__(spec, settings)
        if settings.page_title.strip() == Scene.ULTRA_CAMPAIGN.value:
            self.title = title_marker(spec.key, self.policy.label)
        self.navigator = navigator

    def make_screens(self, tick, run):
        return self.screens_type(tick, run, self.settings, self.policy, self.title, self.navigator)

    @property
    def result(self):
        run = self.last_run
        if run and run.phase == 'LEAVE' and (not run.campaign_ended or run.returned):
            return HandlerResult(Status.COMPLETED if run.attacks else Status.SKIPPED, run.reason, {
                'completed': run.completed, 'attacks': run.attacks, 'target': self.settings.times,
            })
        return None
