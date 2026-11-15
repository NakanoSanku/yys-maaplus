import json
import os

from yys.console import history


def _write(path, events):
    path.write_text('\n'.join(json.dumps(e) for e in events) + '\n', encoding='utf-8')


def test_run_jsonl_parse_is_cached_until_the_file_changes(tmp_path, monkeypatch):
    run = tmp_path / 'run.jsonl'
    _write(run, [{'event': 'task.started', 'ts': '2026-11-15T09:00:00+08:00', 'task': 'awakening'}])
    calls = []
    real = history._parse_run_jsonl_uncached
    monkeypatch.setattr(history, '_parse_run_jsonl_uncached', lambda p: calls.append(p) or real(p))

    first = history._parse_run_jsonl(run)
    first['outcome'] = 'mutated by caller'
    first['counts']['completed'] = 99
    second = history._parse_run_jsonl(run)
    assert len(calls) == 1
    assert second['outcome'] != 'mutated by caller'
    assert second['counts'].get('completed') != 99

    _write(run, [{'event': 'task.started', 'ts': '2026-11-15T10:00:00+08:00', 'task': 'personal'},
                 {'event': 'task.finished', 'ts': '2026-11-15T10:05:00+08:00', 'task': 'personal'}])
    stat = run.stat()
    os.utime(run, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    third = history._parse_run_jsonl(run)
    assert len(calls) == 2
    assert third['started_at'].startswith('2026-11-15T10:00')
