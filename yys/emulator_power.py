"""Opt-in standby and reconnect recovery for configured emulator instances."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from logging import getLogger
from pathlib import Path
from threading import Event, RLock
from time import monotonic

from .adb import AdbError, serial_key
from .emulators import match_address, read_boot_id, wait_for_boot
from .persistence import Journal


logger = getLogger(__name__)


def power_policy_journal(workspace):
    return Journal('emulator-power', Path(workspace) / '.maaplus/console')


@dataclass(frozen=True)
class PowerSettings:
    enabled: bool = False
    idle_seconds: int = 900
    action: str = 'limit_fps'
    idle_fps: int = 15
    restart_on_daemon_hang: bool = False
    auto_mute_on_start: bool = False
    restart_on_frozen: bool = False

    def __post_init__(self):
        flags = (self.enabled, self.restart_on_daemon_hang, self.auto_mute_on_start, self.restart_on_frozen)
        if (any(type(flag) is not bool for flag in flags)
                or type(self.idle_seconds) is not int or not 60 <= self.idle_seconds <= 86400
                or type(self.idle_fps) is not int or not 10 <= self.idle_fps <= 60
                or self.action not in ('limit_fps', 'shutdown')):
            raise ValueError('模拟器节能参数无效')

    @classmethod
    def read(cls, journal):
        values = journal.read()
        if values.keys() - cls.__dataclass_fields__.keys():
            raise ValueError('模拟器节能参数无效')
        return cls(**values)


class EmulatorPower:
    def __init__(self, workspace, *, resolver=match_address, clock=monotonic):
        directory = Path(workspace) / '.maaplus/console'
        self.policy = power_policy_journal(workspace)
        self.standby = Journal('emulator-standby', directory)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='yys-emulator-power')
        self.lock = RLock()
        self.job = None
        self.idle_seen = {}
        self.restart_after = {}
        self.mute_jobs = {}
        self.closed = Event()
        self.resolve = resolver
        self.clock = clock

    def settings(self):
        return PowerSettings.read(self.policy)

    def configure(self, changes, *, confirm):
        from .console.safety import confirm_emulator_power

        confirm_emulator_power(confirm)
        if not isinstance(changes, dict) or changes.keys() - PowerSettings.__dataclass_fields__.keys():
            raise ValueError('模拟器节能参数无效')
        with self.lock:
            config = PowerSettings(**{**asdict(self.settings()), **changes})
            self.policy.write(asdict(config))
            self.idle_seen.clear()
            return asdict(config)

    def poll(self, get_devices, get_state):
        if not self.policy.path.is_file():
            return
        with self.lock:
            if self.job is None or self.job.done():
                self.job = self.executor.submit(self._poll, get_devices, get_state)

    def _poll(self, get_devices, get_state):
        from .bootstrap import DeviceLeaseBusy, device_lease

        config = self.settings()
        if not config.enabled:
            return
        for device in get_devices():
            key = device.id
            now = self.clock()
            with self.lock:
                if not device.enabled or device.safe_mode or get_state(key) != 'idle':
                    self.idle_seen.pop(key, None)
                    continue
                if now - self.idle_seen.setdefault(key, now) < config.idle_seconds:
                    continue
            if not device.identity:
                continue
            try:
                with device_lease(device.identity):
                    # A worker may have started after polling its last state.
                    if get_state(key) == 'idle':
                        self._sleep(device, config)
            except (DeviceLeaseBusy, OSError, ValueError, RuntimeError, KeyError):
                logger.warning('模拟器 %s 暂时无法进入节能状态', key)

    def _sleep(self, device, config):
        with self.lock:
            saved = self.standby.read()
            if device.id in saved or not (found := self.resolve(serial_key(device.serial))):
                return
        adapter, instance = found
        if config.action == 'limit_fps':
            try:
                original = adapter.frame_rate(instance.index)
            except NotImplementedError:
                # The installed manager cannot limit only the bound instance.
                return
            if original <= config.idle_fps:
                return
        else:
            original = None
        intent = {'identity': device.identity, 'serial': device.serial, 'vendor': instance.vendor,
                  'index': instance.index, 'fps': original, 'pending': True}
        with self.lock:
            saved = self.standby.read()
            saved[device.id] = intent
            # Preserve the recovery information if this process exits during the change.
            self.standby.write(saved)
        try:
            if original is not None:
                adapter.frame_rate(instance.index, config.idle_fps)
            else:
                adapter.shutdown(instance.index)
        except Exception:
            try:
                if original is not None:
                    unchanged = adapter.frame_rate(instance.index) == original
                else:
                    bound = self.resolve(serial_key(device.serial), include_stopped=True)
                    unchanged = bool(bound and bound[1].vendor == instance.vendor
                                     and bound[1].index == instance.index and bound[1].running)
                if unchanged:
                    self._delete_standby(device.id, intent)
            except (OSError, ValueError, RuntimeError, KeyError):
                logger.warning('无法复核模拟器 %s 的节能状态，将在下次启动时恢复', device.id)
            raise
        with self.lock:
            saved = self.standby.read()
            if saved.get(device.id) == intent:
                saved[device.id] = {key: value for key, value in intent.items() if key != 'pending'}
                self.standby.write(saved)

    def _delete_standby(self, device_id, expected):
        with self.lock:
            saved = self.standby.read()
            if saved.get(device_id) != expected:
                return False
            del saved[device_id]
            self.standby.write(saved)
            return True

    @staticmethod
    def _stale(device, record):
        return device is None or (device['identity'], device['serial']) != (record['identity'], record['serial'])

    def stale_standby(self, devices):
        current = {device['id']: device for device in devices}
        with self.lock:
            return [
                {'device_id': device_id, 'name': current.get(device_id, {}).get('name', device_id),
                 'recorded_serial': record['serial']}
                for device_id, record in self.standby.read().items()
                if self._stale(current.get(device_id), record)
            ]

    def clear_stale_standby(self, device_id, devices, *, confirm):
        if confirm is not True:
            raise ValueError('请核对设备绑定后确认清理')
        with self.lock:
            record = self.standby.read().get(device_id)
            if record is None:
                return False
            device = next((item for item in devices if item['id'] == device_id), None)
            if not self._stale(device, record):
                raise ValueError('设备仍使用原有绑定，请启动模拟器以恢复节能前设置')
            self.idle_seen.pop(device_id, None)
            return self._delete_standby(device_id, record)

    def before_start(self, device):
        if not self.standby.path.is_file():
            return
        with self.lock:
            self.idle_seen.pop(device.id, None)
            old = self.standby.read().get(device.id)
        if old is None:
            return
        if old['identity'] != device.identity or old['serial'] != device.serial:
            raise ValueError('设备绑定已改变，请检查原模拟器的节能设置')
        found = self.resolve(serial_key(device.serial), include_stopped=True)
        if not found or (found[1].vendor, found[1].index) != (old['vendor'], old['index']):
            raise ValueError('找不到进入节能状态的模拟器')
        adapter, instance = found
        if old['fps'] is not None:
            adapter.frame_rate(instance.index, old['fps'])
        elif not instance.running:
            adapter.launch(instance.index)
            wait_for_boot(adapter.adb_path() or device.adb_path, instance.address or device.serial)
        self._delete_standby(device.id, old)

    def start_bound_instance(self, device):
        """Start a team participant only if its saved endpoint maps to one known instance."""
        found = self.resolve(serial_key(device.serial), include_stopped=True)
        if found and not found[1].running:
            adapter, instance = found
            adapter.launch(instance.index)
            wait_for_boot(adapter.adb_path() or device.adb_path, instance.address or device.serial)

    def mute_on_takeover(self, device):
        if not device.identity or not self.settings().auto_mute_on_start:
            return False
        try:
            found = self.resolve(serial_key(device.serial))
        except (OSError, RuntimeError, ValueError):
            return False
        return self.mute_on_launch(*found) if found else False

    def mute_on_launch(self, adapter, instance):
        if not self.settings().auto_mute_on_start:
            return False
        key = instance.vendor, instance.index
        with self.lock:
            if self.closed.is_set():
                return False
            if key not in self.mute_jobs:
                job = self.executor.submit(self._mute_started, adapter, instance)
                self.mute_jobs[key] = job
                job.add_done_callback(lambda _job: self._remove_mute_job(key))
        return True

    def _remove_mute_job(self, key):
        with self.lock:
            self.mute_jobs.pop(key, None)

    def _mute_started(self, adapter, original):
        from .window_manager import mute_processes

        try:
            for _ in range(4):
                if self.closed.is_set() or not self.settings().auto_mute_on_start:
                    return
                matches = [row for row in adapter.instances() if row.vendor == original.vendor
                           and row.index == original.index and row.running and row.pid]
                if len(matches) == 1 and mute_processes({matches[0].pid}, True):
                    return
                if self.closed.wait(1):
                    return
        except Exception:
            # Desktop audio availability does not determine whether the device can run tasks.
            logger.warning('无法自动静音已选择的模拟器实例', exc_info=True)

    def recover_unreachable(self, device, error):
        if (not isinstance(error, AdbError) or error.code != 'DAEMON_HUNG'
                or not self.settings().restart_on_daemon_hang):
            return False
        return self._restart_bound(device)

    def recover_frozen(self, device, *, stopping):
        if device.safe_mode or not self.settings().restart_on_frozen or stopping():
            return False
        return self._restart_bound(device, stopping=stopping)

    def _restart_bound(self, device, *, stopping=None):
        if not device.identity:
            return False
        found = self.resolve(serial_key(device.serial), include_stopped=True)
        if not found or (stopping and stopping()):
            return False
        with self.lock:
            now = self.clock()
            if now < self.restart_after.get(device.id, 0):
                return False
            self.restart_after[device.id] = now + 600
        adapter, instance = found
        path = adapter.adb_path() or device.adb_path
        address = instance.address or device.serial
        options = {'stopping': stopping} if stopping is not None else {}
        if instance.running:
            try:
                options['previous_boot_id'] = read_boot_id(path, address)
            except AdbError as error:
                if error.code == 'DEVICE_UNAUTHORIZED':
                    raise
                options['previous_boot_id'] = ''
            if stopping and stopping():
                return False
            adapter.restart(instance.index)
        else:
            adapter.launch(instance.index)
        wait_for_boot(path, address, **options)
        return True

    def close(self):
        self.closed.set()
        self.executor.shutdown(wait=True, cancel_futures=True)
