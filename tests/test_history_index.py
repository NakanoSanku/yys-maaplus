"""Recoverable storage and writer concurrency for console execution history."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

import json
import pytest

from yys.console.history import initialize_history_index, scan_run_history
from yys.console.history_index import anomaly_counts, connection, put, queues, seed_runs, select
from yys.console.service import ConsoleService


def record_trace(workspace, name, *, finished=True):
    folder = workspace / '.maaplus/runs' / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'run.jsonl'
    event = 'task.done' if finished else 'task.started'
    with path.open('a', encoding='utf-8') as output:
        output.write(json.dumps({'ts': datetime.now(timezone.utc).isoformat(), 'task': 'mail',
                                 'event': event}) + '\n')
    return folder


@pytest.mark.parametrize('suffix', ['', '-wal'])
def test_console_quarantines_broken_index_and_rebuilds(tmp_path, suffix):
    record_trace(tmp_path, 'deadbeef')
    initialize_history_index(tmp_path)
    with connection(tmp_path) as db:
        put(db, 'queue', {'id': 'previous', 'task': 'mail'})
    path = tmp_path / f'.maaplus/console/history.db{suffix}'
    path.write_bytes(b'broken sqlite header')

    service = ConsoleService(tmp_path, start_scheduler=False)
    try:
        assert any(row['run_id'] == 'deadbeef' and row['outcome'] == 'done' for row in service.list_history())
        assert list(path.parent.glob(path.name + '.corrupt-*'))
        if suffix == '-wal':
            assert [row['id'] for row in queues(tmp_path)] == ['previous']
    finally:
        service.close()


def test_existing_directory_is_refreshed_after_trace_finishes(tmp_path):
    folder = record_trace(tmp_path, 'deadbeef', finished=False)
    assert scan_run_history(tmp_path)[0]['outcome'] == 'recorded'
    before = folder.parent.stat().st_mtime_ns
    record_trace(tmp_path, 'deadbeef')
    assert folder.parent.stat().st_mtime_ns == before
    assert scan_run_history(tmp_path)[0]['outcome'] == 'done'


def test_concurrent_initialization_indexing_reads_and_writes(tmp_path):
    root = record_trace(tmp_path, 'deadbeef').parent
    workers = 8
    starting = Barrier(workers)

    def describe(path):
        return {'id': 'run-' + path.name, 'run_id': path.name, 'outcome': 'done',
                'finished_at': datetime.now(timezone.utc).isoformat()}

    def exercise(index):
        starting.wait(timeout=10)
        for attempt in range(6):
            with connection(tmp_path) as db:
                seed_runs(db, root, describe)
                put(db, 'queue', {'id': f'queue-{index}-{attempt}', 'device_id': 'test'})
            with connection(tmp_path) as db:
                assert select(db, [], '', 10, 0)
            assert anomaly_counts(tmp_path, device='test', since=0)['classifications'] == {}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(exercise, range(workers)))
    assert len(queues(tmp_path)) == workers * 6
