"""一键绘卷的轮次、子任务与休息。"""
import random
from datetime import datetime, timedelta, timezone
from maaplus import DONE, script, TaskStatus

from ..decisions import guild_day, rest_range, rest_rounds
from ..logic import explain
from .common import Status


class ScrollQueue:
    def __init__(self, settings, *, rng=None, clock=None):
        self.settings = settings
        self.rng = rng or random.Random()
        self.clock = clock or (lambda: datetime.now(timezone(timedelta(hours=8))))
        self.results = []

    def next_rest(self):
        return rest_rounds(self.rng.randint(5, 10), self.rng.randint(5, 10))

    def run(self, app, tasks, *, interval=300):
        self.results = []
        rest_at = self.next_rest()
        beaten_day = None

        @script
        def rest(s):
            seconds = self.rng.randint(*rest_range(self.rng.random()))
            explain(s.tick, f'休息 {seconds} 秒', wait_seconds=seconds)
            yield from s.sleep(seconds * 1000)
            return DONE

        rest_handle = app.task('绘卷休息', rest, timeout=510000)
        for round_index in range(1, self.settings.times + 1):
            order = ['exploration', 'personal']
            if self.settings.guild and beaten_day != guild_day(self.clock()):
                order.append('guild')
            for key in order:
                handle, handler = tasks[key]
                handle.submit()
                app.run(interval=interval, raise_on_failure=True)
                if handle.status is not TaskStatus.DONE:
                    raise RuntimeError(f'Scroll {key} interrupted; round is incomplete')
                run = getattr(handler, 'last_run', None)
                result = getattr(handler, 'result', None)
                if result and result.status is Status.FAILED:
                    raise RuntimeError(f'Scroll {key}: {result.reason}')
                reason = getattr(run, 'reason', '')
                self.results.append({'round': round_index, 'task': key, 'completed': handler.completed,
                                     'attacks': getattr(run, 'attacks', 0), 'reason': str(reason)})
                if key == 'guild' and reason == 'guild target already defeated':
                    beaten_day = guild_day(self.clock())
            if self.settings.random_rest and round_index >= rest_at:
                rest_handle.submit()
                app.run(interval=interval, raise_on_failure=True)
                if rest_handle.status is not TaskStatus.DONE:
                    raise RuntimeError('Scroll rest interrupted')
                rest_at = round_index + self.next_rest()
        return {'completed_rounds': self.settings.times, 'results': self.results}
