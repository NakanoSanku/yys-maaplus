import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from maaplus.debug import Debug
from PIL import Image
import pytest

from yys.settings import EngineSettings
from yys.failure_images import FRAME_LIMIT, FailureFrames, create_task_debug
from yys.narration import EVIDENCE_LIMIT, TaskTraceSession


def test_failure_keeps_distinct_raw_frames_and_links_recognitions_to_their_shared_pixels(tmp_path):
    def pixels(value):
        image = np.zeros((9, 13, 3), dtype=np.uint8)
        image[:, :, 0] = value
        return image

    first = pixels(9)
    scenes = [first, first.copy(), *[pixels(i) for i in range(1, FRAME_LIMIT + 2)]]
    with TaskTraceSession(tmp_path, failure_image_format='png', emit=lambda **entry: None) as trace:
        debug = create_task_debug(trace, 'on_failure')
        for index, image in enumerate(scenes):
            debug.observe(image)
            if index == len(scenes) - 1:
                break  # Failure before recognition on the final captured screen.
            digest = sha256(image).hexdigest()
            for name in ('button', 'popup', 'warning'):
                hit = index == 0 and name == 'button'
                box = (1, 2, 3, 4) if hit else None
                debug._match(image, None, SimpleNamespace(hit=hit, box=box), name)
                trace.write('recognition', name=name, hit=hit, box=box, image_sha256=digest)
        assert debug.pending == FRAME_LIMIT
        assert not list(trace.directory.rglob('*.png'))
        report = trace.failure_report('个人突破', TimeoutError('等待超时'), attempts=1)
        assert debug.pending == 0
        assert debug.flush() == []

    images = list((report.parent / 'images').glob('*.png'))
    assert len(images) == FRAME_LIMIT
    hit_path, = [path for path in images if 'last-hit' in path.name]
    end_path, = [path for path in images if 'last-frame' in path.name]
    for path, expected in [(hit_path, first), (end_path, scenes[-1])]:
        with Image.open(path) as saved:
            assert np.array_equal(np.asarray(saved)[..., ::-1], expected)
            note = json.loads(saved.info['maaplus'])
            assert note['raw'] and note['image_sha256'] == sha256(expected).hexdigest()
            assert note['last_frame'] == (path == end_path)
            if path == hit_path:
                assert (note['last_hit'], note['hit_box']) == ('button', [1, 2, 3, 4])
    evidence = [json.loads(row) for row in report.with_name('evidence.jsonl').read_text(encoding='utf-8').splitlines()]
    first_frame = [row for row in evidence if row['image_sha256'] == sha256(first).hexdigest()]
    assert len(first_frame) == 6
    assert {report.parent / row['raw_path'] for row in first_frame} == {hit_path}
    assert all('debug_path' not in row for row in first_frame)
    assert {Path(name) for name in json.loads(report.with_suffix('.json').read_text(encoding='utf-8'))['debug_paths']} == set(images)


def test_republished_capture_buffer_keeps_earlier_failure_evidence(tmp_path):
    debug = FailureFrames(SimpleNamespace(assets_dir=tmp_path, failure_image_format='png', run_id='reused-buffer'))
    initial = np.arange(36, dtype=np.uint8).reshape(3, 4, 3)
    final = initial.copy()
    final[1, 0, 0] = 59  # The sparse sample agrees, so the full comparison must detect this change.
    buffer = initial.copy()
    first_digest = sha256(initial).hexdigest()
    final_digest = sha256(final).hexdigest()

    assert debug.observe(buffer, '测试截图') == first_digest
    assert debug.record_recognition(buffer, '旧画面按钮', True, (1, 1, 2, 2)) == first_digest
    assert debug.record_input('测试截图') == first_digest
    buffer[:] = final
    assert debug.observe(buffer, '测试截图') == final_digest
    assert debug.record_recognition(buffer, '新画面无按钮', False, None) == final_digest
    buffer.fill(0)

    snapshots = {}
    for path in debug.flush():
        with Image.open(path) as photo:
            note = json.loads(photo.info['maaplus'])
            snapshots[note['image_sha256']] = (note, np.asarray(photo)[..., ::-1])
    assert set(snapshots) == {first_digest, final_digest}
    note, pixels = snapshots[first_digest]
    assert note['last_input'] and note['last_hit'] == '旧画面按钮'
    assert np.array_equal(pixels, initial)
    note, pixels = snapshots[final_digest]
    assert note['last_frame']
    assert np.array_equal(pixels, final)


