"""Property-based tests for Historical Bugs #11-#36, #46, #53-#57, and #65:
Console state durability, transactions, scheduling/DST/retries, plans, backup,
LAN auth, webhooks/quiet hours, feedback, cleanup, and history statistics.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import random
import struct
from urllib.parse import parse_qsl
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile
from zoneinfo import ZoneInfo

import pytest

from yys.console import backup, completions, history_stats, models, plans
from yys.console.auth import LanAuthManager, is_allowed_origin, is_loopback_client, resolve_bind_host
from yys.console.feedback import resolve_feedback_file, steps_from_trace
from yys.console.history import append_queue_history, load_queue_history
from yys.console.logs import EventBroadcaster, filter_log_entries
from yys.console.models import (
    MAX_SCHEDULE_RETRIES,
    MAX_SCHEDULE_RETRY_DELAY_MINUTES,
    QueueItem,
    ScheduleRule,
    atomic_write_text,
    read_json,
    write_json,
)
from yys.console.scheduler import MAX_MISSED_EVENTS, ScheduleManager, compute_next_run
from yys.console.service import ConsoleService
from yys.maintenance import CleanupPolicy, run_cleanup
from yys.notifications import PushConfig, QuietHours, TaskNotice, quiet_hours_suppress, render_webhook
from yys.paths import _comparison_path, within_project
from yys.persistence import device_state_root, initialize_device_state, migrate_legacy_state

from .pbt import (
    binary,
    booleans,
    datetimes_utc,
    dicts,
    floats,
    forall,
    integers,
    lists,
    one_of,
    run_state_machine,
    sampled_from,
    text,
)

TZ8 = timezone(timedelta(hours=8))


# ── Bugs #11 & #12: Arbitrary corrupt JSON / wrong root types / record isolation
@forall(
    examples=40,
    corrupt_bytes=one_of(
        binary(min_size=0, max_size=48),
        sampled_from((b'null', b'[]', b'123', b'"str"', b'{"devices": 123}', b'{"queues": [1]}', b'{"missed": [123]}')),
    ),
)
def test_pbt_bugs_11_12_corrupt_state_files_never_crash_console_boot(tmp_path, corrupt_bytes):
    """[Bugs #11, #12 / 5a435b7 + Counterexample #5] Any byte sequence in state files never prevents ConsoleService boot."""
    ws = tmp_path / f'ws_{abs(hash(corrupt_bytes)) % 100000}'
    state = ws / '.maaplus/console'
    state.mkdir(parents=True, exist_ok=True)
    for fname in ('devices.json', 'queues.json', 'schedules.json'):
        (state / fname).write_bytes(corrupt_bytes)
    svc = ConsoleService(ws, start_scheduler=False, discovery_runner=lambda *a, **k: None)
    try:
        assert isinstance(svc.list_devices(), list)
        assert isinstance(svc.list_schedules()['rules'], list)
    finally:
        svc.close()


# ── Bugs #13, #17, #18, #23, #31, #36: Stateful ConsoleService Machine ────────
def test_pbt_bugs_13_17_18_23_31_36_console_service_state_machine(tmp_path):
    """[Bugs #13, #17, #18, #23, #31, #36] Randomized queue/plan/device/rollback/stale-update state machine."""
    trial_counter = [0]

    class Machine:
        def __init__(self):
            trial_counter[0] += 1
            self.ws = tmp_path / f'sm_{trial_counter[0]}'
            self.svc = ConsoleService(self.ws, start_scheduler=False, discovery_runner=lambda *a, **k: None)
            self.svc.add_device({'id': 'd1', 'serial': 'fake1'})
            self.svc.add_device({'id': 'd2', 'serial': 'fake2'})
            self.orig_save = self.svc._save_queues_locked

        def close(self):
            self.svc.close()

    def gen_enqueue(m, rng):
        return {'dev': rng.choice(('d1', 'd2')), 'task': rng.choice(('solo', 'mail', 'awakening')), 'times': rng.randint(1, 5)}

    def act_enqueue(m, dev, task, times):
        if dev not in m.svc._devices:
            return
        snap = m.svc.enqueue(dev, task=task, times=None if task == 'mail' else times)
        # Bug #17: deep mutation of returned snapshot must not affect stored state!
        snap['options']['__mutated__'] = True
        assert '__mutated__' not in m.svc.get_queue(dev)[-1]['options']

    def gen_fault_edit(m, rng):
        return {'dev': rng.choice(('d1', 'd2')), 'op': rng.choice(('remove', 'clear', 'skip', 'reorder'))}

    def act_fault_edit(m, dev, op):
        """[Bug #13 / 981fc99] Injected save OSError rolls back memory 100% cleanly."""
        if dev not in m.svc._devices:
            return
        before_q = deepcopy(m.svc.get_queue(dev))
        before_plans = deepcopy(m.svc._plan_runs)
        if not before_q:
            return

        def boom():
            raise OSError('injected disk failure')

        m.svc._save_queues_locked = boom
        try:
            if op == 'remove':
                m.svc.remove_queue_item(dev, before_q[0]['id'])
            elif op == 'clear':
                m.svc.clear_queue(dev, only_finished=False)
            elif op == 'skip':
                m.svc.skip_device(dev)
            elif op == 'reorder' and len(before_q) >= 2:
                ids = [x['id'] for x in reversed(before_q)]
                m.svc.reorder_queue(dev, ids)
        except (OSError, ValueError):
            pass
        finally:
            m.svc._save_queues_locked = m.orig_save
        assert m.svc.get_queue(dev) == before_q
        assert m.svc._plan_runs == before_plans

    def gen_plan_skip(m, rng):
        return {'rounds': rng.randint(2, 3)}

    def act_plan_skip(m, rounds):
        """[Bug #31 / 5a435b7] Skipping all waiting items of a plan round advances the plan."""
        if 'd1' not in m.svc._devices:
            return
        preset = m.svc.save_preset(name='P', items=[{'task': 'mail'}], rounds=rounds)
        added = m.svc.apply_preset('d1', preset['id'])
        assert len(added) == 1
        gid = added[0]['group_id']
        # Skip every waiting task of round 1 -> must advance to round 2!
        while any(it['group_id'] == gid and it['round'] == 1 and it['status'] == 'pending' for it in m.svc.get_queue('d1')):
            pending_idx = [it['id'] for it in m.svc.get_queue('d1') if it['status'] == 'pending']
            if not pending_idx:
                break
            m.svc.skip_device('d1')
        assert any(it['group_id'] == gid and it['round'] == 2 for it in m.svc.get_queue('d1'))

    def gen_stale_update(m, rng):
        return {'dev': 'd1'}

    def act_stale_update(m, dev):
        """[Bug #18] Late worker updates with wrong attempt_id never rewind finished items."""
        q = m.svc.get_queue(dev)
        if not q:
            return
        item_dict = q[0]
        stale = QueueItem(id=item_dict['id'], task=item_dict['task'], status='running', attempt_id='stale-attempt-id')
        before = deepcopy(m.svc.get_queue(dev))
        m.svc._handle_item_updated(dev, stale)
        assert m.svc.get_queue(dev) == before

    def inv_referential_integrity(m):
        for gid, run in m.svc._plan_runs.items():
            assert run['device_id'] in m.svc._devices
            assert plans.is_valid_run(run)
        for rule in m.svc.list_schedules()['rules']:
            assert rule['device_id'] in m.svc._devices

    run_state_machine(
        Machine,
        [
            ('enqueue', gen_enqueue, act_enqueue),
            ('fault_edit', gen_fault_edit, act_fault_edit),
            ('plan_skip', gen_plan_skip, act_plan_skip),
            ('stale_update', gen_stale_update, act_stale_update),
        ],
        [inv_referential_integrity],
        trials=12,
        steps=14,
    )


# ── Bug #14: Windows transient PermissionError(5/32) retry & zero leftover .tmp
@forall(examples=25, transient_errors=integers(0, 3), winerror=sampled_from((5, 32)))
def test_pbt_bug_14_atomic_write_survives_transient_windows_locks(tmp_path, monkeypatch, transient_errors, winerror):
    """[Bug #14 / a12c7c1] Up to 3 transient WinError 5/32 locks succeed cleanly with zero leftover .tmp files."""
    import os
    target = tmp_path / f't_{transient_errors}_{winerror}.txt'
    real_replace = os.replace
    remaining = [transient_errors]

    def flaky_replace(src, dst):
        if remaining[0] > 0:
            remaining[0] -= 1
            err = PermissionError('locked')
            err.winerror = winerror
            raise err
        return real_replace(src, dst)

    monkeypatch.setattr(os, 'replace', flaky_replace)
    from yys import atomic_io
    monkeypatch.setattr(atomic_io, 'sleep', lambda _d: None)
    atomic_write_text(target, 'ok\n')
    assert target.read_bytes() == b'ok\n'
    assert not list(tmp_path.glob('*.tmp'))


# ── Bug #15: Windows \\?\ and \\?\UNC\ prefix-invariant path containment ──────
@forall(
    examples=50,
    sub=lists(sampled_from(('a', 'b', 'state', 'dev_1')), min_size=1, max_size=4),
    root_prefix=sampled_from(('', '\\\\?\\')),
    child_prefix=sampled_from(('', '\\\\?\\')),
)
def test_pbt_bug_15_comparison_path_and_within_project_prefix_invariant(tmp_path, sub, root_prefix, child_prefix):
    """[Bug #15 / 2096f8d] Extended Windows prefixes compare identically; escapes are always rejected."""
    r = PureWindowsPath(f'{root_prefix}C:\\workspace\\proj')
    c = PureWindowsPath(f'{child_prefix}C:\\workspace\\proj\\' + '\\'.join(sub))
    assert _comparison_path(c).is_relative_to(_comparison_path(r))
    sibling = PureWindowsPath(f'{child_prefix}C:\\workspace\\proj-other\\x')
    assert not _comparison_path(sibling).is_relative_to(_comparison_path(r))
    with pytest.raises(ValueError):
        within_project(tmp_path / '..' / 'outside.json', tmp_path)


# ── Bug #16: Device state isolation & exclusive resumable legacy migration ────
@forall(
    examples=25,
    id_a=text(alphabet='abcdef0123456789:-', min_size=1, max_size=16),
    id_b=text(alphabet='abcdef0123456789:-', min_size=1, max_size=16),
)
def test_pbt_bug_16_device_state_isolation_and_migration(tmp_path, id_a, id_b):
    """[Bug #16 / 2096f8d] Distinct identities get disjoint state roots; partial migration blocks until resumed."""
    ws = tmp_path / f'm_{abs(hash((id_a, id_b))) % 100000}'
    ra = device_state_root(ws, id_a)
    rb = device_state_root(ws, id_b)
    assert (ra == rb) == (id_a == id_b)
    if id_a == id_b:
        return
    legacy_dir = ws / '.maaplus/state'
    legacy_dir.mkdir(parents=True, exist_ok=True)
    (legacy_dir / 'foster.json').write_text(json.dumps({'next_due': 100}), encoding='utf-8')
    # Simulate crashed partial migration
    (legacy_dir / 'legacy_owner.json').write_text(json.dumps({'device': ra.name, 'complete': False}), encoding='utf-8')
    with pytest.raises(RuntimeError):
        initialize_device_state(ws, id_a)
    with pytest.raises(ValueError):
        migrate_legacy_state(ws, id_b)
    # Resuming for owner completes idempotently
    assert migrate_legacy_state(ws, id_a) == ra
    assert migrate_legacy_state(ws, id_a) == ra
    assert initialize_device_state(ws, id_a) == ra


# ── Bug #19 & #21: Concurrent history appends + cache equivalence ─────────────
@forall(examples=15, count=integers(2, 12))
def test_pbt_bugs_19_21_concurrent_history_and_cache_equivalence(tmp_path, count):
    """[Bugs #19, #21 / 2096f8d, a3a7557] Concurrent appends lose 0 records; cache never aliases or drifts."""
    ws = tmp_path / f'h_{count}'
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [
            pool.submit(append_queue_history, ws, {'id': f'rec-{i}', 'task': 'solo', 'status': 'done'})
            for i in range(count)
        ]
        for f in futs:
            f.result()
    rows = load_queue_history(ws)
    assert {r['id'] for r in rows} == {f'rec-{i}' for i in range(count)}
    # Mutating returned rows must never pollute cache!
    rows[0]['task'] = '__mutated__'
    assert load_queue_history(ws)[0]['task'] == 'solo'


# ── Bug #20: load_completion sanitizes corrupt fields & never overwrites ──────
@forall(
    examples=50,
    bad_task_name=one_of(sampled_from((None, '', 123)), text(min_size=1, max_size=10)),
    result_status=sampled_from(('completed', 'skipped', 'not ported')),
)
def test_pbt_bug_20_load_completion_preserves_sanitized_fields(bad_task_name, result_status):
    """[Bug #20 + Counterexample #7] load_completion never lets raw entry overwrite normalized QueueItem fields."""
    raw = {
        'entry': {
            'id': 'q1-a1', 'task': 'solo', 'task_name': bad_task_name,
            'status': 'done', 'result': {'status': result_status},
            'device_id': None, 'device_name': None, 'finished_at': '2026-12-01T10:00:00+08:00',
        },
        'history_pending': True,
        'destination': 'dest',
    }
    loaded = completions.load_completion(raw)
    assert loaded is not None
    entry = loaded['entry']
    assert isinstance(entry['task_name'], str) and entry['task_name']
    assert isinstance(entry['device_id'], str)
    assert isinstance(entry['device_name'], str)
    if result_status in ('skipped', 'not ported'):
        assert entry['status'] == 'skipped'
        assert completions.completion_notice(entry) is None
    else:
        notice = completions.completion_notice(entry)
        assert notice is not None
        title, body = notice.message()
        assert isinstance(title, str) and isinstance(body, str)


# ── Bug #22 & #23: delete_device cascades cleanly to schedules & plans ────────
@forall(examples=20, num_rules=integers(1, 5))
def test_pbt_bugs_22_23_delete_device_removes_all_schedules_and_plans(tmp_path, num_rules):
    """[Bugs #22, #23 / 5a435b7] Deleting a device leaves 0 orphaned schedules/plans while keeping sibling devices."""
    svc = ConsoleService(tmp_path / f'del_{uuid4().hex[:8]}', start_scheduler=False, discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id': 'd1', 'serial': 's1'})
        svc.add_device({'id': 'd2', 'serial': 's2'})
        for i in range(num_rules):
            svc.upsert_schedule({'id': f'r1_{i}', 'name': f'R1_{i}', 'device_id': 'd1',
                                 'kind': 'interval', 'interval_minutes': 60, 'target_type': 'task', 'target_key': 'solo'})
        svc.upsert_schedule({'id': 'r2', 'name': 'R2', 'device_id': 'd2',
                             'kind': 'interval', 'interval_minutes': 60, 'target_type': 'task', 'target_key': 'solo'})
        svc.delete_device('d1')
        assert all(r['device_id'] != 'd1' for r in svc.list_schedules()['rules'])
        assert [r['id'] for r in svc.list_schedules()['rules']] == ['r2']
        assert all(run['device_id'] != 'd1' for run in svc._plan_runs.values())
    finally:
        svc.close()


# ── Bug #24: Backup export hygiene + ZIP-bomb manifest rejection ──────────────
@forall(examples=20, secret_tok=text(alphabet='abcdefghij0123456789', min_size=8, max_size=20))
def test_pbt_bug_24_backup_redacts_secrets_and_blocks_manifest_zip_bomb(tmp_path, secret_tok):
    """[Bug #24 / ddf8d6f + Counterexample #1] Export redacts secrets; forged manifest zip-bomb is rejected."""
    push = PushConfig(enabled=True, provider='pushplus', token=secret_tok)
    files = backup.make_export(tmp_path, devices={}, presets={}, schedules={}, ui={}, push=push, include_secrets=False)
    for data in files.values():
        assert secret_tok.encode('utf-8') not in data
    blob, _ = backup.pack_export(files, include_secrets=False)
    parsed = backup.read_archive(blob)
    assert parsed.secrets_included is False

    # Forge a zip whose manifest.json claims file_size=20 while expanding to > 20 bytes (zip bomb bypass!).
    buf = BytesIO()
    payload = b'{"format_version":1,"exported_at":"2026-12-01","secrets_included":false,"files":{}}' + b' ' * 4096
    with ZipFile(buf, 'w', compression=ZIP_DEFLATED) as zf:
        zf.writestr(backup.MANIFEST, payload)
    raw = bytearray(buf.getvalue())
    # Patch uncompressed size in central directory + local header to lie (20 bytes instead of len(payload))
    real_len = struct.pack('<I', len(payload))
    fake_len = struct.pack('<I', 20)
    assert real_len in raw
    patched = bytes(raw).replace(real_len, fake_len)
    with pytest.raises(ValueError):
        backup.read_archive(patched)


# ── Bugs #25, #26, #27, #28: Schedule durable handoff, _deliver isolation, cap
@forall(examples=25, extra_misses=integers(205, 240))
def test_pbt_bugs_25_28_schedule_handoff_isolation_and_missed_cap(tmp_path, extra_misses):
    """[Bugs #25-#28 + Counterexample #8] _deliver OSError never strands remaining rules; missed capped <= 200."""
    now = [datetime(2026, 6, 1, 10, 0, tzinfo=TZ8)]
    ws = tmp_path / f'sch_{uuid4().hex[:8]}'
    svc = ConsoleService(ws, clock=lambda: now[0], start_scheduler=False, discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id': 'd1', 'serial': 's1'})
        svc.upsert_schedule({'id': 'r1', 'name': 'R1', 'device_id': 'd1', 'kind': 'interval',
                             'interval_minutes': 30, 'target_type': 'task', 'target_key': 'solo', 'auto_start': False})
        svc.upsert_schedule({'id': 'r2', 'name': 'R2', 'device_id': 'd1', 'kind': 'interval',
                             'interval_minutes': 30, 'target_type': 'task', 'target_key': 'mail', 'auto_start': False})
        # Inject transient OSError on the second _save_locked (inside _deliver of r1)
        orig_save = svc.scheduler._save_locked
        calls = [0]

        def flaky_save():
            calls[0] += 1
            if calls[0] == 2:
                raise OSError('transient lock during r1 deliver')
            return orig_save()

        svc.scheduler._save_locked = flaky_save
        now[0] += timedelta(minutes=35)
        fired = svc.scheduler.tick()
        assert set(fired) == {'r1', 'r2'}
        assert {it['task'] for it in svc.get_queue('d1')} == {'solo', 'mail'}
        # Missed notices cap invariant <= 200
        svc.scheduler._save_locked = orig_save
        with svc.scheduler._lock:
            svc.scheduler._missed_events = [{'kind': 'schedule', 'idx': i} for i in range(extra_misses)]
            svc.scheduler._save_locked()
        assert len(svc.list_schedules()['missed']) == MAX_MISSED_EVENTS
    finally:
        svc.close()


# ── Bugs #29 & #30: Strict weekday domain & DST-safe monotonic compute_next_run
@forall(
    examples=80,
    dt_utc=datetimes_utc(2025, 2027),
    hour=integers(0, 23),
    minute=integers(0, 59),
    weekdays=lists(integers(0, 6), min_size=1, max_size=7, unique=True),
    tz_name=sampled_from(('UTC', 'Asia/Shanghai', 'America/New_York', 'Europe/London')),
)
def test_pbt_bugs_29_30_compute_next_run_strict_monotonic_and_dst_safe(dt_utc, hour, minute, weekdays, tz_name):
    """[Bugs #29, #30 / 2f1ffe2] compute_next_run is strictly > after, respects weekdays, and round-trips through UTC."""
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = TZ8
    after = dt_utc.astimezone(tz)
    rule = ScheduleRule(
        id='r', name='r', device_id='d1', kind='daily',
        time_hhmm=f'{hour:02d}:{minute:02d}', weekdays=weekdays,
        target_type='task', target_key='solo', enabled=True,
    )
    nxt = compute_next_run(rule, after, tz=tz)
    assert nxt is not None
    assert nxt.astimezone(timezone.utc) > after.astimezone(timezone.utc)
    assert nxt.weekday() in weekdays
    # DST roundtrip validity (never a non-existent spring-forward time)
    assert nxt.astimezone(timezone.utc).astimezone(tz) == nxt


# ── Bugs #32, #33, #34, #35: Retry backoff bounds, exclusivity & guild deferral
@forall(
    examples=60,
    initial=integers(1, MAX_SCHEDULE_RETRY_DELAY_MINUTES),
    used=integers(0, MAX_SCHEDULE_RETRIES),
    status=sampled_from(('pending', 'running', 'done', 'failed', 'cancelled', 'skipped')),
    error=sampled_from(('', 'timeout', 'stopped by user', 'skipped by user')),
    manual_hold=booleans(),
    has_sched=booleans(),
)
def test_pbt_bugs_32_35_retry_delay_and_eligibility_invariants(
    initial, used, status, error, manual_hold, has_sched,
):
    """[Bugs #32-#35 / 1401c1a] Retry backoff is monotonic & <= 120m; eligibility strictly excludes non-failures."""
    delay = completions.retry_delay_minutes(initial, used)
    assert initial <= delay <= MAX_SCHEDULE_RETRY_DELAY_MINUTES
    assert delay == min(MAX_SCHEDULE_RETRY_DELAY_MINUTES, initial * (2 ** used))
    if used < MAX_SCHEDULE_RETRIES:
        assert delay <= completions.retry_delay_minutes(initial, used + 1)

    item = QueueItem(
        id='q1', task='solo', status=status, error=error,
        schedule_id='s1' if has_sched else '',
        result={'details': {'manual_input_required': True}} if manual_hold else None,
    )
    eligible = completions.can_retry_schedule_failure(item)
    expected = bool(has_sched and status == 'failed' and not manual_hold and error not in ('stopped by user', 'skipped by user'))
    assert eligible is expected


# ── Bug #46: EventBroadcaster bounded ingress & single-callback coalescing ────
@forall(examples=20, burst=integers(1, 3000))
def test_pbt_bug_46_broadcaster_bounded_and_single_callback(burst):
    """[Bug #46 / 2f1ffe2] Publishing N events schedules <= 1 loop callback and caps pending <= 2000."""
    callbacks = []

    class FakeLoop:
        def is_closed(self):
            return False

        def call_soon_threadsafe(self, fn):
            callbacks.append(fn)

    b = EventBroadcaster()
    b.attach_loop(FakeLoop())  # type: ignore[arg-type]
    with b._lock:
        b._clients['c1'] = (None, None, False)  # type: ignore[assignment]
    for i in range(burst):
        b.publish({'type': 'log', 'seq': i})
    assert len(callbacks) == 1
    assert len(b._pending) <= 2000
    assert b._overflowed == (burst > 2000)


# ── Bug #53: LAN Auth zero-trust boundaries over fuzzed inputs ────────────────
@forall(
    examples=80,
    bad_origin=one_of(
        sampled_from((
            'javascript://localhost/evil', 'javascript://127.0.0.1:8765',
            'http://127.0.0.1:99999', 'http://localhost/path', 'http://localhost?q=1',
            'http://localhost#frag', 'http://user:pass@localhost:8765',
            'http://evil.com', 'null', 'ftp://localhost',
        )),
        text(alphabet='abc:/?# @0123456789\r\n', min_size=1, max_size=28),
    ),
    lan=booleans(),
)
def test_pbt_bug_53_origin_and_auth_boundaries(bad_origin, lan):
    """[Bug #53 + Counterexample #8] Malformed/non-http(s)/path/port-invalid origins are rejected in ALL modes."""
    allowed = is_allowed_origin(bad_origin, host_header='192.168.1.10:8765', lan=lan)
    if allowed:
        assert bad_origin.startswith(('http://', 'https://'))
        assert not any(c.isspace() for c in bad_origin)
        assert '?' not in bad_origin and '#' not in bad_origin
    assert is_loopback_client('127.0.0.1') is True
    assert is_loopback_client('::ffff:127.0.0.1') is True
    assert is_loopback_client('192.168.1.10') is False
    with pytest.raises(ValueError):
        resolve_bind_host('8.8.8.8', lan=True)


@forall(
    examples=30,
    token=text(min_size=0, max_size=30),
    client_ip=sampled_from(('192.168.1.5', '10.0.0.2', '172.16.0.9', '')),
)
def test_pbt_bug_53_lan_auth_unicode_safe_and_bounded(token, client_ip):
    """[Bug #53 / 2f1ffe2] LanAuthManager handles arbitrary Unicode tokens without raising and never accepts wrong tokens."""
    mgr = LanAuthManager(lan=True, pairing_token='real-secret-token')
    res = mgr.attempt_pair(token, client_ip)
    assert res.ok == (token == 'real-secret-token')
    assert mgr.session_count() <= 256


# ── Bug #54: Feedback bundle path safety & trace byte-cap ─────────────────────
@forall(
    examples=40,
    bad_name=one_of(
        sampled_from(('../x.zip', 'feedback.zip.part', 'a/b.zip', 'feedback.txt', '')),
        text(alphabet='abc./\\-_0123456789', min_size=0, max_size=24),
    ),
)
def test_pbt_bug_54_feedback_file_resolution_and_trace_cap(tmp_path, bad_name):
    """[Bug #54 / f9b4cd3, bb13d8c] resolve_feedback_file rejects traversal/.part; steps_from_trace obeys max_bytes."""
    with pytest.raises((KeyError, ValueError)):
        resolve_feedback_file(tmp_path, bad_name)
    trace = tmp_path / 'run.jsonl'
    lines = [json.dumps({'timestamp': f'2026-12-01T10:00:{i:02d}+08:00', 'event': 'logic.step',
                         'key_log': True, 'message': f'msg-{i}-' + 'x' * 40})
             for i in range(40)]
    trace.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    out = steps_from_trace(trace, max_bytes=512)
    assert len(out.encode('utf-8')) <= 512
    assert 'msg-39-' in out


# ── Bug #55: Webhook secret non-interference, template round-trip & quiet hours
@forall(
    examples=60,
    title=text(min_size=0, max_size=20),
    content=one_of(
        text(min_size=0, max_size=25),
        sampled_from(('{title}', '{content}', '"quote" \\slash\nline', 'a=1&b=2+3')),
    ),
    start_h=integers(0, 23),
    start_m=integers(0, 59),
    end_h=integers(0, 23),
    end_m=integers(0, 59),
    cur_h=integers(0, 23),
    cur_m=integers(0, 59),
    status=sampled_from(('done', 'failed', 'skipped')),
)
def test_pbt_bug_55_webhook_templates_secrets_and_quiet_hours(
    title, content, start_h, start_m, end_h, end_m, cur_h, cur_m, status,
):
    """[Bug #55 / 93272b9] JSON/form webhooks round-trip arbitrary Unicode; secrets never leak; quiet hours wrap cleanly."""
    secret = 'SuperSecretToken987'
    cfg_json = PushConfig(
        enabled=True, provider='webhook', url=f'https://hooks.example.com/hook?key={secret}',
        headers={'Authorization': f'Bearer {secret}'},
    )
    assert secret not in repr(cfg_json)
    assert secret not in json.dumps(cfg_json.public_view())

    vals = {'title': title, 'content': content, 'status': status, 'task': 'solo', 'device': 'd1', 'time': '2026-12-01'}
    rendered_json = json.loads(render_webhook(cfg_json, vals))
    assert rendered_json['title'] == title
    assert rendered_json['content'] == content

    cfg_form = PushConfig(
        enabled=True, provider='webhook', url='https://hooks.example.com/form',
        content_type='application/x-www-form-urlencoded', body_template='t={title}&c={content}',
    )
    parsed_form = dict(parse_qsl(render_webhook(cfg_form, vals), keep_blank_values=True))
    assert parsed_form['t'] == title
    assert parsed_form['c'] == content

    start, end = f'{start_h:02d}:{start_m:02d}', f'{end_h:02d}:{end_m:02d}'
    if start == end:
        with pytest.raises(ValueError, match='起止时间不能相同'):
            QuietHours(enabled=True, start=start, end=end)
        return
    qh = QuietHours(enabled=True, start=start, end=end)
    dt = datetime(2026, 12, 1, cur_h, cur_m, tzinfo=TZ8)
    suppressed = quiet_hours_suppress(qh, status, dt)
    if status != 'done':
        assert suppressed is False
    else:
        s_min, e_min, c_min = start_h * 60 + start_m, end_h * 60 + end_m, cur_h * 60 + cur_m
        expected = (s_min <= c_min < e_min) if s_min < e_min else (c_min >= s_min or c_min < e_min)
        assert suppressed is expected


# ── Bugs #56 & #57: CleanupPolicy NaN/Inf rejection & dry_run purity ──────────
@forall(
    examples=35,
    bad_val=one_of(floats(-10, -0.01), sampled_from((float('nan'), float('inf'), float('-inf'), True, False, '3'))),
    field_name=sampled_from(('images_days', 'run_days', 'runs_max_bytes', 'native_keep', 'native_days', 'protect_hours')),
)
def test_pbt_bugs_56_57_cleanup_policy_rejects_invalid_and_dry_run_is_pure(tmp_path, bad_val, field_name):
    """[Bugs #56, #57 + Counterexample] CleanupPolicy rejects NaN/Inf/neg/bool; dry_run mutates 0 files."""
    with pytest.raises(ValueError):
        CleanupPolicy.from_dict({field_name: bad_val})
    maaplus = tmp_path / f'c_{field_name}'
    run_dir = maaplus / 'runs' / ('a' * 32)
    (run_dir / 'images').mkdir(parents=True, exist_ok=True)
    img = run_dir / 'images' / 'x.png'
    img.write_bytes(b'123456')
    res = run_cleanup(maaplus, CleanupPolicy(images_days=0, run_days=0, protect_hours=1), dry_run=True, now=2_000_000_000)
    assert img.is_file()
    assert res.dry_run is True


# ── Bug #65: History stats total defensive aggregation & conservation laws ────
@forall(
    examples=50,
    days=sampled_from((1, 7, 30)),
    records=lists(
        one_of(
            sampled_from((None, [], 'bad', 123)),
            dicts(
                sampled_from(('task', 'task_name', 'status', 'started_at', 'finished_at', 'completed', 'error', 'run_id')),
                one_of(
                    sampled_from(('solo', 'mail', 'done', 'failed', 'skipped', 'cancelled', 'pending', True, None, '')),
                    sampled_from(('2026-12-06T10:00:00+08:00', '2026-12-06T10:01:00+08:00', '2026-12-06', 'bad-ts')),
                    integers(-5, 10),
                ),
                min_size=0,
                max_size=6,
            ),
        ),
        min_size=0,
        max_size=15,
    ),
)
def test_pbt_bug_65_history_stats_conservation_and_defensiveness(days, records):
    """[Bug #65 / a3a7557 + Counterexample #9] Dirty records never crash; conservation & bounds always hold."""
    now = datetime(2026, 12, 7, 16, 0, tzinfo=TZ8)
    out = history_stats.aggregate_history_stats(records, days=days, now=now, to_local=lambda d: d.astimezone(TZ8))
    ov = out['overview']
    assert ov['runs'] == ov['done'] + ov['failed'] + ov['skipped'] + ov['cancelled']
    assert ov['runs'] == sum(d['runs'] for d in out['daily'])
    assert len(out['daily']) == days
    assert len(out['failures']) <= 10
    if ov['runs'] > 0:
        assert 0.0 <= ov['success_rate'] <= 1.0
    else:
        assert ov['success_rate'] is None
    assert ov['duration_seconds'] >= 0.0
    # bool days rejected!
    with pytest.raises(ValueError):
        history_stats.aggregate_history_stats([], days=True, now=now, to_local=lambda d: d.astimezone(TZ8))
    # Case-insensitive run_id stripping
    assert history_stats._normalize_reason('Run_ID custom-id-1 failed', 'custom-id-1') == 'failed'
