from base64 import b64encode
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from PIL import Image
import pytest

from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.demon_quiz import answers_for, load_bank, normalize
from yys.pack_format import PackStore, build, verify
from yys.persistence import Journal, journal_scope
from yys.plugins import EventStore
from yys.settings import PluginSettings, Settings


def json_data(value):
    return json.dumps(value, ensure_ascii=False).encode('utf-8')


def quiz(private, version, answer, *, identity='sample-quiz'):
    bank = {'questions': [{'question': '签名包离线验收题目', 'answer': answer}]}
    return build(private, identity=identity, version=version, kind='quiz', title='离线题库',
                 assets={'questions.json': json_data(bank)})


def test_every_byte_is_authenticated_and_zip_entries_are_declarative():
    key = Ed25519PrivateKey.generate()
    data = quiz(key, 'v1', '验证')
    verify(data)
    for index in range(len(data)):
        changed = data[:index] + bytes([data[index] ^ 1]) + data[index + 1:]
        with pytest.raises(ValueError):
            verify(changed)
    for malicious in ('../questions.json', 'asset.py', r'C:\other.json', 'con.json'):
        source = BytesIO()
        with ZipFile(source, 'w') as archive:
            valid = verify(data).manifest
            assets = {'questions.json': b'[]', malicious: b'fixture'}
            manifest = {**valid, 'files': {key: sha256(raw).hexdigest() for key, raw in assets.items()}}
            archive.writestr('manifest.json', json_data(manifest))
            for name, raw in assets.items():
                archive.writestr(name, raw)
            archive.comment = b'YYSPACK1\x00' + bytes(64)
        envelope = source.getvalue()[:-64]
        with pytest.raises(ValueError, match='禁止'):
            verify(envelope + key.sign(envelope))


def test_trust_prompt_revision_and_rollback_update_quiz_catalog(tmp_path):
    store = PackStore(tmp_path)
    private = Ed25519PrivateKey.generate()
    first, second = quiz(private, 'v1', '第一版'), quiz(private, 'v2', '第二版')
    p1, p2 = verify(first), verify(second)
    with pytest.raises(ValueError, match='公钥'):
        store.install(first)
    store.install(first, allow_untrusted=True, expected=p1.digest)
    assert answers_for('签名包离线验收题目', load_bank(tmp_path)) == {normalize('第一版')}
    store.path('trusted.json').write_bytes(json_data({p1.manifest['public_key']: '离线测试维护者'}))
    assert store.preview(p2)['changes'] == [{'path': 'questions.json', 'state': 'changed'}]
    with pytest.raises(ValueError, match='预览'):
        store.install(second, expected=p1.digest)
    assert store.install(second, expected=p2.digest)['trusted']
    assert answers_for('签名包离线验收题目', load_bank(tmp_path)) == {normalize('第二版')}
    with pytest.raises(ValueError, match='已更新'):
        store.rollback('sample-quiz', expected=p1.digest)
    rollback = store.rollback('sample-quiz', expected=p2.digest)
    assert rollback['active'] == p1.digest
    assert answers_for('签名包离线验收题目', load_bank(tmp_path)) == {normalize('第一版')}
    assert store.rollback('sample-quiz')['active'] == ''
    assert store.active('sample-quiz') is None


def test_each_asset_kind_is_reusable_and_signed_event_still_needs_local_approval(tmp_path):
    key = Ed25519PrivateKey.generate()
    store = PackStore(tmp_path)
    assets = {'event.toml': Path('examples/events/moon-trial.toml').read_bytes()}
    assets.update((path.name, path.read_bytes()) for path in Path('examples/events/moon-trial').glob('*.png'))
    event = build(key, identity='signed-trial', version='v1', kind='event', title='示例活动签名包', assets=assets)
    store.install(event, allow_untrusted=True)
    configured = replace(Settings(), plugins=PluginSettings(enabled=True, event_id='signed-trial'))
    events = EventStore(tmp_path)
    item, = events.catalog()
    assert item['event_id'] == 'signed-trial' and not item['approved']
    with pytest.raises(ValueError, match='审批'):
        events.selected(configured)
    events.approve('signed-trial', item['digest'])
    assert events.selected(configured).event.id == 'signed-trial'
    rules = build(key, identity='score', version='v1', kind='souls', title='御魂评分',
                  assets={'rules.json': json_data({'targets': ['速度']})})
    store.install(rules, allow_untrusted=True)
    raw = store.active('score').assets['rules.json']
    assert json.loads(raw)['targets'] == ['速度']
    crop = BytesIO()
    screenshot = next(Path('tests/fixtures/live/courtyard').glob('*.png'))
    with Image.open(screenshot) as image:
        image.crop((640, 30, 790, 155)).save(crop, 'PNG')
    calibration = {'labels': {'探索': {'box': [640, 30, 150, 125],
                                  'png': b64encode(crop.getvalue()).decode(), 'threshold': .85}}}
    skin = build(key, identity='theme', version='v1', kind='skin', title='庭院校准',
                 assets={'skin.json': json_data(calibration)})
    store.install(skin, allow_untrusted=True)
    assert store.active('theme').manifest['kind'] == 'skin'


