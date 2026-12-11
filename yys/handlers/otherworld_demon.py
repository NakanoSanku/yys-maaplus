"""Run the dedicated 彼世逢魔 challenge with confirmed costs and daily limits."""
from dataclasses import dataclass
import re

from maaplus import CONTINUE, NavigationError

from ..navigation import Scene
from ..persistence import Journal
from ..presets import apply
from ..steps import (
    InputGate, Outcome, StableButton, auto_battle_step, now, ocr_rows,
    prepare_step, settlement, stable_reading, wait_for,
)
from ..telemetry import game_day, sample
from ..ui import locator
from ..ui.screens.demon_encounter.otherworld_demon import (
    BONUS_LABEL, COST_LABEL, OtherworldDemonUI as UI, cost_after_icon, otherworld_visible,
    overlay_control, team_lock,
)
from .common import CountedHandler, HandlerRun, Status, navigate


GROUP = 'otherworld_demon'


@dataclass(frozen=True)
class Quote:
    difficulty: str = ''
    stamina_cost: int | None = None
    weekly_bonus: int | None = None
    stamina: int | None = None


def integer_field(tick, marker, pattern):
    if match := re.fullmatch(pattern, tick.match(marker).text or ''):
        return int(match[1])


def read_quote(tick):
    if not otherworld_visible(tick) or overlay_control(tick):
        return None
    bonus = integer_field(tick, UI.本周奖励加成, BONUS_LABEL)
    if bonus is not None and not 0 <= bonus <= 60:
        bonus = None
    selected = ocr_rows(tick.match(UI.当前难度))
    if len(selected) != 1 or selected[0][0] not in ('普通', '困难', '梦魇') or not tick.match(UI.挑战):
        return Quote(weekly_bonus=bonus)
    difficulty = selected[0][0]
    icon = tick.match(UI.挑战体力图标)
    if not icon or not icon.box:
        return Quote(difficulty, weekly_bonus=bonus)
    cost = integer_field(tick, cost_after_icon(icon.box), COST_LABEL)
    val = sample(tick).get('体力') if cost else None
    stamina = max(0, val[0] - val[1] + 1) if val is not None else None
    return Quote(difficulty, cost, bonus, stamina)


def protection_reason(quote, settings, budget=None):
    if quote is None or not quote.difficulty or quote.stamina_cost is None:
        return '未能核对已解锁的彼世逢魔难度与挑战体力费用'
    if quote.stamina is None or quote.stamina - quote.stamina_cost < settings.stamina_reserve:
        return '无法满足彼世逢魔体力保留量'
    if settings.ticket_reserve:
        return '当前彼世逢魔界面无法核对门票保留量'
    if budget is not None and quote.stamina_cost > budget:
        return '方案剩余体力预算不足一场彼世逢魔'
    return ''


@dataclass
class OtherworldDemonRun(HandlerRun):
    completed: int = 0
    defeats: int = 0
    cost: int = 0
    unconfirmed_cost: int = 0
    daily_attempted: int = 0
    weekly_bonus: int | None = None


