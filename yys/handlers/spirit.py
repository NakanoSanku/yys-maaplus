"""确认御灵种类、层数和阵容控制条。"""
from dataclasses import dataclass

from maaplus import CONTINUE

from ..dungeon_choices import SPIRIT_CURRENT_FLOOR
from ..logic import explain
from ..navigation import Scene, spirit_challenge_page
from ..steps import only_selected, select_challenge_tab, wait_for
from ..ui import any_hit, click, locator
from ..ui.screens.spirit.spirit_challenge import SPIRIT_TABS
from .battle import BattleHandler, BattleRun, Phase
from .common import navigate


FLOOR_NAMES = ('一', '二', '三')
BOSS_MARKERS = {boss: locator('spirit_challenge', boss + '已选') for boss in SPIRIT_TABS}
FLOOR_MARKERS = {
    1: locator('御灵', '御灵一层_已选择'),
    2: locator('spirit_challenge', '二层选中底纹'),
    3: locator('御灵', '御灵三层_已选择'),
}


def boss_selected(tick, boss):
    return only_selected(tick, BOSS_MARKERS, boss)


def floor_selected(tick, difficulty):
    return only_selected(tick, FLOOR_MARKERS, difficulty)


def read_selected_floor(tick):
    selected = [floor for floor, marker in FLOOR_MARKERS.items() if tick.match(marker)]
    return selected[0] if len(selected) == 1 else None


def confirm_current_floor(session, on_boss_page, timeout):
    previous_floor = None

    def observe(tick):
        nonlocal previous_floor
        floor = read_selected_floor(tick) if on_boss_page(tick) else None
        confirmed = floor is not None and floor == previous_floor
        previous_floor = floor
        return confirmed

    if (yield from wait_for(session, observe, timeout)):
        return previous_floor
    return None


def formation_controls(tick):
    return spirit_challenge_page(tick) and any_hit(tick, '御灵', ('御灵阵容上锁', '御灵阵容解锁'))


@dataclass
class SpiritRun(BattleRun):
    current_floor: int | None = None


class SpiritHandler(BattleHandler):
    run_type = SpiritRun

    def __init__(self, spec, settings, navigator):
        super().__init__(spec, settings)
        self.navigator = navigator

    def configure_challenge(self, session):
        settings = self.settings
        boss, difficulty = settings.boss, settings.difficulty

        def select_boss():
            return select_challenge_tab(session, spirit_challenge_page, lambda tick: boss_selected(tick, boss),
                                        SPIRIT_TABS[boss], boss, page_timeout=settings.wait_timeout_ms)

        def on_boss_page(tick):
            return spirit_challenge_page(tick) and boss_selected(tick, boss)

        def selected(tick):
            return on_boss_page(tick) and floor_selected(tick, difficulty)

        yield from select_boss()
        run = session.tick.state['battle']
        if difficulty == SPIRIT_CURRENT_FLOOR:
            if run.current_floor is None:
                run.current_floor = yield from confirm_current_floor(session, on_boss_page,
                                                                     min(settings.wait_timeout_ms, 4000))
                if run.current_floor is None:
                    raise TimeoutError(f'未确认「{boss}」当前选中的层数')
            difficulty = run.current_floor

        if settings.lock_team and not (yield from wait_for(session, formation_controls, 3000)):
            explain(session.tick, '御灵阵容控制条缺失，重新进入挑战页')
            yield from navigate(session, self.navigator, Scene.EXPLORE, settings.wait_timeout_ms)
            yield from navigate(session, self.navigator, Scene.SPIRIT, settings.wait_timeout_ms)
            yield from select_boss()
            if not (yield from wait_for(session, formation_controls, 3500)):
                raise RuntimeError('重新进入御灵后仍找不到阵容控制条')
            session.tick.state.pop('preset_application', None)
            run.preset_applied = False
        level = FLOOR_NAMES[difficulty - 1]
        key = '选择御灵' + level + '层'
        for timeout in (min(1200, settings.wait_timeout_ms), settings.wait_timeout_ms):
            if not on_boss_page(session.tick):
                yield from select_boss()
            if floor_selected(session.tick, difficulty):
                return
            if not click(session.tick, '御灵', key):
                raise RuntimeError(f'选择御灵{level}层失败')
            yield CONTINUE
            if (yield from wait_for(session, selected, timeout)):
                return
        raise TimeoutError(f'御灵「{boss} · {difficulty} 层」未出现选中标记')

    def _start(self, tick, run):
        boss = self.settings.boss
        difficulty = self.settings.difficulty or run.current_floor
        if difficulty is None or not spirit_challenge_page(tick):
            return CONTINUE
        target = f'{boss} · {difficulty} 层'
        if not boss_selected(tick, boss) or not floor_selected(tick, difficulty):
            return self._retry_challenge_selection(tick, run, target, boss=boss, difficulty=difficulty)
        result = super()._start(tick, run, boss=boss, difficulty=difficulty)
        if run.phase is Phase.STARTING and not run.completed:
            explain(tick, f'已确认御灵「{target}」', boss=boss, difficulty=difficulty)
        return result