def test_admin_preview_install_download_and_rollback(tmp_path):
    key = Ed25519PrivateKey.generate()
    data = quiz(key, 'v1', '验证')
    service = ConsoleService(tmp_path, start_scheduler=False)
    with TestClient(create_app(service, owns_service=True)) as client:
        binary = {'Content-Type': 'application/octet-stream'}
        preview = client.post('/api/packs/preview', content=data, headers=binary)
        assert preview.is_success, preview.text
        note = preview.json()
        request = '/api/packs/install?expected=' + note['sha256']
        assert client.post(request, content=data, headers=binary).status_code == 400
        assert client.post(request + '&allow_untrusted=true', content=data, headers=binary).is_success
        assert client.get('/api/packs').json()['items'][0]['id'] == 'sample-quiz'
        asset = client.get('/api/packs/sample-quiz/assets/questions.json')
        assert asset.headers['Content-Disposition'] == 'attachment; filename="questions.json"'
        assert client.post('/api/packs/sample-quiz/rollback', json={'expected': note['sha256']}).is_success
        assert client.get('/api/packs').json()['items'] == []


@pytest.mark.parametrize('damage', ['missing', 'corrupt'])
def test_catalog_isolates_bad_package_and_same_version_can_be_reinstalled(tmp_path, damage):
    store = PackStore(tmp_path)
    key = Ed25519PrivateKey.generate()
    first = quiz(key, 'v1', '稳定版')
    second = quiz(key, 'v2', '覆盖版')
    other = quiz(key, 'v1', '独立包', identity='unrelated-quiz')
    store.install(first, allow_untrusted=True)
    store.install(second, allow_untrusted=True)
    store.install(other, allow_untrusted=True)
    second_digest = verify(second).digest
    archive = store.path('archives', second_digest + '.yyspack')
    assert store.active('sample-quiz').digest == second_digest
    if damage == 'missing':
        archive.unlink()
    else:
        archive.write_bytes(b'unreadable archive')
    assert store.active('sample-quiz') is None
    service = ConsoleService(tmp_path, start_scheduler=False)
    with TestClient(create_app(service, owns_service=True)) as client:
        headers = {'Content-Type': 'application/octet-stream'}
        current = client.get('/api/packs')
        assert current.status_code == 200
        assert [row['id'] for row in current.json()['items']] == ['unrelated-quiz']
        assert current.json()['unavailable'] == [{'id': 'sample-quiz', 'kind': 'quiz', 'sha256': second_digest}]
        assert client.get('/api/packs/sample-quiz/assets/questions.json').status_code == 404
        preview = client.post('/api/packs/preview', content=second, headers=headers)
        assert preview.is_success and preview.json()['previous_unavailable']
        request = '/api/packs/install?allow_untrusted=true&expected=' + second_digest
        assert client.post(request, content=second, headers=headers).is_success
        assert store.active('sample-quiz').manifest['version'] == 'v2'
        assert client.get('/api/packs').json()['unavailable'] == []
        result = client.post('/api/packs/sample-quiz/rollback', json={'expected': second_digest})
        assert result.is_success and result.json()['active'] == verify(first).digest
        assert not archive.exists()


def test_rollback_skips_corrupt_history_and_archive_collection_keeps_referenced_versions(tmp_path):
    from yys.pack_format import _MAX_VERSIONS

    store = PackStore(tmp_path)
    key = Ed25519PrivateKey.generate()
    digests = []
    for number in range(_MAX_VERSIONS + 2):
        data = quiz(key, 'v1', f'不同内容{number}')
        store.install(data, allow_untrusted=True)
        digests.append(verify(data).digest)
    archives = store.path('archives')
    retained = set(digests[-_MAX_VERSIONS:])
    assert {path.stem for path in archives.glob('*.yyspack')} == retained
    store.path('archives', digests[-2] + '.yyspack').write_bytes(b'corrupt version')
    note = archives / 'notes.yyspack'
    note.write_bytes(b'user file')
    assert store.rollback('sample-quiz', expected=digests[-1])['active'] == digests[-3]
    assert note.read_bytes() == b'user file'
    assert {path.stem for path in archives.glob('*.yyspack')} == (retained - set(digests[-2:])) | {'notes'}


