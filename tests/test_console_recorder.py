from io import BytesIO
import json
from types import SimpleNamespace
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
import pytest

from yys.console.api import create_app
from yys.console.recorder import Recorder, encode, suggest
from yys.console.recorder_api import guided_smoke
from yys.console.service import ConsoleService


class CaptureDevice:
    def __init__(self, root):
        self.workspace_dir = root
        self.stamp = 0
        self.taps = []
        self.fail_once = False
        frame = Image.new('RGB', (1280, 720), (230, 183, 30))
        frame.paste((40, 20, 230), (194, 99, 207, 114))
        out = BytesIO()
        frame.save(out, 'PNG')
        self.image = out.getvalue()

    def _ensure_device(self, device):
        assert device == 'test'
        return SimpleNamespace(id=device, serial='fixture', config_file='config.toml', adb_path='adb')

    def get_screenshot_png(self, device):
        self._ensure_device(device)
        return self.image, str(self.stamp)

    def capture_screenshot(self, device):
        if self.fail_once:
            self.fail_once = False
            raise ValueError('画面暂不可用')
        self.stamp += 1
        return {'captured_at': str(self.stamp)}

    def send_device_input(self, device, gesture, *, expected_frame, on_attempt):
        assert expected_frame == str(self.stamp)
        on_attempt()
        self.taps.append(gesture.point)


def test_recorder_pair_crops_export_and_idempotent_controls(tmp_path):
    dev = CaptureDevice(tmp_path)
    recorder = Recorder(dev, delay=lambda _seconds: None)
    sid = recorder.begin('test')['id']
    assert recorder.begin('test')['id'] == sid
    for i, role in enumerate(('title', 'challenge', 'settlement', 'entry', 'entry_title')):
        data = {'role':role, 'request_id':str(i),'captured_at':str(dev.stamp),'send_input':i==1,
                'confirm_input':i==1,'x':201,'y':109}
        result = recorder.record('test', sid, data)
        assert recorder.record('test', sid, data) == result
        assert len(result['steps']) == i+1
    assert dev.taps == [(201,109)]
    assert dev.stamp == 2
    first = result['steps'][0]
    refined = [*first['box'][:2], first['box'][2]-1, first['box'][3]]
    recorder.edit('test', sid, 0, {**first, 'box':refined})
    with pytest.raises(ValueError, match='包含'):
        recorder.edit('test',sid,0,{**first,'roi':[0,0,3,3]})
    event = recorder.export('test',sid,'session_one','event')
    assert event['event_id']=='session_one' and len(event['digest'])==64
    assert {'entry', 'entry_title'} <= set(event['markers'])
    with pytest.raises(ValueError, match='已存在'):
        recorder.export('test',sid,'session_one','event')
    fixture = recorder.export('test',sid,'example_scene','fixture')
    assert fixture['path'] == '.maaplus/recordings/example_scene'
    destination = tmp_path / fixture['path']
    assert len(list(destination.glob('*.png')))==10
    assert json.loads((destination/'expected.json').read_text('utf8'))['01-before.png']['locators']['title']['box']==refined
    for frame in destination.glob('*.png'):
        with Image.open(frame) as image:
            assert image.size==(1280,720)
    with pytest.raises(ValueError):
        recorder.export('test',sid,'../outside','fixture')
    dev.fail_once=True
    next_mark={**data,'captured_at':str(dev.stamp),'request_id':'after-failure','send_input':True,'confirm_input':True}
    result = recorder.record('test',sid,next_mark)
    assert result['steps'][-1]['has_after']
    assert recorder.record('test',sid,next_mark) == result
    assert len(dev.taps)==2


def test_recorder_waits_for_cloud_transition_before_retaining_after_frame(tmp_path):
    dev = CaptureDevice(tmp_path)
    solid = (64, 37, 110)
    frames = iter([*(Image.new('RGB', (1280, 720), color) for color in ((225, 229, 233), (145, 157, 187))),
                   Image.new('RGB', (1280, 720), solid), Image.new('RGB', (1280, 720), solid)])
    sleeps = []
    recorder = Recorder(dev, delay=sleeps.append)
    session = recorder.begin('test')['id']
    capture = dev.capture_screenshot

    def show_transition(device):
        dev.image = encode(next(frames))
        return capture(device)

    dev.capture_screenshot = show_transition
    mark = {'role': 'entry', 'request_id': 'cloud', 'captured_at': '0', 'send_input': True, 'x': 200, 'y': 100}
    with pytest.raises(ValueError, match='0–5000'):
        recorder.record('test', session, {**mark, 'settle_ms': True})
    assert not dev.taps
    with pytest.raises(ValueError, match='请确认'):
        recorder.record('test', session, mark)
    mark['confirm_input'] = True
    assert len(recorder.record('test', session, mark)['steps']) == 1
    assert dev.taps == [(200, 100)] and dev.stamp == 4
    assert sleeps == [1.8, .3, .3, .3]
    step = recorder.get('test', session).steps[0]
    with Image.open(BytesIO(step.after)) as image:
        assert image.getpixel((200, 100)) == solid


