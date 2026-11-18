import json
import os

import pytest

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


@pytest.mark.parametrize(('summary', 'has_evidence', 'has_sibling', 'expected'), [
    ({'task': '寄养', 'debug_paths': []}, False, False, []),
    ({'task': '寄养', 'debug_paths': ['missing.png']}, False, False, []),
    ({'task': '寄养'}, True, False, []),
    ({'task': '寄养'}, False, True, []),
    ({'task': '寄养'}, False, False, ['images/previous-frame.png']),
])
def test_run_images_are_only_used_by_a_lone_legacy_failure(tmp_path, summary, has_evidence, has_sibling, expected):
    (tmp_path / 'images').mkdir()
    (tmp_path / 'images/previous-frame.png').write_bytes(b'earlier task frame')
    report = tmp_path / 'failures/child'
    report.mkdir(parents=True)
    (report / 'summary.json').write_text(json.dumps(summary), encoding='utf-8')
    if has_evidence:
        (report / 'evidence.jsonl').write_text('', encoding='utf-8')
    if has_sibling:
        (tmp_path / 'failures/parent').mkdir()
    child, = history._collect_failures(tmp_path, report_dir=report)
    assert child['images'] == expected