def test_failed_catalog_commit_preserves_the_current_archive(tmp_path, monkeypatch):
    import yys.pack_format as pack_format

    store = PackStore(tmp_path)
    key = Ed25519PrivateKey.generate()
    first, second = quiz(key, 'v1', '原始版本'), quiz(key, 'v1', '替换内容')
    store.install(first, allow_untrusted=True)
    existing = pack_format.atomic_write_bytes

    def write(path, data):
        if path.name == 'installed.json':
            raise PermissionError('catalog is busy')
        existing(path, data)

    monkeypatch.setattr(pack_format, 'atomic_write_bytes', write)
    with pytest.raises(PermissionError, match='catalog is busy'):
        store.install(second, allow_untrusted=True)
    assert store.active('sample-quiz').digest == verify(first).digest
    monkeypatch.setattr(pack_format, 'atomic_write_bytes', existing)
    store.install(second, allow_untrusted=True)
    assert store.rollback('sample-quiz', expected=verify(second).digest)['active'] == verify(first).digest


def test_installed_skin_profile_is_scoped_to_workspace_and_loses_access_on_rollback(tmp_path):
    from yys.replay_device import load_frame
    from yys.ui.skin_calibration import calibrated_label_box, invalidate_skin_profiles

    store = PackStore(tmp_path)
    key = Ed25519PrivateKey.generate()
    screenshot = next(Path('tests/fixtures/live/courtyard').glob('*.png'))

    def entry(box):
        x, y, width, height = box
        crop = BytesIO()
        with Image.open(screenshot) as image:
            image.crop((x, y, x + width, y + height)).save(crop, 'PNG')
        return {'box': list(box), 'png': b64encode(crop.getvalue()).decode()}

    community, local = (640, 30, 150, 125), (625, 35, 155, 130)
    profile = {'labels': {'探索': entry(community)}, 'schema_version': 1}
    for invalid in (True, 1.0, '1', 2):
        with pytest.raises(ValueError, match='庭院皮肤预设格式'):
            build(key, identity='theme', version='v1', kind='skin', title='庭院校准',
                  assets={'skin.json': json_data({**profile, 'schema_version': invalid})})
    data = build(key, identity='theme', version='v1', kind='skin', title='庭院校准',
                 assets={'skin.json': json_data(profile)})
    store.install(data, allow_untrusted=True)
    frame = SimpleNamespace(image=load_frame(screenshot))
    with journal_scope(tmp_path / 'another-workspace' / '.maaplus/state/devices/device'):
        assert calibrated_label_box(frame, '探索') is None
    with journal_scope(tmp_path / '.maaplus/state/devices/device'):
        assert calibrated_label_box(frame, '探索') == community
        Journal('skin_profile').write({'labels': {'探索': entry(local)}})
        invalidate_skin_profiles()
        assert calibrated_label_box(frame, '探索') == local
    with journal_scope(tmp_path / '.maaplus/state/devices/another-device'):
        assert calibrated_label_box(frame, '探索') == community
        store.rollback('theme')
        assert calibrated_label_box(frame, '探索') is None


def test_soul_scoring_cli_consumes_the_installed_rule_set(tmp_path, capsys):
    from yys.cli import main
    from yys.soul_scoring import dry_report

    store = PackStore(tmp_path)
    assets = {'rules.json': json_data({'schema_version': 1, 'weights': {'速度': 5}, 'targets': ['速度']})}
    data = build(Ed25519PrivateKey.generate(), identity='score', version='v1', kind='souls', title='御魂评分',
                 assets=assets)
    store.install(data, allow_untrusted=True)
    report = tmp_path / 'observed.json'
    sample = {'key': '御魂-1', 'set_name': '破势', 'slot': 1, 'stars': 6, 'level': 0, 'locked': False,
              'discarded': False, 'main': '攻击', 'substats': ['速度+2'], 'substat_count': 1}
    report.write_bytes(json_data({'souls': [sample]}))
    assert main(['souls', 'score', str(report), '--config-dir', str(tmp_path), '--pack', 'score']) == 0
    output = json.loads(capsys.readouterr().out)
    assert output['rules_pack'] == 'score' and output['items'][0]['score'] == 10
    assert dry_report(report, workspace=tmp_path)['items'][0]['score'] == 10
    report.write_bytes(json_data({'souls': [sample], 'rules': {'weights': {'速度': 1}}}))
    assert dry_report(report, workspace=tmp_path)['items'][0]['score'] == 2
    assert dry_report(report, workspace=tmp_path, pack_id='score')['items'][0]['score'] == 10
    store.rollback('score')
    with pytest.raises(ValueError, match='未安装或归档不可读'):
        dry_report(report, workspace=tmp_path, pack_id='score')
