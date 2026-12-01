"""现世挑战与邀请房间核对。"""
from dataclasses import dataclass

from maaplus import DONE

from ..navigation import Scene, detect_scene_among
from ..steps import region_box
from .activities import ManualHandler, Run, Screens, Spec
from .common import HandlerResult, Status
from .team import invite_only


ROOM_ACTIONS = ('确定', '现世组队', '创建', '策划鼠')
OUTSIDE_ROOMS = (Scene.COURTYARD, Scene.EXPLORE, Scene.TOWN, Scene.TEAM_SELECT, Scene.TEAM_ROOM, Scene.CONTRACT_TEAM)
ROOM_REQUIRED = '请通过指定队友的邀请进入现世挑战房间'
PRIVATE_ROOM_REQUIRED = '现世挑战需要「不公开（仅邀请）」房间'


@dataclass
class LBSRun(Run):
    observed_outside: Scene | None = None
    invite_only_room: bool = False
    progress_target: int | None = None
    result: HandlerResult | None = None

    def finish(self, status, reason):
        details = {'completed': self.completed, 'attacks': self.attacks, 'invite_only_room': self.invite_only_room,
                   'target': self.progress_target}
        self.result = HandlerResult(status, reason, details)


class LBSScreens(Screens):
    def __init__(self, tick, run, settings, spec, title, navigator=None):
        super().__init__(tick, run, settings, spec, title)
        self.navigator = navigator

    def finish(self, status, reason):
        self.r.finish(status, reason)
        self.stop(reason)

    def overlays(self):
        if self.hit('无次数') and (self.r.active or self.label()):
            status = Status.COMPLETED if self.r.completed else Status.SKIPPED
            self.finish(status, '现世挑战次数已用完')
            return True
        return False

    def entry(self):
        if self.r.active or self.page():
            self.r.observed_outside = None
            return False
        self.r.invite_only_room = False
        observed = detect_scene_among(self.navigator, self.tick, OUTSIDE_ROOMS) if self.navigator else None
        if observed is not None and observed is self.r.observed_outside:
            self.finish(Status.SKIPPED, ROOM_REQUIRED)
        self.r.observed_outside = observed
        return observed is not None

    def lobby(self):
        if self.r.active or not any(self.hit(key) for key in ROOM_ACTIONS) or not self.label():
            return False
        self.finish(Status.SKIPPED, ROOM_REQUIRED)
        return True

    def before_challenge(self):
        already_verified = self.r.invite_only_room
        self.r.invite_only_room = invite_only(self.tick)
        if not self.r.invite_only_room:
            self.finish(Status.SKIPPED, PRIVATE_ROOM_REQUIRED)
            return False
        return already_verified

    def mark_target(self):
        if self.r.gate.click(self.tick, 'battle', '准备_检测在战斗场景',
                             area=region_box(self.settings.mark_region)):
            self.r.marked = True


class LBSHandler(ManualHandler):
    policy = Spec('LBS现世', ('点击挑战',), ('加成结算_图色', '通用达摩奖励'), attempts=6, label='现世')
    screens_type = LBSScreens
    run_type = LBSRun

    def __init__(self, spec, settings, navigator=None):
        super().__init__(spec, settings)
        self.navigator = navigator

    @property
    def result(self):
        return self.last_run.result if self.last_run else None

    def make_screens(self, tick, run):
        run.progress_target = self.settings.times
        return self.screens_type(tick, run, self.settings, self.policy, self.title, self.navigator)

    def __call__(self, tick):
        outcome = super().__call__(tick)
        if outcome is DONE and self.result is None:
            self.last_run.finish(Status.COMPLETED, self.last_run.reason)
        return outcome
