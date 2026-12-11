"""Promote an explicitly reviewed capture and its annotations, optionally cropped.

uv run python tools/promote_fixture.py CAPTURE ANNOTATION --scene personal
ANNOTATION is one JSON object with reviewed scene/locators (never inferred hits).
For regional tests use --crop x y width height; metadata retains original origin.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image

from yys.atomic_io import atomic_write_bytes, atomic_write_text
from yys.bootstrap import device_lease
from yys.paths import within_project


FIXTURES = Path(__file__).resolve().parents[1] / 'tests/fixtures/live'


def failure_source(directory):
    directory = Path(directory).resolve()
    if not directory.is_dir():
        raise ValueError(f'Failure directory does not exist: {directory}')
    latest = sorted(p for p in directory.rglob('frame-*-last-frame-*') if p.suffix.lower() in ('.png', '.webp'))
    if len(latest) == 1:
        return latest[0]
    if not latest:
        latest = sorted(p for p in directory.rglob('*') if p.suffix.lower() in ('.png', '.webp'))
        if len(latest) == 1:
            return latest[0]
    raise ValueError('Select one failure directory containing exactly one last-frame PNG')


def promote(source, annotation, scene, crop=None, *, destination_root=None):
    if not isinstance(scene, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}', scene):
        raise ValueError('scene must be a single directory name')
    expected = json.loads(Path(annotation).read_text(encoding='utf-8'))
    if not isinstance(expected, dict) or not expected.get('review') or not expected.get('locators'):
        raise ValueError('Reviewed locator expectations required')
    root = Path(destination_root or FIXTURES).resolve()
    destination = within_project(root / scene, root)
    source = Path(source)
    with Image.open(source) as image, BytesIO() as encoded:
        image = image.convert('RGB')
        if crop:
            x, y, width, height = crop
            if min(x, y) < 0 or min(width, height) <= 0 or x + width > image.width or y + height > image.height:
                raise ValueError('crop outside source')
            expected['crop'] = list(crop)
            image = image.crop((x, y, x + width, y + height))
        image.save(encoded, format='PNG', optimize=True, compress_level=9)
        pixels = encoded.getvalue()
    with device_lease(f'fixture:{destination}'):
        manifest = within_project(destination / 'expected.json', destination)
        records = json.loads(manifest.read_text(encoding='utf-8')) if manifest.is_file() else {}
        if not isinstance(records, dict):
            raise ValueError('Fixture manifest must be an object')
        frame = within_project(destination / f'{source.stem}.png', destination)
        if frame.is_file() and frame.read_bytes() != pixels:
            # Preserve the image referenced by earlier annotations while a new revision is installed.
            frame = within_project(destination / f'{source.stem}-{sha256(pixels).hexdigest()[:12]}.png', destination)
        created = not frame.exists()
        records[frame.name] = expected
        text = json.dumps(records, ensure_ascii=False, indent=2) + '\n'
        if created:
            atomic_write_bytes(frame, pixels)
        try:
            atomic_write_text(manifest, text)
        except OSError:
            if created:
                frame.unlink(missing_ok=True)
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', nargs='?', type=Path)
    parser.add_argument('--from-failure', type=Path, metavar='REPORT_DIR')
    parser.add_argument('annotation', type=Path)
    parser.add_argument('--scene', required=True)
    parser.add_argument('--crop', nargs=4, type=int)
    args = parser.parse_args()
    if (args.source is None) == (args.from_failure is None):
        parser.error('provide a source PNG or --from-failure REPORT_DIR')
    promote(failure_source(args.from_failure) if args.from_failure else args.source,
            args.annotation, args.scene, args.crop)
