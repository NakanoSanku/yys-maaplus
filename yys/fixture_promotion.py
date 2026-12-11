"""Check a reviewed crop in an isolated native matcher before exporting fixture assets."""

import json
import re
import subprocess
import sys
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from PIL import Image

_SLUG = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}')
_PNG = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,120}\.png')


def _root(workspace, kind):
    if kind not in ('tour', 'recording'):
        raise ValueError('未知截图批次类型')
    return workspace / '.maaplus' / ('capture-tours' if kind == 'tour' else 'recordings')


def _folder(workspace, kind, name):
    root = _root(workspace, kind).resolve()
    if not _SLUG.fullmatch(name):
        raise ValueError('截图批次编号无效')
    folder = (root / name).resolve()
    if folder.parent != root or not folder.is_dir():
        raise KeyError(name)
    return folder


def batches(workspace):
    rows = []
    for kind in ('tour', 'recording'):
        root = _root(workspace, kind)
        if not root.is_dir():
            continue
        for directory in sorted(root.iterdir(), reverse=True)[:60]:
            if directory.is_symlink() or not directory.is_dir() or not _SLUG.fullmatch(directory.name):
                continue
            if kind == 'tour':
                path = directory / 'tour-report.json'
                if path.is_symlink() or not path.is_file() or path.stat().st_size > 512_000:
                    continue
                try:
                    report = json.loads(path.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if not isinstance(report, dict) or not isinstance(rows_here := report.get('scenes'), list):
                    continue
                frames = [row for row in rows_here if isinstance(row, dict) and row.get('status') in ('captured', 'mismatch')
                          and isinstance(row.get('image'), str) and _PNG.fullmatch(row['image'])]
            else:
                frames = [{'key': path.stem, 'scene': path.stem, 'image': path.name}
                          for path in sorted(directory.glob('*.png'))[:36] if _PNG.fullmatch(path.name)]
            if frames:
                rows.append({'id': directory.name, 'kind': kind, 'frames': frames})
    return rows


def reviewed_frame(workspace, kind, name, filename):
    folder = _folder(workspace, kind, name)
    if not _PNG.fullmatch(filename):
        raise ValueError('实拍文件名无效')
    file = (folder / filename).resolve()
    if file.parent != folder or not file.is_file() or file.stat().st_size > 5 * 1024**2:
        raise KeyError(filename)
    with Image.open(file) as image:
        if image.format != 'PNG' or image.size != (1280, 720):
            raise ValueError('需要完整的 1280×720 实拍 PNG')
        image.verify()
    return file


def _fixture_manifest(project, screen, key, scene):
    declared = [project / entry for entry in screen.FIXTURES if entry.startswith('tests/fixtures/live/')]
    if exact := next((path for path in declared if path.parent.name == key), None):
        return exact
    for path in declared:
        if path.is_file() and any(row.get('scene') == scene for row in json.loads(path.read_text(encoding='utf-8')).values()):
            return path
    if declared:
        return declared[0]
    raise ValueError('该界面尚未登记回归样本清单')


def _box(value, name):
    if (not isinstance(value, (tuple, list)) or len(value) != 4
            or any(type(part) is not int for part in value)):
        raise ValueError(f'{name}须包含四个整数')
    x, y, width, height = value
    if x < 0 or y < 0 or width < 8 or height < 8 or x + width > 1280 or y + height > 720:
        raise ValueError(f'{name}超出可用的 1280×720 画面区域')
    return x, y, width, height


@dataclass(frozen=True)
class Candidate:
    name: str
    key: str
    crop: tuple[int, int, int, int]
    roi: tuple[int, int, int, int]

    @classmethod
    def from_body(cls, document):
        from .capture_tour import TOUR_SCREENS
        name, key = document.get('marker'), document.get('scene')
        if not isinstance(name, str) or not _SLUG.fullmatch(name) or not isinstance(key, str) or key not in TOUR_SCREENS:
            raise ValueError('请选择有效的场景和标识名称')
        crop = _box(document.get('crop'), '模板选区')
        roi = _box(document.get('roi'), '搜索区域')
        if (roi[0] > crop[0] or roi[1] > crop[1] or roi[0] + roi[2] < crop[0] + crop[2]
                or roi[1] + roi[3] < crop[1] + crop[3]):
            raise ValueError('搜索区域须覆盖模板选区')
        return cls(name, key, crop, roi)


def promote(workspace, document):
    from .assets import resource_directory
    from .capture_tour import TOUR_SCREENS
    from .ui import SCREENS
    draft = Candidate.from_body(document)
    original = reviewed_frame(workspace, str(document.get('kind')), str(document.get('id')), str(document.get('image')))
    project = resource_directory().parent
    fixture_root = project / 'tests' / 'fixtures' / 'live'
    if not fixture_root.is_dir() or not (project / 'tools' / 'regression_harness.py').is_file():
        raise ValueError('跨库验收需要安装工作区对应的已审阅回归截图')
    scene, group = TOUR_SCREENS[draft.key]
    if draft.name in SCREENS[group].LOCATORS:
        raise ValueError('该场景已定义同名定位器')
    manifest = _fixture_manifest(project, SCREENS[group], draft.key, scene.name)
    x, y, width, height = draft.crop
    original_data = original.read_bytes()
    with Image.open(BytesIO(original_data)) as full, BytesIO() as pixels:
        full.crop((x, y, x + width, y + height)).save(pixels, format='PNG')
        png = pixels.getvalue()
    with TemporaryDirectory(prefix='yys-fixture-review-') as temporary:
        directory = Path(temporary)
        candidate = directory / 'bundle' / 'image'
        candidate.mkdir(parents=True)
        (candidate / 'studio-candidate.png').write_bytes(png)
        frozen_source = directory / 'source.png'
        frozen_source.write_bytes(original_data)
        data = {'scene': scene.name, 'roi': draft.roi, 'source': str(frozen_source), 'fixtures': str(fixture_root),
                'size': (width, height)}
        (directory / 'input.json').write_text(json.dumps(data), encoding='utf-8')
        try:
            job = subprocess.run((sys.executable, '-m', 'yys.fixture_promotion', str(directory)), cwd=project,
                                 capture_output=True, timeout=100, check=False,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except subprocess.TimeoutExpired as error:
            raise RuntimeError('跨库验收超时，未生成资源包') from error
        result_file = directory / 'result.json'
        if job.returncode or not result_file.exists():
            raise RuntimeError('跨库原生验收未完成，未生成资源包')
        result = json.loads(result_file.read_text(encoding='utf-8'))
    if not result['accepted']:
        return result, None
    digest = sha256(original_data).hexdigest()
    template = f'live/studio/{draft.key}/{draft.name}.png'
    frame = f'capture-{draft.name}-{digest[:12]}.png'
    entries = json.loads(manifest.read_text(encoding='utf-8')) if manifest.is_file() else {}
    entries[frame] = {'scene': scene.name, 'source': f'{document["id"]}/{original.name}',
                      'sha256': digest, 'review': '已通过 Studio 跨库验证',
                      'locators': {f'{group}/{draft.name}': {'hit': True}}}
    with BytesIO() as output:
        with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
            archive.writestr(f'resource/image/{template}', png)
            folder = manifest.parent.relative_to(project).as_posix() + '/'
            archive.writestr(folder + frame, original_data)
            archive.writestr(folder + 'expected.json', json.dumps(entries, ensure_ascii=False, indent=2) + '\n')
            metadata = {'screen': group, 'name': draft.name, 'template': template, 'roi': draft.roi, 'threshold': .88}
            archive.writestr('locator.json', json.dumps(metadata, ensure_ascii=False, indent=2) + '\n')
        return result, output.getvalue()


def check_native(directory):
    from maa.pipeline import JTemplateMatch
    from maaplus import Tick

    from tools.regression_harness import OutsideCrop, RegionalTick, variants

    from .bootstrap import load_resource
    from .diagnostics import image_runtime
    from .navigation import create_navigator
    from .replay_device import load_frame
    from .settings import Settings

    data = json.loads((directory / 'input.json').read_text(encoding='utf-8'))
    marker = JTemplateMatch(template=['studio-candidate.png'], roi=tuple(data['roi']), threshold=[.88])
    size = tuple(data['size'])

    def resources():
        resource = load_resource()
        if not resource.post_bundle(str(directory / 'bundle')).wait().succeeded:
            raise RuntimeError('无法载入临时模板')
        return resource

    collisions = []
    checked, collision_count = 0, 0
    with image_runtime(native_dir=directory / 'native', resource_loader=resources, compact=True) as runtime:
        source = load_frame(data['source'])
        navigator = create_navigator(Settings())
        runtime.observe_frame(source, '晋升复核来源')
        tick = Tick(runtime, source)
        target_scene = navigator.detect(tick)
        positive = bool(target_scene and target_scene.name == data['scene'] and tick.match(marker))
        for manifest in sorted(Path(data['fixtures']).rglob('expected.json')):
            for filename, expected in json.loads(manifest.read_text(encoding='utf-8')).items():
                if data['scene'] in {expected.get('scene'), *expected.get('visible_underlays', ())}:
                    continue
                region = expected.get('crop')
                with Image.open(manifest.parent / filename) as image:
                    image = image.convert('RGB')
                for label, photo in variants(image):
                    frame = np.asarray(photo)[:, :, ::-1].copy()
                    runtime.tasker.clear_cache()
                    if region:
                        tick = RegionalTick(runtime._recognizer, frame, region, size_reader=lambda _: size)
                    else:
                        runtime.observe_frame(frame, '晋升校验')
                        tick = Tick(runtime, frame)
                    try:
                        hit = tick.match(marker)
                        checked += 1
                    except OutsideCrop:
                        continue
                    if hit:
                        collision_count += 1
                        if len(collisions) < 24:
                            collisions.append(f'{manifest.parent.name}/{filename} · {label}')
        timings = []
        for index in range(14):
            frame = np.zeros_like(source)
            frame[-1, -1] = index
            runtime.tasker.clear_cache()
            runtime.observe_frame(frame, '晋升延迟')
            tick = Tick(runtime, frame)
            started = perf_counter()
            navigator.detect(tick)
            tick.match(marker)
            if index >= 2:
                timings.append((perf_counter() - started) * 1000)
        p95 = round(float(np.percentile(timings, 95)), 3)
    (directory / 'result.json').write_text(json.dumps({'accepted': positive and checked > 0 and not collision_count and p95 < 20,
        'positive': positive, 'checked': checked, 'collision_count': collision_count, 'collisions': collisions,
        'unknown_p95_ms': p95}, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    check_native(Path(sys.argv[1]))
