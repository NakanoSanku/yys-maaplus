import json
from pathlib import Path

from PIL import Image
import pytest

from tools.promote_fixture import promote


def test_every_committed_png_is_annotated_and_budgeted():
    root = Path('tests/fixtures/live')
    documentation = root / 'doc_reference'  # Specs in tools/doc_shots review these separately.
    annotated = set()
    region_bytes = 0
    capture_bytes = 0
    existing_bytes = 0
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
                if image.size != (1280, 720):
                    assert 'crop' in expected, path
                    region_bytes += path.stat().st_size
                elif name.startswith('capture-') and expected.get('source'):
                    capture_bytes += path.stat().st_size
                else:
                    existing_bytes += path.stat().st_size
            annotated.add(path)
    assert annotated == {path for path in root.rglob('*.png') if not path.is_relative_to(documentation)}
    total = sum(p.stat().st_size for p in root.rglob('*') if p.is_file() and not p.is_relative_to(documentation))
    # Wave 4 keeps full frames for the new map/overlays, audited inventory states
    # and pet navigation so safety checks can also see the unrelated controls.
    # Wave 5 adds 16,686,466 bytes for 15 full frames, including the three
    # specialty-store shelves. Their scene checks must
    # see the competing controls outside the measured regions.
    assert capture_bytes < 88_000_000, f'Promoted full frames: {capture_bytes:,} bytes'
    assert existing_bytes < 27_800_000, f'Existing full frames: {existing_bytes:,} bytes'
    metadata_bytes = total - region_bytes - capture_bytes - existing_bytes
    assert metadata_bytes < 250_000, f'Recognition metadata: {metadata_bytes:,} bytes'
    # Dec 5 guild and vehicle-navigation evidence adds about 280 kB of reviewed crops.
    # The sign-in replay adds a 423 kB crop of the card and the receipt's title and footer.
    # The 「已攻破」 dimmed-lock crop (guild_breached) adds about 8 kB.
    # The sparkling 功勋商店 card title crop (shrine_sparkle) adds about 15 kB.
    # The other solo floors, shrine counters and lock markers retain only the checked regions.
    # Wave 4 preserves individual inventory and navigation regions where a full frame is unnecessary.
    # Wave 5 adds 152,836 B for the checked six-star soul detail fields, without the equipped action buttons.
    assert region_bytes < 13_000_000, f'Reviewed regional PNGs: {region_bytes:,} bytes'


def test_promotion_is_explicit_and_crop_pixels_are_lossless(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / 'source.png'
    original = Image.new('RGB', (100, 80), (12, 54, 89))
    original.putpixel((15, 25), (33, 44, 55))
    original.save(source)
    annotation = tmp_path / 'annotation.json'
    annotation.write_text(json.dumps({'scene': None, 'locators': {'test/button': {'hit': True}}, 'review': 'reviewed'}))
    with pytest.raises(ValueError, match='directory name'):
        promote(source, annotation, '', destination_root=tmp_path/'tests/fixtures/live')
    assert not (tmp_path/'tests/fixtures/live').exists()
    promote(source, annotation, 'button', (10, 20, 30, 40), destination_root=tmp_path/'tests/fixtures/live')
    result = Image.open('tests/fixtures/live/button/source.png')
    assert result.tobytes() == original.crop((10, 20, 40, 60)).tobytes()
    expected = json.loads(Path('tests/fixtures/live/button/expected.json').read_text())
    assert expected['source.png']['crop'] == [10, 20, 30, 40]