@pytest.mark.native
def test_native_screenshot_is_safe_to_retain_without_a_second_copy(tmp_path):
    from maa.tasker import Tasker
    from yys.diagnostics import ImageController
    from yys.task_runtime import TaskRuntime

    class CaptureController(ImageController):
        def screencap(self):
            return np.full((720, 1280, 3), 37, dtype=np.uint8)

    controller = CaptureController()
    assert controller.post_connection().wait().succeeded
    debug = FailureFrames(SimpleNamespace(assets_dir=tmp_path, failure_image_format='png', run_id='native-capture'))
    runtime = TaskRuntime(tasker=Tasker(), controller=controller, resource=None, trace=None, debug=debug)

    image = runtime.screenshot()
    assert image.flags.owndata and not image.flags.writeable
    assert image.shape == (720, 1280, 3) and np.all(image == 37)
    runtime.observe_frame(image, '测试截图')
    assert debug._tasks['测试截图'].current.pixels is image


@pytest.mark.parametrize('policy', ['hits', 'all'])
def test_explicit_image_modes_use_the_original_annotated_writer(tmp_path, policy):
    with TaskTraceSession(tmp_path, failure_image_format='png', emit=lambda **entry: None) as trace:
        debug = create_task_debug(trace, policy)
        assert type(debug) is Debug and debug.save == policy


def test_maintenance_probe_can_disable_debug_images_without_a_writer(tmp_path):
    with TaskTraceSession(tmp_path, emit=lambda **entry: None) as trace:
        assert create_task_debug(trace, 'off') is None
        assert not trace._debugs


def test_defeat_frame_and_marker_survive_return_navigation(tmp_path):
    from yys.steps import Outcome, step
    from yys.ui import locator

    task = '英杰技能本'
    defeat = np.full((5, 7, 3), 255, dtype=np.uint8)
    last_input = np.full_like(defeat, 240)
    box = (1, 1, 2, 2)
    marker = locator('结算', 'settlements/失败结算通用')
    with TaskTraceSession(tmp_path, failure_image_format='png', emit=lambda **entry: None) as trace:
        debug = create_task_debug(trace, 'on_failure')
        debug.observe(defeat, task)
        tick = SimpleNamespace(
            image=defeat, runtime=SimpleNamespace(debug=debug), context=SimpleNamespace(task_name=task),
            match=lambda candidate: SimpleNamespace(box=box) if candidate is marker else None,
            click_area=lambda area: True,
        )
        assert step(tick, success=()) is Outcome.FAILURE
        debug.observe(np.full_like(defeat, 241), task)
        trace.write('controller.action', task=task, action='click', point=(3, 3))
        debug.observe(last_input, task)
        trace.write('controller.action', task=task, action='swipe', points=((4, 3), (6, 2)))
        for value in range(EVIDENCE_LIMIT + 2):
            after = np.full_like(defeat, value)
            debug.observe(after, task)
            trace.write('recognition', task=task, name='返程识别', hit=True, image_sha256=sha256(after).hexdigest())
        assert not list(trace.directory.rglob('*.png'))
        report = trace.failure_report(task, RuntimeError('战败后返回探索'), attempts=1)

    frames = list((report.parent / 'images').glob('*.png'))
    assert len(frames) == FRAME_LIMIT
    scene, = (path for path in frames if 'defeat' in path.name)
    with Image.open(scene) as saved:
        assert np.array_equal(np.asarray(saved)[..., ::-1], defeat)
        note = json.loads(saved.info['maaplus'])
        assert (note['defeat_marker'], note['defeat_box']) == ('失败结算通用', list(box))
    evidence = [json.loads(row) for row in report.with_name('evidence.jsonl').read_text(encoding='utf-8').splitlines()]
    pinned, = (row for row in evidence if row['event'] == 'battle.defeat')
    assert report.parent / pinned['raw_path'] == scene
    action = [row for row in evidence if row['event'] == 'controller.action'][-1]
    assert action['points'] == [[4, 3], [6, 2]]
    action_frame, = (path for path in frames if 'last-input' in path.name)
    assert report.parent / action['raw_path'] == action_frame
    with Image.open(action_frame) as saved:
        assert np.array_equal(np.asarray(saved)[..., ::-1], last_input)
        assert json.loads(saved.info['maaplus'])['last_input']


