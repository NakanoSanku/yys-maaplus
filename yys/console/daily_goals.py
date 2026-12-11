"""Account-scoped progress and catch-up bounded by Beijing game-day windows."""

from datetime import datetime, time, timedelta

from ..decisions import KIRIN_CLOSE_HOUR, KIRIN_OPEN_HOUR, KIRIN_WEEKDAYS
from ..persistence import Journal
from ..tasks import find_task
from ..telemetry import CHINA, game_day
from .arbitration import tier
from .models import TERMINAL_QUEUE_STATUSES
from .service import QueueEditConflict


DEFAULT_TASKS = (
    'mail', 'shop', 'agency', 'flower', 'bond', 'share', 'bounty', 'digui', 'demon_encounter',
    'kirin', 'yinjie', 'foster', 'barrier_card', 'guild',
)
GOAL_TASKS = (*DEFAULT_TASKS, 'delegation', 'stamina_box', 'experience_box', 'guild_daily',
              'guild_boss', 'guild_feast', 'courtyard_sweep')
WINDOWS = {
    'digui': (6, 24, range(7)),
    'demon_encounter': (17, 23, range(7)),
    'kirin': (KIRIN_OPEN_HOUR, KIRIN_CLOSE_HOUR, KIRIN_WEEKDAYS),
    'yinjie': (19, 23, range(4, 7)),
    'guild_boss': (10, 23, (5,)),
}


def _timestamp(value):
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo else dt.replace(tzinfo=CHINA)
    except (TypeError, ValueError):
        return None


def _bounds(task, date, day_start):
    if task not in WINDOWS:
        return day_start, day_start + timedelta(days=1), True
    start, end, weekdays = WINDOWS[task]
    midnight = datetime.combine(date, time(), CHINA)
    return midnight + timedelta(hours=start), midnight + timedelta(hours=end), date.weekday() in weekdays


class DailyGoals:
    def __init__(self, service):
        self.service = service

    def _context(self, device_id, account_id):
        self.service._ensure_device(device_id)
        account = self.service._account_for(device_id, account_id)
        root = self.service._device_state_root(device_id, account)
        if root is None:
            raise ValueError('当前设备尚未配置独立记录目录')
        return account, Journal('daily_goals', root)

    def _report(self, device_id, account, journal, when):
        date = game_day(when)
        start = datetime.combine(date, time(6), CHINA)
        settings = journal.read()
        saved_tasks = settings.get('tasks', list(DEFAULT_TASKS))
        if isinstance(saved_tasks, list):
            saved_tasks = [task for task in saved_tasks if task != 'otherworld_demon']
        selected = self._validate(saved_tasks)
        queue = self.service.get_queue(device_id)
        receipts = self.service._queue_history_entries(device_id, since=start.timestamp())
        done, queued = set(), set()
        for row in (*queue, *receipts):
            if row.get('account_id', '') != account:
                continue
            completed = _timestamp(row.get('finished_at'))
            if row.get('status') == 'done' and completed and start <= completed <= when:
                done.add(row.get('task'))
        for row in queue:
            if row.get('account_id', '') == account and row.get('status') not in TERMINAL_QUEUE_STATUSES:
                queued.add(row.get('task'))
        goals = []
        for task in selected:
            opens, closes, active = _bounds(task, date, start)
            if not active:
                continue
            if task in done:
                status = 'done'
            elif task in queued:
                status = 'queued'
            elif when < opens:
                status = 'waiting'
            elif when >= closes:
                status = 'closed'
            else:
                status = 'open'
            goals.append({'task': task, 'name': find_task(task).name, 'state': status,
                          'opens_at': opens.isoformat(), 'closes_at': closes.isoformat()})
        return {'day': date.isoformat(), 'reset_at': (start + timedelta(days=1)).isoformat(),
                'device_id': device_id, 'account_id': account, 'goals': goals, 'configured': selected,
                'choices': [{'task': task, 'name': find_task(task).name} for task in GOAL_TASKS]}

    @staticmethod
    def _validate(tasks):
        if not isinstance(tasks, list) or any(not isinstance(key, str) or key not in GOAL_TASKS for key in tasks):
            raise ValueError('每日目标包含无法补跑的任务')
        if len(tasks) != len(set(tasks)):
            raise ValueError('每日目标有重复项')
        return tasks

    def _now(self):
        now = self.service._clock()
        return now.replace(tzinfo=CHINA) if now.tzinfo is None else now

    def report(self, device_id, account_id):
        with self.service._lock:
            account, journal = self._context(device_id, account_id)
            return self._report(device_id, account, journal, self._now())

    def save(self, device_id, account_id, tasks):
        chosen = self._validate(tasks)
        with self.service._lock:
            account, journal = self._context(device_id, account_id)
            journal.write({'tasks': chosen})
            return self._report(device_id, account, journal, self._now())

    def catch_up(self, device_id, account_id):
        with self.service._lock:
            account, journal = self._context(device_id, account_id)
            if not self.service._ensure_device(device_id).enabled:
                raise ValueError('设备已禁用')
            if device_id in self.service._maintenance_devices():
                raise QueueEditConflict('服务器维护中，开服后可补跑今日目标')
            report = self._report(device_id, account, journal, self._now())
            entries = [{'task': row['task'], 'account_id': account, 'deadline_at': row['closes_at'],
                        'priority': tier(row['task'])}
                       for row in report['goals'] if row['state'] == 'open']
            added = self.service.enqueue_batch(device_id, entries, operator=True) if entries else []
        return {'added': len(added), 'report': self.report(device_id, account)}


def register_daily_goals(app, service, call, require_admin):
    from fastapi import Body, Depends

    goals = DailyGoals(service)

    @app.get('/api/stats/daily-goals')
    def daily_goals(device_id: str, account_id: str = ''):
        return call(goals.report, device_id, account_id)

    @app.put('/api/stats/daily-goals', dependencies=[Depends(require_admin)])
    def save_daily_goals(device_id: str, payload: dict = Body(...), account_id: str = ''):
        return call(goals.save, device_id, account_id, payload.get('tasks'))

    @app.post('/api/devices/{device_id}/queue/catch-up')
    def catch_up(device_id: str, account_id: str = ''):
        return call(goals.catch_up, device_id, account_id)
