"""Review original game captures and generate native locator templates and fixture contracts."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from .atomic_io import atomic_write_bytes

ROOT = Path(__file__).resolve().parents[1]


def box_spec(spec):
    try:
        key, coordinates = spec.rsplit('=', 1)
        box = tuple(map(int, coordinates.split(',')))
    except (ValueError, AttributeError):
        raise ValueError('标注格式为 定位器名=x,y,w,h') from None
    if not key.isidentifier() or key.startswith('_') or len(box) != 4:
        raise ValueError('标注需要合法的定位器名和四个整数')
    x, y, w, h = box
    if min(x, y) < 0 or min(w, h) < 3 or x + w > 1280 or y + h > 720:
        raise ValueError('标注必须完整落在 1280×720 截图中')
    return key, box


def original(png):
    from PIL import Image

    with Image.open(BytesIO(png)) as image:
        if image.format != 'PNG' or image.size != (1280, 720):
            raise ValueError('只接受原始 1280×720 PNG 整屏截图')
        return image.convert('RGB')


def choose_boxes(image):
    import tkinter as tk
    from tkinter import messagebox, simpledialog

    from PIL import ImageTk

    root = tk.Tk()
    root.title('框选图标后输入定位器名；按 Enter 保存，Esc 取消')
    canvas = tk.Canvas(root, width=1024, height=576)
    canvas.pack()
    preview = ImageTk.PhotoImage(image.resize((1024, 576)))
    canvas.create_image(0, 0, anchor='nw', image=preview)
    names = []
    selections = {}
    origin = []

    def begin(event):
        origin[:] = [event.x, event.y]
        canvas.delete('selection')

    def drag(event):
        if origin:
            canvas.delete('selection')
            canvas.create_rectangle(*origin, event.x, event.y, outline='yellow', width=2, tags='selection')

    def end(event):
        if not origin:
            return
        x0, x1 = sorted((round(origin[0] * 1.25), round(event.x * 1.25)))
        y0, y1 = sorted((round(origin[1] * 1.25), round(event.y * 1.25)))
        name = simpledialog.askstring('标注定位器', '页面字段名（可填写现有图标字段名）', parent=root)
        if name:
            try:
                key, box = box_spec(f'{name}={x0},{y0},{x1 - x0},{y1 - y0}')
                selections[key] = box
                canvas.create_text(origin[0], origin[1], anchor='sw', text=key, fill='yellow')
            except ValueError as error:
                messagebox.showerror('标注无效', str(error), parent=root)
        origin.clear()

    def accept(*_):
        names.extend(selections.items())
        root.destroy()

    canvas.bind('<ButtonPress-1>', begin)
    canvas.bind('<B1-Motion>', drag)
    canvas.bind('<ButtonRelease-1>', end)
    root.bind('<Return>', accept)
    root.bind('<Escape>', lambda *_: root.destroy())
    root.mainloop()
    if not names:
        raise ValueError('未保存标注')
    return dict(names)


def module_source(source, fixture, replacements):
    """Replace named fields in their page class so direct users and legacy aliases see the same object."""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    positions = {}
    edits = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for member in node.body:
                if isinstance(member, ast.Assign) and isinstance(member.targets[0], ast.Name):
                    positions[member.targets[0].id] = member
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == 'FIXTURES'
        ):
            fixtures = tuple(ast.literal_eval(node.value))
            if fixture not in fixtures:
                edits.append((node.lineno - 1, node.end_lineno, f'FIXTURES = {(*fixtures, fixture)!r}\n'))
    additions = []
    for name, expression in replacements.items():
        node = positions.get(name)
        if node:
            edits.append((node.lineno - 1, node.end_lineno, f'    {name} = {expression}\n'))
        else:
            additions.append(f'    {name} = {expression}\n')
    for start, stop, expression in sorted(edits, reverse=True):
        lines[start:stop] = [expression]
    if additions:
        # Repeated calibrations update this last declaration and retain its public class identity.
        lines.extend(
            [
                '\n\nclass ReviewedCaptureUI(UI):\n',
                *additions,
                '\nLOCATORS.update(ReviewedCaptureUI.locators())\n',
            ]
        )
    source = ''.join(lines)
    needs_template = any(value.startswith('JTemplateMatch(') for value in replacements.values())
    if needs_template and not any(
        isinstance(n, ast.ImportFrom)
        and n.module == 'maa.pipeline'
        and any(a.name == 'JTemplateMatch' for a in n.names)
        for n in tree.body
    ):
        position = next(
            (i for i, line in enumerate(source.splitlines(True)) if line.startswith('from maa.')), None
        )
        if position is None:
            raise ValueError('找不到页面 Maa 定位器导入')
        lines = source.splitlines(True)
        lines.insert(position, 'from maa.pipeline import JTemplateMatch\n')
        source = ''.join(lines)
    compile(source, '<calibrated screen>', 'exec')
    return source


def _json(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def calibrate_screen(
    screen_id, png, *, icons, rois, review, origin, scene=None, witnesses=(), underlays=(), root=ROOT
):
    from maa.pipeline import JOCR, JTemplateMatch

    from .bootstrap import device_lease
    from .navigation import Scene
    from .ui import SCREENS

    if screen_id not in SCREENS or not review.strip() or (scene and scene not in Scene.__members__):
        raise ValueError('需要已注册画面、有效场景以及实拍审核说明')
    if not icons and not rois and not witnesses:
        raise ValueError('请至少标注一个图标或 OCR 区域')
    if any(name not in Scene.__members__ or name == scene for name in underlays):
        raise ValueError('下层场景标注无效')
    if icons.keys() & rois.keys():
        raise ValueError('同一定位器不能同时标注为图标和 OCR')
    image = original(png)
    screen = SCREENS[screen_id]
    root = Path(root).resolve()
    module = root / Path(screen.__file__).resolve().relative_to(ROOT)
    if not module.is_file() or not (root / 'tests/fixtures/ui_contract.json').is_file():
        raise ValueError('请指定包含页面源码和 tests/fixtures/ui_contract.json 的项目工作区')
    manifest = root / 'tests/fixtures/live' / screen_id / 'expected.json'
    relative = manifest.relative_to(root).as_posix()
    name = 'capture-' + sha256(image.tobytes()).hexdigest()[:16] + '.png'
    changes = {}
    replacements = {}
    expected = {}
    for key in witnesses:
        if key not in screen.LOCATORS:
            raise ValueError(f'未知实拍定位器 {key}')
        expected[f'{screen_id}/{key}'] = {'hit': True}
    for key, box in {**icons, **rois}.items():
        box_spec(f'{key}=' + ','.join(map(str, box)))
        x, y, w, h = box
        if key in icons:
            crop = image.crop((x, y, x + w, y + h))
            if max(hi - lo for lo, hi in crop.getextrema()) < 20:
                raise ValueError(f'{key} 模板对比度不足')
            buffer = BytesIO()
            crop.save(buffer, format='PNG')
            target = f'live/calibrated/{screen_id}/{sha256(buffer.getvalue()).hexdigest()[:20]}.png'
            changes[root / 'resource/image' / target] = buffer.getvalue()
            left, top = max(0, x - 18), max(0, y - 18)
            roi = (left, top, min(1280, x + w + 18) - left, min(720, y + h + 18) - top)
            previous = screen.LOCATORS.get(key)
            if isinstance(previous, JTemplateMatch) and target not in previous.template:
                if previous.green_mask or type(previous.roi) not in (tuple, list) or len(previous.roi) != 4:
                    raise ValueError(f'{key} 使用特殊掩码或相对 ROI，请以新字段名标注')
                px, py, pw, ph = previous.roi
                nx, ny = min(px, left), min(py, top)
                union = (nx, ny, max(px + pw, left + roi[2]) - nx, max(py + ph, top + roi[3]) - ny)
                templates = [*previous.template, target]
                thresholds = list(previous.threshold)
                if len(thresholds) == 1:
                    thresholds *= len(previous.template)
                if len(thresholds) != len(previous.template):
                    raise ValueError(f'{key} 模板阈值映射有歧义')
                # Preserve every existing match option, including the algorithm and ordering.
                definitions = [
                    member.value
                    for node in ast.parse(module.read_text('utf-8')).body
                    if isinstance(node, ast.ClassDef)
                    for member in node.body
                    if isinstance(member, ast.Assign)
                    and isinstance(member.targets[0], ast.Name)
                    and member.targets[0].id == key
                ]
                expression = definitions[-1] if definitions else None
                if not isinstance(expression, ast.Call):
                    raise ValueError(f'{key} 不支持自动追加模板')
                fields = {'template': templates, 'roi': union, 'threshold': [*thresholds, 0.90]}
                expression.keywords = [kw for kw in expression.keywords if kw.arg not in fields]
                expression.keywords.extend(
                    ast.keyword(arg=k, value=ast.parse(repr(v), mode='eval').body) for k, v in fields.items()
                )
                replacements[key] = ast.unparse(expression)
            elif not isinstance(previous, JTemplateMatch):
                replacements[key] = f'JTemplateMatch(template=[{target!r}], roi={roi!r}, threshold=[0.90])'
            expected[f'{screen_id}/{key}'] = {'hit': True, 'box': list(box)}
        else:
            marker = screen.LOCATORS.get(key)
            if not isinstance(marker, JOCR) or w * h > 1280 * 720 // 3:
                raise ValueError(f'{key} 需要现有 OCR 字段和紧凑 ROI')
            definitions = [
                member.value
                for node in ast.parse(module.read_text('utf-8')).body
                if isinstance(node, ast.ClassDef)
                for member in node.body
                if isinstance(member, ast.Assign)
                and isinstance(member.targets[0], ast.Name)
                and member.targets[0].id == key
            ]
            expression = definitions[-1] if definitions else None
            if (
                not isinstance(expression, ast.Call)
                or not isinstance(expression.func, ast.Name)
                or expression.func.id != 'JOCR'
            ):
                raise ValueError('无法生成该 OCR 字段')
            for keyword in expression.keywords:
                if keyword.arg == 'roi':
                    keyword.value = ast.parse(repr(box), mode='eval').body
            replacements[key] = ast.unparse(expression)
            expected[f'{screen_id}/{key}'] = {'hit': True}
    evidence = {'source': origin, 'review': review, 'locators': expected, 'scene': scene}
    if underlays:
        evidence['visible_underlays'] = list(underlays)
    with device_lease('screen-calibration:' + str(root)):
        source = module.read_text('utf-8')
        manifest_rows = json.loads(manifest.read_text('utf-8')) if manifest.exists() else {}
        old = manifest_rows.get(name, {})
        if old.get('scene') and scene and old['scene'] != scene:
            raise ValueError('该截图已有不同的场景审核标注')
        manifest_rows[name] = {**old, **evidence, 'locators': {**old.get('locators', {}), **expected}}
        lossless = BytesIO()
        image.save(lossless, format='PNG', compress_level=7)
        changes[manifest.parent / name] = lossless.getvalue()
        changes[manifest] = _json(manifest_rows)
        changes[module] = module_source(source, relative, replacements).encode()
        baseline = root / 'tests/fixtures/ui_contract.json'
        with ExitStack() as rollback:
            for path, data in changes.items():
                old_data = path.read_bytes() if path.exists() else None
                if old_data == data:
                    continue
                if old_data is None:
                    rollback.callback(path.unlink, missing_ok=True)
                else:
                    rollback.callback(atomic_write_bytes, path, old_data)
                atomic_write_bytes(path, data)
            # A fresh interpreter binds the edited page instead of the CLI's old imported UI classes.
            try:
                result = subprocess.run(
                    [
                        sys.executable,
                        '-m',
                        'yys.screen_calibration',
                        '--verify',
                        screen_id,
                        str(manifest.parent / name),
                    ],
                    cwd=root,
                    check=False,
                    capture_output=True,
                    timeout=120,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                )
            except subprocess.TimeoutExpired as error:
                raise ValueError('原生校准回读超时，已还原此次标注') from error
            if result.returncode:
                raise ValueError('原生回读校验失败：' + result.stderr.decode('utf-8', 'replace')[-1000:])
            patch = json.loads(result.stdout)
            contract = json.loads(baseline.read_text('utf-8'))
            for group, fields in patch.items():
                target = contract['screens' if group == screen_id else 'groups'][group]['locators']
                target.update(fields)
            atomic_write_bytes(
                baseline, (json.dumps(contract, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
            )
            rollback.pop_all()
    return {'screen': screen_id, 'fixture': str(manifest.parent / name), 'locators': list(expected)}


def check_previous_annotations(root, source, references, runtime):
    import numpy as np
    from maaplus import Tick
    from maaplus.dev.fixtures import assert_expected
    from PIL import Image

    from .ui import locator

    for manifest in sorted(root.glob('*/expected.json')):
        for name, record in json.loads(manifest.read_text('utf-8')).items():
            path = manifest.parent / name
            related = references.intersection(record.get('locators', {}))
            if path.resolve() == source.resolve() or not related:
                continue
            with Image.open(path) as image:
                pixels = np.asarray(image.convert('RGB'))[..., ::-1].copy()
            runtime.observe_frame(pixels, '校准旧样本')
            tick = Tick(runtime, pixels)
            for reference in related:
                field = locator(*reference.split('/', 1))
                expected = dict(record['locators'][reference])
                if crop := record.get('crop'):
                    from tools.regression_harness import OutsideCrop, crop_marker

                    x, y, w, h = crop
                    left, top, rw, rh = field.roi
                    right, bottom = min(left + rw, x + w), min(top + rh, y + h)
                    left, top = max(x, left), max(y, top)
                    try:
                        field = crop_marker(field, (left - x, top - y, right - left, bottom - top))
                    except OutsideCrop as error:
                        raise ValueError(f'{path.name} 的既有裁片不足以校验 {reference}') from error
                    if 'box' in expected:
                        bx, by, bw, bh = expected['box']
                        expected['box'] = [bx - x, by - y, bw, bh]
                result = tick.match(field)
                try:
                    assert_expected(result, expected, box_tolerance=2)
                    if 'text' in expected and result.text != expected['text']:
                        raise ValueError('OCR 文字变更')
                    if 'count' in expected:
                        from .decisions import parse_qiling_count

                        if parse_qiling_count(result.text if result else '') != expected['count']:
                            raise ValueError('OCR 数量变更')
                except (AssertionError, ValueError) as error:
                    raise ValueError(f'既有实拍 {path.name} 的 {reference} 发生回归：{error}') from error
            runtime.tasker.clear_cache()


def verify(screen_id, source):
    from dataclasses import asdict

    from maaplus import Tick

    from .diagnostics import _inspection_image, image_runtime
    from .navigation import create_navigator
    from .settings import Settings
    from .ui import SCREENS, locator

    screen = SCREENS[screen_id]
    record = json.loads((source.parent / 'expected.json').read_text('utf-8'))[source.name]
    image = _inspection_image(source.read_bytes())
    patch = {screen_id: {}}
    with image_runtime(compact=True) as runtime:
        tick = Tick(runtime, image)
        observed = create_navigator(Settings()).detect(tick)
        if getattr(observed, 'name', None) != record['scene']:
            raise ValueError(f'所选场景 {record["scene"]} 与识别结果 {observed} 不一致，请核对原图')
        for path, value in record['locators'].items():
            group, key = path.split('/', 1)
            marker = locator(group, key)
            hit = tick.match(marker)
            if bool(hit) != value['hit'] or ('box' in value and list(hit.box or ()) != value['box']):
                raise ValueError(f'{path} 未能在指定位置复现')
            if group == screen_id:
                spec = {'type': type(marker).__name__, **asdict(marker)}
                patch[group][key] = spec
                for (legacy, old), field in screen.LEGACY.items():
                    if field == key:
                        patch.setdefault(legacy, {})[old] = spec
        references = {f'{group}/{key}' for group, fields in patch.items() for key in fields}
        check_previous_annotations(source.parent.parent, source, references, runtime)
    return patch


def parser_into(parser):
    parser.add_argument('screen_id')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--serial', help='只读 ADB 设备序列号')
    mode.add_argument('--image', type=Path, help='待人工标注的原始实拍 PNG')
    parser.add_argument('--config', type=Path, default=Path('config.toml'))
    parser.add_argument('--scene', help='人工核实的导航场景枚举名')
    parser.add_argument('--underlay', action='append', default=[], help='实拍中仍可见的下层场景')
    parser.add_argument('--review', required=True, help='记录实拍来源与可见控件')
    parser.add_argument(
        '--workspace', type=Path, default=Path.cwd(), help='要写入定位器和 fixture 的项目检出目录'
    )
    parser.add_argument('--icon', action='append', default=[], metavar='字段=x,y,w,h')
    parser.add_argument('--ocr-roi', action='append', default=[], metavar='字段=x,y,w,h')
    parser.add_argument('--witness', action='append', default=[], help='核实未经修改的现有定位器')


def command(args):
    from dataclasses import replace

    from .bootstrap import device_lease, resolve_device_identity
    from .console.discovery import adb_idle_capture
    from .settings import load

    if args.image:
        png = args.image.read_bytes()
        origin = args.image.name
    else:
        settings = load(args.config)
        device = replace(settings.device, serial=args.serial)
        with device_lease(resolve_device_identity(device.serial, device.adb_path)):
            png = adb_idle_capture(device, args.config.resolve().parent, local_cli=True)
        origin = 'adb exec-out screencap'
    icons = dict(map(box_spec, args.icon))
    rois = dict(map(box_spec, args.ocr_roi))
    if not icons and not rois and not args.witness:
        icons = choose_boxes(original(png))
    result = calibrate_screen(
        args.screen_id,
        png,
        icons=icons,
        rois=rois,
        review=args.review,
        origin=origin,
        scene=args.scene,
        witnesses=args.witness,
        underlays=args.underlay,
        root=args.workspace,
    )
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__' and len(sys.argv) == 4 and sys.argv[1] == '--verify':
    print(json.dumps(verify(sys.argv[2], Path(sys.argv[3])), ensure_ascii=True))
