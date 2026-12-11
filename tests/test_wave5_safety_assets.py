from hashlib import sha256
from io import BytesIO
import json
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
import pytest

from tools.release.sign_release import sign
from yys import vault
from yys.console.api import create_app
from yys.console.service import ConsoleService
from yys.demon_quiz import answers_for, bank_summary, validate_bank
from yys.pack_format import _read_member
from yys.version_info import CHECKSUMS, SIGNATURE, verify_release_asset


def test_resource_member_read_has_a_limit_and_compares_read_size():
    class Stream(BytesIO):
        def read(self, count=-1):
            assert count == 5
            return super().read(count)

    member = SimpleNamespace(file_size=4)
    assert _read_member(SimpleNamespace(open=lambda _: Stream(b'four')), member, 8) == b'four'
    with pytest.raises(ValueError, match='声明尺寸'):
        _read_member(SimpleNamespace(open=lambda _: Stream(b'extra')), member, 8)
    with pytest.raises(ValueError, match='解压限制'):
        _read_member(SimpleNamespace(), member, 3)


@pytest.mark.skipif(not vault.available(), reason='DPAPI requires Windows')
def test_feishu_verification_token_alone_is_encrypted_at_rest(tmp_path):
    service = ConsoleService(tmp_path, start_scheduler=False)
    token = 'fixture-verification-token'
    with TestClient(create_app(service, owns_service=True)) as client:
        result = client.put('/api/bots/feishu', json={'verification_token': token})
        assert result.is_success
        assert token not in result.text
        raw = service.remote_bots.path.read_text(encoding='utf-8')
        assert token not in raw
        plain, encrypted = vault.unwrap(json.loads(raw))
        assert encrypted and plain['channels']['feishu']['verification_token'] == token


def test_release_verifies_tagged_assets_and_rejects_changed_download(tmp_path):
    key = Ed25519PrivateKey.generate()
    private = key.private_bytes_raw().hex()
    public = key.public_key().public_bytes_raw().hex()
    files = ['YYS-MaaPlus-0.1.0-Windows.zip', 'YYS-MaaPlus-0.1.0-Windows-Setup.exe',
             'yys_maaplus-0.1.0-py3-none-any.whl']
    digest = sha256(b'release asset fixture').hexdigest()
    for name in files:
        (tmp_path / name).write_bytes(b'release asset fixture')
    checksums = tmp_path / CHECKSUMS
    checksums.write_bytes(''.join(f'{digest}  {name}\n' for name in files).encode('ascii'))
    signature = tmp_path / SIGNATURE
    with pytest.raises(ValueError, match='标签不符'):
        sign(tmp_path, 'v0.1.1', private, public)
    assert not signature.exists()
    sign(tmp_path, 'v0.1.0', private, public)
    asset = tmp_path / files[0]
    assert verify_release_asset(asset, checksums, signature, public) == digest
    asset.write_bytes(b'wrong download')
    with pytest.raises(ValueError, match='SHA-256'):
        verify_release_asset(asset, checksums, signature, public)
    checksums.write_bytes(checksums.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='验签失败'):
        verify_release_asset(asset, checksums, signature, public)


def test_quiz_aliases_do_not_inflate_question_count_or_relax_numbers():
    question = {'question': '测试任务第1次奖励是多少？', 'aliases': ['测试任务第一次奖励是多少？'], 'answer': '三枚'}
    assert bank_summary([question, question]) == {'questions': 1, 'aliases': 1}
    bank = validate_bank([question])
    assert answers_for('测试任务第１次奖励是多少？', bank) == {'三枚'}
    assert not answers_for('测试任务第2次奖励是多少？', bank)
    with pytest.raises(ValueError, match='冲突答案'):
        validate_bank([question, {'question': question['aliases'][0], 'answer': '六枚'}])
