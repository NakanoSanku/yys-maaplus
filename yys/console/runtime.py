"""Instrument full MaaPlus ticks, including guards/navigation, and startup safe points.

MaaPlus Scheduler has slots, so use a subclass with the same existing state instead
of monkey-patching methods on the instance. No framework file is modified.
"""
from maaplus.scheduler import Scheduler


class ConsoleScheduler(Scheduler):
    @classmethod
    def wrap(cls, scheduler, *, tick_scope, on_started):
        wrapped = cls.__new__(cls)
        for name in Scheduler.__slots__:
            setattr(wrapped, name, getattr(scheduler, name))
        wrapped._console_tick_scope = tick_scope
        wrapped._console_started = on_started
        return wrapped

    def _tick(self, task, execution):
        from maaplus import TaskResult
        with self._console_tick_scope(task.name) as allowed:
            return super()._tick(task, execution) if allowed else TaskResult.CONTINUE

    def run(self, *, on_started=None, **kwargs):
        def started():
            if on_started is not None:
                on_started()
            self._console_started()
        return super().run(on_started=started, **kwargs)
