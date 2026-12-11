"""Read retained screenshots and their annotations without running any device code."""
import base64
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
import json
from math import isfinite
from pathlib import Path, PurePosixPath
import re
from stat import S_IFMT, S_IFREG
from struct import Struct
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as ZipDataError

from PIL import Image

from .paths import within_project


@dataclass
class ReplayFrame:
    name: str
    pixels: bytes
    events: list = field(default_factory=list)
    task: str = ''
    report: str = ''


_IMAGE = {'.png', '.webp', '.jpg', '.jpeg'}
_IMAGE_FORMATS = ('PNG', 'JPEG', 'WEBP')
_MAX_FRAMES = 100
_MAX_PIXELS = 8_000_000
_MAX_FILES = 2048
_MAX_BYTES = 64 * 1024**2
_MAX_IMAGE_BYTES = 8 * 1024**2
_MAX_EVIDENCE_BYTES = 2 * 1024**2
_MAX_SUMMARY_BYTES = 256 * 1024
_MAX_EVENTS_PER_FRAME = 512
_ZIP_FOOTER = Struct('<4s4H2LH')
_EVENT_FIELDS = {
    'recognition': ('name', 'hit', 'box', 'roi', 'score'),
    'controller.action': ('action', 'point', 'points'),
    'battle.defeat': ('name', 'box'),
    'navigation.scene': ('scene',),
    'task.phase': ('phase',),
    'task.progress': ('completed', 'target'),
    'task.done': ('completed', 'target'),
    'task.failed': ('completed', 'target'),
    'guard.handled': ('guard', 'decision'),
    'task.guard': ('guard', 'decision'),
    'logic.step': ('phase',),
}


def _member_limit(name):
    path = PurePosixPath(name)
    if path.name == 'summary.json':
        return _MAX_SUMMARY_BYTES
    if path.name == 'evidence.jsonl':
        return _MAX_EVIDENCE_BYTES
    if path.parent.name == 'images' and path.suffix.lower() in _IMAGE:
        return _MAX_IMAGE_BYTES
    return 0


def _read_limited(handle, limit, expected=None):
    data = handle.read(limit + 1)
    if len(data) > limit or (expected is not None and len(data) != expected):
        raise ValueError('回放文件超出大小限制或大小与文件清单不符')
    return data


def _check_zip_index(handle, size):
    if size > _MAX_BYTES:
        raise ValueError('回放 ZIP 超过 64 MB')
    handle.seek(max(0, size - 65557))
    tail = handle.read(65557)
    offset = tail.rfind(b'PK\x05\x06')
    if offset < 0 or len(tail) - offset < _ZIP_FOOTER.size:
        raise ValueError('回放 ZIP 目录无效')
    _, disk, start, disk_count, count, index_size, _, comment = _ZIP_FOOTER.unpack_from(tail, offset)
    if (disk or start or disk_count != count or count > _MAX_FILES or index_size > 1024**2
            or offset + _ZIP_FOOTER.size + comment != len(tail)
            or (offset >= 20 and tail[offset - 20:offset - 16] == b'PK\x06\x07')):
        raise ValueError('回放 ZIP 文件数量或目录超出限制')


