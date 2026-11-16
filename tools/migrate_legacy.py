"""Import legacy assets into explicit screen modules. Run: uv run python -m tools.migrate_legacy."""
from __future__ import annotations

import argparse
import hashlib
import json
import keyword
import re
from collections import Counter
from pathlib import Path

from PIL import Image

try:
    from .render_ui_screens import render_screens
except ImportError:  # Also support the documented direct script invocation.
    from render_ui_screens import render_screens

ROOT = Path(__file__).resolve().parents[1]


def rect(value=None):
    """Auto.js findImg/findMCs x1,y1,x2,y2 -> Maa x,y,w,h (1280x720)."""
    if value is None:
        return (0, 0, 1280, 720)
    if not isinstance(value, (list, tuple)) or len(value) not in (2, 4):
        raise ValueError(f'unknown region shape: {value!r}')
    if any(type(v) is not int for v in value):
        raise ValueError(f'region needs integer coordinates: {value!r}')
    x, y = value[:2]
    right, bottom = value[2:] if len(value) == 4 else (1280, 720)
    if x < 0 or y < 0 or right <= x or bottom <= y:
        raise ValueError(f'invalid region: {value!r}')
    return x, y, right - x, bottom - y


def identifier(key):
    name = re.sub(r'\W', '_', key, flags=re.UNICODE)
    if not name or name[0].isdigit() or keyword.iskeyword(name):
        name = 'item_' + name
    return name


def resolve_extends(data, key, stack=()):
    if key in stack:
        raise ValueError(f'extends cycle: {stack + (key,)}')
    item = data[key]
    if not isinstance(item, dict) or 'extends' not in item:
        return item
    return {**resolve_extends(data, item['extends'], stack + (key,)),
            **{k: v for k, v in item.items() if k != 'extends'}}


def resolve_settlement(data, name):
    name = data.get('aliases', {}).get(name, name)
    item = data['settlements'][name]
    profile = data.get('settlementProfiles', {}).get(item.get('profile'), {})
    if item.get('profile') and not profile:
        raise ValueError(f'missing settlement profile: {item["profile"]}')
    merged = {**profile, **item}
    if 'colorPattern' in item:
        reco = dict(data['colorPatterns'][item['colorPattern']])
        if 'region' in merged:
            reco['region'] = merged['region']
    elif 'imageTemplate' in item:
        reco = {'template': data['imageTemplates'][item['imageTemplate']],
                'threshold': item.get('threshold', data.get('defaults', {}).get('imageThreshold', .8)),
                **item.get('imageOptions', {})}
        if 'region' in merged:
            reco['region'] = merged['region']
    else:
        raise ValueError('settlement has no recognition')
    return reco, {'method': merged.get('method', data.get('defaults', {}).get('method', 1)),
                  'areas': merged.get('settlementArray', [[10, 120, 210, 550], [1100, 50, 1279, 719]])}


def expression(item, image_map):
    if 'ocrFind' in item:
        # Unlike findImg, legacy ocrFind already uses x,y,width,height.
        roi = tuple(item.get('region', [0, 0, 1280, 720]))
        if len(roi) != 4 or any(type(v) is not int for v in roi) or min(roi[:2]) < 0 or min(roi[2:]) <= 0:
            raise ValueError(f'invalid OCR region: {roi}')
        return f'JOCR(roi={roi!r}, expected={[re.escape(item["ocrFind"])]!r}, threshold={item.get("threshold", .8)!r})', 'ocr'
    roi = rect(item.get('region'))
    if 'firstColor' in item:
        colors = item.get('colorS')
        if not isinstance(colors, list) or any(not isinstance(p, list) or len(p) != 3 for p in colors):
            raise ValueError('unknown multi-color shape')
        threshold = item.get('threshold', 30)
        if isinstance(threshold, list):
            threshold = threshold[0]
        param = {'first': item['firstColor'], 'points': colors, 'tolerance': int(threshold),
                 **{k: item[k] for k in ('macMax', 'max', 'maskWidth', 'maskHeight', 'estimateWidth', 'estimateHeight') if k in item}}
        return f'JCustomRecognition(roi={roi!r}, custom_recognition="LegacyMultiColor", custom_recognition_param={param!r})', 'multi_color'
    template = item.get('template')
    templates = template if isinstance(template, list) else [template]
    converted = []
    for entry in templates:
        if not isinstance(entry, str):
            raise ValueError('unknown template shape')
        key = entry.replace('\\', '/').removeprefix('./').removeprefix('img/')
        if key not in image_map:
            raise ValueError(f'missing image: {entry}')
        converted.append(image_map[key])
    threshold = item.get('threshold', .9)
    thresholds = threshold if isinstance(threshold, list) else [threshold]
    if item.get('isColor'):
        param = {'templates': converted, 'thresholds': thresholds,
                 'tolerance': item.get('colorThreshold', 30),
                 'samples': item.get('colorSampleCount', 1), 'ratio': item.get('colorMatchRatio', .7)}
        return f'JCustomRecognition(roi={roi!r}, custom_recognition="LegacyColorTemplate", custom_recognition_param={param!r})', 'color_template'
    return f'JTemplateMatch(template={converted!r}, roi={roi!r}, threshold={thresholds!r})', 'template'


