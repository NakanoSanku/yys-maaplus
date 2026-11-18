"""Visual UI workbench: isolated image recognition and revision-checked page editing."""

from __future__ import annotations

import ast
import base64
import json
import re
import threading
import time
import uuid
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from pprint import pformat
import numpy as np
from PIL import Image, UnidentifiedImageError
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from ..bootstrap import ROOT
from ..ui import SCREENS
from ..ui.configuration import describe, image_path, rectangle, validate_definition


# ── 工作台 ──────────────────────────────────────────────────────

BEGIN = '# BEGIN WORKBENCH CONFIGURATION\n'
END = '# END WORKBENCH CONFIGURATION\n'
MAX_IMAGE_BYTES = 12 * 1024 * 1024


class RevisionConflict(ValueError):
    pass


class Workbench:
    def __init__(self, workspace, *, source_root=ROOT, screens=None, runtime_factory=None):
        self.root = Path(source_root).resolve()
        self.store = Path(workspace).resolve() / '.maaplus/workbench'
        self.screens = SCREENS if screens is None else screens
        self.runtime_factory = runtime_factory
        self.lock = threading.RLock()
        self.recognition_lock = threading.Lock()
        self.baseline = {s: {k: describe(v, m.CLICK_AREAS.get(k)) for k, v in m.LOCATORS.items()}
                         for s, m in self.screens.items()}

    def _screen(self, screen_id):
        if screen_id not in self.screens:
            raise KeyError('游戏画面不存在')
        module = self.screens[screen_id]
        path = Path(module.__file__).resolve()
        if not path.is_relative_to(self.root / 'yys/ui/screens'):
            raise ValueError('页面文件路径无效')
        return module, path

    def _read(self, screen_id):
        module, path = self._screen(screen_id)
        source = path.read_text(encoding='utf-8')
        config = {}
        if BEGIN in source:
            if source.count(BEGIN) != 1 or source.count(END) != 1:
                raise ValueError('工作台配置区标记损坏，请先检查页面文件')
            block = source.split(BEGIN, 1)[1].split(END, 1)[0]
            tree = ast.parse(block)
            assignments = [n for n in tree.body if isinstance(n, ast.Assign)
                           and any(isinstance(t, ast.Name) and t.id == 'WORKBENCH_CONFIG' for t in n.targets)]
            if len(assignments) != 1:
                raise ValueError('工作台配置区格式无效')
            config = ast.literal_eval(assignments[0].value)
        return module, path, source, config

    def catalog(self):
        return {'screens': [{'id': sid, 'name': mod.SCREEN_NAME, 'count': len(self.baseline[sid]),
                             'scenario': mod.SCENARIO, 'scenario_name': mod.SCENARIO_NAME,
                             'fixtures': len(mod.FIXTURES)} for sid, mod in self.screens.items()]}

    def page(self, screen_id):
        with self.lock:
            module, path, source, config = self._read(screen_id)
            definitions = {**deepcopy(self.baseline[screen_id]), **config}
            aliases = {}
            for key, marker in module.LOCATORS.items():
                aliases[key] = [name for name, other in module.LOCATORS.items() if other is marker and name != key]
            return {'id': screen_id, 'name': module.SCREEN_NAME,
                    'source': path.relative_to(self.root).as_posix(),
                    'revision': sha256(source.encode()).hexdigest(), 'locators': definitions,
                    'aliases': aliases, 'saved_keys': list(config),
                    'fixtures': self.fixtures(screen_id)}

    def fixtures(self, screen_id):
        module, _ = self._screen(screen_id)
        result = []
        for reference in module.FIXTURES:
            expected = (self.root / reference).resolve()
            fixture_root = self.root / 'tests/fixtures'
            if not expected.is_relative_to(fixture_root) or not expected.is_file():
                continue
            for name, info in json.loads(expected.read_text(encoding='utf-8')).items():
                path = (expected.parent / name).resolve()
                if path.parent != expected.parent or not path.is_file() or 'crop' in info:
                    continue
                result.append({'id': path.relative_to(self.root).as_posix(), 'name': path.name})
        return result

    def _image(self, content):
        if not content or len(content) > MAX_IMAGE_BYTES:
            raise ValueError('截图不能超过 12 MB')
        try:
            with Image.open(BytesIO(content)) as img:
                if img.size != (1280, 720):
                    raise ValueError('请使用 1280×720 的完整游戏截图；不会自动缩放坐标')
                img.load()
                return img.convert('RGB')
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
            raise ValueError('无法读取图片') from exc

    def store_image(self, content):
        image = self._image(content)
        buf = BytesIO()
        image.save(buf, format='PNG')
        png = buf.getvalue()
        identifier = sha256(png).hexdigest()
        directory = self.store / 'images'
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f'{identifier}.png'
        with self.lock:
            if not path.exists():
                self._atomic_write(path, png)
        return {'id': identifier, 'url': f'/api/developer/images/{identifier}', 'width': 1280, 'height': 720}

    def upload(self, value):
        if not isinstance(value, str) or len(value) > MAX_IMAGE_BYTES * 4 // 3 + 4:
            raise ValueError('截图数据过大或格式错误')
        try:
            raw = base64.b64decode(value, validate=True)
        except ValueError as exc:
            raise ValueError('截图编码无效') from exc
        return self.store_image(raw)

    def fixture_image(self, screen_id, fixture_id):
        if fixture_id not in {f['id'] for f in self.fixtures(screen_id)}:
            raise ValueError('请选择当前画面的测试截图')
        return self.store_image((self.root / fixture_id).read_bytes())

    def image_file(self, identifier):
        if not re.fullmatch('[a-f0-9]{64}', identifier):
            raise ValueError('截图 ID 无效')
        path = (self.store / 'images' / f'{identifier}.png').resolve()
        if not path.is_relative_to(self.store.resolve()) or not path.is_file():
            raise KeyError('截图不存在，请重新导入')
        return path

    def template_file(self, name):
        return image_path(name, self.root / 'resource/image')

    def template_catalog(self):
        root = self.root / 'resource/image'
        return {'templates': sorted(p.relative_to(root).as_posix() for p in root.rglob('*')
                                    if p.is_file() and p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.bmp')
                                    and p.resolve().is_relative_to(root.resolve()))}

    def upload_template(self, screen_id, value):
        self._screen(screen_id)
        if not isinstance(value, str) or len(value) > MAX_IMAGE_BYTES * 4 // 3 + 4:
            raise ValueError('模板数据过大或格式错误')
        try:
            content = base64.b64decode(value, validate=True)
            if not content or len(content) > MAX_IMAGE_BYTES:
                raise ValueError('模板不能超过 12 MB')
            with Image.open(BytesIO(content)) as image:
                if not (0 < image.width <= 1280 and 0 < image.height <= 720):
                    raise ValueError('模板尺寸不能超过 1280×720')
                return self._store_template(screen_id, image.convert('RGB'))
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
            raise ValueError('无法读取模板图片') from exc

    def _store_template(self, screen_id, image):
        buf = BytesIO()
        image.save(buf, format='PNG')
        data = buf.getvalue()
        name = f'workbench/{screen_id}/{sha256(data).hexdigest()[:24]}.png'
        path = self.root / 'resource/image' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock:
            self._atomic_write(path, data)
        return {'template': name}

    def crop_template(self, screen_id, image_id, region):
        self._screen(screen_id)
        x, y, width, height = rectangle(region)
        image = self._image(self.image_file(image_id).read_bytes())
        return self._store_template(screen_id, image.crop((x, y, x+width, y+height)))

    def _definitions(self, screen_id, changes):
        page = self.page(screen_id)
        if not isinstance(changes, dict) or len(changes) > 200:
            raise ValueError('识别项数量或格式无效')
        definitions = page['locators']
        for key, value in changes.items():
            if not isinstance(key, str) or not key.isidentifier() or key.startswith('_') or len(key) > 100:
                raise ValueError('识别项名称请用中文、字母、数字或下划线，不能以数字或下划线开头')
            marker, _ = validate_definition(value, image_root=self.root / 'resource/image')
            if key in definitions and definitions[key]['kind'] != value['kind']:
                raise ValueError('已有识别项不能改变识别类型，请新增识别项')
            definitions[key] = deepcopy(value)
            # Two names for one marker must remain one definition after editing.
            for alias in page['aliases'].get(key, []):
                if alias in changes and changes[alias]['params'] != value['params']:
                    raise ValueError(f'{key} 与 {alias} 是同一识别项，参数不能冲突')
                definitions[alias] = {**definitions[alias], 'params': deepcopy(value['params'])}
        return definitions

    def test(self, screen_id, image_id, changes, keys=None):
        definitions = self._definitions(screen_id, changes)
        selected = list(definitions) if keys is None else keys
        if not isinstance(selected, list) or not selected or len(selected) > 200 or any(k not in definitions for k in selected):
            raise ValueError('请选择有效的识别项')
        image = np.asarray(self._image(self.image_file(image_id).read_bytes()))[:, :, ::-1].copy()
        if not self.recognition_lock.acquire(blocking=False):
            raise RevisionConflict('另一项识别测试正在运行，请稍后重试')
        try:
            from maaplus import Tick
            from ..diagnostics import image_runtime
            started = time.perf_counter()
            with (self.runtime_factory or image_runtime)() as runtime:
                tick = Tick(runtime, image)
                results = []
                for key in selected:
                    marker, _ = validate_definition(definitions[key], image_root=self.root / 'resource/image')
                    begin = time.perf_counter()
                    hit = tick.match(marker)
                    results.append({'key': key, 'hit': bool(hit), 'box': hit.box, 'boxes': hit.boxes,
                                    'score': hit.score, 'text': hit.text, 'texts': hit.texts,
                                    'elapsed_ms': round((time.perf_counter()-begin)*1000, 1)})
            return {'image_id': image_id, 'results': results,
                    'elapsed_ms': round((time.perf_counter()-started)*1000, 1)}
        finally:
            self.recognition_lock.release()

    def save(self, screen_id, revision, changes):
        with self.lock:
            module, path, source, config = self._read(screen_id)
            if sha256(source.encode()).hexdigest() != revision:
                raise RevisionConflict('页面文件已被修改，请重新加载后再保存；当前草稿未覆盖文件')
            definitions = self._definitions(screen_id, changes)
            for key in changes:
                config[key] = definitions[key]
                for alias in self.page(screen_id)['aliases'].get(key, []):
                    config[alias] = definitions[alias]
            block = BEGIN + 'WORKBENCH_CONFIG = ' + pformat(config, width=100, sort_dicts=True) + '\n'
            block += 'from yys.ui.configuration import apply_configuration as _apply_workbench_configuration\n'
            block += '_apply_workbench_configuration(globals(), WORKBENCH_CONFIG)\n' + END
            if BEGIN in source:
                start, tail = source.split(BEGIN, 1)
                _, tail = tail.split(END, 1)
                updated = start + block + tail
            else:
                if '# BEGIN SCREEN CUSTOMIZATIONS' not in source:
                    raise ValueError('页面缺少人工校正区，不能自动写入')
                updated = source.rstrip() + '\n\n' + block
            ast.parse(updated)
            backups = self.store / 'backups' / screen_id
            backups.mkdir(parents=True, exist_ok=True)
            self._atomic_write(backups / f'{sha256(source.encode()).hexdigest()}.py', source.encode())
            self._atomic_write(path, updated.encode())
            return {**self.page(screen_id), 'restart_required': True}

    @staticmethod
    def _atomic_write(path, data):
        temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            temp.write_bytes(data)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


