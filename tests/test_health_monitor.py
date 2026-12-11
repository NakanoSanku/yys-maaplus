from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import sqlite3
from threading import Event
from types import SimpleNamespace

from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.health_monitor import HealthMonitor, rendering_health
from yys.metrics import Metrics


def test_health_checks_persistent_growth_and_checkpoints_sqlite(tmp_path):
    samples = iter({'rss_bytes': (100 + 15 * n) * 1024**2, 'handles': 10 + 30 * n, 'threads': 4}
                   for n in range(6))
    meter = Metrics()
    monitor = HealthMonitor(tmp_path, lambda: {'queues': {'offline': 4}, 'queue_items': 4,
                                              'log_entries': 7, 'orphan_workers': ['offline']},
                            collector=lambda: meter, sampler=lambda: next(samples), wal_limit=1)
    monitor.database.parent.mkdir(parents=True)
    with closing(sqlite3.connect(monitor.database)) as database:
        database.execute('PRAGMA journal_mode=WAL')
        database.execute('CREATE TABLE sample(value)')
        database.execute('INSERT INTO sample values(1)')
        database.commit()
        assert monitor.wal.stat().st_size > 1
        first = monitor.sample(maintain=True)
        assert first['wal_checkpoint'] == 'truncated' and first['wal_bytes'] == 0
        for _ in range(5):
            result = monitor.sample(maintain=True)
        assert database.execute('SELECT value FROM sample').fetchone() == (1,)
    assert set(result['warnings']) == {'memory_growth', 'handle_growth', 'orphan_workers'}
    assert 'yys_health_queue_items 4' in meter.exposition()


def test_health_api_samples_current_console_usage(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False)
    service.log_store.append('offline', message='offline sample')
    with TestClient(create_app(service, owns_service=True)) as client:
        result = client.get('/api/health').json()
        assert result['log_entries'] == 1
        assert result['threads'] > 0 and result['sampled_at']
        assert result['queues'] == {} and result['orphan_workers'] == []


def test_health_sampling_does_not_wait_for_an_in_progress_wal_checkpoint(tmp_path, monkeypatch):
    monitor = HealthMonitor(tmp_path, lambda: {'queue_items': 0, 'log_entries': 0, 'orphan_workers': []},
                            sampler=lambda: {'rss_bytes': 0, 'handles': 0, 'threads': 1}, wal_limit=4)
    entered, release = Event(), Event()

    def checkpoint():
        entered.set()
        assert release.wait(5)
        return 'busy'

    monkeypatch.setattr(monitor, '_wal_bytes', lambda: 42)
    monkeypatch.setattr(monitor, '_checkpoint', checkpoint)
    with ThreadPoolExecutor(max_workers=2) as tasks:
        maintenance = tasks.submit(monitor.sample, maintain=True)
        try:
            assert entered.wait(5)
            sample = tasks.submit(monitor.sample).result(2)
            assert sample['wal_bytes'] == 42 and sample['warnings'] == ['wal_growth']
            assert not maintenance.done()
        finally:
            release.set()
        assert maintenance.result(5)['wal_checkpoint'] == 'busy'


def test_health_falls_back_when_checkpoint_or_wal_stat_is_unavailable(tmp_path, monkeypatch):
    from pathlib import Path

    monitor = HealthMonitor(tmp_path, lambda: {'queue_items': 0, 'log_entries': 0, 'orphan_workers': []},
                            sampler=lambda: {'rss_bytes': 0, 'handles': 0, 'threads': 1})
    stat = Path.stat

    def unavailable(*_a, **_kw):
        raise PermissionError('temporarily unavailable')

    monkeypatch.setattr(sqlite3, 'connect', unavailable)
    assert monitor._checkpoint() == 'unavailable'
    monkeypatch.setattr(Path, 'stat', lambda self, *a, **kw: unavailable() if self == monitor.wal else stat(self, *a, **kw))
    result = monitor.sample(maintain=True)
    assert result['wal_checkpoint'] == 'unavailable' and result['wal_bytes'] is None


