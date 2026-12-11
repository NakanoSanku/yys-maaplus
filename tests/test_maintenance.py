"""Automatic cleanup of `.maaplus` debug output."""
from __future__ import annotations

from datetime import datetime, timezone
import os
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from yys import cli
from yys.console.api import create_app
from yys.console.auth import LanAuthManager
from yys.console.cleanup import CleanupManager, FIRST_RUN_DELAY_SECONDS
from yys.console.models import write_json
from yys.console.service import ConsoleService
from yys.maintenance import GB, CleanupPolicy, run_cleanup


def test_cleanup_reaps_only_expired_unheld_leases_and_trims_history(tmp_path):
    from yys.console.history_index import connection, put, queues
    from yys.maintenance import _lease_lock

    leases = tmp_path / 'runtime' / 'leases'
    leases.mkdir(parents=True)
    stale = leases / 'device-old-aaaaaaaaaaaaaaaa.lock'
    active = leases / 'device-busy-bbbbbbbbbbbbbbbb.lock'
    for lease in (stale, active):
        lease.write_bytes(b'0')
        os.utime(lease, (NOW - 75 * 86400,) * 2)
    private = tmp_path / '.maaplus/configs/user.corrupt-keep'
    private.parent.mkdir(parents=True)
    private.write_bytes(b'keep')
    os.utime(private, (NOW - 75 * 86400,) * 2)
    with connection(tmp_path) as db:
        for key, timestamp in [('old', NOW - 60 * 86400), ('new', NOW - 3600)]:
            put(db, 'queue', {'id': key, 'finished_at': datetime.fromtimestamp(timestamp, timezone.utc).isoformat()})
    with _lease_lock(active) as held:
        assert held
        preview = run_cleanup(tmp_path / '.maaplus', now=NOW, lease_dir=leases, dry_run=True)
        assert stale.exists() and any('1 条过期执行历史' in action for action in preview.actions)
        result = run_cleanup(tmp_path / '.maaplus', now=NOW, lease_dir=leases)
        assert not result.errors and not stale.exists() and active.exists()
    assert private.exists() and [attempt['id'] for attempt in queues(tmp_path)] == ['new']

NOW = 2_000_000_000.0
DAY = 86400


def _touch_tree(path: Path, mtime: float) -> None:
    for root, dirs, files in os.walk(path):
        for name in files + dirs:
            os.utime(Path(root) / name, (mtime, mtime))
    os.utime(path, (mtime, mtime))


def _make_run(maaplus: Path, run_id: str, age_days: float, *, images: int = 1000,
              failures: bool = False) -> Path:
    run = maaplus / 'runs' / run_id
    (run / 'images').mkdir(parents=True)
    (run / 'images' / 'a.png').write_bytes(b'x' * images)
    (run / 'run.jsonl').write_text('{"event": "task.started"}\n', encoding='utf-8')
    (run / 'index.json').write_text('{}', encoding='utf-8')
    if failures:
        (run / 'failures' / 'r1' / 'images').mkdir(parents=True)
        (run / 'failures' / 'r1' / 'images' / 'f.png').write_bytes(b'f' * 10)
    _touch_tree(run, NOW - age_days * DAY)
    return run


def _rid(n: int) -> str:
    return f'{n:032x}'


def test_old_images_go_failures_and_traces_stay(tmp_path: Path) -> None:
    maaplus = tmp_path / '.maaplus'
    old = _make_run(maaplus, _rid(1), 5, failures=True)
    fresh = _make_run(maaplus, _rid(2), 1)
    result = run_cleanup(maaplus, CleanupPolicy(), now=NOW)
    assert not (old / 'images').exists()
    assert (old / 'run.jsonl').is_file() and (old / 'index.json').is_file()
    assert (old / 'failures' / 'r1' / 'images' / 'f.png').is_file()
    assert (fresh / 'images' / 'a.png').is_file()
    assert result.images_removed == 1 and result.runs_removed == 0
    assert result.freed_bytes == 1000


def test_very_old_runs_are_removed_entirely(tmp_path: Path) -> None:
    maaplus = tmp_path / '.maaplus'
    ancient = _make_run(maaplus, _rid(1), 40, failures=True)
    result = run_cleanup(maaplus, CleanupPolicy(), now=NOW)
    assert not ancient.exists()
    assert result.runs_removed == 1


