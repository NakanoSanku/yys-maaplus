"""给 docs/tasks 的任务文档生成标注截图：在真实截图上跑识别项，画出命中位置。

每个任务一个规格文件：tools/doc_shots/<文档名>.py，里面定义 SHOTS 列表，每项是
    (图片名, 截图路径, [(识别组, 识别项, 说明), ...])
截图若是 tests/fixtures/live 里的局部截图，原图坐标从同目录 expected.json 的 crop 自动读取。

    uv run python tools/render_doc_shots.py 探索          # 生成图片，并打印每张图的 Markdown 图例表
    uv run python tools/render_doc_shots.py --scan 组 项  # 列出这个识别项命中的整屏截图（tests/fixtures 和 .maaplus）

图片写到 docs/tasks/images/<文档名>/<图片名>.jpg。
实线框加编号表示命中位置，同色虚线框表示搜索范围（只在整屏截图上画）。
"""
import importlib.util
import json
from shutil import copyfile
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
COLORS = ['#ff3b30', '#34c759', '#0a84ff', '#ff9f0a', '#bf5af2', '#00c7be', '#ffd60a',
          '#ff375f', '#64d2ff', '#30d158', '#5e5ce6', '#ff6482', '#ac8e68']
FRAME = (1280, 720)


def crop_origin(path):
    manifest = path.parent / 'expected.json'
    if manifest.exists():
        entry = json.loads(manifest.read_text(encoding='utf-8')).get(path.name, {})
        if 'crop' in entry:
            return tuple(entry['crop'][:2])
    return None


def dashed(draw, box, color, step=6):
    x0, y0, x1, y1 = box
    for x in range(x0, x1, step * 2):
        draw.line([(x, y0), (min(x + step, x1), y0)], fill=color, width=1)
        draw.line([(x, y1), (min(x + step, x1), y1)], fill=color, width=1)
    for y in range(y0, y1, step * 2):
        draw.line([(x0, y), (x0, min(y + step, y1))], fill=color, width=1)
        draw.line([(x1, y), (x1, min(y + step, y1))], fill=color, width=1)


def hit_boxes(hit):
    if not hit:
        return []
    return list(hit.boxes or ((hit.box,) if hit.box else ()))


def render(runtime, name, source, targets, out, font):
    from maaplus import Tick
    from yys.ui import locator
    path = ROOT / source
    image = Image.open(path).convert('RGB')
    origin = crop_origin(path) if image.size != FRAME else None
    if image.size != FRAME and origin is None:
        raise ValueError(f'{source} 不是整屏截图，expected.json 里也没有 crop')
    ox, oy = origin or (0, 0)
    canvas = Image.new('RGB', FRAME)
    canvas.paste(image, (ox, oy))
    tick = Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())
    scale = 1 if origin is None else max(1, min(4, 600 // max(image.size)))
    shown = image.resize((image.width * scale, image.height * scale), Image.NEAREST)
    draw = ImageDraw.Draw(shown)

    def place(box):
        x, y, w, h = box
        return [(x - ox) * scale, (y - oy) * scale, (x - ox + w) * scale, (y - oy + h) * scale]

    rows, number = [], 0
    for group, key, label in targets:
        marker = locator(group, key)
        hit = tick.match(marker)
        boxes = hit_boxes(hit)
        if not boxes:
            rows.append({'label': label, 'locator': f'{group}/{key}', 'hit': False})
            continue
        number += 1
        color = COLORS[(number - 1) % len(COLORS)]
        for box in boxes:
            draw.rectangle(place(box), outline=color, width=3)
        roi = getattr(marker, 'roi', None)
        if roi and origin is None and tuple(roi) != (0, 0, *FRAME):
            r = [int(v) for v in place(roi)]
            dashed(draw, (max(r[0], 0), max(r[1], 0), min(r[2], shown.width - 1), min(r[3], shown.height - 1)), color)
        x0, y0 = place(boxes[0])[:2]
        tag = str(number)
        width = draw.textlength(tag, font=font) + 8
        tx, ty = max(0, x0 - 2), max(0, y0 - 22)
        draw.rectangle([tx, ty, tx + width, ty + 20], fill=color)
        draw.text((tx + 4, ty), tag, fill='white', font=font)
        text = getattr(hit, 'text', None) or None
        rows.append({'n': number, 'label': label, 'locator': f'{group}/{key}', 'hit': True, 'text': text})
    out.mkdir(parents=True, exist_ok=True)
    shown.save(out / f'{name}.jpg', quality=90, optimize=True)
    return rows, origin is not None


def table(rows):
    lines = ['| 编号 | 识别目标 | 识别项 |', '|---|---|---|']
    for row in rows:
        label = row['label']
        if row.get('text'):
            label += f'（这张图读到「{row["text"]}」）'
        if not row['hit']:
            label += '：这张图上不出现'
        lines.append(f'| {row.get("n", "—")} | {label} | `{row["locator"]}` |')
    return '\n'.join(lines)


def load_spec(doc):
    path = ROOT / 'tools' / 'doc_shots' / f'{doc}.py'
    spec = importlib.util.spec_from_file_location(f'doc_shots_{abs(hash(doc))}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.SHOTS


def scan(group, key):
    from maaplus import Tick
    from yys.diagnostics import image_runtime
    from yys.ui import locator
    marker = locator(group, key)
    paths = sorted((ROOT / 'tests' / 'fixtures' / 'live').rglob('*.png')) + sorted((ROOT / '.maaplus').rglob('*.png'))
    with image_runtime() as runtime:
        for path in paths:
            image = Image.open(path).convert('RGB')
            origin = crop_origin(path) if image.size != FRAME else (0, 0)
            if origin is None:
                continue
            canvas = Image.new('RGB', FRAME)
            canvas.paste(image, origin)
            if Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy()).match(marker):
                kind = '整屏' if image.size == FRAME else f'局部{image.size}'
                print(f'{path.relative_to(ROOT).as_posix()}  [{kind}]')


def main(argv):
    sys.path.insert(0, str(ROOT))
    if argv[:1] == ['--scan']:
        return scan(argv[1], argv[2])
    import argparse
    from yys.diagnostics import image_runtime
    parser = argparse.ArgumentParser(description='Render annotated screenshots from retained real images.')
    parser.add_argument('document', help='文档名，或 all 生成所有任务文档')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    doc = args.document
    if not doc or Path(doc).name != doc:
        parser.error('document must be a name from tools/doc_shots')
    output = args.output or ROOT / 'docs' / 'tasks' / 'images'
    documents = sorted(path.stem for path in (ROOT / 'tools/doc_shots').glob('*.py')) if doc == 'all' else [doc]
    for family in ('msyhbd.ttc', 'PingFang.ttc', 'NotoSansCJK-Bold.ttc', 'DejaVuSans.ttf'):
        try:
            font = ImageFont.truetype(family, 15)
            break
        except OSError:
            continue
    else:
        font = ImageFont.load_default(size=15)
    with image_runtime() as runtime:
        for document in documents:
            out = output / document if doc == 'all' or args.output is None else output
            for name, source, targets in load_spec(document):
                if source.endswith('-annotated.jpg'):
                    out.mkdir(parents=True, exist_ok=True)
                    copyfile(ROOT / source, out / f'{name}.jpg')
                    print(f'### {name}\n\n已保留原有标注图。\n')
                    print(f'![{name}](images/{document}/{name}.jpg)\n')
                    continue
                rows, cropped = render(runtime, name, source, targets, out, font)
                print(f'### {name}{"（局部截图）" if cropped else ""}\n')
                print(f'![{name}](images/{document}/{name}.jpg)\n')
                print(table(rows) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:])