def migrate(source: Path, output: Path, *, screen_map=None, customization_root=None):
    source, output = source.resolve(), output.resolve()
    if output == source or source in output.parents or output in source.parents:
        raise ValueError('source and output must be separate directory trees')
    image_dir = output / 'resource/image'
    image_dir.mkdir(parents=True, exist_ok=True)
    report = {'config_files': 0, 'images': 0, 'locators': 0, 'kinds': Counter(),
              'skipped': [], 'warnings': [], 'non_images': [], 'data_entries': [], 'sources': {}, 'modules': {}}
    image_map = {}
    for file in sorted((source / 'img').rglob('*')):
        if not file.is_file():
            continue
        relative = file.relative_to(source / 'img').as_posix()
        if file.suffix.lower() in ('.md', '.txt'):
            report['non_images'].append('img/' + relative)
            continue
        dest = Path(relative).with_suffix('.png').as_posix()
        if dest in image_map.values():
            dest = relative + '.png'  # never overwrite different source formats
        try:
            with Image.open(file) as im:
                target = image_dir / dest
                target.parent.mkdir(parents=True, exist_ok=True)
                im.convert('RGBA' if 'A' in im.getbands() else 'RGB').save(target, format='PNG')
        except (OSError, ValueError) as exc:
            report['skipped'].append({'file': 'img/' + relative, 'key': '', 'reason': 'unreadable image: ' + type(exc).__name__})
            continue
        image_map[relative] = dest
        report['sources']['img/' + relative] = hashlib.sha256(file.read_bytes()).hexdigest()
        report['images'] += 1
    records = {}
    for file in sorted((source / 'src/config').glob('*.json')):
        label = file.relative_to(source).as_posix()
        raw = json.loads(file.read_text(encoding='utf-8-sig'))
        report['sources'][label] = hashlib.sha256(file.read_bytes()).hexdigest()
        report['config_files'] += 1
        expressions, locator_keys, areas, metadata, settlements = {}, {}, {}, {}, {}

        def add(key, item):
            try:
                expr, kind = expression(item, image_map)
                attr = identifier(key)
                if attr in locator_keys.values():
                    raise ValueError(f'identifier collision: {attr}')
                if 'clickRegion' in item:
                    areas[key] = rect(item['clickRegion'])
                locator_keys[key] = attr
                metadata[key] = item
                expressions[key] = expr
                report['locators'] += 1
                report['kinds'][kind] += 1
                if 'region0' in item:
                    report['warnings'].append({'file': label, 'key': key, 'reason': 'region0 ignored by legacy findImg; full-screen ROI retained'})
                if 'imgconfig' in item:
                    visit(key + '/imgconfig', item['imgconfig'])
            except (ValueError, KeyError, TypeError) as exc:
                report['skipped'].append({'file': label, 'key': key, 'reason': str(exc)})

        def visit(key, value):
            if isinstance(value, dict):
                if any(k in value for k in ('template', 'firstColor', 'ocrFind')):
                    add(key, value)
                elif set(value) == {'clickRegion'}:
                    areas[key] = rect(value['clickRegion'])
                    report['data_entries'].append(label + ':' + key)
                else:
                    for subkey, subvalue in value.items():
                        visit(key + '/' + subkey, subvalue)
            else:
                report['data_entries'].append(label + ':' + key)

        for key in raw:
            if file.stem == '副本组队' and key in ('最近好友位1', '最近好友位2'):
                # 组队战斗.js clickRecentFriendSlot uses region directly, never findImg.
                areas[key] = rect(raw[key]['region'])
                report['data_entries'].append(label + ':' + key + ' (action-only; template is a label)')
            elif file.stem == '结算' and key == 'settlements':
                for name in raw[key]:
                    try:
                        reco, action = resolve_settlement(raw, name)
                        add('settlements/' + name, reco)
                        method = action['method']
                        if method not in (1, 2):
                            raise ValueError(f'unknown settlement method: {method}')
                        settlements[name] = {'method': method, 'areas': [rect(a) if method == 1 else tuple(a) for a in action['areas']]}
                    except (ValueError, KeyError) as exc:
                        report['skipped'].append({'file': label, 'key': name, 'reason': str(exc)})
            elif file.stem == '结算' and key == 'imageTemplates':
                for name, path in raw[key].items():
                    add('imageTemplates/' + name, {'template': path})
            else:
                try:
                    visit(key, resolve_extends(raw, key))
                except (ValueError, KeyError) as exc:
                    report['skipped'].append({'file': label, 'key': key, 'reason': str(exc)})
        records[file.stem] = {'locators': expressions, 'CLICK_AREAS': areas,
                             'METADATA': metadata, 'SETTLEMENTS': settlements, 'DATA': raw}
    report['modules'] = render_screens(records, output, screen_map=screen_map,
                                       customization_root=customization_root)
    report['image_map'] = image_map
    report['kinds'] = dict(sorted(report['kinds'].items()))
    (output / 'docs').mkdir(exist_ok=True)
    (output / 'docs/MIGRATION_REPORT.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    summary = f"configs={report['config_files']} images={report['images']} locators={report['locators']} skipped={len(report['skipped'])}\n"
    summary += json.dumps(report['kinds'], ensure_ascii=False) + '\n'
    summary += ''.join(f"SKIP {e['file']}:{e['key']}: {e['reason']}\n" for e in report['skipped'])
    (output / 'docs/MIGRATION_OUTPUT.txt').write_text(summary, encoding='utf-8', newline='\n')
    return report, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT.parent / '打包版')
    parser.add_argument('--output', type=Path, default=ROOT,
                        help='输出目录；可先输出到临时目录审查，画面归属与手工修正仍取自本项目')
    args = parser.parse_args()
    _, summary = migrate(args.source, args.output, customization_root=ROOT / 'yys/ui/screens')
    print(summary, end='')


if __name__ == '__main__':
    main()