def test_recorder_adaptive_box_contains_small_icon_and_large_button():
    image = Image.new('RGB', (1280, 720), (18, 22, 30))
    draw = ImageDraw.Draw(image)
    draw.rectangle((4, 5, 22, 19), fill=(190, 185, 120))
    draw.rounded_rectangle((520, 285, 684, 344), radius=12, fill=(190, 185, 120))
    draw.rectangle((585, 306, 626, 324), fill=(50, 45, 42))
    small, small_roi = suggest(image, 13, 10)
    large, large_roi = suggest(image, 602, 316)
    assert small[2:] == [32, 24]
    assert 164 <= large[2] <= 220 and 59 <= large[3] <= 110
    for box, region, expected in ((small, small_roi, (4, 5, 22, 19)), (large, large_roi, (520, 285, 684, 344))):
        x, y, w, h = box
        left, top, right, bottom = expected
        assert x <= left < right < x + w <= 1280 and y <= top < bottom < y + h <= 720
        rx, ry, rw, rh = region
        assert 0 <= rx <= x and 0 <= ry <= y and x + w <= rx + rw <= 1280 and y + h <= ry + rh <= 720


def test_recorder_serves_repository_export_as_a_session_bound_zip(tmp_path, monkeypatch):
    from yys.console import recorder as recording

    repo = tmp_path / 'source'
    library = repo / 'tests' / 'fixtures' / 'live'
    library.mkdir(parents=True)
    (repo / '.git').mkdir()
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    monkeypatch.setattr(recording, 'SOURCE_ROOT', repo)
    device = CaptureDevice(workspace)
    service = ConsoleService(workspace, start_scheduler=False)
    service.add_device({'id': 'test', 'serial': 'fake'})
    monkeypatch.setattr(service, 'get_screenshot_png', device.get_screenshot_png)
    monkeypatch.setattr(service, 'capture_screenshot', device.capture_screenshot)
    with TestClient(create_app(service, owns_service=True)) as client:
        base = '/api/devices/test/recordings'
        session = client.post(base).json()
        assert session['repository_export']
        url = f"{base}/{session['id']}"
        response = client.post(url + '/steps', json={'request_id': 'first', 'role': 'title', 'x': 200, 'y': 100,
                                                   'captured_at': '0'})
        assert response.is_success, response.text
        payload = {'kind': 'fixture', 'name': 'smoke_draft', 'target': 'repository'}
        response = client.post(url + '/export', json=payload)
        assert response.json()['path'] == 'tests/fixtures/drafts/smoke_draft'
        assert not list(library.iterdir())
        assert (repo / response.json()['path'] / 'expected.json').is_file()
        assert client.get(url + '/exports/unknown').status_code == 404
        archive = client.get(url + '/exports/smoke_draft')
        assert archive.headers['content-disposition'] == 'attachment; filename="smoke_draft.zip"'
        with ZipFile(BytesIO(archive.content)) as zipped:
            assert set(zipped.namelist()) == {f'smoke_draft/{name}' for name in ('expected.json', '01-before.png', '01-after.png')}
        assert client.delete(url).is_success
        assert client.get(url + '/exports/smoke_draft').status_code == 404


def test_guided_smoke_requires_exact_registered_serial_and_keeps_checks_read_only(tmp_path,monkeypatch):
    dev=CaptureDevice(tmp_path)
    dev.pool=SimpleNamespace(get=lambda _id: SimpleNamespace(status_snapshot=lambda:{'state':'idle'}))
    dev._config_path_for=lambda **args: tmp_path/'config.toml'
    dev.get_config=lambda **args:{'raw_toml':'schema_version = 1\n'}
    for payload in ({'serial':'other','confirm':True},{'serial':'fixture','confirm':1},{'serial':'fixture','confirm':True,'navigate':True}):
        with pytest.raises(ValueError):
            guided_smoke(dev,'test',payload)
    def run(settings,*,serial,output,navigate,cold_start):
        assert settings.device.live_check_serials==(serial,) and serial=='fixture'
        assert not navigate and not cold_start and not settings.device.auto_repair_display
        assert output.is_relative_to(tmp_path)
        return {'passed':True,'checks':{'connection':{'status':'passed'}}}
    monkeypatch.setattr('yys.smoke.run',run)
    assert guided_smoke(dev,'test',{'serial':'fixture','confirm':True})['checks']=={'connection':'passed'}
