"""Ordered queue of ordinary App tasks, with durable per-flow outcomes."""
from datetime import datetime, timezone, timedelta
from maaplus import TaskStatus
from .flows.common import FlowResult, Status
from .persistence import Journal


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
                    result = FlowResult(Status.SKIPPED, result.reason, result.details)
                if result is None:
                    run = getattr(handler, 'last_run', None)
                    result = FlowResult(Status.COMPLETED, 'task returned', {
                        'completed': handler.completed, 'attacks': getattr(run, 'attacks', 0)})
                state['results'][key] = result.json()
                if result.status is Status.FAILED:
                    raise RuntimeError(f'{key}: {result.reason}')
            except BaseException as error:
                status = Status.INTERRUPTED if isinstance(error, (KeyboardInterrupt, SystemExit)) else Status.FAILED
                state['results'][key] = FlowResult(status, str(error)).json()
                self.journal.write(state)
                raise
            state['current'] = None
            self.journal.write(state)
        return state
