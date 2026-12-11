import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import datetime, timedelta
from io import BytesIO
from threading import RLock
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from yys.persistence import Journal, device_state_root, journal_scope
from yys.settings import Settings
from yys.ui import skin_calibration as skin


def test_account_calibration_reuses_resources_and_follows_selected_account(tmp_path, monkeypatch):
    from yys.console.worker import DeviceWorker

    device = SimpleNamespace(accounts={'main': object(), 'alt': object()})
    cache = object()
    worker = SimpleNamespace(
        _screenshot_lock=RLock(),
        _lock=RLock(),
        _state='idle',
        _closed=False,
        _device=device,
        _require_idle_input_finished_locked=lambda: None,
        _resource_cache=cache,
        _workspace_dir=tmp_path,
        _identity_resolver=lambda _: 'real-device',
        _idle_captures=lambda _: nullcontext(lambda: b'pixels'),
    )
    monkeypatch.setattr(
        skin, 'calibrate', lambda capture, root, resource_loader: (capture(), root, resource_loader)
    )
    root = device_state_root(tmp_path, 'real-device')
    Journal('active_account', root).write({'id': 'alt'})
    assert DeviceWorker.calibrate_courtyard(worker) == (
        b'pixels',
        device_state_root(tmp_path, 'real-device', 'alt'),
        cache,
    )
    assert DeviceWorker.calibrate_courtyard(worker, 'main')[1] == device_state_root(
        tmp_path, 'real-device', 'main'
    )
    with pytest.raises(ValueError):
        DeviceWorker.calibrate_courtyard(worker, 'unknown')
    device.accounts.clear()
    assert DeviceWorker.calibrate_courtyard(worker)[1] == root


def test_profile_decode_is_cached_by_account_and_generation_and_shape_lock_expires(tmp_path, monkeypatch):
    template = np.arange(18 * 14 * 3, dtype=np.uint8).reshape(14, 18, 3)
    png = BytesIO()
    Image.fromarray(template).save(png, 'PNG')
    blob = base64.b64encode(png.getvalue()).decode()
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    box = (30, 40, 18, 14)
    frame[40:54, 30:48] = template[..., ::-1]
    Journal('skin_profile', tmp_path / 'a').write(
        {'labels': {'探索': {'box': list(box), 'png': blob, 'threshold': 0.99}}}
    )
    calls = []
    decode = skin._decode
    monkeypatch.setattr(skin, '_decode', lambda entry: (calls.append(entry), decode(entry))[1])
    clock = [10.0]
    monkeypatch.setattr(skin.time, 'monotonic', lambda: clock[0])
    with journal_scope(tmp_path / 'a'):
        assert skin._profile_box(frame, '探索') == box
        count = len(calls)
        assert skin._profile_box(frame, '探索') == box and len(calls) == count
    with journal_scope(tmp_path / 'b'):
        assert skin._profile_box(frame, '探索') is None
    monkeypatch.setattr(skin, 'battle_arrow', lambda _: box)
    clicks = []
    tick = SimpleNamespace(state={}, image=frame, click_area=lambda rect: clicks.append(rect) or True)
    assert not skin.click_battle_arrow(tick)
    tick.image = frame.copy()
    assert skin.click_battle_arrow(tick) and not skin.click_battle_arrow(tick)
    clock[0] += 6
    assert not skin.click_battle_arrow(tick)
    tick.image = frame.copy()
    assert skin.click_battle_arrow(tick) and clicks == [box, box]


def test_telemetry_skips_battles_deduplicates_sources_and_serializes_game_day(tmp_path, monkeypatch):
    from yys import telemetry

    handled = []
    tick = SimpleNamespace(
        state={'battle': SimpleNamespace(phase='BATTLE')},
        match=lambda marker: handled.append(marker),
        runtime=None,
    )
    assert telemetry.sample(tick) == {} and not handled
    amount = object()
    first, second = object(), object()

    def match(marker):
        handled.append(marker)
        if marker is first:
            return True
        if marker is amount:
            return SimpleNamespace(texts=['12'], boxes=[(2, 3, 4, 5)])
        return False

    tick.state.clear()
    tick.match = match
    monkeypatch.setattr(
        telemetry, 'resource_fields', lambda: [('体力', first, amount), ('体力', second, amount)]
    )
    assert telemetry.sample(tick) == {'体力': (12, 1)} and second not in handled
    stamp = datetime(2026, 12, 9, 10, tzinfo=telemetry.CHINA)
    journal = Journal('daily_metrics', tmp_path)

    def record(n):
        telemetry.ResourceObserver.record(journal, {'体力': (n, 1)}, stamp + timedelta(seconds=n))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(record, reversed(range(20))))
    row = journal.read()['days']['2026-12-09']['体力']
    assert (row['first']['value'], row['last']['value']) == (0, 19)

    def result(task, completed, details):
        return {
            'task': task,
            'device_id': 'A',
            'run_id': 'run-' + task,
            'completed': completed,
            'finished_at': stamp.isoformat(),
            'result': {'details': details},
        }

    rows = [
        result('exploration', 3, {}),
        result('secret', 2, {}),
        result('six_paths_realms', 1, {}),
        result('event_tower', 4, {}),
    ]
    digest = telemetry.daily_digest(journal, [*rows, *rows], stamp, 'A')
    assert digest['exploration_chapters'] == 3 and digest['wins'] == 7 and digest['tasks']['secret'] == 1