def test_emulator_graphics_reads_saved_modes_and_tolerates_partial_config(tmp_path):
    from yys.emulators import EmulatorAdapter

    configs = tmp_path / 'vms' / 'MuMuPlayer-15.0-0' / 'configs'
    configs.mkdir(parents=True)
    customer = configs / 'customer_config.json'
    customer.write_text(json.dumps({'setting': {
        'render': {'mode': {'choose': 'render.mode.highperformance', 'highperformance': 'Vulkan'}},
        'frame_setting': {'desired_framerate': '60', 'max_frame_rate_limit_v2': '480'},
    }}), encoding='utf-8-sig')
    (configs / 'vm_config.json').write_text('{"vm":{"memory":"6"}}', encoding='utf-8')
    shell = configs / 'shell_config.json'
    shell.write_text('{"renderer":{"fps_limit":"30","fps_limit_real":"60"}}', encoding='utf-8')
    mumu = EmulatorAdapter('mumu', tmp_path, tmp_path / 'MuMuManager.exe')
    assert mumu.graphics(0) == {'engine': 'Vulkan', 'fps_limit': 60, 'memory_mib': 6144}
    assert mumu.graphics(1) == {'engine': None, 'fps_limit': None, 'memory_mib': None}
    customer.write_bytes(b'{"unreadable": \xff')
    assert mumu.graphics(0) == {'engine': None, 'fps_limit': 60, 'memory_mib': 6144}
    shell.unlink()
    assert mumu.graphics(0)['fps_limit'] is None

    ld_config = tmp_path / 'vms' / 'config'
    ld_config.mkdir()
    (ld_config / 'leidian2.config').write_text(json.dumps({
        'basicSettings.fps': 90, 'advancedSettings.memory': 4096, 'graphicsSettings.renderMode': 'DirectX 11',
    }), encoding='utf-8')
    ld = EmulatorAdapter('ld', tmp_path, tmp_path / 'ldconsole.exe')
    assert ld.graphics(2) == {'engine': 'DirectX 11', 'fps_limit': 90, 'memory_mib': 4096}


def test_render_history_warns_at_two_incidents_and_counts_legacy_freeze_samples_once(tmp_path):
    from yys.console.history_index import connection, put

    now = datetime(2026, 12, 9, 9, tzinfo=timezone.utc)

    def save(db, run_id, hours, anomalies, device='demo'):
        put(db, 'run_dir', {'id': 'run-' + run_id, 'run_id': run_id, 'device_id': device,
                            'finished_at': (now - timedelta(hours=hours)).isoformat(),
                            'anomalies': [{'type': kind, 'count': n} for kind, n in anomalies.items()]})

    with connection(tmp_path) as db:
        save(db, 'first', 2, {'VIEWPORT_3D_BLACK': 1, 'VIEWPORT_3D_RECOVERED': 1})
        save(db, 'legacy', 25, {'SCREEN_FROZEN_NO_INPUT': 12, 'SCREEN_FROZEN_RECOVERED': 1}, device='')
        put(db, 'queue', {'id': 'legacy-primary', 'run_id': 'legacy', 'device_id': 'demo'})
        put(db, 'queue', {'id': 'legacy-interrupt', 'run_id': 'legacy', 'device_id': 'demo'})
        save(db, 'second', 4, {'VIEWPORT_3D_BLACK': 1})
        save(db, 'different', 2, {'SCREEN_FROZEN_NO_INPUT': 24}, device='different')
        save(db, 'expired', 7 * 24 + 1, {'VIEWPORT_3D_BLACK': 4})

    result = rendering_health(tmp_path, 'demo', now=now, vendor='mumu', engine='Vulkan')
    assert (result['blackouts_7d'], result['frozen_runs_7d'], result['recovered_7d']) == (2, 1, 2)
    assert result['recovery_rate'] == 2 / 3 and result['warning'] and result['incidents_24h'] == 2
    assert 'DirectX' in result['suggestion']
    other = rendering_health(tmp_path, 'different', now=now)
    assert other['incidents_24h'] == 1 and not other['warning']
    empty = tmp_path / 'empty'
    assert not rendering_health(empty, 'demo', now=now)['available'] and not empty.exists()