def test_recent_runs_are_protected_even_over_the_cap(tmp_path: Path) -> None:
    maaplus = tmp_path / '.maaplus'
    running = _make_run(maaplus, _rid(1), 0.01, images=5000)  # written minutes ago
    policy = CleanupPolicy(runs_max_bytes=10)
    result = run_cleanup(maaplus, policy, now=NOW)
    assert (running / 'images' / 'a.png').is_file()
    assert result.freed_bytes == 0


def test_size_cap_strips_images_oldest_first_before_deleting_runs(tmp_path: Path) -> None:
    maaplus = tmp_path / '.maaplus'
    older = _make_run(maaplus, _rid(1), 2, images=4000)
    newer = _make_run(maaplus, _rid(2), 1, images=4000)
    small = (newer / 'run.jsonl').stat().st_size + (newer / 'index.json').stat().st_size
    policy = CleanupPolicy(runs_max_bytes=4000 + 2 * small + 10)
    result = run_cleanup(maaplus, policy, now=NOW)
    assert not (older / 'images').exists()
    assert (newer / 'images' / 'a.png').is_file()
    assert older.exists() and result.runs_removed == 0

    policy = CleanupPolicy(runs_max_bytes=small + 5)
    result = run_cleanup(maaplus, policy, now=NOW)
    assert not older.exists()
    assert newer.exists() and not (newer / 'images').exists()


def test_dry_run_deletes_nothing_and_unknown_paths_are_ignored(tmp_path: Path) -> None:
    maaplus = tmp_path / '.maaplus'
    run = _make_run(maaplus, _rid(1), 40)
    stray = maaplus / 'runs' / 'not-a-run-id'
    stray.mkdir()
    _touch_tree(stray, NOW - 100 * DAY)
    captures = maaplus / 'captures' / 'scene'
    captures.mkdir(parents=True)
    (captures / 'c.png').write_bytes(b'c')
    _touch_tree(captures, NOW - 100 * DAY)

    result = run_cleanup(maaplus, CleanupPolicy(), now=NOW, dry_run=True)
    assert run.exists() and result.runs_removed == 1 and result.freed_bytes > 0
    run_cleanup(maaplus, CleanupPolicy(), now=NOW)
    assert stray.exists() and not (captures / 'c.png').exists()


def test_native_rotated_logs_keep_newest_and_never_the_live_log(tmp_path: Path) -> None:
    debug = tmp_path / '.maaplus' / 'native' / 'debug'
    debug.mkdir(parents=True)
    live = debug / 'maafw.log'
    live.write_bytes(b'live')
    os.utime(live, (NOW - 30 * DAY, NOW - 30 * DAY))
    for i in range(15):
        log = debug / f'maafw.bak.2026.11.{i:02d}.log'
        log.write_bytes(b'l' * 100)
        os.utime(log, (NOW - (1 + i * 0.1) * DAY,) * 2)
    result = run_cleanup(tmp_path / '.maaplus', CleanupPolicy(native_keep=10), now=NOW)
    remaining = sorted(p.name for p in debug.iterdir())
    assert 'maafw.log' in remaining
    assert len([n for n in remaining if n.startswith('maafw.bak.')]) == 10
    assert 'maafw.bak.2026.11.00.log' in remaining  # newest kept
    assert result.logs_removed == 5


def test_policy_validation() -> None:
    with pytest.raises(ValueError):
        CleanupPolicy.from_dict({'images_days': -1})
    with pytest.raises(ValueError):
        CleanupPolicy.from_dict({'protect_hours': 0})
    with pytest.raises(ValueError):
        CleanupPolicy.from_dict({'run_days': 'soon'})
    assert CleanupPolicy.from_dict({'runs_max_bytes': 5 * GB}).runs_max_bytes == 5 * GB


def _service(tmp_path: Path) -> ConsoleService:
    (tmp_path / 'config.example.toml').write_text('[device]\nserial = "127.0.0.1:16384"\n', encoding='utf-8')
    return ConsoleService(tmp_path, start_scheduler=False)


