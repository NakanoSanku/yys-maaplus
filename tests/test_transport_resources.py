from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event
from time import perf_counter
from types import SimpleNamespace

import numpy as np
import pytest
from maa.pipeline import JAnd, JOCR, JOr, JTemplateMatch
from maaplus import Runtime

from yys import adb, bootstrap, ocr_engine
from yys.settings import Settings
from yys.task_runtime import LiveRuntime, TaskRuntime


def test_stalled_repair_does_not_block_other_captures_or_restart_shared_daemon(tmp_path):
    path = str(tmp_path / 'vendor-adb')
    stuck, release = Event(), Event()
    commands = []
    def runner(command, **kwargs):
        commands.append(command[1])
        if command[1] == 'disconnect':
            stuck.set()
            assert release.wait(3)
        return SimpleNamespace(returncode=0, stdout='', stderr='')
    with ThreadPoolExecutor(2) as executor:
        repair = executor.submit(adb.repair_transport, path, 'localhost:7311', runner=runner, offline=True)
        try:
            assert stuck.wait(2)
            timings = []
            for _ in range(20):
                started = perf_counter()
                assert adb.run_transport(lambda: 'frame', path, '127.0.0.1:7312') == 'frame'
                timings.append((perf_counter() - started) * 1000)
            assert np.percentile(timings, 95) < 50
        finally:
            release.set()
        assert not repair.result(timeout=2) and 'kill-server' not in commands


def test_daemon_keeps_a_healthy_external_adb_client(tmp_path):
    commands = []
    def runner(command, **kwargs):
        commands.append(command[1])
        lines = 'List of devices attached\nother-serial\tdevice\n' if command[1] == 'devices' else ''
        return SimpleNamespace(returncode=0, stdout=lines, stderr='')
    assert not adb.repair_transport(str(tmp_path / 'adb'), 'broken', runner=runner, offline=True)
    assert 'devices' in commands and 'kill-server' not in commands


def test_software_fallback_rebinds_cache_and_reuses_vendor_connection(monkeypatch, tmp_path):
    settings = Settings()
    actual = str(tmp_path / 'Vendor' / 'adb.exe')
    addr = '127.0.0.1:7411'
    opens, closed, reads = [], [], []
    def controller(name):
        return SimpleNamespace(transport=(actual, addr), connected=True, release=lambda: closed.append(name),
                               post_screencap=lambda: SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True)))
    old, software = controller('old'), controller('software')
    old.software_capture = lambda: software
    def connect(settings, *, serial):
        opens.append(serial)
        return old, addr, actual
    monkeypatch.setattr(bootstrap, 'connect_device', connect)
    cache = bootstrap.QueueConnectionCache()
    first = cache(settings, serial='localhost:7411')
    assert cache(settings, serial=addr) is first
    tasker = SimpleNamespace(clear_cache=lambda: True, bind=lambda resource, device: device is software)
    runtime = LiveRuntime(tasker=tasker, controller=old, resource=object())
    runtime.connection_replaced = cache.replaced
    def screenshot(owner):
        if owner.controller is old:
            raise RuntimeError('capture failed')
        return np.zeros((4, 4, 3), dtype=np.uint8)
    def transport(operation, path, address):
        reads.append((path, address))
        return operation()
    monkeypatch.setattr(Runtime, 'screenshot', screenshot)
    monkeypatch.setattr(adb, 'run_transport', transport)
    assert runtime.screenshot().shape == (4, 4, 3)
    assert cache(settings, serial=addr) == (software, addr, actual)
    assert opens == ['localhost:7411'] and reads == [(actual, addr)] * 2 and closed == ['old']
    cache.clear()
    cache.clear()
    assert closed == ['old', 'software']


def test_pool_publishes_only_warmed_fallback_and_reuses_across_nonmodel_settings(monkeypatch, tmp_path):
    cfg = replace(Settings().engine, inference_ep='directml', ocr_threads=1)
    started, release = Event(), Event()
    loads = []
    def create(path, ep):
        loads.append(ep)
        return SimpleNamespace(ep=ep)
    def warm(resource):
        if resource.ep == 'directml':
            started.set()
            assert release.wait(3)
            raise RuntimeError('GPU unavailable')
        resource.warmed = True
    monkeypatch.setattr(bootstrap, '_load_bundle', create)
    monkeypatch.setattr(ocr_engine, '_warm', warm)
    first, second = bootstrap.QueueResourceCache(tmp_path), bootstrap.QueueResourceCache(tmp_path)
    a = ocr_engine.load_in_background(first, cfg)
    assert started.wait(2)
    b = ocr_engine.load_in_background(second, replace(cfg, ocr_threads=4, failure_image_format='png'))
    try:
        assert not a.done() and not b.done()
    finally:
        release.set()
    result = a.result(2)
    assert result is b.result(2) and result.warmed and result.ep == 'cpu'
    assert ocr_engine.load_in_background(second, cfg).result(2) is result
    assert loads == ['directml', 'cpu']


def test_failed_warmup_future_is_retried(monkeypatch, tmp_path):
    cfg = replace(Settings().engine, inference_ep='cpu')
    cache = bootstrap.QueueResourceCache(tmp_path)
    attempts = []
    def warm(resource):
        attempts.append(resource)
        if len(attempts) == 1:
            raise RuntimeError('transient')
    monkeypatch.setattr(bootstrap, '_load_bundle', lambda *_: SimpleNamespace())
    monkeypatch.setattr(ocr_engine, '_warm', warm)
    with pytest.raises(RuntimeError, match='transient'):
        ocr_engine.load_in_background(cache, cfg).result(2)
    assert ocr_engine.load_in_background(cache, cfg).result(2) is attempts[1]


@pytest.mark.parametrize('kind', [LiveRuntime, TaskRuntime])
def test_nested_ocr_and_different_profiles_share_one_gate(kind, monkeypatch):
    inside, release, second = Event(), Event(), Event()
    marker = JAnd(all_of=[{'recognition': {'type': 'Or', 'param': {'any_of': [
        {'recognition': {'type': 'OCR', 'param': {'expected': ['x']}}}]}}}])
    assert ocr_engine.uses_ocr(JOr(any_of=[JAnd(all_of=[JOCR()])]))
    plain = JTemplateMatch(template=['x.png'])
    a, b = (kind(tasker=object(), controller=object(), resource=object(), debug=None, trace=None) for _ in range(2))
    a.ocr_threads, b.ocr_threads = 1, 4
    def match(owner, locator, image, **kwargs):
        if locator is plain:
            return True
        if owner is a:
            inside.set()
            assert release.wait(3)
        else:
            second.set()
        return True
    monkeypatch.setattr(Runtime if kind is LiveRuntime else TaskRuntime, 'match' if kind is LiveRuntime else '_match', match)
    with ThreadPoolExecutor(2) as executor:
        one = executor.submit(a.match, marker, None)
        try:
            assert inside.wait(2)
            two = executor.submit(b.match, marker, None)
            assert not second.wait(.06)
            assert b.match(plain, None)
        finally:
            release.set()
        assert one.result() and two.result()