def test_console_trace_indexes_rendering_without_a_finished_queue_item(tmp_path):
    from yys.narration import TaskTraceSession

    trace = TaskTraceSession(tmp_path / '.maaplus/runs', emit=lambda **_: None, device_id='demo')
    trace.write('profile.anomaly', kind='VIEWPORT_3D_BLACK', scene='COURTYARD')
    trace.write('profile.anomaly', kind='VIEWPORT_3D_RECOVERED', scene='COURTYARD')
    trace.close()
    assert rendering_health(tmp_path, 'demo')['recovery_rate'] == 1
    assert rendering_health(tmp_path, 'other')['blackouts_7d'] == 0


def test_diagnostics_api_and_cli_show_render_warning_for_the_registered_serial(tmp_path, monkeypatch, capsys):
    from maa.toolkit import Toolkit
    from yys import adb, doctor, emulators
    from yys.console.history_index import connection, put

    address = '127.0.0.1:33335'
    now = datetime.now(timezone.utc)
    service = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: now,
                             discovery_runner=lambda *_a, **_kw: SimpleNamespace(returncode=1))
    service.add_device({'id': 'demo', 'serial': address, 'name': '验收模拟器'})
    config = tmp_path / 'config.toml'
    config.write_text('', encoding='utf-8')
    with connection(tmp_path) as database:
        for index in range(2):
            put(database, 'run_dir', {'id': f'run-{index}', 'run_id': str(index), 'device_id': 'demo',
                                     'finished_at': (now - timedelta(hours=1+index)).isoformat(),
                                     'anomalies': [{'type': 'VIEWPORT_3D_BLACK', 'count': 1}]})
    adapter = SimpleNamespace(vendor='mumu', graphics=lambda _index: {
        'engine': 'Vulkan', 'fps_limit': 60, 'memory_mib': 6144,
    }, extras=lambda _instance: {})
    instance = emulators.Instance('mumu', 0, '验收模拟器', address, True)
    monkeypatch.setattr(emulators, 'match_address', lambda *_args, **_kw: (adapter, instance))
    monkeypatch.setattr(Toolkit, 'find_adb_devices', lambda: [])
    monkeypatch.setattr(doctor, 'which', lambda _configured: 'fake-adb')
    monkeypatch.setattr(adb, 'adb', lambda *_a, **_kw: 'device')
    monkeypatch.setattr(adb, 'check_and_repair_display', lambda *_a, **_kw: None)

    def adb_read(argv, **_):
        if argv[1:] == ['devices', '-l']:
            return SimpleNamespace(stdout=f'List of devices attached\n{address}\tdevice\n')
        return SimpleNamespace(stdout={('wm', 'size'): '1280x720', ('wm', 'density'): '240',
                                       ('dumpsys', 'input'): 'SurfaceOrientation: 1'}[tuple(argv[4:])])

    monkeypatch.setattr(adb, 'run_command', adb_read)
    with TestClient(create_app(service, owns_service=True)) as client:
        response = client.get('/api/devices/demo/diagnostics')
        assert response.is_success, response.text
        assert response.json()['rendering']['warning'] and response.json()['rendering']['incidents_24h'] == 2
        assert response.json()['graphics']['engine'] == 'Vulkan'
    assert doctor.doctor(address, config) == 0
    report = capsys.readouterr().out
    assert '模拟器图形 · 验收模拟器 · Vulkan · 帧率上限 60 FPS · 分配内存 6144 MiB' in report
    assert '[警告] 渲染稳定性 · 验收模拟器 · 近 24 小时黑屏或冻屏 2 次' in report
