"""Durable gameplay time by device and bound account, split at the 06:00 game-day boundary."""
from datetime import datetime, time, timedelta
from threading import RLock

from ..telemetry import CHINA, game_day
from .models import read_json, write_json


def rollover(when):
    return datetime.combine(game_day(when) + timedelta(days=1), time(6), tzinfo=CHINA)


class RuntimeLimits:
    def __init__(self, workspace, clock):
        self.path = workspace / '.maaplus/console/runtime-limits.json'
        self.clock = clock
        self.lock = RLock()
        self.spent = read_json(self.path, {}, quarantine=True)
        self.active = {}
        self._last_write = 0

    @staticmethod
    def configured(device, account):
        profile = device.accounts.get(account)
        return device.daily_runtime_limit_minutes or (profile and profile.daily_runtime_limit_minutes)

    def _advance(self, device, until):
        if device not in self.active:
            return
        account, start = self.active[device]
        if start > until:
            return
        while start < until:
            end = min(until, rollover(start))
            days = self.spent.setdefault(str(game_day(start)), {})
            usage = days.setdefault(device, {'device': 0, 'accounts': {}})
            seconds = end.timestamp() - start.timestamp()
            usage['device'] += seconds
            accounts = usage['accounts']
            if account:
                accounts[account] = accounts.get(account, 0) + seconds
            start = end
        self.active[device] = account, until

    def _save(self, now):
        last_day = str(game_day(now) - timedelta(days=1))
        self.spent = {key: value for key, value in self.spent.items() if key >= last_day}
        write_json(self.path, self.spent, compact=True)
        self._last_write = now.timestamp()

    def start(self, device, account):
        if self.configured(device, account):
            with self.lock:
                now = self.clock().astimezone(CHINA)
                self._advance(device.id, now)
                self.active[device.id] = account, now

    def stop(self, device_id):
        with self.lock:
            if device_id in self.active:
                now = self.clock().astimezone(CHINA)
                self._advance(device_id, now)
                del self.active[device_id]
                self._save(now)

    def heartbeat(self):
        with self.lock:
            now = self.clock().astimezone(CHINA)
            if self.active and now.timestamp() - self._last_write >= 30:
                for device_id in self.active:
                    self._advance(device_id, now)
                self._save(now)

    def notify_once(self, device_id, account_id):
        with self.lock:
            now = self.clock().astimezone(CHINA)
            days = self.spent.setdefault(str(game_day(now)), {})
            usage = days.setdefault(device_id, {'device': 0, 'accounts': {}})
            keys = usage.setdefault('notices', [])
            if account_id in keys:
                return False
            keys.append(account_id)
            self._save(now)
            return True

    def blocked_until(self, device, account):
        if not self.configured(device, account):
            return 0
        with self.lock:
            now = self.clock().astimezone(CHINA)
            self._advance(device.id, now)
            if self.active and now.timestamp() - self._last_write >= 30:
                self._save(now)
            usage = self.spent.get(str(game_day(now)), {}).get(device.id, {})
            profile = device.accounts.get(account)
            if ((device.daily_runtime_limit_minutes and usage.get('device', 0) >= 60 * device.daily_runtime_limit_minutes)
                    or (profile and profile.daily_runtime_limit_minutes and
                        usage.get('accounts', {}).get(account, 0) >= 60 * profile.daily_runtime_limit_minutes)):
                return rollover(now).timestamp()
            return 0
