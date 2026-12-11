"""业原火阵型设置与战斗。"""
from dataclasses import dataclass

from maaplus import CONTINUE, DONE

from ..dungeon_choices import SOUGENBI_FORMATIONS
from ..logic import explain
from ..navigation import Scene
from ..steps import only_selected, wait_for
from ..presets import panel
from ..ui import any_hit, click, locator
from ..ui.screens.soul.sougenbi_challenge import SougenbiChallengeUI
from .battle import BattleHandler, BattleRun, Phase
from .common import HandlerResult, Status, navigate


PRESET_ENTRY = ('solo_challenge', '觉醒御魂预设')
FORMATION_MARKERS = {name: locator('sougenbi_challenge', name + '已选') for name in SOUGENBI_FORMATIONS}
TICKET_MARKERS = {
    '贪之阵': SougenbiChallengeUI.贪之卷数量,
    '嗔之阵': SougenbiChallengeUI.嗔之卷数量,
    '痴之阵': SougenbiChallengeUI.痴之卷数量,
}


def formation_selected(tick, formation):
    return only_selected(tick, FORMATION_MARKERS, formation)


def ticket_count(tick, formation):
    hit = tick.match(TICKET_MARKERS[formation])
    text = hit.text if hit else None
    return int(text) if text and len(text) <= 6 and text.isascii() and text.isdecimal() else None


@dataclass
class SougenbiRun(BattleRun):
    saw_empty_tickets: bool = False
    buffs_active: bool = False
    result: HandlerResult | None = None


class SougenbiHandler(BattleHandler):
    run_type = SougenbiRun

    def __init__(self, spec, settings, navigator=None):
        super().__init__(spec, settings)
        self.navigator = navigator

    @property
    def result(self):
        return getattr(self.last_run, 'result', None)

    def _configure(self, tick, run):
        # The top bar shows every formation's stock before any tab or preset change.
        formation = self.settings.formation
        if 'setup' not in run.scripts and self.spec.on_page(tick) and ticket_count(tick, formation) == 0:
            if not run.saw_empty_tickets:
                run.saw_empty_tickets = True
                return CONTINUE
            run.result = HandlerResult(Status.COMPLETED if run.completed else Status.SKIPPED, f'业原火「{formation}」挑战券已用完', {
                'completed': run.completed, 'target': self.settings.times, 'ticket_stock': {formation: 0},
            })
            run.enter(Phase.CLEANUP if run.buffs_active else Phase.FINISHED, tick)
            return CONTINUE if run.buffs_active else DONE
        run.saw_empty_tickets = False
        return super()._configure(tick, run)

    def configure_challenge(self, session):
        settings = self.settings
        formation = settings.formation
        page = locator('sougenbi_challenge', '业原火式神录')
        yield from session.wait(page)
        if settings.lock_team and not (yield from wait_for(session, self._lock_controls, 2500)):
            if self.navigator is None:
                raise RuntimeError('业原火阵容控制条缺失')
            explain(session.tick, '业原火阵容控制条缺失，重新进入挑战页')
            yield from navigate(session, self.navigator, Scene.EXPLORE, settings.wait_timeout_ms)
            yield from navigate(session, self.navigator, Scene.SOUGENBI, settings.wait_timeout_ms)
            if not (yield from wait_for(session, self._lock_controls, 3500)):
                raise RuntimeError('重新进入业原火后仍找不到阵容控制条')
            session.tick.state.pop('preset_application', None)
            if run := session.tick.state.get('battle'):
                run.preset_applied = False
        for timeout in (min(1500, settings.wait_timeout_ms), settings.wait_timeout_ms):
            yield from session.wait(page)
            if formation_selected(session.tick, formation):
                return
            if not click(session.tick, '业原火', '选择' + formation):
                raise RuntimeError(f'业原火「{formation}」点击失败')
            yield CONTINUE
            if (yield from wait_for(session, lambda tick: tick.match(page) and formation_selected(tick, formation),
                                    timeout)):
                return
        raise TimeoutError(f'业原火「{formation}」未出现选中标记')

    def _lock_controls(self, tick):
        return any_hit(tick, self.spec.group, (*self.spec.locked, *self.spec.unlocked))

    def _buff(self, tick, run):
        outcome = super()._buff(tick, run)
        if run.phase is Phase.START:
            run.buffs_active = True
        return outcome

    def _start(self, tick, run):
        formation = self.settings.formation
        if not formation_selected(tick, formation):
            return self._retry_challenge_selection(tick, run, formation, formation=formation)
        result = super()._start(tick, run, formation=formation)
        if run.phase is Phase.STARTING and not run.completed:
            explain(tick, f'已确认业原火「{formation}」', formation=formation)
        return result

    def _starting(self, tick, run):
        if self.spec.on_page(tick) and tick.match(locator('sougenbi_challenge', '挑战券不足')):
            run.result = HandlerResult(Status.COMPLETED if run.completed else Status.SKIPPED,
                                       f'业原火「{self.settings.formation}」挑战券不足',
                                       {'completed': run.completed, 'target': self.settings.times})
            run.enter(Phase.CLEANUP, tick)
            return CONTINUE
        return super()._starting(tick, run)

    def _preset(self, tick, run):
        application = tick.state.get('preset_application')
        if not application or application.get('done'):
            # The same badge matches on spirit and awakening. A privilege
            # tooltip can also cover it on the actual Sougenbi challenge page.
            if panel(tick) or not self.spec.on_page(tick):
                return CONTINUE
            if not application and not tick.match(locator(*PRESET_ENTRY)):
                return CONTINUE
        return super()._preset(tick, run, entry=PRESET_ENTRY)
