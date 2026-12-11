from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest
from PIL import Image

from yys.narration import TaskTraceSession
from yys.profiler import RunProfiler
from yys.replay_bundle import html_for, read_frames


def test_scan_misses_preserve_preceding_actions_hits_and_transitions(tmp_path):
    with TaskTraceSession(tmp_path, emit=lambda **kwargs: None) as trace:
        for i in range(24):
            trace.write('task.phase', task='probe', phase=f'P{i}')
            trace.write('recognition', task='probe', name=f'hit{i}', hit=True, box=[1,2,4,4])
            trace.write('controller.action', task='probe', action='click', point=[4,4])
        for i in range(119):
            trace.write('recognition', task='probe', name=f'miss{i}', hit=False, elapsed_ms=i)
        report = trace.failure_report('probe', RuntimeError('timeout'), attempts=1)
    rows = [json.loads(s) for s in report.with_name('evidence.jsonl').read_text('utf-8').splitlines()]
    assert sum(r['event'] == 'controller.action' for r in rows) == 24
    assert sum(r.get('hit') is True for r in rows) == 24
    assert sum(r['event'] == 'task.phase' for r in rows) == 24
    assert sum(r.get('hit') is False for r in rows) == 64
    assert (trace.directory / 'profile.json').stat().st_size < 15 * 1024


@pytest.mark.parametrize('expected', [
    'SCREEN_FROZEN_NO_INPUT', 'INPUT_INEFFECTIVE', 'LOADING_OR_NETWORK',
    'UNRECOGNIZED_SCENE_OR_POPUP', 'PHASE_LOOP_OSCILLATION',
])
def test_stall_classification_and_profile_size(tmp_path, expected):
    profiler = RunProfiler()
    frame = np.zeros((90, 160, 3), dtype=np.uint8)
    for _ in range(4 if expected in ('SCREEN_FROZEN_NO_INPUT', 'INPUT_INEFFECTIVE') else 1):
        profiler.frame(frame)
    if expected == 'INPUT_INEFFECTIVE':
        profiler.event('controller.action', {'point': [110, 250], 'action': 'click'})
    if expected == 'LOADING_OR_NETWORK':
        profiler.event('recognition', {'name':'监听游戏异常.正在连接','hit':True})
    if expected == 'PHASE_LOOP_OSCILLATION':
        for phase in ('A', 'B') * 4:
            profiler.event('task.phase', {'phase':phase})
    assert profiler.stall() == expected
    for i in range(1200):
        profiler.event('recognition', {'name':f'识别器{i}', 'elapsed_ms':i+1, 'cached':bool(i%2)})
    path = tmp_path/'profile.json'
    profiler.save(path)
    assert path.stat().st_size < 15*1024
    result = json.loads(path.read_text('utf-8'))
    assert result['omitted_groups'] > 0 and result['cache_hits'] == 600


@pytest.mark.native
def test_failure_zip_replays_offline_and_exports_only_reviewed_fields(tmp_path):
    from yys.bundle_replay import compare, run
    from yys.ui import locator
    from maaplus import locator_name
    capture = next(Path('tests/fixtures/live/courtyard').glob('*.png'))
    marker = locator_name(locator('courtyard', '庭院事务清单'))
    rows = [{'event':'navigation.scene','scene':'COURTYARD','token':'secret-that-must-not-be-exported'},
            {'event':'recognition','name':marker,'hit':True,'box':[853,382,26,26],'roi':[120,300,1000,250]},
            {'event':'controller.action','action':'click','point':[700,173]}]
    path = tmp_path/'failure.zip'
    with ZipFile(path, 'w') as bundle:
        bundle.write(capture, 'failures/example/images/current.png')
        bundle.writestr('failures/example/evidence.jsonl', '\n'.join(json.dumps(r) for r in rows))
        bundle.writestr('config.toml', 'webhook_key="secret-that-must-not-be-exported"')
    viewer = html_for(read_frames(path))
    assert 'secret-that-must-not-be-exported' not in viewer and 'data:image/webp;base64,' in viewer
    result, = compare(path)
    assert result['scene'] == 'COURTYARD' and not result['changes']
    script = tmp_path/'test_generated.py'
    assert run(path, script) == 0 and compile(script.read_text('utf-8'), str(script), 'exec')


@pytest.mark.native
def test_fatal_guard_in_report_is_a_replayed_observation(tmp_path):
    from yys.bundle_replay import compare
    images = tmp_path / 'images'
    images.mkdir()
    im = Image.new('RGB', (1280,720))
    with Image.open('resource/image/游戏弹窗处理/无体力.png') as marker:
        im.paste(marker.convert('RGB'), (493,315))
    im.save(images / 'frame-1.png')
    (tmp_path / 'summary.json').write_text(json.dumps({'task':'每月活动'}), encoding='utf-8')
    (tmp_path / 'evidence.jsonl').write_text(json.dumps({'event':'task.guard','guard':'致命弹窗'}), encoding='utf-8')
    row, = compare(tmp_path)
    assert row['guard_outcome'] == 'ResourceExhausted' and row['guard'] == '致命弹窗' and not row['changes']


@pytest.mark.native
def test_reviewed_courtyard_marker_keeps_threshold_margin_under_perturbations():
    from tools.regression_harness import variants
    from yys.ui import locator
    from yys.diagnostics import image_runtime
    sample = next(Path('tests/fixtures/live/courtyard').glob('*.png'))
    marker = locator('courtyard', '庭院事务清单')
    with image_runtime(compact=True) as runtime, Image.open(sample) as source:
        for name, im in variants(source.convert('RGB')):
            hit = runtime.match(marker, np.asarray(im)[:,:,::-1].copy())
            dx, dy = {'shift(1,-1)':(1,-1), 'shift(-2,2)':(-2,2)}.get(name, (0,0))
            assert hit.box == (853+dx,382+dy,26,26), name
            assert hit.score > .95, (name, hit.score)
