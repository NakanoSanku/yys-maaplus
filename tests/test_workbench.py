from contextlib import contextmanager
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import base64

from fastapi.testclient import TestClient
from maa.pipeline import JOCR
from PIL import Image
import pytest

from yys.console.workbench import Workbench, RevisionConflict, BEGIN
from yys.ui.configuration import describe, apply_configuration, validate_definition


def png(size=(1280, 720)):
    buf = BytesIO()
    Image.new('RGB', size, 'white').save(buf, 'PNG')
    return buf.getvalue()


@pytest.fixture
def bench(tmp_path):
    directory = tmp_path / 'yys/ui/screens/mail'
    directory.mkdir(parents=True)
    (directory / 'mail.py').write_text('''from maa.pipeline import JOCR
from maaplus import UI
SCREEN_ID = 'mail'
class MailUI(UI):
    label = JOCR(expected=['邮件'], roi=(10, 20, 100, 50), threshold=.85)
LOCATORS = {'label': MailUI.label, 'alias': MailUI.label}
CLICK_AREAS = {'label': (5, 6, 10, 20)}
# BEGIN SCREEN CUSTOMIZATIONS
# Human edits must survive.
''', encoding='utf-8')
    marker = JOCR(expected=['邮件'], roi=(10, 20, 100, 50), threshold=.85)
    screen = SimpleNamespace(SCREEN_NAME='邮箱', FIXTURES=(), LOCATORS={'label': marker, 'alias': marker},
                             __file__=str(directory / 'mail.py'), SCENARIO='mail', SCENARIO_NAME='邮箱',
                             CLICK_AREAS={'label': (5, 6, 10, 20)})
    return Workbench(tmp_path, source_root=tmp_path, screens={'mail': screen})


def test_save_is_revision_checked_preserves_source_and_does_not_mutate_running_objects(bench):
    page = bench.page('mail')
    assert page['source'] == 'yys/ui/screens/mail/mail.py'
    assert bench.catalog()['screens'][0]['scenario'] == 'mail'
    change = deepcopy(page['locators']['label'])
    change['params']['roi'] = [20, 30, 40, 50]
    saved = bench.save('mail', page['revision'], {'label': change})
    assert saved['restart_required']
    assert saved['locators']['alias']['params']['roi'] == [20, 30, 40, 50]
    assert bench.screens['mail'].LOCATORS['label'].roi == (10, 20, 100, 50)
    source = (bench.root / 'yys/ui/screens/mail/mail.py').read_text(encoding='utf-8')
    assert '# Human edits must survive.' in source and source.count(BEGIN) == 1
    assert list((bench.store / 'backups/mail').glob('*.py'))
    with pytest.raises(RevisionConflict):
        bench.save('mail', page['revision'], {'label': change})
    assert (bench.root / 'yys/ui/screens/mail/mail.py').read_text(encoding='utf-8') == source
    # The actual page import on the next process applies saved parameters to all aliases.
    namespace = {'__package__': 'yys.ui.screens.mail'}
    exec(compile(source, 'mail.py', 'exec'), namespace)
    assert namespace['MailUI'].label is namespace['LOCATORS']['alias']
    assert namespace['MailUI'].label.roi == (20, 30, 40, 50)


def test_screen_source_cannot_escape_screen_directory(bench):
    bench.screens['mail'].__file__ = str(bench.root / 'config.py')
    with pytest.raises(ValueError, match='路径无效'):
        bench.page('mail')


def test_upload_geometry_crop_and_path_boundaries(bench):
    stored = bench.upload(base64.b64encode(png()).decode())
    assert stored['width'] == 1280
    assert bench.image_file(stored['id']).is_file()
    cropped = bench.crop_template('mail', stored['id'], [20, 30, 40, 50])
    with Image.open(bench.template_file(cropped['template'])) as image:
        assert image.size == (40, 50)
    for path in ('../secret.png', '/outside.png', 'C:/outside.png'):
        with pytest.raises(ValueError):
            bench.template_file(path)
    with pytest.raises(ValueError):
        bench.image_file('../secret')
    with pytest.raises(ValueError, match='1280'):
        bench.store_image(png((640, 360)))
    with pytest.raises(ValueError):
        bench.upload('not base64!')
    with pytest.raises(ValueError):
        bench.fixture_image('mail', '../../config.toml')