@pytest.fixture(params=[False, True], ids=['compact', 'verbose'])
def frame_trace(tmp_path, request):
    with TaskTraceSession(tmp_path, failure_image_format='png', emit=lambda **entry: None, verbose=request.param) as trace:
        yield trace


def test_cut_in_flush_keeps_each_tasks_latest_frame_and_hit(frame_trace):
    debug = create_task_debug(frame_trace, 'on_failure')
    shared = np.full((4, 6, 3), 12, dtype=np.uint8)
    host_final = np.full_like(shared, 96)
    debug.observe(shared, '探索')
    debug._match(shared, None, SimpleNamespace(hit=True, box=(1, 1, 2, 2)), '地图')
    debug.observe(shared, '寄养')
    debug._match(shared, None, SimpleNamespace(hit=True, box=(1, 1, 2, 2)), '好友')
    child_frames = [np.full_like(shared, i) for i in range(FRAME_LIMIT + 2)]
    for frame in child_frames:
        debug.observe(frame, '寄养')
    debug.observe(host_final, '探索')  # The worker can report the cut-in after the host has resumed.

    def notes(task):
        report = frame_trace.failure_report(task, RuntimeError('测试截图'), attempts=1)
        out = []
        for path in sorted((report.parent / 'images').glob('*.png')):
            with Image.open(path) as saved:
                out.append(json.loads(saved.info['maaplus']))
        return out

    assert not notes('尚未截屏')  # No unrelated fallback on failure before the first capture.
    child = notes('寄养')
    assert len(child) == FRAME_LIMIT and {n['task'] for n in child} == {'寄养'}
    assert [n['last_hit'] for n in child if n['last_hit']] == ['好友']
    assert [n['image_sha256'] for n in child if n['last_frame']] == [sha256(child_frames[-1]).hexdigest()]
    host = notes('探索')
    assert [n['task'] for n in host] == ['探索', '探索']
    assert [n['last_hit'] for n in host] == ['地图', '']
    assert [n['image_sha256'] for n in host if n['last_frame']] == [sha256(host_final).hexdigest()]


def test_discarding_finished_task_prevents_reuse_on_next_submission(tmp_path):
    trace = SimpleNamespace(assets_dir=tmp_path, failure_image_format='png', run_id='discard', reporting_task='')
    debug = FailureFrames(trace)
    for value, name in enumerate(('探索', '寄养')):
        debug.observe(np.full((3, 4, 3), value, dtype=np.uint8), name)
    debug.discard_task('寄养')
    trace.reporting_task = '寄养'
    assert debug.flush() == []
    trace.reporting_task = '探索'
    assert len(debug.flush()) == 1
    debug.observe(np.full((3, 4, 3), 9, dtype=np.uint8), '寄养')
    trace.reporting_task = '寄养'
    saved, = debug.flush()
    with Image.open(saved) as frame:
        assert np.all(np.asarray(frame) == 9)