def test_mutating_writable_source_changes_frame_and_preserves_previous_pixels():
    from yys.failure_images import _TaskFrames

    frames = _TaskFrames()
    pixels = np.zeros((6, 7, 3), dtype=np.uint8)
    old = frames.remember(pixels)
    pixels[2, 3] = 127
    new = frames.remember(pixels)
    assert new.digest != old.digest and not old.pixels.any() and new.pixels[2, 3, 0] == 127


def test_watcher_released_once_and_legacy_pillow_default_font_warms(monkeypatch):
    from yys import diagnostics, ocr_engine
    from yys.resource_pool import _WindowsChanges

    closed = []
    watch = object.__new__(_WindowsChanges)
    watch.handle, watch.api = 7, SimpleNamespace(FindCloseChangeNotification=closed.append)
    watch.close()
    watch.close()
    assert closed == [7]
    actual_default = ocr_engine.ImageFont.load_default

    def old_font(*, size=None):
        if size is not None:
            raise TypeError('unsupported')
        return actual_default()

    monkeypatch.setattr(ocr_engine.ImageFont, 'load_default', old_font)
    monkeypatch.setattr(
        diagnostics,
        'ImageController',
        lambda: SimpleNamespace(
            post_connection=lambda: SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True))
        ),
    )
    monkeypatch.setattr(ocr_engine, 'Tasker', lambda: SimpleNamespace(bind=lambda *a: True))
    matches = []
    monkeypatch.setattr(
        ocr_engine,
        'Runtime',
        lambda **kw: SimpleNamespace(
            match=lambda marker, frame: matches.append((frame.shape, int(frame.min()))) or True,
            stop=lambda: None,
        ),
    )
    ocr_engine._warm(object())
    assert len(matches) == 2 and all(shape == (48, 160, 3) and minimum < 15 for shape, minimum in matches)


def test_offline_doctor_checks_bad_model_config_disk_and_package_without_adb(tmp_path, monkeypatch, capsys):
    import json

    from yys import bootstrap, doctor

    model = tmp_path / 'model/ocr'
    model.mkdir(parents=True)
    (model / 'one.txt').write_bytes(b'wrong')
    (model / 'source.json').write_text(json.dumps({'files': {'one.txt': {'sha256': 'bad'}}}))
    monkeypatch.setattr(bootstrap, 'RESOURCE', tmp_path)
    monkeypatch.setattr(
        doctor, 'audit_assets', lambda _: SimpleNamespace(errors=[], locators=0, missing=[], warnings={})
    )
    monkeypatch.setattr(doctor, 'disk_usage', lambda _: SimpleNamespace(free=0))

    def unknown(package):
        raise doctor.PackageNotFoundError(package)

    monkeypatch.setattr(doctor, 'version', unknown)
    assert doctor.doctor(None, tmp_path / 'missing.toml') == 1
    result = capsys.readouterr().out
    for message in ('缺少安装元数据', '[失败] OCR SHA-256', '[失败] 配置', '磁盘剩余'):
        assert message in result


def test_replay_releases_png_handle_checks_geometry_and_accommodates_other_drives(tmp_path, monkeypatch):
    from yys import bundle_replay
    from yys.replay_device import load_frame

    photo = tmp_path / 'wrong.png'
    Image.new('RGB', (5, 7)).save(photo)
    with pytest.raises(ValueError, match='1280x720'):
        load_frame(photo)
    photo.unlink()
    source = tmp_path / 'source.zip'
    target = tmp_path / 'replay_test.py'
    monkeypatch.setattr(bundle_replay, 'compare', lambda _: [{'changes': []}])

    def other_mount(*args):
        raise ValueError('path is on another mount')

    monkeypatch.setattr(bundle_replay.os.path, 'relpath', other_mount)
    assert bundle_replay.run(source, target) == 0
    assert repr(source.resolve().as_posix()) in target.read_text('utf-8')


