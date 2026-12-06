import json
from pathlib import Path
from PIL import Image
from tools.promote_fixture import promote


def test_every_committed_png_is_annotated_and_budgeted():
    root = Path('tests/fixtures/live')
    annotated = set()
    region_bytes = 0
    for manifest in root.rglob('expected.json'):
        records = json.loads(manifest.read_text(encoding='utf-8'))
        for name, expected in records.items():
            path = manifest.parent / name
            assert path.is_file()
            assert expected['locators'] and expected['review']
            with Image.open(path) as image:
                if 'crop' in expected:
                    x, y, width, height = expected['crop']
                    assert 0 <= x < x + width <= 1280 and 0 <= y < y + height <= 720, path
                    assert image.size == (width, height), path
                else:
                    assert image.size == (1280, 720), path
                if image.size != (1280, 720):
                    region_bytes += path.stat().st_size
            annotated.add(path)
    assert annotated == set(root.rglob('*.png'))
    total = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    # The chat incident adds about 100 kB of original UI pixels at full-frame coordinates.
    assert total - region_bytes < 27_800_000, f'Full frames and metadata: {total - region_bytes:,} bytes'
    # Dec 5 guild and vehicle-navigation evidence adds about 280 kB of reviewed crops.
    # The sign-in replay adds a 423 kB crop of the card and the receipt's title and footer.
    # The 「已攻破」 dimmed-lock crop (guild_breached) adds about 8 kB.
    # The sparkling 功勋商店 card title crop (shrine_sparkle) adds about 15 kB.
    assert region_bytes < 10_880_000, f'Reviewed regional PNGs: {region_bytes:,} bytes'


def test_promotion_is_explicit_and_crop_pixels_are_lossless(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / 'source.png'
    original = Image.new('RGB', (100, 80), (12, 54, 89))
    original.putpixel((15, 25), (33, 44, 55))
    original.save(source)
    annotation = tmp_path / 'annotation.json'
    annotation.write_text(json.dumps({'scene': None, 'locators': {'test/button': {'hit': True}}, 'review': 'reviewed'}))
    promote(source, annotation, 'button', (10, 20, 30, 40))
    result = Image.open('tests/fixtures/live/button/source.png')
    assert result.tobytes() == original.crop((10, 20, 40, 60)).tobytes()
    expected = json.loads(Path('tests/fixtures/live/button/expected.json').read_text())
    assert expected['source.png']['crop'] == [10, 20, 30, 40]