def _zip_frames(source):
    with source.open('rb') as handle:
        handle.seek(0, 2)
        _check_zip_index(handle, handle.tell())
        with ZipFile(handle) as archive:
            entries = archive.infolist()
            if len(entries) > _MAX_FILES or sum(entry.file_size for entry in entries) > _MAX_BYTES:
                raise ValueError('回放 ZIP 解压后超过 64 MB 或文件数量超出限制')
            members = {}
            seen = set()
            for entry in entries:
                name = entry.orig_filename
                path = PurePosixPath(name)
                if (not path.parts or path.is_absolute() or '..' in path.parts
                        or any(char in name for char in '\\:\0') or name in seen):
                    raise ValueError('回放 ZIP 包含不安全或重复的路径')
                seen.add(name)
                limit = _member_limit(name)
                if limit and not entry.is_dir():
                    if (entry.file_size > limit or entry.file_size > 250 * max(1, entry.compress_size)
                            or S_IFMT(entry.external_attr >> 16) not in (0, S_IFREG)
                            or entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                        raise ValueError('回放 ZIP 条目超出限制或格式无效')
                    members[name] = entry

            def read(name):
                entry = members[name]
                with archive.open(entry) as stream:
                    return _read_limited(stream, _member_limit(name), entry.file_size)

            return _read_members(members, read)


def _directory_members(source):
    members = {}
    count = 0
    total = 0
    for path in source.rglob('*'):
        count += 1
        if count > _MAX_FILES:
            raise ValueError('回放目录文件过多')
        name = path.relative_to(source).as_posix()
        limit = _member_limit(name)
        if limit and path.is_file() and not path.is_symlink():
            try:
                resolved = within_project(path, source)
            except ValueError:
                continue
            size = resolved.stat().st_size
            total += size
            if size > limit or total > _MAX_BYTES:
                raise ValueError('回放目录文件超出大小限制')
            members[name] = resolved, size
    return members


def _read_directory_member(source, members, name):
    path, size = members[name]
    with within_project(path, source).open('rb') as stream:
        return _read_limited(stream, _member_limit(name), size)


def _directory_frames(source):
    members = _directory_members(source)
    return _read_members(members, lambda name: _read_directory_member(source, members, name))


def _open_frame(pixels):
    try:
        image = Image.open(BytesIO(pixels), formats=_IMAGE_FORMATS)
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError('回放截图格式或尺寸不受支持') from error
    if image.width * image.height > _MAX_PIXELS or getattr(image, 'n_frames', 1) != 1:
        image.close()
        raise ValueError('回放截图必须为单帧且不超过 800 万像素')
    return image


def _frame_reports(names):
    images = {}
    reports = {}
    for name in names:
        path = PurePosixPath(name)
        if path.suffix.lower() in _IMAGE:
            images.setdefault(path.parent, []).append(name)
        elif path.name == 'evidence.jsonl' or path.name == 'summary.json' and str(path.with_name('evidence.jsonl')) not in names:
            reports[name] = path.parent
    count = 0
    for evidence, parent in sorted(reports.items()):
        local = sorted(images.get(parent / 'images', ()))
        count += len(local)
        if count > _MAX_FRAMES:
            raise ValueError('回放最多包含 100 张截图')
        yield evidence, parent, local


def read_directory_frame(source, index):
    """Read the selected picture without loading other pictures or their logs."""
    source = Path(source).resolve()
    members = _directory_members(source)
    names = [name for _, _, images in _frame_reports(members) for name in images]
    if not 0 <= index < len(names):
        raise IndexError(index)
    name = names[index]
    return ReplayFrame(PurePosixPath(name).name, _read_directory_member(source, members, name))


def _read_members(names, read):
    frames = []
    for evidence, parent, images in _frame_reports(names):
        summary = str(parent / 'summary.json')
        task = ''
        if summary in names:
            try:
                metadata = json.loads(read(summary))
                if isinstance(metadata, dict) and isinstance(metadata.get('task'), str):
                    task = metadata['task'][:128]
            except (ValueError, UnicodeError):
                pass
        local = []
        for name in images:
            pixels = read(name)
            with _open_frame(pixels):
                local.append(ReplayFrame(PurePosixPath(name).name, pixels, task=task, report=str(parent)))
        if not local:
            continue
        frames.extend(local)
        if not evidence.endswith('.jsonl'):
            continue
        by_name = {frame.name: frame for frame in local}
        by_digest = {PurePosixPath(frame.name).stem.rsplit('-', 1)[-1]: frame for frame in local}
        assigned = local[0]
        for line in read(evidence).decode('utf-8-sig').splitlines():
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if not isinstance(row, dict) or not isinstance(row.get('event'), str) or row['event'] not in _EVENT_FIELDS:
                continue
            filename = PurePosixPath(str(row.get('raw_path') or row.get('debug_path') or '').replace('\\', '/')).name
            digest = row.get('image_sha256')
            shared = by_digest.get(digest) if isinstance(digest, str) else None
            assigned = by_name.get(filename) or shared or assigned
            if len(assigned.events) < _MAX_EVENTS_PER_FRAME:
                assigned.events.append(row)
    return frames


def read_frames(source):
    source = Path(source).resolve()
    try:
        if source.is_file() and source.suffix.lower() == '.zip':
            frames = _zip_frames(source)
        elif source.is_dir():
            frames = _directory_frames(source)
        else:
            raise ValueError('找不到回放目录或 ZIP')
    except (BadZipFile, RuntimeError, EOFError, ZipDataError, RecursionError) as error:
        raise ValueError('回放包文件无法读取') from error
    if not frames:
        raise ValueError('该运行没有含截图的故障或跳过报告')
    return frames


def _safe_event(row, known):
    # Do not embed raw logs, arbitrary fields, filenames, config, metadata or exception strings.
    kind = row['event']
    result = {'event': kind}
    for key in _EVENT_FIELDS[kind]:
        value = row.get(key)
        if key in ('name', 'guard', 'phase', 'scene', 'decision', 'action'):
            if not isinstance(value, str) or len(value) > 80:
                continue
            if key == 'name' and value not in known:
                continue
            if not re.fullmatch(r'[\w. /·-]{1,80}', value) or re.search(r'(?:token|secret|password|api.?key)', value, re.I):
                continue
        elif key in ('roi', 'box', 'point', 'points'):
            if not isinstance(value, (list, tuple)):
                continue
            sizes = (2,) if key == 'point' else (4,)
            if key == 'points':
                if not all(isinstance(p, (list, tuple)) and len(p)==2 and all(type(n) is int for n in p)
                           for p in value[:64]):
                    continue
                value = value[:64]
            elif len(value) not in sizes or not all(type(n) is int for n in value):
                continue
        elif type(value) not in (int, float, bool):
            continue
        elif isinstance(value, float) and not isfinite(value):
            continue
        result[key] = value
    return result


def frame_metadata(frames):
    from .ui import locator_symbols
    known = locator_symbols().keys()
    result = []
    for index, frame in enumerate(frames):
        with _open_frame(frame.pixels) as src:
            width, height = src.size
        result.append({'index': index, 'width': width, 'height': height,
                       'events': [_safe_event(row, known) for row in frame.events]})
    return result


def frame_webp(frame):
    with _open_frame(frame.pixels) as src:
        clean = BytesIO()
        src.convert('RGB').save(clean, format='WEBP', quality=92)
        return clean.getvalue()


def html_for(frames):
    slides = frame_metadata(frames)
    for slide, frame in zip(slides, frames):
        slide['image'] = base64.b64encode(frame_webp(frame)).decode()
    data = json.dumps(slides, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
    return _VIEWER.replace('__POLICY__', replay_content_policy()).replace('__FRAMES__', data)


_VIEWER = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="__POLICY__">
<title>运行回放</title><style>
*{box-sizing:border-box}body{margin:auto;background:#12151b;color:#f4f5f6;font:16px/1.5 system-ui,sans-serif;max-width:1120px;padding:16px}
h1{font-size:22px;margin:0}header,nav{display:flex;align-items:center;gap:12px;margin:12px 0}output{margin-left:auto}
svg{display:block;width:100%;background:#20252b}button{font:inherit;padding:4px 12px;background:#263344;color:white;border:1px solid #8194a6;border-radius:4px}
input{flex:1;min-width:0}li{overflow-wrap:anywhere}ol{max-height:180px;overflow:auto;margin-top:8px}
</style><header><h1>运行回放</h1><output id="pos"></output></header>
<svg id="screen" aria-label="截图及识别和输入标注"><defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10" fill="#ffbd62"/></marker></defs><image id="shot"/><g id="layer"></g></svg>
<nav><button id="prev">上一帧</button><input id="seek" type="range" min="0" value="0" aria-label="关键帧"><button id="next">下一帧</button></nav>
<details open><summary>识别与操作记录</summary><ol id="events"></ol></details>
<script type="application/json" id="data">__FRAMES__</script><script>
const frames=JSON.parse(document.getElementById('data').textContent),q=id=>document.getElementById(id),seek=q('seek');
seek.max=frames.length-1;
function el(tag,attrs){const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);q('layer').append(n);return n;}
function show(index){index=Math.max(0,Math.min(frames.length-1,index));seek.value=index;let f=frames[index];
q('prev').disabled=!index;q('next').disabled=index===frames.length-1;q('pos').textContent=(index+1)+' / '+frames.length;
q('screen').setAttribute('viewBox',[0,0,f.width,f.height].join(' '));q('shot').setAttribute('width',f.width);q('shot').setAttribute('height',f.height);
q('shot').setAttribute('href','data:image/webp;base64,'+f.image);q('layer').replaceChildren();q('events').replaceChildren();
for(const e of f.events){const label=[e.name,e.scene,e.phase,e.guard,e.decision,e.action].filter(Boolean).join(' · ');
for(const k of ['roi','box']){const a=e[k];if(a&&a[2]&&a[3]){el('rect',{x:a[0],y:a[1],width:a[2],height:a[3],fill:'none',stroke:k==='roi'?'#a5cfff':'#6bffb1','stroke-width':2,'stroke-dasharray':k==='roi'?'7 4':'none'});if(k==='box'){el('text',{x:a[0],y:Math.max(16,a[1]-3),fill:'white',stroke:'#20252b','paint-order':'stroke'}).textContent=label+(typeof e.score==='number'?' '+e.score.toFixed(2):'');}}}
if(e.point)el('circle',{cx:e.point[0],cy:e.point[1],r:9,fill:'none',stroke:'#ffbd62','stroke-width':3});
if(e.points&&e.points.length>1)el('polyline',{points:e.points.map(p=>p.join(',')).join(' '),fill:'none',stroke:'#ffbd62','stroke-width':4,'marker-end':'url(#arrow)'});
const li=document.createElement('li');li.textContent=e.event+(label?' · '+label:'')+(e.hit===false?' · 未命中':'');q('events').append(li);}}
seek.oninput=()=>show(+seek.value);q('prev').onclick=()=>show(+seek.value-1);q('next').onclick=()=>show(+seek.value+1);show(0);
</script></html>'''


def replay_content_policy():
    script = _VIEWER.split('<script>')[1].split('</script>')[0]
    digest = base64.b64encode(sha256(script.encode('utf-8')).digest()).decode('ascii')
    return (f"default-src 'none'; script-src 'sha256-{digest}'; style-src 'unsafe-inline'; img-src data:; "
            "base-uri 'none'; form-action 'none'")