def test_smoke_rejects_unlisted_device_before_adb_and_calibration_rejects_resize(tmp_path, monkeypatch):
    from yys import bootstrap, smoke
    from yys.screen_calibration import original

    monkeypatch.setattr(
        bootstrap, 'resolve_device_identity', lambda *_: pytest.fail('unapproved device access')
    )
    with pytest.raises(ValueError, match='白名单'):
        smoke.run(Settings(), serial='not-allowed', output=tmp_path / 'report.json')
    with pytest.raises(ValueError, match='只接受原始'):
        data = BytesIO()
        Image.new('RGB', (640, 360)).save(data, 'PNG')
        original(data.getvalue())
    assert not (tmp_path / 'report.json').exists()


def test_latency_alarm_and_smaller_changes_have_separate_cutoffs():
    from tools.regression_harness import compare_latency

    prior = {'courtyard': {'p50_ms': 4.0, 'p95_ms': 10.0}}
    assert compare_latency([('courtyard', 5.9, 12.4, 80)], prior, 0.25) == []
    assert compare_latency([('courtyard', 6.1, 13.0, 80)], prior, 0.25) == [
        {'name': 'courtyard', 'quantile': 'p50_ms', 'previous_ms': 4.0, 'current_ms': 6.1},
        {'name': 'courtyard', 'quantile': 'p95_ms', 'previous_ms': 10.0, 'current_ms': 13.0},
    ]


@pytest.mark.parametrize('failure', ['native_exit', 'timeout'])
def test_screenshot_matrix_retires_workers_and_preserves_every_fixture(tmp_path, monkeypatch, failure):
    import json
    import subprocess
    from pathlib import Path

    from tools import regression_harness as harness

    monkeypatch.setattr(harness, 'FRAMES', tmp_path)
    records = [(tmp_path / f'{index}.png', {'scene': None}) for index in range(5)]
    attempts = []

    def inspect(command, *, timeout, **options):
        payload = json.loads(Path(command[-2]).read_text('utf-8'))
        filenames = [name for name, _ in payload['records']]
        assert payload['perturb'] and command[-3] == '_batch'
        assert options['env']['OPENCV_FOR_THREADS_NUM'] and 0 < timeout <= 360
        attempts.append(filenames)
        if filenames == ['2.png', '3.png']:
            if failure == 'timeout':
                raise subprocess.TimeoutExpired(command, timeout)
            return SimpleNamespace(returncode=11)
        Path(command[-1]).write_text(json.dumps(filenames))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(harness.subprocess, 'run', inspect)
    results = harness.bounded_batches(records, perturb=True, jobs=2, batch_size=2, progress=False, reports=tmp_path)
    assert sorted(name for group in results for name in group) == [f'{index}.png' for index in range(5)]
    assert sorted(attempts) == [['0.png', '1.png'], ['2.png'], ['2.png', '3.png'], ['3.png'], ['4.png']]


def test_smoke_uses_installed_frames_outside_checkout(tmp_path, monkeypatch):
    from yys import assets, smoke
    from yys.navigation import Scene

    monkeypatch.setattr(assets, 'PACKAGED', tmp_path / 'wheel' / '_assets')
    monkeypatch.setattr(assets, 'SOURCE_ROOT', tmp_path / 'absent-checkout')
    directory = assets.PACKAGED / 'smoke'
    directory.mkdir(parents=True)
    for scene in (Scene.COURTYARD, Scene.EXPLORE):
        path = directory / f'{scene.name.lower()}.png'
        path.write_bytes(b'packaged fixture')
        assert smoke.reviewed_frame(scene) == path


def test_trace_summary_and_markdown_are_atomically_replaced(tmp_path, monkeypatch):
    from yys import narration

    trace = SimpleNamespace(
        _evidence_lock=RLock(),
        _latest_frames={'task': np.zeros((8, 12, 3), dtype=np.uint8)},
        directory=tmp_path,
        _report_path=lambda _: tmp_path / 'sample/summary.md',
        path=tmp_path / 'trace.jsonl',
        run_id='run',
        failure_image_format='png',
    )
    written = []
    atomic = narration.atomic_write_bytes

    def save(path, data):
        written.append(path.name)
        atomic(path, data)

    monkeypatch.setattr(narration, 'atomic_write_bytes', save)
    result = narration.TaskTraceSession._skip_report(trace, 'task', 'reason')
    assert set(written) == {'summary.md', 'summary.json'} and 'reason' in result.read_text('utf-8')


