"""Signed, data-only community ZIP bundles and a rollbackable local catalog."""

from base64 import b64decode
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
import stat
from struct import Struct
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as CompressionError

from .atomic_io import atomic_write_bytes


MAX_ARCHIVE = 16 * 1024**2
MAX_MEMBER = 4 * 1024**2
MAX_CONTENT = 24 * 1024**2
MAX_FILES = 24
KINDS = {'quiz': 'questions.json', 'event': 'event.toml', 'skin': 'skin.json', 'souls': 'rules.json'}
_SIGNATURE_PREFIX = b'YYSPACK1\x00'
_SIGNATURE_BYTES = 64
_ZIP_END = Struct('<4s4H2LH')
_ID = re.compile(r'[a-z0-9][a-z0-9_-]{0,47}\Z')
_VERSION = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,47}\Z')
_DIGEST = re.compile(r'[a-f0-9]{64}\Z')
_ASSET = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,70}\.(?:png|toml|json)\Z')
_MANIFEST_FIELDS = {'schema', 'id', 'version', 'kind', 'title', 'public_key', 'files'}
_MAX_INSTALLED = 64
_MAX_VERSIONS = 8
_CRYPTO_IMPORT_ERROR = '无法加载 cryptography，请运行 uv sync 安装或修复签名依赖'
logger = logging.getLogger(__name__)