# ── 接口 ────────────────────────────────────────────────────────
# Local-administrator routes for the UI workbench.

def router(service, require_admin):
    routes = APIRouter(prefix='/api/developer', dependencies=[Depends(require_admin)])
    workbench = Workbench(service.workspace_dir)

    def call(fn, *args):
        try:
            return fn(*args)
        except RevisionConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (ValueError, TypeError, OSError, RuntimeError) as exc:
            raise HTTPException(400, str(exc)) from exc

    @routes.get('/screens')
    def screens():
        return call(workbench.catalog)

    @routes.get('/screens/{screen_id}')
    def page(screen_id: str):
        return call(workbench.page, screen_id)

    @routes.post('/screens/{screen_id}/save')
    def save(screen_id: str, payload: dict = Body(...)):
        return call(workbench.save, screen_id, payload.get('revision'), payload.get('changes', {}))

    @routes.post('/screens/{screen_id}/test')
    def test(screen_id: str, payload: dict = Body(...)):
        return call(workbench.test, screen_id, payload.get('image_id', ''),
                    payload.get('changes', {}), payload.get('keys'))

    @routes.post('/screens/{screen_id}/fixture')
    def fixture(screen_id: str, payload: dict = Body(...)):
        return call(workbench.fixture_image, screen_id, payload.get('fixture_id'))

    @routes.post('/screens/{screen_id}/crop')
    def crop(screen_id: str, payload: dict = Body(...)):
        return call(workbench.crop_template, screen_id, payload.get('image_id', ''), payload.get('region'))

    @routes.get('/templates')
    def template(path: str = Query(...)):
        return FileResponse(call(workbench.template_file, path), headers={'Cache-Control': 'no-store'})

    @routes.get('/templates/catalog')
    def template_catalog():
        return call(workbench.template_catalog)

    @routes.post('/screens/{screen_id}/templates')
    def upload_template(screen_id: str, payload: dict = Body(...)):
        return call(workbench.upload_template, screen_id, payload.get('data'))

    @routes.post('/images')
    def upload(payload: dict = Body(...)):
        return call(workbench.upload, payload.get('data'))

    @routes.get('/images/{image_id}')
    def image(image_id: str):
        return FileResponse(call(workbench.image_file, image_id), media_type='image/png')

    @routes.post('/devices/{device_id}/capture')
    def capture(device_id: str):
        result = call(service.capture_screenshot, device_id)
        if not result.get('captured'):
            raise HTTPException(409, result.get('reason') or '设备暂时无法截图')
        png, captured_at = call(service.get_screenshot_png, device_id)
        return {**call(workbench.store_image, png), 'captured_at': captured_at}

    return routes