def test_audit_git_is_bounded_and_uses_hidden_windows(tmp_path, monkeypatch):
    import shutil
    import subprocess

    from yys.ui import audit

    (tmp_path / '.git').mkdir()
    resource = tmp_path / 'resource'
    resource.mkdir()
    monkeypatch.setattr(audit, 'SCREENS', {})
    monkeypatch.setattr(shutil, 'which', lambda _: str(tmp_path / 'git'))

    def timeout(argv, **options):
        assert 0 < options['timeout'] <= 10
        assert options['creationflags'] == getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        raise subprocess.TimeoutExpired(argv, options['timeout'])

    monkeypatch.setattr(subprocess, 'run', timeout)
    assert any('git ls-files failed' in error for error in audit.audit_assets(resource).errors)


def test_unverified_cut_in_requires_named_confirmation_on_active_device(tmp_path):
    from dataclasses import replace

    from yys.console.worker import DeviceWorker
    from yys.tasks import CUT_IN_KEYS, find_task

    assert 'kirin' not in CUT_IN_KEYS and not find_task('kirin').live_verified
    settings = Settings()

    def worker(confirmed):
        guards = replace(settings.guards, confirmed_unverified_cut_ins=confirmed)
        return SimpleNamespace(
            _interrupt_lock=RLock(),
            _lock=RLock(),
            _device=SimpleNamespace(id='a', safe_mode=False),
            _current_item=SimpleNamespace(task='solo', run_id='run'),
            _manual_input_in_progress=False,
            _stop_requested=False,
            _skip_requested=False,
            _waiting_interrupts=[],
            _submit_interrupt=lambda: None,
            _active_config=(None, None, replace(settings, guards=guards)),
        )

    assert not DeviceWorker.interrupt(worker(()), 'kirin', lambda _: None)
    assert not DeviceWorker.interrupt(worker(('guild_boss',)), 'kirin', lambda _: None)
    allowed = worker(('kirin',))
    assert DeviceWorker.interrupt(allowed, 'kirin', lambda _: None) and len(allowed._waiting_interrupts) == 1


def test_custom_cli_adb_executable_is_not_shared_with_lan_validator(tmp_path, monkeypatch):
    from yys.console.discovery import PNG_SIGNATURE, adb_idle_capture

    executable = tmp_path / 'portable' / 'adb.exe'
    executable.parent.mkdir()
    executable.touch()
    device = SimpleNamespace(serial='test', adb_path=str(executable))
    import shutil

    monkeypatch.setattr(shutil, 'which', lambda command: str(executable))
    paths = []

    def capture(command, **kwargs):
        paths.append(command[0])
        return SimpleNamespace(returncode=0, stdout=PNG_SIGNATURE)

    assert adb_idle_capture(device, tmp_path / 'workspace', runner=capture, local_cli=True) == PNG_SIGNATURE
    assert paths == [str(executable)]
    with pytest.raises(ValueError):
        adb_idle_capture(device, tmp_path / 'workspace', runner=capture)


def test_screen_calibration_checks_prior_crop_coordinates_before_committing(tmp_path, monkeypatch):
    import json

    from maa.pipeline import JTemplateMatch
    from maaplus import Tick

    from yys import ui
    from yys.screen_calibration import check_previous_annotations

    directory = tmp_path / 'previous'
    directory.mkdir()
    Image.new('RGB', (133, 58), 'white').save(directory / 'lobby.png')
    key = 'liudao_entry/月之海标题'
    row = {'crop': [88, 12, 133, 58], 'locators': {key: {'hit': True, 'box': [105, 22, 92, 36]}}}
    (directory / 'expected.json').write_text(json.dumps({'lobby.png': row}))
    field = JTemplateMatch(
        template=['live/six_paths_moon_lobby_title.png'], roi=(88, 13, 131, 54), threshold=[0.87]
    )
    monkeypatch.setattr(ui, 'locator', lambda *args: field)
    result = SimpleNamespace(hit=True, box=(8, 7, 103, 36))
    monkeypatch.setattr(Tick, 'match', lambda *args: result)
    runtime = SimpleNamespace(
        observe_frame=lambda *args: None, tasker=SimpleNamespace(clear_cache=lambda: None)
    )
    with pytest.raises(ValueError, match='lobby.png.*发生回归'):
        check_previous_annotations(tmp_path, tmp_path / 'new.png', {key}, runtime)
    result.box = (17, 10, 92, 36)
    check_previous_annotations(tmp_path, tmp_path / 'new.png', {key}, runtime)
