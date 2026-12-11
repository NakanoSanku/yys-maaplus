"""Read stable release metadata and verify locally downloaded Windows release assets."""
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


RELEASES = 'https://github.com/NakanoSanku/yys-maaplus/releases'
_API = 'https://api.github.com/repos/NakanoSanku/yys-maaplus/releases/latest'
_VERSION = re.compile(r'v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})')
_CHECKSUM = re.compile(r'([a-f0-9]{64})  ([A-Za-z0-9][A-Za-z0-9._-]{1,159}\.(?:zip|exe|whl))')
CHECKSUMS = 'SHA256SUMS.txt'
SIGNATURE = 'SHA256SUMS.txt.sig'


def checksum_bytes(path):
    with Path(path).open('rb') as stream:
        data = stream.read(16 * 1024 + 1)
    if len(data) > 16 * 1024:
        raise ValueError('发布校验清单过大')
    return data


def checksum_entries(data):
    entries = {}
    seen = set()
    for line in data.decode('ascii').splitlines():
        match = _CHECKSUM.fullmatch(line)
        if not match or match[2].lower() in seen:
            raise ValueError('发布校验清单包含不支持的文件名或重复记录')
        entries[match[2]] = match[1]
        seen.add(match[2].lower())
    if not entries:
        raise ValueError('发布校验清单缺少软件包')
    return entries


def asset_sha256(path):
    digest = sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def verify_release_asset(asset, checksums, signature, public_key):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if not re.fullmatch(r'[a-fA-F0-9]{64}', public_key):
        raise ValueError('请提供从独立渠道核对过的 64 位十六进制 Ed25519 发布公钥')
    asset = Path(asset)
    data = checksum_bytes(checksums)
    with Path(signature).open('rb') as stream:
        signed = stream.read(65)
    if len(signed) != 64:
        raise ValueError('发布签名长度不正确')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(signed, data)
    except InvalidSignature as error:
        raise ValueError('发布清单 Ed25519 验签失败') from error
    entries = checksum_entries(data)
    if asset.name not in entries:
        raise ValueError('安装包文件名不在已签名清单中，请保留下载时的名称')
    digest = asset_sha256(asset)
    if digest != entries[asset.name]:
        raise ValueError('安装包 SHA-256 与签名清单不符')
    return digest


def release_version(*, check=False):
    current = version('yys-maaplus')
    result = {'current': current, 'releases_url': RELEASES, 'latest': '', 'update_available': False,
              'verification': {'manifest': CHECKSUMS, 'signature': SIGNATURE, 'command': 'yys verify-release'}}
    if not check:
        return result
    request = Request(_API, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'yys-maaplus'})
    try:
        with urlopen(request, timeout=4) as response:  # noqa: S310 - fixed GitHub HTTPS endpoint
            data = json.loads(response.read(1 << 20))
    except HTTPError as error:
        if error.code == 404:
            return result
        raise ValueError('暂时无法查询 GitHub 发布版本') from None
    except (URLError, OSError, ValueError):
        raise ValueError('暂时无法查询 GitHub 发布版本') from None
    tag = data.get('tag_name') if isinstance(data, dict) else None
    latest = _VERSION.fullmatch(tag) if isinstance(tag, str) else None
    installed = _VERSION.match(current)
    if latest and installed:
        result.update(latest=latest[0].removeprefix('v'),
                      update_available=tuple(map(int, latest.groups())) > tuple(map(int, installed.groups())))
    return result