def test_background_cleanup_uses_the_recorded_interval_after_restart(tmp_path, monkeypatch):
    last_finished = NOW - 3 * 3600
    countdown_start = NOW
    waited = []
    completed = []
    clock = [countdown_start]
    maaplus = tmp_path / '.maaplus'
    old = _make_run(maaplus, _rid(1), 5)
    write_json(maaplus / 'console/cleanup.json', {
        'last_result': {'dry_run': False, 'finished_at': datetime.fromtimestamp(last_finished, timezone.utc).isoformat()},
    })
    manager = CleanupManager(tmp_path, clock=lambda: clock[0], on_finished=completed.append)

    def wait(delay):
        waited.append(delay)
        if len(waited) <= 2:
            assert (old / 'images').is_dir()
        clock[0] += delay
        return len(waited) == 3

    monkeypatch.setattr(manager._stop, 'wait', wait)
    manager._loop()

    assert waited == [FIRST_RUN_DELAY_SECONDS, last_finished + DAY - countdown_start - FIRST_RUN_DELAY_SECONDS, DAY]
    assert len(completed) == 1 and completed[0]['images_removed'] == 1
    assert not (old / 'images').exists()


def test_maintenance_api_status_save_run_and_admin_only(tmp_path: Path, monkeypatch) -> None:
    _make_run(tmp_path / '.maaplus', _rid(1), 5)
    dist = tmp_path / 'dist'
    dist.mkdir()
    (dist / 'index.html').write_text('<!doctype html>', encoding='utf-8')
    service = _service(tmp_path)
    events = []
    monkeypatch.setattr(service.broadcaster, 'publish', events.append)
    service.cleanup._clock = lambda: NOW
    auth = LanAuthManager(lan=True)
    app = create_app(service, dist_dir=dist, lan=True, lan_ips=['192.168.1.10'], port=8765, auth_manager=auth)
    try:
        with TestClient(app) as desktop:
            status = desktop.get('/api/maintenance').json()
            assert status['enabled'] is True and status['usage']['runs'] > 0
            assert desktop.put('/api/maintenance', json={'enabled': True, 'policy': {'images_days': -3}}).status_code == 400
            saved = desktop.put('/api/maintenance', json={'enabled': False, 'policy': {'images_days': 4}}).json()
            assert saved['enabled'] is False and saved['policy']['images_days'] == 4
            preview = desktop.post('/api/maintenance/run', json={'dry_run': True}).json()
            assert preview['dry_run'] and preview['images_removed'] == 1 and preview['actions']
            assert preview['actions'][0].endswith('(1000 B)')
            assert desktop.get('/api/maintenance').json()['last_result'] is None
            assert not events
            done = desktop.post('/api/maintenance/run', json={}).json()
            assert done['images_removed'] == 1
            assert desktop.get('/api/maintenance').json()['last_result']['images_removed'] == 1
            assert [event['type'] for event in events] == ['cleanup_finished']
            assert events[0]['result']['dry_run'] is False

        with TestClient(app, base_url='http://192.168.1.10:8765', client=('192.168.1.50', 50000)) as phone:
            pair = phone.post('/api/auth/pair', json={'token': auth.pairing_token},
                              headers={'Origin': 'http://192.168.1.10:8765'})
            assert pair.status_code == 200
            assert phone.get('/api/maintenance').status_code == 200
            assert phone.post('/api/maintenance/run', json={'dry_run': True}).status_code == 403
            assert phone.put('/api/maintenance', json={'enabled': True, 'policy': {}}).status_code == 403
    finally:
        service.close()


def test_clean_cli_dry_run_reports_and_keeps_files(tmp_path: Path, monkeypatch, capsys) -> None:
    import yys.bootstrap as bootstrap
    import time
    run = _make_run(tmp_path / '.maaplus', _rid(1), 5)
    _touch_tree(run, time.time() - 5 * DAY)  # the CLI uses the real clock
    monkeypatch.chdir(tmp_path)
    assert cli.main(['clean', '--dry-run']) == 0
    out = capsys.readouterr().out
    assert '[演练]' in out and '可以腾出' in out
    assert (run / 'images' / 'a.png').exists()
