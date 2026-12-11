"""麒麟和逢魔首领的预设、战斗标记与结算。"""
from datetime import datetime, timedelta, timezone

from maaplus import CONTINUE

from ..battle_targets import ally_bar_region, enemy_bar_region, prepared_ally_slot
from ..presets import apply
from ..steps import InputGate, Marking, Outcome, StableButton, auto_battle_step, now, ocr_rows, prepare_step, settlement, switch_buffs
from ..ui import locator
from ..ui.screens.guild.kirin_challenge import KirinUI


def game_time():
    return datetime.now(timezone(timedelta(hours=8)))


def challenge_boss(s, config, screen, button, page, return_page, boss, preset='', *, preset_key='队伍预设',
                   automatic=False):
    if preset:
        if not page(s.tick):
            raise RuntimeError('未确认首领挑战页，无法切换预设')
        yield from apply(s, preset, entry=(screen, preset_key))
    gate = InputGate()
    buffs = getattr(config, 'buffs', ())
    if buffs:
        yield from switch_buffs(s, buffs, True, config.wait_timeout_ms)
    submitted, entered = automatic, False
    outcome = Outcome.NONE
    since = now(s.tick)
    previous_return = False
    prepare_control, auto = StableButton(), StableButton()
    enemy = Marking(config.mark_boss, getattr(config, 'mark_position', 2), region=enemy_bar_region)
    ally_name = getattr(config, 'ally_name', '')
    ally = Marking(False, 0, region=ally_bar_region)
    previous_slot = None
    while True:
        tick = s.tick
        at = now(tick)
        paused = tick.state.pop('network_resumed_from', None)
        if paused is not None:
            since += max(0, at - max(since, paused))
        if tick.state.pop('recovered_to_home', False):
            tick.state.pop('preset_application', None)
            if buffs:
                yield from switch_buffs(s, buffs, False, config.wait_timeout_ms)
            return Outcome.FAILURE
        limit = (config.battle_timeout_ms if entered and outcome is Outcome.NONE else
                 config.assembly_wait_ms if automatic and not entered and outcome is Outcome.NONE else config.wait_timeout_ms)
        if at - since > limit:
            raise TimeoutError('未能确认首领集结、入战、结算或返回')
        if submitted:
            seen = settlement(tick, gate, success=('通用胜利结算', '通用达摩奖励'))
            if seen is not Outcome.NONE:
                if seen in (Outcome.SUCCESS, Outcome.FAILURE):
                    outcome = seen
                    since = now(tick)
                previous_return = False
                yield CONTINUE
                continue
        if outcome is not Outcome.NONE:
            returned = bool(return_page(tick))
            if returned and previous_return:
                if buffs:
                    yield from switch_buffs(s, buffs, False, config.wait_timeout_ms)
                return outcome
            previous_return = returned
        elif not submitted and page(tick):
            if gate.click(tick, screen, button, limit=1):
                submitted = True
                since = now(tick)
        elif submitted:
            if ally_name and not entered and tick.match(locator('battle_prepare', '准备_配置队伍')):
                slot = prepared_ally_slot(ocr_rows(tick.match(KirinUI.友方)), ally_name)
                ally.enabled = slot is not None and slot == previous_slot
                ally.position = slot
                previous_slot = slot
            if prepare_step(tick, prepare_control, getattr(config, 'prepare_stable_ms', 1200)):
                yield CONTINUE
                continue
            if not tick.match(locator('battle', '准备_检测在战斗场景')):
                yield CONTINUE
                continue
            if not entered:
                entered = True
                since = now(tick)
            if not enemy.step(tick) and not ally.step(tick):
                auto_battle_step(tick, auto)
        yield CONTINUE
