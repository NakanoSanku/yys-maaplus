"""Run a three-file event package through the same registration, guards and Maa recognition as monthly."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw, ImageFont

from yys.plugins import EventStore
from yys.settings import PluginSettings, Settings


EXAMPLE = Path('examples/events')
ID = 'moon-trial'


def payload():
    return {'toml': (EXAMPLE / (ID + '.toml')).read_text('utf-8'),
            'images': {p.name: b64encode(p.read_bytes()).decode() for p in (EXAMPLE / ID).glob('*.png')}}


def configured():
    return replace(Settings(), plugins=PluginSettings(enabled=True, event_id=ID))


def test_active_event_template_overrides_never_touch_the_shared_resource():
    from yys.event_template import EventTemplate

    class Context:
        def __init__(self):
            self.templates = {}

        def clone(self):
            return Context()

        def override_image(self, key, image):
            self.templates[key] = image
            return True

        def run_recognition_direct(self, _algorithm, rule, source):
            template = self.templates[rule.template[0]]
            hit = bytes(template[0, 0]) == source
            return SimpleNamespace(hit=hit, box=(0, 0, 3, 2) if hit else None)

    def recognize(red):
        encoded = BytesIO()
        Image.new('RGB', (3, 2), (red, 0, 0)).save(encoded, 'PNG')
        parameters = json.dumps({'name': 'same-template.png', 'threshold': .9,
                                 'png': b64encode(encoded.getvalue()).decode()})
        frame = SimpleNamespace(image=bytes([0, 0, red]), roi=(0, 0, 10, 10), custom_recognition_param=parameters)
        return EventTemplate().analyze(shared, frame)

    shared = Context()
    with ThreadPoolExecutor(max_workers=2) as threads:
        assert all(threads.map(recognize, (40, 220)))
    assert not shared.templates


def test_package_approval_covers_text_and_each_image(tmp_path):
    store = EventStore(tmp_path)
    source = payload()
    preview = store.install(ID, source)
    with pytest.raises(ValueError, match='启用'):
        store.selected(replace(Settings(), plugins=PluginSettings(event_id=ID)))
    with pytest.raises(ValueError, match='审批'):
        store.selected(configured())
    with pytest.raises(ValueError, match='变化'):
        store.approve(ID, '0' * 64)
    store.approve(ID, preview['digest'])
    host = store.selected(configured())
    trace = SimpleNamespace(run_id='offline-1')
    host.on_failure_report(trace)
    host.on_task_finished(trace, 'failed')
    records = [json.loads(row) for row in (tmp_path / '.maaplus/plugin-notifications/moon-trial.jsonl').read_text().splitlines()]
    assert [r['hook'] for r in records] == ['on_failure_report', 'on_task_finished']
    source['images']['challenge.png'] = source['images']['reward.png']
    changed = store.install(ID, source)
    assert changed['digest'] != preview['digest']
    with pytest.raises(ValueError, match='审批'):
        store.selected(configured())
    store.approve(ID, changed['digest'])
    (tmp_path / '.maaplus/events/moon-trial.toml').write_text(source['toml'] + '\n', encoding='utf-8')
    with pytest.raises(ValueError, match='审批'):
        store.selected(configured())


@pytest.mark.parametrize('change', [
    lambda s: s.replace('schema_version = 1', 'schema_version = 1\npython = "unsafe"'),
    lambda s: s.replace('challenge.png', '../challenge.png'),
    lambda s: s.replace('challenge.png', 'CON.png'),
    lambda s: s.replace('record = "journal"', 'record = "http"'),
    lambda s: s.replace('on_task_finished = ["record"]', 'on_task_finished = ["undeclared"]'),
    lambda s: s.replace('max_runs = 10', 'max_runs = -1'),
    lambda s: s.replace('roi = [10, 10, 310, 94]', 'roi = [-1, 5, 4, 94]'),
])
def test_package_rejects_unregistered_capabilities_and_unsafe_values(tmp_path, change):
    source = payload()
    source['toml'] = change(source['toml'])
    with pytest.raises(ValueError):
        EventStore(tmp_path).install(ID, source)
    assert not (tmp_path / '.maaplus/events/moon-trial.toml').exists()


def test_cli_checks_plugin_approval_before_connecting(tmp_path, monkeypatch):
    from yys import bootstrap, cli
    monkeypatch.setattr(bootstrap, 'create_app', lambda *a, **k: pytest.fail('unapproved device connection'))
    (tmp_path / 'config.toml').write_text('[plugins]\nenabled=true\nevent_id="moon-trial"\n', encoding='utf-8')
    EventStore(tmp_path).install(ID, payload())
    with pytest.raises(SystemExit) as raised:
        cli.main(['run', 'monthly', '--config-dir', str(tmp_path), '--confirm-risky'])
    assert raised.value.code == 1


def test_only_local_admin_can_install_and_approve_an_event(tmp_path):
    from fastapi.testclient import TestClient
    from yys.console.api import create_app
    from yys.console.auth import LanAuthManager
    from tests.test_console_lan_auth import _make_service
    auth = LanAuthManager(lan=True)
    service = _make_service(tmp_path)
    app = create_app(service, lan=True, lan_ips=['192.168.1.10'], auth_manager=auth)
    url = '/api/plugins/events/moon-trial'
    try:
        with TestClient(app, client=('127.0.0.1', 8181)) as admin:
            response = admin.put(url, json=payload())
            assert response.status_code == 200
            digest = response.json()['digest']
            assert admin.get(url).json()['digest'] == digest
            assert admin.post(url + '/approve', json={'digest': 'stale'}).status_code == 400
        with TestClient(app, client=('192.168.1.31', 8181)) as operator:
            assert operator.post('/api/auth/pair', json={'token': auth.pairing_token}).status_code == 200
            assert operator.put(url, json=payload()).status_code == 403
            assert operator.post(url + '/approve', json={'digest': digest}).status_code == 403
        with TestClient(app, client=('127.0.0.1', 8181)) as admin:
            assert admin.post(url + '/approve', json={'digest': digest}).status_code == 200
        assert EventStore(tmp_path).selected(configured()).event.digest == digest
    finally:
        service.close()


def event_frames(root, barrier):
    # Compose isolated screens from the event's two real PNG assets and literal OCR labels.
    # The game-specific images under test are untouched. Rendering the text makes OCR deterministic.
    root = Path(root)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 36) if Path('C:/Windows/Fonts/msyh.ttc').is_file() else None
    if font is None:
        from subprocess import run
        candidate = run(['fc-match', '-f', '%{file}', ':lang=zh'], capture_output=True, text=True, check=True).stdout
        font = ImageFont.truetype(candidate, 36)
    def frame(name, labels=(), images=()):
        im = Image.new('RGB', (1280, 720), '#25232a')
        draw = ImageDraw.Draw(im)
        for position, label in labels:
            draw.text(position, label, fill='white', font=font)
        for position, filename in images:
            with Image.open(filename) as template:
                im.paste(template.convert('RGB'), position)
        path = root / (name + '.png')
        im.save(path)
        return path
    title = ((30, 25), '月度试炼')
    button = ((930, 510), EXAMPLE / ID / 'challenge.png')
    before = frame('entry', [((30, 25), '活动入口'), ((840, 465), '进入试炼')])
    locked = frame('locked', [title, ((380, 420), '已锁定')], [button])
    danger = {
        'purchase': ((580, 110), Path('resource/image/副本/契灵/购买鸣契石.png')),
        'stamina': ((495, 315), Path('resource/image/游戏弹窗处理/无体力.png')),
    }
    extra = [danger[barrier]] if barrier else []
    unlocked = frame('unlocked', [title, ((380, 420), '未锁定')], [button, *extra])
    reward = frame('reward', images=[((590, 175), EXAMPLE / ID / 'reward.png')])
    return before, unlocked, locked, reward


def steps_for(root, barrier=''):
    from yys.replay_device import Step
    entry, unlocked, locked, reward = event_frames(root, barrier)
    if barrier:
        return [Step(unlocked, advance='hold', forbid=((0, 0, 1280, 720),))]
    return [Step(entry, click_in=(820, 430, 300, 150)), Step(unlocked, click_in=(360, 410, 250, 95)),
            Step(locked, click_in=(930, 510, 140, 94)), Step(reward, click_in=(590, 175, 50, 23)),
            Step(locked, advance='hold', forbid=((0, 0, 1280, 720),))]


@pytest.mark.native
@pytest.mark.parametrize('barrier', ['', 'purchase', 'stamina'])
def test_three_file_event_with_native_replay_and_global_guards(tmp_path, fake_clock, barrier):
    from maaplus import TaskFailedError
    from yys.diagnostics import image_runtime
    from yys.guards import OWN_CONFIRM_TASKS, register_guards
    from yys.navigation import NavigationApp, create_navigator
    from yys.replay_device import ReplayDevice
    from yys.tasks import register_tasks

    store = EventStore(tmp_path)
    store.approve(ID, store.install(ID, payload())['digest'])
    settings = configured()
    assert '每月活动' in OWN_CONFIRM_TASKS
    assert len(list((tmp_path / '.maaplus/events').rglob('*.png'))) == 2
    steps = steps_for(tmp_path, barrier)
    with image_runtime(compact=True) as native:
        device = ReplayDevice(native, steps, fake_clock, seconds_per_capture=2, max_captures=22)
        with NavigationApp.from_runtime(device, navigator=create_navigator(settings)) as app:
            register_guards(app, settings)
            handle, handler = register_tasks(app, settings, overrides={'monthly': {'times': 1}},
                                             plugin_host=store.selected(settings))['monthly']
            handle.submit()
            if barrier:
                with pytest.raises(TaskFailedError):
                    app.run(interval=0, raise_on_failure=True)
                assert not device.actions
            else:
                app.run(interval=0, raise_on_failure=True)
                assert handler.completed == 1
                assert [a.frame for a in device.actions] == [0, 1, 2, 3]
                assert device.finished


@pytest.mark.native
@pytest.mark.parametrize(('entrypoint', 'barrier'), [('cli', ''), ('worker', ''), ('worker', 'purchase')])
def test_cli_and_console_worker_dispatch_real_event_notifications(tmp_path, monkeypatch, fake_clock, entrypoint, barrier):
    import json
    from time import monotonic, sleep
    from yys import bootstrap, cli
    from yys.console.safety import approve_config
    from yys.console.service import ConsoleService
    from yys.diagnostics import image_runtime
    from yys.guards import register_guards
    from yys.navigation import NavigationApp, create_navigator
    from yys.replay_device import ReplayDevice

    store = EventStore(tmp_path)
    store.approve(ID, store.install(ID, payload())['digest'])
    config = tmp_path / 'config.toml'
    raw = '[plugins]\nenabled=true\nevent_id="moon-trial"\n[device]\ninterval_ms=0\n'
    config.write_text(raw, encoding='utf-8')
    approve_config(config, raw)
    with image_runtime(compact=True) as native:
        device = ReplayDevice(native, steps_for(tmp_path, barrier), fake_clock, seconds_per_capture=2, max_captures=24)
        def build(settings, *, trace, **_):
            device.trace = trace
            app = NavigationApp.from_runtime(device, navigator=create_navigator(settings), trace=trace)
            register_guards(app, settings)
            return app
        if entrypoint == 'cli':
            monkeypatch.setattr(bootstrap, 'create_app', build)
            assert cli.main(['run', 'monthly', '--times', '1', '--config-dir', str(tmp_path)]) == 0
        else:
            service = ConsoleService(tmp_path, app_builder=build, start_scheduler=False,
                                     discovery_runner=lambda *a, **kw: None)
            try:
                service.add_device({'id':'replay', 'identity':'replay-' + tmp_path.name,
                                    'serial':'127.0.0.1:26388', 'config_file':'config.toml'})
                service.enqueue('replay', task='monthly', times=1)
                service.start_device('replay')
                deadline = monotonic() + 12
                while monotonic() < deadline:
                    item, = service.get_queue('replay')
                    if item['status'] in ('done', 'failed'):
                        break
                    sleep(.05)
                assert item['status'] == ('failed' if barrier else 'done'), item
            finally:
                service.close()
    notices = tmp_path / '.maaplus/plugin-notifications/moon-trial.jsonl'
    hooks = [json.loads(line)['hook'] for line in notices.read_text().splitlines()]
    assert hooks == (['on_failure_report', 'on_task_finished'] if barrier else ['on_task_finished'])
    assert len(device.actions) == (0 if barrier else 4)
