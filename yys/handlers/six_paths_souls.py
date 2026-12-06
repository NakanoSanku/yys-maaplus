"""Equip two saved soul presets without using the game's deployment control."""
from maaplus import CONTINUE, DONE, script

from ..logic import explain
from ..navigation import Scene
from ..steps import wait_for
from ..presets import soul_state
from ..ui import click, locator
from ..ui.screens.liudao.liudao_prepare import SixPathsRosterUI
from ..ui.screens.liudao_jue.jue_entry import ObservedJueEntryUI
from .common import navigate, press
from .roster_presets import equip_roster_team, ROSTER


ROSTER_ROUTE_SCENES = frozenset({
    Scene.COURTYARD, Scene.EXPLORE, Scene.SIX_PATHS, Scene.LIUDAO, Scene.LIUDAO_JUE, Scene.ROSTER, Scene.ROSTER_PRESETS,
})
PREPARE_SCREEN = 'liudao_prepare'


def at_formation(tick):
    return bool(tick.match(SixPathsRosterUI.选择试炼式神) or tick.match(ObservedJueEntryUI.上阵提示))


def roster_access(tick, navigator, group):
    if at_formation(tick) and tick.match(SixPathsRosterUI.编队式神录):
        return 'formation'
    if tick.match(locator(group, '备战界面')) and tick.match(SixPathsRosterUI.备战式神录):
        return 'prepare'
    if navigator is not None and navigator.detect(tick) in ROSTER_ROUTE_SCENES:
        return 'navigation'
    if tick.match(locator(group, '备战按钮')):
        return 'open_prepare'


def apply_souls(s, presets, navigator, group, access, timeout):
    if access == 'navigation':
        yield from navigate(s, navigator, Scene.ROSTER_PRESETS, timeout)
    else:
        if access == 'open_prepare':
            yield from press(s, group, '备战按钮', timeout)
            yield from s.wait(locator(group, '备战界面'), timeout=timeout)
        entry = '编队式神录' if access == 'formation' else '备战式神录'
        yield from press(s, PREPARE_SCREEN, entry, timeout)
        yield from press(s, 'preset', '式神录预设', timeout)
        yield from s.wait(locator('preset', ROSTER), timeout=timeout)

    if soul_state(s.tick) in ('confirm', 'contract'):
        raise RuntimeError('式神录已有待确认的御魂更换，请核对后重试')
    for reference in presets:
        yield from equip_roster_team(s, reference)
        explain(s.tick, f'已确认六道预设御魂 · {reference}')

    if access == 'navigation':
        yield from navigate(s, navigator, Scene.COURTYARD, timeout)
    else:
        yield from press(s, 'preset', '式神录返回', timeout)
        if access == 'formation':
            if not (yield from wait_for(s, at_formation, timeout)):
                raise TimeoutError('应用御魂后未确认返回六道上阵页')
        else:
            yield from s.wait(locator(group, '备战界面'), timeout=timeout)
            if access == 'open_prepare':
                if not click(s.tick, group, '左上角返回'):
                    raise RuntimeError('应用御魂后未识别到六道备战返回按钮')
                yield CONTINUE
                if not (yield from wait_for(s, lambda tick: not tick.match(locator(group, '备战界面')), timeout)):
                    raise TimeoutError('应用御魂后未离开六道备战页')


def equip_six_paths_souls(tick, run, settings, navigator, group):
    if not settings.preset_enabled or run.souls_ready:
        return False
    if run.soul_script is None:
        access = roster_access(tick, navigator, group)
        if access is None:
            return False

        @script
        def equip(s):
            yield from apply_souls(s, settings.preset, navigator, group, access, settings.wait_timeout_ms)
            return DONE

        run.soul_script = equip

    tick.expedite_next_tick(150)
    if run.soul_script(tick) is DONE:
        run.souls_ready = True
        run.soul_script = None
    return True
