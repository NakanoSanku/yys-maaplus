"""Verify the packaged assets and sign the exact published checksum manifest."""
import argparse
import os
from pathlib import Path
import re

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from yys.atomic_io import atomic_write_bytes
from yys.version_info import CHECKSUMS, SIGNATURE, asset_sha256, checksum_bytes, checksum_entries


def sign(directory, tag, private_hex, public_hex):
    if not re.fullmatch(r'v\d{1,6}\.\d{1,6}\.\d{1,6}', tag):
        raise ValueError('发布标签须采用 vMAJOR.MINOR.PATCH')
    if not re.fullmatch(r'[a-fA-F0-9]{64}', private_hex) or not re.fullmatch(r'[a-fA-F0-9]{64}', public_hex):
        raise ValueError('发布流程需要已配置的 Ed25519 私钥与公钥')
    key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(private_hex))
    if key.public_key().public_bytes_raw().hex() != public_hex.lower():
        raise ValueError('发布签名密钥与存档公钥不匹配')
    version = tag[1:]
    data = checksum_bytes(directory / CHECKSUMS)
    entries = checksum_entries(data)
    windows = f'YYS-MaaPlus-{version}-Windows'
    wheels = [name for name in entries if re.fullmatch(rf'yys_maaplus-{re.escape(version)}-[\w.-]+\.whl', name)]
    if len(wheels) != 1 or set(entries) != {f'{windows}.zip', f'{windows}-Setup.exe', *wheels}:
        raise ValueError('发布产物的版本、名称或数量与标签不符')
    for name, expected in entries.items():
        if asset_sha256(directory / name) != expected:
            raise ValueError(f'发布产物 SHA-256 校验失败（{name}）')
    atomic_write_bytes(directory / SIGNATURE, key.sign(data))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('tag')
    args = parser.parse_args()
    sign(args.directory, args.tag, os.environ.get('YYS_RELEASE_ED25519_PRIVATE_KEY', ''),
         os.environ.get('YYS_RELEASE_ED25519_PUBLIC_KEY', ''))
