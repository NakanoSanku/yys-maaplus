"""Read-only navigation through the current encounter lobby and map."""

from .navigation import Scene
from .steps import InputGate, now
from .ui.screens.demon_encounter.demon_encounter import (EncounterUI as UI, boss_room_visible, demon_hub_visible,
                                                        demon_map_visible, gathering_list_visible)
from .ui.screens.demon_encounter.otherworld_demon import OtherworldDemonUI, otherworld_visible, overlay_control


def prologue(tick):
    return bool(tick.match(UI.过场月相) and (tick.match(UI.过场跳过) or tick.match(UI.彼世引导继续)))


def encounter_page(tick):
    if demon_map_visible(tick):
        tick.state.pop('demon_unlock', None)
        return True
    return gathering_list_visible(tick)


def hub_page(tick):
    if demon_hub_visible(tick):
        tick.state.pop('otherworld_exit', None)
        return True
    return False


def unlocked_overlay(tick):
    return bool(tick.match(UI.标题) and tick.match(UI.极挑战开启横幅))


def register_demon_scenes(nav):
    nav.scene(Scene.DEMON_UNLOCK_OVERLAY, unlocked_overlay, anchors=(UI.极挑战开启横幅,))
    nav.scene(Scene.DEMON_PROLOGUE, prologue, anchors=(UI.过场月相,))
    nav.scene(Scene.DEMON_HUB, hub_page, anchors=(UI.大厅标题,))
    nav.scene(Scene.OTHERWORLD_DEMON, otherworld_visible, anchors=(OtherworldDemonUI.标题,))
    nav.scene(Scene.DEMON_ENCOUNTER, encounter_page, anchors=(UI.标题, UI.模式标题))
    nav.scene(Scene.DEMON_BOSS_ROOM, boss_room_visible, anchors=(UI.首领,))


def leave_otherworld(tick):
    control = overlay_control(tick) or '返回'
    gate = tick.state.setdefault('otherworld_exit', InputGate())
    return gate.click(tick, 'otherworld_demon', control)


def dismiss_unlock_banner(tick):
    if not unlocked_overlay(tick):
        tick.state.pop('demon_unlock', None)
        return False
    seen, gate = tick.state.setdefault('demon_unlock', (now(tick), InputGate()))
    return now(tick) - seen >= 2600 and gate.click(tick, 'demon_encounter', '极挑战开启横幅', limit=3)