@pytest.fixture
def offline_captures(tmp_path, monkeypatch):
    from yys import bootstrap
    frames = []
    job = SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True, get=lambda: frames.pop(0)))
    controller = SimpleNamespace(post_screencap=lambda: job)
    tasker = SimpleNamespace(bind=lambda *args: True, clear_cache=lambda: True,
                             add_sink=lambda sink: 1, remove_sink=lambda sink_id: None)
    monkeypatch.setattr(bootstrap, 'connect_device', lambda *a, **kw: (controller, 'fake', 'adb'))
    monkeypatch.setattr(bootstrap, 'resolve_package', lambda settings, *args: settings)
    monkeypatch.setattr(bootstrap, 'Toolkit', SimpleNamespace(init_option=lambda *args: None))
    monkeypatch.setattr(bootstrap, 'Tasker', lambda: tasker)
    monkeypatch.setattr(bootstrap, 'load_resource', lambda: object())
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, 'resolve_device_identity', lambda *a: 'offline')
    monkeypatch.setattr(bootstrap, 'register_guards', lambda *a: None)
    return frames


def test_bootstrap_observes_the_real_slotted_runtime_via_the_resolution_guard(tmp_path, offline_captures):
    from maaplus import TaskFailedError
    from maaplus.runtime import Runtime
    from yys import bootstrap
    from yys.settings import Settings

    # A bad screen size fails before the first recognition, but its original pixels are available.
    frame = np.arange(8 * 9 * 3, dtype=np.uint8).reshape(8, 9, 3)
    offline_captures.append(frame)
    with TaskTraceSession(tmp_path, failure_image_format='png', emit=lambda **entry: None) as trace:
        app, _, _ = bootstrap._build_app(Settings(engine=EngineSettings(failure_image_format='png')), trace=trace)
        with app:
            assert isinstance(app.scheduler.runtime, Runtime)
            assert not hasattr(app.scheduler.runtime, '__dict__')
            app.task('测试截图', pytest.fail, retries=0).submit()
            with pytest.raises(TaskFailedError, match='1280x720'):
                app.run(raise_on_failure=True)
    end, = trace.failures_dir.glob('*/images/*last-frame*.png')
    with Image.open(end) as saved:
        assert json.loads(saved.info['maaplus'])['task'] == '测试截图'
        assert np.array_equal(np.asarray(saved)[..., ::-1], frame)


@pytest.mark.parametrize('policy', ['on_failure', 'hits', 'all'])
def test_bootstrap_skip_report_links_only_the_final_frame(tmp_path, offline_captures, policy):
    from maaplus import CONTINUE, DONE
    from yys import bootstrap
    from yys.console.history import list_failure_images
    from yys.settings import Settings

    first, last = (np.full((720, 1280, 3), value, dtype=np.uint8) for value in (29, 37))
    offline_captures.extend((first, last))
    task = '阴界之门'
    reason = '阴阳寮左上未找到可进入的阴界之门'
    events = []
    with TaskTraceSession(tmp_path / '.maaplus/runs', emit=lambda **entry: events.append(entry)) as trace:
        app, _, _ = bootstrap._build_app(Settings(), trace=trace, debug_images=policy)

        def step(tick):
            if tick.image is first:
                return CONTINUE
            trace.write('task.outcome', task=task, status='skipped', reason=reason)
            return DONE

        with app:
            app.task(task, step).submit()
            app.run(interval=0, raise_on_failure=True)

    skipped, = [event for event in events if event['event'] == 'task.skipped']
    report = Path(skipped['fields']['report_path'])
    manifest = json.loads(report.with_suffix('.json').read_text(encoding='utf-8'))
    assert (manifest['status'], manifest['reason']) == ('skipped', reason)
    frame, = list_failure_images(tmp_path, trace.run_id, report.parent.name)
    assert frame.roles == ('last-frame',)
    assert manifest['debug_paths'] == [str(frame.path)]
    assert f'[最后一帧截图](<images/{frame.path.name}>)' in report.read_text(encoding='utf-8')
    assert list(trace.directory.rglob('*.webp')) == [frame.path]
    assert frame.path.relative_to(trace.directory).parts[0] == 'skips'
    with Image.open(frame.path) as saved:
        assert np.array_equal(np.asarray(saved)[..., ::-1], last)


