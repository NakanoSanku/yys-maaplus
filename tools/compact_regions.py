"""Round 1 region-only reward/tower cases; full scene negatives remain elsewhere."""
import json
from pathlib import Path
from PIL import Image

root = Path('tests/fixtures/live')
for directory in ('awakening_settlement', 'solo_settlement', 'sougenbi_settlement',
                  'spirit_result_御灵胜利结算', 'awakening_tower'):
    manifest = root / directory / 'expected.json'
    records = json.loads(manifest.read_text(encoding='utf-8'))
    for name, expected in records.items():
        if 'crop' in expected:
            continue
        positives = {key: value for key, value in expected['locators'].items() if value['hit']}
        boxes = [value['box'] for value in positives.values()]
        x = max(0, min(box[0] for box in boxes) - 30)
        y = max(0, min(box[1] for box in boxes) - 30)
        right = min(1280, max(box[0] + box[2] for box in boxes) + 30)
        bottom = min(720, max(box[1] + box[3] for box in boxes) + 30)
        source = Path('.maaplus/captures/round1') / directory / name
        with Image.open(source) as image:
            image.crop((x, y, right, bottom)).convert('RGB').save(root / directory / name, optimize=True)
        expected['locators'] = positives
        expected['crop'] = [x, y, right - x, bottom - y]
        expected['review'] += ' Round 2: region-only positive regression; full-scene negatives covered by retained full frames.'
    manifest.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
