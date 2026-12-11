"""Monthly battle lifecycle with floor readback, per-currency caps and stage-specific presets."""
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace

from maaplus import DONE
from ..presets import optional_step
from ..ui import locator
from .activities import EventScreens, Run
from .advanced_battle import Board
from .common import HandlerResult, Status
from .declarative_event import DeclarativeScreens
from .monthly import MonthlyHandler
from .true_orochi import floor_number


@dataclass
class TowerRun(Run):
    cleared_floor: int = 0
    floor: int = 0
    stage: str = ''
    currency: str = ''
    costs_stamina: bool = False
    ticket_battles: int = 0
    stamina_battles: int = 0
    boss_battles: int = 0
    exhausted: bool = False
    preset_stage: str = ''
    applied_stage: str = ''
    queue_limit: int | None = None
    charged: bool = False

    def next_battle(self, now):
        withdrew_from_floor = self.stage == 'climb' and self.timed_exit
        super().next_battle(now)
        self.charged = False
        if withdrew_from_floor:
            self.reason = f'第 {self.floor} 层限时退战，已停止爬层'
            self.phase_to('LEAVE', now)


class TowerRules:
    @property
    def board(self):
        return Board(self.tick, 'event_tower')

    def overlays(self):
        board, run = self.board, self.r
        markers = getattr(self, 'markers', {})
        for key, reason in (('limit', '活动已达上限'), ('fatigue', '活动疲劳')):
            if markers.get(key) is not None and self.tick.match(markers[key]):
                self.stop(reason)
                return True
        no_tickets = bool(board.find('档位', '门票不足', '门票已用完', '剩余门票0')
                          or markers.get('no_tickets') is not None and self.tick.match(markers['no_tickets']))
        purchase = self.tick.match(locator('活动', '限购界面'))
        if purchase or no_tickets:
            run.exhausted = True
            if purchase:
                if self.settings.stamina_budget <= run.stamina_battles:
                    self.stop('活动门票已用完')
                else:
                    board.press(run, '操作', '取消', '返回活动')
                return True
            # The inline zero-ticket counter can persist on both modes.
            return False
        return super().overlays()

    def stop_at_win_count(self):
        return self.r.completed >= self.settings.times

    def _stage(self):
        run, cfg = self.r, self.settings
        if run.cleared_floor < 10:
            return 'climb'
        if not run.exhausted and run.ticket_battles < cfg.ticket_budget:
            return 'ticket'
        if run.stamina_battles < cfg.stamina_budget:
            return 'stamina'
        if run.boss_battles < cfg.boss_budget:
            return 'boss'
        return ''

    def before_challenge(self):
        run, cfg, board = self.r, self.settings, self.board
        if run.active:
            return not run.entered
        if not run.stage and floor_number(board.rows('楼层')) == 10:
            run.cleared_floor = 10
            run.floor = 10
        stage = self._stage()
        if not stage:
            self.stop('活动各阶段的挑战目标已完成')
            return False
        if stage == 'climb':
            floor = floor_number(board.rows('楼层'))
            if floor is None:
                return False
            if floor <= run.cleared_floor:
                board.press(run, '操作', '下一层', '前往下一层')
                return False
            if run.cleared_floor and floor != run.cleared_floor + 1:
                return False
            run.floor = floor
        if stage == 'boss' and not board.find('档位', '二阶段首领', '首领模式'):
            board.press(run, '操作', '二阶段首领', '首领挑战')
            return False
        currency = ('stamina' if stage == 'stamina' or run.exhausted
                    or run.ticket_battles >= cfg.ticket_budget else 'ticket')
        if stage == 'boss':
            currency = 'boss'
        # Budgeted modes need positive readback after the switch; a visible tab can be unselected.
        expected = {'ticket': ('门票模式', '消耗门票', '已选门票'),
                    'stamina': ('体力模式', '消耗体力', '已选体力'), 'boss': ('二阶段首领', '首领模式')}
        if currency == 'stamina' and run.stamina_battles >= cfg.stamina_budget:
            self.stop('活动门票或体力挑战次数已达预算')
            return False
        if not board.find('档位', *expected[currency]):
            if currency != 'boss':
                board.press(run, '操作', *({'ticket': ('切换门票', '门票档'), 'stamina': ('切换体力', '体力档')}[currency]))
            return False
        run.stage, run.currency = stage, currency
        run.costs_stamina = bool(currency == 'stamina' or board.find('档位', '同时消耗体力', '消耗体力'))
        if run.costs_stamina and (
                run.stamina_battles >= cfg.stamina_budget or run.queue_limit is not None and run.stamina_battles >= run.queue_limit):
            self.stop('本次活动的体力挑战预算已达上限')
            return False
        preset = getattr(cfg, stage + '_preset') or cfg.preset
        if (getattr(cfg, stage + '_preset') or cfg.preset_enabled) and run.applied_stage != stage:
            if run.preset_stage != stage:
                self.tick.state.pop('preset_application', None)
                run.preset_stage = stage
            self.phase('PRESET')
            self.preset()
            return False
        return True

    def preset(self):
        stage = self.r.preset_stage
        setting = SimpleNamespace(preset_enabled=True, preset=getattr(self.settings, stage + '_preset') or self.settings.preset)
        if hasattr(self, 'markers'):
            marker = self.markers.get('preset_entry')
            if marker is None:
                applied = optional_step(self.tick, setting, entry=None)
            else:
                applied = optional_step(self.tick, setting, entry_marker=marker)
        else:
            applied = optional_step(self.tick, setting, entry=('monthly_challenge_1', '活动预设'))
        if applied and self.page():
            self.r.applied_stage = stage
            self.r.preset_applied = True
            self.phase('PAGE')

    def charge_entry(self):
        run = self.r
        if run.active and run.entered and not run.charged:
            run.charged = True
            run.ticket_battles += int(run.currency == 'ticket')
            run.stamina_battles += int(run.costs_stamina)
            run.boss_battles += int(run.stage == 'boss')

    def battle(self):
        handled = super().battle()
        self.charge_entry()
        return handled

    def observe_settlement(self):
        if self.board.find('标题', '挑战胜利', '爬塔奖励', '首领讨伐奖励'):
            if self.board.press(self.r, '操作', '领取奖励', '领取'):
                self.r.entered = self.r.result_seen = self.r.victory_seen = True
                self.charge_entry()
                self.phase('RESULT')
            return True
        handled = super().observe_settlement()
        self.charge_entry()
        return handled

    def result_return(self):
        returned, counted = super().result_return()
        if returned and counted and self.r.stage == 'climb':
            if self.r.timed_exit:
                counted = False
            else:
                self.r.cleared_floor = max(self.r.cleared_floor, self.r.floor)
        return returned, counted


