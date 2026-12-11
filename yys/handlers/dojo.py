"""道馆挑战页战斗。"""

from dataclasses import dataclass, replace
import re

from maaplus import DONE

from ..navigation import Scene, detect_scene_among
from ..persistence import Journal
from ..presets import optional_step
from ..telemetry import game_day
from ..ui import locator
from ..ui.screens.dungeons.dojo_overview import ATTEMPTS_PATTERN, DojoOverviewUI, is_overview
from .activities import ManualHandler, Run, Screens, Spec
from .common import HandlerResult, Status


OUTSIDE_DOJO = (Scene.COURTYARD, Scene.GUILD, Scene.GUILD_INFO, Scene.SHRINE, Scene.DOJO_OVERVIEW)
ENTER_GUIDE = '请从阴阳寮 → 神社 → 道馆进入本寮已开启的挑战页'
PRESET_ENTRY = ('dojo_challenge', '队伍预设')


@dataclass
class DojoRun(Run):
    observed_scene: Scene | None = None
    result: HandlerResult | None = None
    master_observed: bool | None = None
    master_in_flight: bool = False
    preset_reference: str = ''
    last_preset: str = ''

    def finish(self, status, reason, **details):
        self.result = HandlerResult(status, reason, {'completed': self.completed, 'attacks': self.attacks, **details})


class DojoScreens(Screens):
    continue_on_failure = True

    def __init__(self, tick, run, settings, spec, title, navigator, journal):
        super().__init__(tick, run, settings, spec, title)
        self.navigator = navigator
        self.journal = journal

    def overlays(self):
        if self.r.master_in_flight and not self.r.active:
            self.r.finish(Status.FAILED, '馆主挑战结果待核对', manual_input_required=True)
            self.stop(self.r.result.reason)
            return True
        if not self.r.active and not self.settings.challenge_master and self.hit('馆主') and self.label():
            self.stop('馆主 reached')
            return True
        return False

    def entry(self):
        if self.r.active or self.navigator is None:
            return False
        scene = detect_scene_among(self.navigator, self.tick, OUTSIDE_DOJO)
        if scene is not None and self.settings.enter_from_shrine and not self.r.attacks:
            if scene is not Scene.DOJO_OVERVIEW:
                self.navigator.ensure(Scene.DOJO_OVERVIEW, self.tick)
                return True
            if scene is self.r.observed_scene:
                label = self.tick.match(DojoOverviewUI.今日可挑战机会).text or ''
                attempts = re.fullmatch(ATTEMPTS_PATTERN, label)
                reason = '已进入道馆总览，请在游戏内选定本寮的挑战目标'
                self.r.finish(Status.SKIPPED, reason, remaining=int(attempts[1]) if attempts else None)
                self.stop(reason)
            self.r.observed_scene = scene
            return True
        if scene is not None and scene is self.r.observed_scene:
            reason = '已结算并离开道馆挑战页' if self.r.attacks else ENTER_GUIDE
            self.r.finish(Status.COMPLETED if self.r.attacks else Status.SKIPPED, reason)
            self.stop(reason)
        self.r.observed_scene = scene
        return scene is not None

    def result_return(self):
        return self.page() or is_overview(self.tick) or (self.hit('馆主') and self.label()), self.count_result()

    def results(self):
        run = self.r
        settled, defeated = run.result_seen, run.failed
        handled = super().results()
        if run.master_in_flight and not run.active and settled:
            ledger = self.journal.read()
            intent = ledger.pop('pending')
            self.journal.write({**ledger, 'last_completed': {**intent, 'won': not defeated}})
            run.master_in_flight = False
            status = Status.FAILED if defeated else Status.COMPLETED
            run.finish(status, '已核对馆主挑战结算', boss='馆主', preset=intent['preset'])
            self.stop(run.result.reason)
        return handled

    def preset(self):
        run = self.r
        config = replace(self.settings, preset_enabled=True, preset=run.preset_reference)
        if optional_step(self.tick, config, entry=PRESET_ENTRY) and self.page():
            run.last_preset = run.preset_reference
            run.preset_applied = True
            self.phase('PAGE')

    def challenge(self):
        run, cfg = self.r, self.settings
        if not self.page():
            return False
        if run.master_in_flight:
            if run.entered:
                raise RuntimeError('馆主挑战已离开战斗但未见结算，保留待核对记录')
            return True
        if run.active:
            return super().challenge()
        master = bool(self.hit('馆主'))
        if master != run.master_observed:
            run.master_observed = master
            run.gate.previous = None
            return True
        reference = cfg.master_preset if master else cfg.preset if cfg.preset_enabled else ''
        if master and cfg.master_dry_run:
            run.finish(Status.SKIPPED, '已核对馆主挑战页', boss='馆主', preset=reference, dry_run=True)
            self.stop(run.result.reason)
            return True
        if self.stop_at_win_count():
            self.stop('requested count reached')
            return True
        if not self.before_challenge():
            return True
        if reference and (reference != run.last_preset or not run.preset_applied):
            if self.tick.match(locator(*PRESET_ENTRY)):
                run.preset_reference = reference
                self.phase('PRESET')
                self.preset()
            return True
        if not master:
            return super().challenge()

        def reserve():
            ledger = self.journal.read()
            if ledger.get('pending'):
                raise RuntimeError('馆主挑战结果仍待核对')
            intent = {'day': game_day().isoformat(), 'boss': '馆主', 'preset': reference}
            self.journal.write({**ledger, 'pending': intent})

        hit = self.hit('道馆挑战')
        serial = run.gate.serial
        if hit.box and run.gate.target(self.tick, ('dojo', '馆主'), hit.box, limit=1, before_click=reserve):
            run.active = run.master_in_flight = True
            self.phase('ENTER')
        elif serial != run.gate.serial:
            raise RuntimeError('未确认馆主挑战提交，保留待核对记录')
        return True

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
        self.journal = Journal('dojo')

    @property
    def result(self):
        return self.last_run.result if self.last_run else None

    def make_screens(self, tick, run):
        return self.screens_type(tick, run, self.settings, self.policy, self.title, self.navigator, self.journal)

    def __call__(self, tick):
        if (self.settings.challenge_master and not self.settings.master_dry_run and self.spec.key not in tick.state
                and self.journal.read().get('pending')):
            self.last_run = self.run_type()
            self.last_run.finish(Status.FAILED, '上次馆主挑战结果待核对', manual_input_required=True)
            return DONE
        outcome = super().__call__(tick)
        if outcome is DONE and self.result is None:
            self.last_run.finish(Status.COMPLETED if self.last_run.attacks else Status.SKIPPED, self.last_run.reason)
        return outcome
