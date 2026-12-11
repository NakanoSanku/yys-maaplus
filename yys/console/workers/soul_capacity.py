"""Plan soul capacity checks at queue boundaries, outside combat and rooms."""
import logging

from ...dungeon_choices import SOLO_SEA_AND_SUN_STAGES, TEAM_SOUL_DUNGEONS
from ...soul_capacity import SOUL_DROPS, CapacityLedger


class QueueCapacityWatch:
    def __init__(self, task, config, guards, *, root, completed, safe_mode, grouped, clock, times):
        self.ledger = CapacityLedger(root)
        self.task = task
        self.threshold = guards.soul_cleanup_threshold_ratio
        self.target = completed + (times or config.times)
        self.allowed = guards.auto_preemptive_soul_cleanup and not safe_mode
        self.can_drain = self.allowed and not grouped and task in ('solo', 'sougenbi') and not config.buffs
        self.completed = completed
        self.clock = clock
        self.pause = False

    @classmethod
    def build(cls, task, config, guards, **options):
        if task not in SOUL_DROPS:
            return None
        if task == 'team' and config.dungeon not in TEAM_SOUL_DUNGEONS and config.dungeon not in SOLO_SEA_AND_SUN_STAGES:
            return None
        return cls(task, config, guards, **options)

    def forecast(self, rounds=None):
        try:
            return self.ledger.forecast(self.threshold, self.rounds if rounds is None else rounds, self.task,
                                        when=self.clock())
        except (OSError, ValueError):
            logging.getLogger(__name__).debug('未能读取御魂库容估算', exc_info=True)
            return None

    @property
    def rounds(self):
        return min(12, max(0, self.target - self.completed))

    def warn(self, projected):
        try:
            self.ledger.record_warning(projected, self.clock())
        except (OSError, ValueError):
            logging.getLogger(__name__).debug('未能记录御魂库容预警', exc_info=True)

    def credit(self, completed):
        wins = completed - self.completed
        if wins > 0:
            try:
                self.ledger.record_wins(self.task, wins, self.clock())
            except (OSError, ValueError):
                logging.getLogger(__name__).debug('未能记录御魂掉落估算', exc_info=True)
            self.completed = completed

    def request_boundary(self, task):
        # Called before the round's confirmed completion reaches the worker.
        remaining = self.target - self.completed
        return bool(self.can_drain and task == self.task and remaining > 1 and (
            report := self.forecast(min(12, remaining - 1) + 1)) and report['warning'])

    def pause_at_boundary(self):
        if self.can_drain and self.rounds and (report := self.forecast()) and report['warning']:
            self.pause = True
        return self.pause