def test_template_upload_keeps_small_image_dimensions_and_catalog_paths(bench):
    data = base64.b64encode(png((30, 20))).decode()
    result = bench.upload_template('mail', data)
    assert result['template'].startswith('workbench/mail/')
    assert bench.upload_template('mail', data) == result
    with Image.open(bench.template_file(result['template'])) as image:
        assert image.size == (30, 20)
    (bench.root / 'resource/image/ignore.txt').write_text('not an image')
    assert bench.template_catalog() == {'templates': [result['template']]}
    assert bench.page('mail')['saved_keys'] == []
    with pytest.raises(ValueError, match='1280'):
        bench.upload_template('mail', base64.b64encode(png((1281, 20))).decode())
    with pytest.raises(ValueError):
        bench.upload_template('mail', 'invalid')
    with pytest.raises(KeyError):
        bench.upload_template('../outside', data)


def test_draft_test_is_isolated_and_reports_boxes_and_text(bench):
    seen = []
    class Runtime:
        def match(self, marker, image, **kwargs):
            seen.append((marker.roi, image.shape))
            return SimpleNamespace(box=(20, 30, 40, 50), boxes=[(20, 30, 40, 50)], score=.95,
                                   text='邮件', texts=['邮件'])
    @contextmanager
    def runtime():
        yield Runtime()
    bench.runtime_factory = runtime
    image = bench.store_image(png())
    page = bench.page('mail')
    change = deepcopy(page['locators']['label'])
    change['params']['roi'] = [20, 30, 40, 50]
    result = bench.test('mail', image['id'], {'label': change}, ['label'])
    assert result['results'][0]['text'] == '邮件'
    assert seen == [((20, 30, 40, 50), (720, 1280, 3))]
    assert bench.page('mail')['revision'] == page['revision']
    assert bench.screens['mail'].LOCATORS['label'].roi == (10, 20, 100, 50)


@pytest.mark.parametrize('region', [[-1, 0, 10, 10], [1200, 0, 100, 50], [0, 0, 10.1, 30], [True, 0, 10, 10]])
def test_invalid_regions_do_not_write(bench, region):
    page = bench.page('mail')
    change = deepcopy(page['locators']['label'])
    change['params']['roi'] = region
    with pytest.raises(ValueError):
        bench.save('mail', page['revision'], {'label': change})
    assert bench.page('mail')['revision'] == page['revision']


def test_new_ocr_and_alias_conflicts(bench):
    page = bench.page('mail')
    new = describe(JOCR(expected=['新按钮'], roi=(0, 0, 100, 100)))
    saved = bench.save('mail', page['revision'], {'新按钮': new})
    assert saved['locators']['新按钮']['params']['expected'] == ['新按钮']
    change = deepcopy(page['locators']['label']); change['params']['threshold'] = .2
    with pytest.raises(ValueError, match='不能冲突'):
        bench.save('mail', saved['revision'], {'label': change, 'alias': page['locators']['alias']})


def test_http_admin_boundary_and_errors(bench, monkeypatch):
    from yys.console.api import create_app
    from yys.console.service import ConsoleService
    from yys.console import workbench as workbench_api
    monkeypatch.setattr(workbench_api, 'Workbench', lambda workspace: bench)
    service = ConsoleService(bench.root, start_scheduler=False)
    try:
        app = create_app(service, lan=True, lan_ips=['192.168.1.10'])
        with TestClient(app) as client:
            assert client.get('/api/developer/screens').json()['screens'][0]['id'] == 'mail'
            assert client.get('/api/developer/screens/missing').status_code == 404
            assert client.get('/api/developer/templates?path=../config.toml').status_code == 400
            assert client.get('/api/developer/templates/catalog').json() == {'templates': []}
            uploaded = client.post('/api/developer/screens/mail/templates', json={'data': base64.b64encode(png((20, 10))).decode()})
            assert uploaded.status_code == 200
            assert uploaded.json()['template'] in client.get('/api/developer/templates/catalog').json()['templates']
            assert client.post('/api/developer/screens/mail/save', json={'revision': 'old'}).status_code == 409
            token = app.state.lan_auth.pairing_token
        with TestClient(app, client=('192.168.1.30', 50000)) as remote:
            assert remote.post('/api/auth/pair', json={'token': token}).status_code == 200
            assert remote.get('/api/developer/screens').status_code == 403
            assert remote.post('/api/developer/images', json={'data': ''}).status_code == 403
    finally:
        service.close()


@pytest.mark.native
def test_real_template_recognition_from_uploaded_screenshot(tmp_path):
    from yys.bootstrap import ROOT
    bench = Workbench(tmp_path)
    image = bench.store_image((ROOT / 'tests/fixtures/live/spirit/20261112T151707_094120.png').read_bytes())
    result = bench.test('spirit_challenge', image['id'], {}, ['御灵挑战按钮'])
    assert result['results'][0]['hit']
    assert result['results'][0]['box']