class OtherworldDemonHandler(CountedHandler):
    run_type = OtherworldDemonRun
    budget_stamina_limit = None

    def __init__(self, settings, navigator, journal=None):
        super().__init__(settings, navigator)
        self.journal = journal

    def start(self, s, run):
        cfg = self.settings
        if not cfg.enabled:
            return self.finish(Status.SKIPPED, '设备配置未启用彼世逢魔')
        journal = self.journal or Journal(GROUP)
        day = game_day().isoformat()
        recorded = journal.read()
        previous = recorded if recorded.get('day') == day else {}
        run.daily_attempted = previous.get('attempted', 0)
        if type(run.daily_attempted) is not int or run.daily_attempted < 0:
            raise ValueError('彼世逢魔每日挑战记录无效')
        if recorded.get('pending'):
            return self.finish_run(run, Status.SKIPPED, '上次彼世逢魔出战仍待核对')
        if run.daily_attempted >= cfg.max_daily_challenges:
            return self.finish_run(run, Status.SKIPPED, '已达到彼世逢魔每日挑战上限')
        if self.budget_stamina_limit == 0:
            return self.finish_run(run, Status.SKIPPED, '方案体力预算已用尽')
        yield from navigate(s, self.navigator, Scene.OTHERWORLD_DEMON, cfg.wait_timeout_ms)
        close_gate = InputGate()

        def lobby_ready(tick):
            if control := overlay_control(tick):
                close_gate.click(tick, GROUP, control)
                return False
            return otherworld_visible(tick)
        if not (yield from wait_for(s, lobby_ready, cfg.wait_timeout_ms)):
            return (yield from self.finish_home(s, run, Status.SKIPPED, '彼世逢魔公告或规则未关闭'))
        applied = False
        for _ in range(cfg.times):
            status = Status.COMPLETED if run.completed else Status.SKIPPED
            if (current_day := game_day().isoformat()) != day:
                day, run.daily_attempted = current_day, 0
            if run.daily_attempted >= cfg.max_daily_challenges:
                return (yield from self.finish_home(s, run, status, '已达到彼世逢魔每日挑战上限'))
            budget = None if self.budget_stamina_limit is None else self.budget_stamina_limit - run.cost
            quote = yield from stable_reading(s, read_quote, cfg.wait_timeout_ms)
            if quote is not None:
                run.weekly_bonus = quote.weekly_bonus
            reason = protection_reason(quote, cfg, budget)
            if reason:
                return (yield from self.finish_home(s, run, status, reason))
            if cfg.preset_enabled and not applied:
                try:
                    yield from apply(s, cfg.preset, entry=(GROUP, '队伍预设'))
                except (RuntimeError, TimeoutError) as error:
                    return (yield from self.finish_home(s, run, Status.FAILED, str(error)))
                applied = True
            if cfg.lock_team and not (yield from self.lock(s)):
                return (yield from self.finish_home(s, run, status, '未确认彼世逢魔阵容已锁定'))
            verified = yield from stable_reading(s, read_quote, cfg.wait_timeout_ms)
            challenge = s.tick.match(UI.挑战)
            if (protection_reason(verified, cfg, budget) or verified.difficulty != quote.difficulty
                    or verified.stamina_cost != quote.stamina_cost or not challenge
                    or cfg.lock_team and team_lock(s.tick) != '阵容上锁'):
                return (yield from self.finish_home(s, run, status, '彼世逢魔开战条件已变化'))
            if game_day().isoformat() != day:
                return (yield from self.finish_home(s, run, status, '彼世逢魔等待跨日后重新核对出战次数'))
            # Persist before sending the only challenge input, so a retry cannot repeat it.
            journal.write({'day': day, 'attempted': run.daily_attempted, 'pending': True,
                           'difficulty': verified.difficulty, 'stamina_cost': verified.stamina_cost})
            run.unconfirmed_cost = verified.stamina_cost
            if not challenge.click():
                return (yield from self.finish_home(s, run, Status.FAILED, '未能确认彼世逢魔挑战提交'))
            s.tick.state.pop('network_resumed_from', None)
            yield CONTINUE
            outcome = yield from self.battle(s)
            if outcome is None:
                return (yield from self.finish_home(s, run, Status.FAILED, '未能核对彼世逢魔结算'))
            run.daily_attempted += 1
            journal.write({'day': day, 'attempted': run.daily_attempted})
            run.cost += verified.stamina_cost
            run.unconfirmed_cost = 0
            if outcome is Outcome.FAILURE:
                run.defeats += 1
                return (yield from self.finish_home(s, run, Status.FAILED, '彼世逢魔战斗失败'))
            run.completed += 1
        return (yield from self.finish_home(s, run, Status.COMPLETED, '已完成彼世逢魔挑战'))

    def lock(self, s):
        gate = InputGate()

        def locked(tick):
            if otherworld_visible(tick) and overlay_control(tick) is None:
                state = team_lock(tick)
                if state == '阵容上锁':
                    return True
                if state == '阵容解锁':
                    gate.click(tick, GROUP, state)
                    return None
            gate.previous = None
            return None

        return (yield from stable_reading(s, locked, self.settings.wait_timeout_ms))

    def battle(self, s):
        cfg = self.settings
        phase_started = now(s.tick)
        phase_timeout = cfg.wait_timeout_ms
        entered = False
        seen_return = False
        result = None
        previous = Outcome.NONE
        gate, prepare, auto = InputGate(), StableButton(), StableButton()
        while True:
            tick = s.tick
            at = now(tick)
            paused_at = tick.state.pop('network_resumed_from', None)
            if paused_at is not None:
                phase_started += max(0, at - max(phase_started, paused_at))
                seen_return = False
                previous = Outcome.NONE
                gate.previous = None
                prepare = StableButton()
            if tick.state.pop('recovered_to_home', False):
                return result
            if at - phase_started > phase_timeout:
                return result
            outcome = settlement(tick, gate, success=('通用胜利结算', '通用达摩奖励'))
            if outcome in (Outcome.SUCCESS, Outcome.FAILURE) and outcome is previous and result is None:
                result = outcome
                phase_started, phase_timeout = at, cfg.wait_timeout_ms
            previous = outcome
            if outcome is not Outcome.NONE:
                yield CONTINUE
                continue
            if result is not None:
                returned = otherworld_visible(tick) and overlay_control(tick) is None
                if returned and seen_return:
                    return result
                seen_return = returned
            elif otherworld_visible(tick):
                if entered:
                    return None
            elif tick.match(locator('battle', '准备_检测在战斗场景')):
                if not entered:
                    entered = True
                    phase_started, phase_timeout = at, cfg.battle_timeout_ms
                auto_battle_step(tick, auto)
            else:
                prepare_step(tick, prepare, cfg.prepare_stable_ms)
            yield CONTINUE

    def finish_home(self, s, run, status, reason):
        try:
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        except (NavigationError, TimeoutError):
            status = Status.FAILED
            reason += '，未能确认返回庭院'
        return self.finish_run(run, status, reason)

    def finish_run(self, run, status, reason):
        details = {'completed': run.completed, 'wins': run.completed, 'defeats': run.defeats,
                   'stamina_spent': run.cost, 'stamina_unconfirmed': run.unconfirmed_cost,
                   'remaining': max(0, self.settings.max_daily_challenges - run.daily_attempted)}
        if run.weekly_bonus is not None:
            details['weekly_bonus_remaining'] = run.weekly_bonus
        return self.finish(status, reason, **details)
