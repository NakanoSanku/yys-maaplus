"""道馆挑战页战斗。"""

from dataclasses import dataclass

from maaplus import DONE

from ..navigation import Scene, detect_scene_among
from ..ui.screens.dungeons.dojo_overview import is_overview
from .activities import ManualHandler, Run, Screens, Spec
from .common import HandlerResult, Status


OUTSIDE_DOJO = (Scene.COURTYARD, Scene.GUILD, Scene.GUILD_INFO, Scene.SHRINE, Scene.DOJO_OVERVIEW)
ENTER_GUIDE = '请从阴阳寮 → 神社 → 道馆进入本寮已开启的挑战页'


@dataclass
class DojoRun(Run):
    observed_scene: Scene | None = None
    result: HandlerResult | None = None

    def finish(self, status, reason):
        self.result = HandlerResult(status, reason, {'completed': self.completed, 'attacks': self.attacks})


class DojoScreens(Screens):
    continue_on_failure = True

    def __init__(self, tick, run, settings, spec, title, navigator):
        super().__init__(tick, run, settings, spec, title)
        self.navigator = navigator


    def overlays(self):
        if self.hit('馆主') and self.label():
            self.stop('馆主 reached')
            return True
        return False

    def entry(self):
        if self.r.active or self.navigator is None:
            return False
        scene = detect_scene_among(self.navigator, self.tick, OUTSIDE_DOJO)
        if scene is not None and scene is self.r.observed_scene:
            reason = '已结算并离开道馆挑战页' if self.r.attacks else ENTER_GUIDE
            self.r.finish(Status.COMPLETED if self.r.attacks else Status.SKIPPED, reason)
            self.stop(reason)
        self.r.observed_scene = scene
        return scene is not None

    def result_return(self):
        return self.page() or is_overview(self.tick), self.count_result()

    def before_challenge(self):
        if self.r.entered:
            self.r.terminal_loss = True
            self.stop('道馆战斗返回后未确认结算')
            return False
        limit = self.settings.attack_limit
        if limit and self.r.attacks >= limit:
            self.stop('已达到进攻上限')
            return False
        return True


class DojoHandler(ManualHandler):
    policy = Spec('寮突', ('道馆挑战',), ('reward',), attempts=6, label='道馆',
                  failure=('fail', '藏金台阁失败'), prepare_key='道馆准备')
    screens_type = DojoScreens
    run_type = DojoRun

    def __init__(self, spec, settings, navigator=None):
        super().__init__(spec, settings)
        self.navigator = navigator

    @property
    def result(self):
        return self.last_run.result if self.last_run else None

    def make_screens(self, tick, run):
        return self.screens_type(tick, run, self.settings, self.policy, self.title, self.navigator)

    def __call__(self, tick):
        outcome = super().__call__(tick)
        if outcome is DONE and self.result is None:
            self.last_run.finish(Status.COMPLETED, self.last_run.reason)
        return outcome