def test_compact_runtime_reuses_capture_digest_and_records_recognitions(tmp_path, monkeypatch):
    from maa.pipeline import JTemplateMatch
    from yys import failure_images
    from yys.task_runtime import TaskRuntime

    hashed = []

    def record_digest(pixels):
        hashed.append(pixels)
        return sha256(pixels)

    monkeypatch.setattr(failure_images, 'sha256', record_digest)
    frame = np.full((48, 60, 3), 70, dtype=np.uint8)
    detail = SimpleNamespace(hit=True, box=(2, 3, 10, 12))
    job = SimpleNamespace(succeeded=True, get=lambda: SimpleNamespace(nodes=[SimpleNamespace(recognition=detail)]))
    tasker = SimpleNamespace(post_recognition=lambda *args: SimpleNamespace(wait=lambda: job))

    with TaskTraceSession(tmp_path, failure_image_format='png', emit=lambda **entry: None) as trace:
        debug = create_task_debug(trace, 'on_failure')
        monkeypatch.setattr(debug, 'image_digest', lambda _image: pytest.fail('Repeated frame digest lookup'))
        runtime = TaskRuntime(tasker=tasker, controller=None, resource=None, trace=trace, debug=debug)
        trace.write('task.started', task='测试截图')
        marker = JTemplateMatch(template=['resource.png'])
        for image in (frame, frame.copy(), frame.copy()):
            runtime.observe_frame(image, '测试截图')
            assert runtime.match(marker, image).box == (2, 3, 10, 12)
        report = trace.failure_report('测试截图', RuntimeError('test'), attempts=1)
    assert len(hashed) == 1
    evidence = [json.loads(line) for line in report.with_name('evidence.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(evidence) == 3
    assert {event['image_sha256'] for event in evidence} == {sha256(frame).hexdigest()}


@pytest.mark.parametrize('policy', ['default', 'hits', 'all'])
def test_direct_python_entry_preserves_compact_or_explicit_trace_policy(offline_captures, policy):
    from maaplus import TaskFailedError
    from yys.bootstrap import create_app
    from yys.settings import Settings

    def task(tick):
        trace = tick.runtime.trace
        trace.write('task.progress', task=tick.context.task_name, completed=1, target=2)
        trace.write('recognition', name='目标不可见', hit=False)
        raise RuntimeError('进展中断')

    offline_captures.append(np.zeros((720, 1280, 3), dtype=np.uint8))
    options = {} if policy == 'default' else {'debug_images': policy}
    with create_app(Settings(), serial='offline', **options) as app:
        trace = app.scheduler.trace
        app.task('测试进度', task, retries=0).submit()
        with pytest.raises(TaskFailedError, match='进展中断'):
            app.run(raise_on_failure=True)
    records = [json.loads(raw) for raw in trace.path.read_text(encoding='utf-8').splitlines()]
    assert (trace.directory / 'index.json').is_file()
    if policy == 'default':
        assert [r['event'] for r in records] == ['task.started', 'task.progress', 'task.failed']
        assert (records[1]['completed'], records[1]['target']) == (1, 2)
        report = Path(records[-1]['report_path'])
        assert report.is_file() and 'in task' in report.with_name('traceback.txt').read_text(encoding='utf-8')
        evidence = [json.loads(line) for line in report.with_name('evidence.jsonl').read_text('utf-8').splitlines()]
        assert any(row['event'] == 'recognition' and row['name'] == '目标不可见' for row in evidence)
    else:
        assert any(row['event'] == 'recognition' and row['name'] == '目标不可见' for row in records)
        assert any(row['event'] == 'guard.checked' for row in records)
