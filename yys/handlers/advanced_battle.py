"""State shared by opt-in advanced encounters. Every action targets a uniquely recognized row."""
from dataclasses import dataclass, field

from maaplus import CONTINUE, DONE
from ..navigation import Scene
from ..steps import InputGate, StableButton, auto_battle_step, make_buff_script, now, ocr_rows, prepare_step, resumed
from ..ui import locator
from .common import HandlerResult, Status


def literal(text):
    return ''.join(text.split()).replace('・', '·')


class Board:
    def __init__(self, tick, screen):
        self.tick, self.screen = tick, screen

    def rows(self, field):
        return [(literal(text), tuple(box)) for text, box in ocr_rows(self.tick.match(locator(self.screen, field))) if box]

    def find(self, field, *labels):
        expected = {literal(label) for label in labels}
        return self.single([box for text, box in self.rows(field) if text in expected])

    @staticmethod
    def single(boxes):
        return boxes[0] if len(boxes) == 1 else None

    def press(self, run, field, *labels, limit=6, before_click=None):
        box = self.find(field, *labels)
        if not box:
            return False
        return run.gate.target(self.tick, (self.screen, field, labels), box, limit=limit, before_click=before_click)


@dataclass
class AdvancedRun:
    phase: str = 'ENTRY'
    since: float | None = None
    completed: int = 0
    gate: InputGate = field(default_factory=InputGate)
    active: bool = False
    result: HandlerResult | None = None
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)
    buff_action: object = None
    buffs_on: bool = False

    def change(self, phase, tick):
        if phase != self.phase:
            self.phase, self.since = phase, now(tick)
            self.gate.reset()

    def finish(self, reason, status=Status.COMPLETED):
        self.result = HandlerResult(status, reason, {'completed': self.completed})
        return DONE


class AdvancedHandler:
    run_type = AdvancedRun

    def __init__(self, settings, navigator):
        self.settings, self.navigator, self.last_run = settings, navigator, None

    @property
    def result(self):
        return self.last_run.result if self.last_run else None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def route(self, tick, scene):
        if self.navigator and self.navigator.detect(tick) is not None:
            self.navigator.ensure(scene, tick)

    def buffs(self, tick, run, enabled):
        if not self.settings.buffs or run.buffs_on == enabled:
            return False
        if run.buff_action is None:
            run.buff_action = make_buff_script(self.settings.buffs, enabled, self.settings.wait_timeout_ms)
        if run.buff_action(tick) is DONE:
            run.buffs_on, run.buff_action = enabled, None
        return True

    def preparing(self, tick, run):
        return prepare_step(tick, run.prepare, self.settings.prepare_stable_ms)

    def after_reconnect(self, run, tick):
        return self.run_type(since=now(tick), completed=run.completed, buffs_on=run.buffs_on)

    def leave(self, tick, run):
        if self.buffs(tick, run, False):
            return CONTINUE
        scene = self.navigator.detect(tick) if self.navigator else None
        if self.navigator is None or scene in (Scene.COURTYARD, Scene.EXPLORE):
            return DONE
        board = Board(tick, self.screen)
        if scene is not None:
            self.navigator.ensure(Scene.COURTYARD, tick)
        elif board.find('标题', *self.exit_titles):
            board.press(run, '操作', '返回庭院', '返回探索', '退出', '返回')
        return CONTINUE

    def __call__(self, tick):
        if not self.settings.enabled:
            raise ValueError(f'{self.screen}: 须显式启用任务')
        run = tick.state.get(self.screen)
        if run is None:
            run = tick.state[self.screen] = self.run_type(since=now(tick))
        self.last_run = run
        paused = tick.state.get('network_resumed_from')
        round_state = getattr(run, 'round', None)
        if paused is not None and getattr(round_state, 'boss_started', None) is not None:
            round_state.boss_started += max(0, now(tick) - max(round_state.boss_started, paused))
        resumed(run, tick)
        if tick.state.pop('recovered_to_home', False):
            tick.state.pop('preset_application', None)
            tick.state.pop('battle_ended_offline', None)
            if run.result is None:
                tick.state[self.screen] = self.last_run = run = self.after_reconnect(run, tick)
        limit = self.settings.battle_timeout_ms if run.phase == 'BATTLE' else self.settings.wait_timeout_ms
        if now(tick) - run.since > limit:
            raise TimeoutError(f'{self.screen}: {run.phase} 未出现预期页面')
        previous = run.gate.previous
        try:
            if run.result:
                return self.leave(tick, run)
            if self.buffs(tick, run, True):
                return CONTINUE
            sent = run.gate.serial
            self.advance(Board(tick, self.screen), run)
            if run.result:
                run.change('LEAVE', tick)
                return self.leave(tick, run)
            if (run.phase == 'BATTLE' and run.gate.serial == sent and run.gate.previous is None and
                    tick.match(locator('battle', '准备_检测在战斗场景'))):
                auto_battle_step(tick, run.auto)
            return CONTINUE
        finally:
            # A guard, a blank frame or another page breaks consecutive evidence.
            if run.gate.previous is previous:
                run.gate.previous = None
