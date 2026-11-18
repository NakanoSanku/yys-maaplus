"""Confirmed task counts shared by the runtime trace and the console."""


def task_counts(handler) -> tuple[int, int | None]:
    run = getattr(handler, 'last_run', None)
    completed = run.completed if hasattr(run, 'completed') else getattr(handler, 'completed', 0)
    target = getattr(run, 'progress_target', getattr(getattr(handler, 'settings', None), 'times', None))
    details = getattr(getattr(handler, 'result', None), 'details', {})
    return completed, details.get('target', target)