class TowerScreens(TowerRules, EventScreens):
    pass


class ApprovedTowerScreens(TowerRules, DeclarativeScreens):
    pass


class EventTowerHandler:
    """Use the original monthly policy, or the same approved declarative package as monthly."""
    def __init__(self, settings, workspace=None, *, plugin_host=None):
        self.settings = settings
        self.workspace = Path(workspace or Path.cwd())
        self.plugin_host = plugin_host
        self.profile = None
        self.delegate = None
        self.budget_battle_limit = None
        self.result = None

    @property
    def last_run(self):
        return self.delegate.last_run if self.delegate else None

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    @property
    def stamina_battles(self):
        return self.last_run.stamina_battles if self.last_run else 0

    def __call__(self, tick):
        from ..tasks import find_task
        if not self.settings.enabled:
            raise ValueError('须显式启用 event_tower')
        if self.delegate is None:
            host = self.plugin_host
            if not host and self.profile and self.profile.plugins.event_id:
                from ..plugins import EventStore
                host = EventStore(self.workspace).selected(self.profile)
            monthly = find_task('monthly')
            if host:
                self.delegate = host.register_task(monthly, self.settings)
                self.delegate.screens_type = ApprovedTowerScreens
                # Both the package maximum and the run's requested number remain binding.
                self.delegate.settings = replace(self.settings, times=self.delegate.settings.times,
                    preset_enabled=bool(host.event.preset) or self.settings.preset_enabled,
                    preset=host.event.preset or self.settings.preset, timed_exit=self.settings.timed_exit or bool(host.event.timed_exit_ms),
                    timed_exit_ms=host.event.timed_exit_ms or self.settings.timed_exit_ms)
            else:
                self.delegate = MonthlyHandler(monthly, self.settings)
                self.delegate.screens_type = TowerScreens
            self.delegate.spec = find_task('event_tower')
            self.delegate.run_type = TowerRun
        run = tick.state.get('event_tower')
        if run is None:
            run = tick.state['event_tower'] = TowerRun()
        run.queue_limit = self.budget_battle_limit
        result = self.delegate(tick)
        if result is DONE:
            self.result = HandlerResult(Status.COMPLETED if run.completed else Status.SKIPPED, run.reason, {
                'completed':run.completed, 'floor':run.cleared_floor, 'ticket_battles':run.ticket_battles,
                'stamina_battles':run.stamina_battles, 'boss_battles':run.boss_battles})
        return result
