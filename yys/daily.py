"""Ordered queue of ordinary App tasks with durable outcomes."""

import random
from datetime import datetime, timedelta, timezone
from maaplus import DONE, script, TaskStatus
from .decisions import rest_range, rest_rounds
from .handlers.common import HandlerResult, Status
from .persistence import Journal


# ── 一键每日 ────────────────────────────────────────────────────

class DailyQueue:
    def __init__(self, settings, journal=None):
        self.settings = settings
        self.journal = journal or Journal('daily')

    def prepare(self, day=None):
        day = day or datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        order = [key for key in self.settings.order if getattr(self.settings, key)]
        old = self.journal.read()
        if old and old.get('day') == day and old.get('order') != order:
            raise ValueError('Daily order changed during the same day; inspect daily journal before resetting it')
        state = old if old.get('day') == day else {'day': day, 'order': order, 'results': {}, 'current': None}
        if not isinstance(state.get('results'), dict) or any(key not in order for key in state['results']):
            raise ValueError('Invalid daily results journal')
        self.journal.write(state)
        return state

    def run(self, app, tasks, *, interval=300, day=None):
        state = self.prepare(day)
        risky = {'exploration', 'bounty', 'shop', 'weekly_shop', 'digui'}
        if state.get('current') in risky:
            raise RuntimeError(f"Interrupted {state['current']} outcome needs review; refusing automatic resource replay")
        for key in state['order']:
            previous = state['results'].get(key)
            if previous and previous['status'] not in ('failed', 'interrupted', 'read_only'):
                continue
            state['current'] = key
            self.journal.write(state)
            handle, handler = tasks[key]
            try:
                handle.submit()
                app.run(interval=interval, raise_on_failure=True)
                if handle.status is not TaskStatus.DONE:
                    raise RuntimeError(f'{key} interrupted before completion')
                result = getattr(handler, 'result', None)
                if key == 'digui' and result is not None and result.status is Status.FAILED:
                    # Auto.js continueOnFail: safely exited regional bosses do not stop daily.
                    result = HandlerResult(Status.SKIPPED, result.reason, result.details)
                if result is None:
                    run = getattr(handler, 'last_run', None)
                    result = HandlerResult(Status.COMPLETED, 'task returned', {
                        'completed': handler.completed, 'attacks': getattr(run, 'attacks', 0)})
                state['results'][key] = result.json()
                if result.status is Status.FAILED:
                    raise RuntimeError(f'{key}: {result.reason}')
            except BaseException as error:
                status = Status.INTERRUPTED if isinstance(error, (KeyboardInterrupt, SystemExit)) else Status.FAILED
                state['results'][key] = HandlerResult(status, str(error)).json()
                self.journal.write(state)
                raise
            state['current'] = None
            self.journal.write(state)
        return state


# ── 一键绘卷 ────────────────────────────────────────────────────
# 一键绘卷: ordered ordinary App tasks, never copied gameplay handlers.

def guild_day(current):
    return (current - timedelta(hours=6)).date()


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
            yield from s.sleep(self.rng.randint(*rest_range(self.rng.random())) * 1000)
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