def _json(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'), sort_keys=True, allow_nan=False).encode('utf-8')


def _unique_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('资源包 JSON 包含重复字段')
        result[key] = value
    return result


def _read_json(data):
    try:
        return json.loads(data, object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError) as error:
        raise ValueError('资源包 JSON 格式无效') from error


def _matches(regex, value):
    return isinstance(value, str) and regex.fullmatch(value) is not None


def _manifest(value):
    if (not isinstance(value, dict) or value.keys() != _MANIFEST_FIELDS
            or type(value['schema']) is not int or value['schema'] != 1 or not _matches(_ID, value['id'])
            or not _matches(_VERSION, value['version']) or not isinstance(value['kind'], str) or value['kind'] not in KINDS
            or not isinstance(value['title'], str) or not 1 <= len(value['title'].strip()) <= 100
            or any(ord(char) < 32 for char in value['title']) or not _matches(_DIGEST, value['public_key'])):
        raise ValueError('资源包清单格式无效')
    entries = value['files']
    if (not isinstance(entries, dict) or not 1 <= len(entries) < MAX_FILES
            or KINDS[value['kind']] not in entries or 'manifest.json' in entries or
            any(not _matches(_ASSET, name) or not _matches(_DIGEST, digest) for name, digest in entries.items())):
        raise ValueError('资源包文件清单无效')
    return value


def _index(archive):
    entries = archive.infolist()
    if not 2 <= len(entries) <= MAX_FILES:
        raise ValueError('资源包条目数量超出限制')
    seen, size = set(), 0
    for row in entries:
        name = row.filename
        mode = (row.external_attr >> 16) & 0xFFFF
        basename = name.partition('.')[0].lower()
        # Flat, declarative names keep ZIP entries portable across Windows and POSIX.
        if (name != row.orig_filename or not _matches(_ASSET, name) or name.lower() in seen
                or basename in {'con', 'prn', 'aux', 'nul'} or re.fullmatch(r'(?:com|lpt)\d', basename)
                or stat.S_IFMT(mode) not in (0, stat.S_IFREG) or row.flag_bits & 1
                or row.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
            raise ValueError('资源包含禁止的路径、文件类型或重复条目')
        if (row.file_size > MAX_MEMBER or row.file_size < 1
                or row.file_size > 128 * max(1, row.compress_size) + 32768):
            raise ValueError('资源包条目超出解压限制')
        seen.add(name.lower())
        size += row.file_size
    if 'manifest.json' not in seen or size > MAX_CONTENT:
        raise ValueError('资源包缺少清单或解压尺寸超出限制')
    return {item.filename: item for item in entries}


def _read_member(archive, member, limit):
    if not 1 <= member.file_size <= limit:
        raise ValueError('资源包条目超出解压限制')
    with archive.open(member) as stream:
        raw = stream.read(member.file_size + 1)
    if len(raw) != member.file_size:
        raise ValueError('资源包条目与声明尺寸不符')
    return raw


def _validate_assets(manifest, content):
    kind = manifest['kind']
    main = KINDS[kind]
    if kind == 'event':
        from .plugins import _parse

        try:
            event = _parse(manifest['id'], content[main], content.__getitem__)
        except KeyError as error:
            raise ValueError('资源包缺少活动引用的图片') from error
        if content.keys() != {main, *event.images}:
            raise ValueError('资源包包含活动未引用的文件')
        return
    if content.keys() != {main}:
        raise ValueError('此类资源包仅支持一个声明文件')
    value = _read_json(content[main])
    if kind == 'quiz':
        from .demon_quiz import validate_bank

        validate_bank(value)
    elif kind == 'souls':
        from .soul_scoring import Rules

        if not isinstance(value, dict):
            raise ValueError('御魂评分预设须为规则对象')
        Rules.read(value)
    else:
        from .ui.skin_calibration import LABELS, _decode

        labels = value.get('labels') if isinstance(value, dict) else None
        version = value.get('schema_version', 1) if isinstance(value, dict) else None
        if (not isinstance(labels, dict) or not labels or labels.keys() - set(LABELS)
                or value.keys() - {'schema_version', 'labels'} or type(version) is not int or version != 1):
            raise ValueError('庭院皮肤预设格式无效')
        for variant in labels.values():
            if (not isinstance(variant, dict) or variant.keys() - {'png', 'box', 'threshold'}
                    or not _decode(variant) or not b64decode(variant['png'], validate=True).startswith(b'\x89PNG\r\n\x1a\n')):
                raise ValueError('庭院皮肤预设含无效的 PNG 或定位范围')


@dataclass(frozen=True)
class VerifiedPack:
    manifest: dict
    assets: dict
    digest: str

    @property
    def fingerprint(self):
        return sha256(bytes.fromhex(self.manifest['public_key'])).hexdigest()


def verify(data):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as error:
        raise RuntimeError(_CRYPTO_IMPORT_ERROR) from error

    if (not isinstance(data, bytes) or len(data) > MAX_ARCHIVE or not data.startswith(b'PK\x03\x04')
            or data[-(_SIGNATURE_BYTES + len(_SIGNATURE_PREFIX)):-_SIGNATURE_BYTES] != _SIGNATURE_PREFIX):
        raise ValueError('资源包格式无效或缺少 Ed25519 签名')
    comment_size = _SIGNATURE_BYTES + len(_SIGNATURE_PREFIX)
    ending = len(data) - comment_size - _ZIP_END.size
    if ending < 0:
        raise ValueError('资源包缺少目录')
    signature, disk, directory_disk, here, total, size, offset, comment = _ZIP_END.unpack_from(data, ending)
    if (signature != b'PK\x05\x06' or disk or directory_disk or here != total or not 2 <= total <= MAX_FILES
            or not 1 <= size <= 32768 or offset < 4 or offset + size != ending or comment != comment_size):
        raise ValueError('资源包 ZIP 目录超出限制或格式无效')
    try:
        with ZipFile(BytesIO(data), allowZip64=False) as archive:
            if archive.comment != data[-(_SIGNATURE_BYTES + len(_SIGNATURE_PREFIX)):]:
                raise ValueError('资源包签名位置无效')
            index = _index(archive)
            if 'manifest.json' not in index:
                raise ValueError('资源包缺少清单')
            manifest_bytes = _read_member(archive, index['manifest.json'], 32 * 1024)
            manifest = _manifest(_read_json(manifest_bytes))
            key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(manifest['public_key']))
            key.verify(data[-_SIGNATURE_BYTES:], data[:-_SIGNATURE_BYTES])
            if index.keys() - {'manifest.json'} != manifest['files'].keys():
                raise ValueError('资源包条目与清单不符')
            content = {}
            remaining = MAX_CONTENT - len(manifest_bytes)
            for name, expected in manifest['files'].items():
                raw = _read_member(archive, index[name], min(MAX_MEMBER, remaining))
                remaining -= len(raw)
                if sha256(raw).hexdigest() != expected:
                    raise ValueError('资源包文件校验失败')
                content[name] = raw
    except InvalidSignature as error:
        raise ValueError('Ed25519 签名验证失败') from error
    except (BadZipFile, EOFError, OSError, OverflowError, RuntimeError, CompressionError) as error:
        raise ValueError('资源包 ZIP 结构损坏') from error
    from PIL import Image

    try:
        _validate_assets(manifest, content)
    except Image.DecompressionBombError as error:
        raise ValueError('资源包图片尺寸超过限制') from error
    return VerifiedPack(manifest, content, sha256(data).hexdigest())


def build(private, *, identity, version, kind, title, assets):
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as error:
        raise RuntimeError(_CRYPTO_IMPORT_ERROR) from error

    if not isinstance(private, Ed25519PrivateKey):
        raise ValueError('需提供 Ed25519 私钥')
    manifest = _manifest({'schema': 1, 'id': identity, 'version': version, 'kind': kind, 'title': title,
                          'public_key': private.public_key().public_bytes_raw().hex(),
                          'files': {name: sha256(raw).hexdigest() for name, raw in assets.items()}})
    _validate_assets(manifest, assets)
    payload = BytesIO()
    with ZipFile(payload, mode='w', compression=ZIP_DEFLATED, allowZip64=False) as archive:
        archive.writestr('manifest.json', _json(manifest))
        for name, raw in sorted(assets.items()):
            archive.writestr(name, raw)
        archive.comment = _SIGNATURE_PREFIX + bytes(_SIGNATURE_BYTES)
    data = payload.getvalue()[:-_SIGNATURE_BYTES]
    signed = data + private.sign(data)
    verify(signed)
    return signed


def _read_file(path, limit):
    with path.open('rb') as file:
        data = file.read(limit + 1)
    if len(data) > limit:
        raise ValueError('资源包文件超出大小限制')
    return data


@lru_cache(maxsize=3)
def _read_verified(path, digest, revision):
    pack = verify(_read_file(path, MAX_ARCHIVE))
    if pack.digest != digest:
        raise ValueError('已安装的资源包和本机记录不一致')
    return pack


@dataclass(frozen=True)
class InstalledPack:
    identity: str
    kind: str
    digest: str
    pack: VerifiedPack | None


class PackStore:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()

    def path(self, *names):
        path = self.workspace.joinpath('.maaplus', 'packs', *names)
        if path.resolve() != path:
            raise ValueError('资源包文件指向工作区以外')
        return path

    @contextmanager
    def _exclusive(self):
        path = self.path('write.lock')
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a+b') as handle:
            handle.seek(0)
            if os.name == 'nt':
                import msvcrt
                acquire = lambda: msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                release = lambda: msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                acquire = lambda: fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                release = lambda: fcntl.flock(handle, fcntl.LOCK_UN)
            try:
                acquire()
            except OSError as error:
                raise ValueError('已有资源包更新，请稍后重试') from error
            try:
                yield
            finally:
                handle.seek(0)
                release()

    def _index(self):
        path = self.path('installed.json')
        rows = _read_json(_read_file(path, 96 * 1024)) if path.exists() else {}
        if (not isinstance(rows, dict) or len(rows) > _MAX_INSTALLED
                or any(not _matches(_ID, key) or not isinstance(row, dict) or row.keys() != {'kind', 'versions'}
                       or not isinstance(row['kind'], str) or row['kind'] not in KINDS or not isinstance(row['versions'], list)
                       or not 1 <= len(row['versions']) <= _MAX_VERSIONS
                       or any(not _matches(_DIGEST, value) for value in row['versions']) for key, row in rows.items())):
            raise ValueError('资源包安装状态无效')
        return rows

    def trusted(self):
        path = self.path('trusted.json')
        keys = _read_json(_read_file(path, 24 * 1024)) if path.exists() else {}
        if (not isinstance(keys, dict) or len(keys) > 128
                or any(not _matches(_DIGEST, key) or not isinstance(value, str) for key, value in keys.items())):
            raise ValueError('维护者公钥环无效')
        return keys

    def _archive(self, identity, kind, digest):
        try:
            path = self.path('archives', digest + '.yyspack')
            stat_info = path.stat()
            if not stat.S_ISREG(stat_info.st_mode):
                return None
            revision = (stat_info.st_ino, stat_info.st_mtime_ns, stat_info.st_ctime_ns, stat_info.st_size)
            pack = _read_verified(path, digest, revision)
        except (OSError, ValueError):
            return None
        if pack.manifest['id'] == identity and pack.manifest['kind'] == kind:
            return pack
        return None

    def active(self, identity, *, kind=None):
        row = self._index().get(identity)
        if not row or (kind and row['kind'] != kind):
            return None
        return self._archive(identity, row['kind'], row['versions'][-1])

    def installed(self, *, kind=None):
        return [identity for identity, row in self._index().items() if not kind or row['kind'] == kind]

    def records(self, *, kind=None):
        for identity, row in self._index().items():
            asset_kind = row['kind']
            if kind is not None and asset_kind != kind:
                continue
            digest = row['versions'][-1]
            yield InstalledPack(identity, asset_kind, digest, self._archive(identity, asset_kind, digest))

    def preview(self, pack):
        return self._preview(pack, self._index().get(pack.manifest['id']))

    def _preview(self, pack, row):
        manifest = pack.manifest
        prior = self._archive(manifest['id'], row['kind'], row['versions'][-1]) if row else None
        before = prior.manifest['files'] if prior else {}
        after = manifest['files']
        identity = manifest['public_key']
        keyring = self.trusted()
        return {**manifest, 'sha256': pack.digest, 'fingerprint': pack.fingerprint,
                'trusted': identity in keyring, 'signer': keyring.get(identity, ''),
                'previous_version': prior.manifest['version'] if prior else '',
                'previous_unavailable': bool(row and prior is None),
                'changes': [{'path': name, 'state': 'removed' if name not in after else 'added' if name not in before
                             else 'unchanged' if before[name] == after[name] else 'changed'}
                            for name in sorted(before.keys() | after.keys())]}

    def install(self, data, *, allow_untrusted=False, expected=''):
        pack = verify(data)
        if expected and expected != pack.digest:
            raise ValueError('资源包与预览不一致')
        manifest = pack.manifest
        identity = manifest['id']
        with self._exclusive():
            rows = self._index()
            previous = rows.get(identity)
            preview = self._preview(pack, previous)
            if not preview['trusted'] and allow_untrusted is not True:
                raise ValueError('签名公钥未加入本机信任环，须核对指纹并明确确认')
            if identity not in rows and len(rows) >= _MAX_INSTALLED:
                raise ValueError('已达可同时安装的资源包上限')
            if previous and previous['kind'] != manifest['kind']:
                raise ValueError('同一资源包 ID 不可更改资产类型')
            versions = list(previous['versions']) if previous else []
            versions = [saved for saved in versions if saved != pack.digest] + [pack.digest]
            rows[identity] = {'kind': manifest['kind'], 'versions': versions[-_MAX_VERSIONS:]}
            atomic_write_bytes(self.path('archives', pack.digest + '.yyspack'), data)
            self._commit_index(rows)
        self._invalidate(manifest['kind'])
        return preview

    def rollback(self, identity, *, expected=''):
        if not _matches(_ID, identity):
            raise ValueError('资源包 ID 无效')
        with self._exclusive():
            rows = self._index()
            row = rows.get(identity)
            if not row:
                raise ValueError('资源包尚未安装')
            versions = row['versions']
            if expected and versions[-1] != expected:
                raise ValueError('资源包已更新，请刷新后再次确认')
            versions.pop()
            while versions and self._archive(identity, row['kind'], versions[-1]) is None:
                versions.pop()
            if not versions:
                del rows[identity]
            self._commit_index(rows)
        self._invalidate(row['kind'])
        return {'id': identity, 'active': versions[-1] if versions else ''}

    def _commit_index(self, rows):
        atomic_write_bytes(self.path('installed.json'), _json(rows))
        referenced = {digest for row in rows.values() for digest in row['versions']}
        try:
            folder = self.path('archives')
            if not folder.is_dir():
                return
            for path in folder.iterdir():
                if (path.suffix == '.yyspack' and _matches(_DIGEST, path.stem)
                        and path.stem not in referenced and not path.is_symlink() and path.is_file()):
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        logger.debug('无法回收旧资源包 %s', path.name, exc_info=True)
        except (OSError, ValueError):
            logger.debug('无法扫描旧资源包目录', exc_info=True)

    @staticmethod
    def _invalidate(kind):
        if kind == 'skin':
            from .ui.skin_calibration import invalidate_skin_profiles

            invalidate_skin_profiles()


def register_cli(parser):
    commands = parser.add_subparsers(dest='pack_command', required=True)
    for name in ('verify', 'preview', 'install'):
        command = commands.add_parser(name)
        command.add_argument('source', type=Path)
        command.add_argument('--config-dir', type=Path, default=Path.cwd())
        if name == 'install':
            command.add_argument('--allow-untrusted', action='store_true', help='明确接受未加入信任环的签名')
    rollback = commands.add_parser('rollback')
    rollback.add_argument('id')
    rollback.add_argument('--config-dir', type=Path, default=Path.cwd())
    sign = commands.add_parser('sign', help='用已有的 Ed25519 PEM 私钥签名纯数据包')
    sign.add_argument('--key', type=Path, required=True)
    sign.add_argument('--id', required=True)
    sign.add_argument('--version', required=True)
    sign.add_argument('--title', required=True)
    sign.add_argument('--kind', choices=KINDS, required=True)
    sign.add_argument('output', type=Path)
    sign.add_argument('assets', type=Path, nargs='+')


def command(args):
    if args.pack_command == 'sign':
        try:
            from cryptography.hazmat.primitives.serialization import load_pem_private_key
        except ImportError as error:
            raise RuntimeError(_CRYPTO_IMPORT_ERROR) from error

        if (len(args.assets) >= MAX_FILES or len({file.name.lower() for file in args.assets}) != len(args.assets)
                or args.output.suffix != '.yyspack'
                or args.output.resolve() in {file.resolve() for file in [args.key, *args.assets]}):
            raise ValueError('请选择有限的不同资产文件和独立的 .yyspack 输出路径')
        private = load_pem_private_key(_read_file(args.key, 16384), password=None)
        assets = {file.name: _read_file(file, MAX_MEMBER) for file in args.assets}
        if sum(map(len, assets.values())) > MAX_CONTENT:
            raise ValueError('资源包文件总大小超出限制')
        data = build(private, identity=args.id, version=args.version, kind=args.kind, title=args.title, assets=assets)
        atomic_write_bytes(args.output, data)
        return {'path': str(args.output), 'sha256': sha256(data).hexdigest()}
    store = PackStore(args.config_dir)
    if args.pack_command == 'rollback':
        return store.rollback(args.id)
    data = _read_file(args.source, MAX_ARCHIVE)
    if args.pack_command == 'install':
        return store.install(data, allow_untrusted=args.allow_untrusted)
    pack = verify(data)
    if args.pack_command == 'verify':
        return {**pack.manifest, 'sha256': pack.digest, 'fingerprint': pack.fingerprint,
                'trusted': pack.manifest['public_key'] in store.trusted()}
    return store.preview(pack)
