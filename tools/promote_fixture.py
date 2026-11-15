"""Promote an explicitly reviewed capture and its annotations, optionally cropped.

uv run python tools/promote_fixture.py CAPTURE ANNOTATION --scene personal
ANNOTATION is one JSON object with reviewed scene/locators (never inferred hits).
For regional tests use --crop x y width height; metadata retains original origin.
"""
import argparse
import json
from pathlib import Path
from PIL import Image


def promote(source, annotation, scene, crop=None):
    if Path(scene).name != scene or scene in ('.', '..'):
        raise ValueError('scene must be a single directory name')
    expected = json.loads(Path(annotation).read_text(encoding='utf-8'))
    if not expected.get('review') or not expected.get('locators'):
        raise ValueError('Reviewed locator expectations required')
    destination = Path('tests/fixtures/live') / scene
    destination.mkdir(parents=True, exist_ok=True)
    source = Path(source)
    with Image.open(source) as image:
        image = image.convert('RGB')
        if crop:
            x, y, width, height = crop
            if min(x, y) < 0 or min(width, height) <= 0 or x + width > image.width or y + height > image.height:
                raise ValueError('crop outside source')
            expected['crop'] = list(crop)
            image = image.crop((x, y, x + width, y + height))
        image.save(destination / source.name, optimize=True, compress_level=9)
    manifest = destination / 'expected.json'
    records = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {}
    records[source.name] = expected
    manifest.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('annotation', type=Path)
    parser.add_argument('--scene', required=True)
    parser.add_argument('--crop', nargs=4, type=int)
    args = parser.parse_args()
    promote(args.source, args.annotation, args.scene, args.crop)
