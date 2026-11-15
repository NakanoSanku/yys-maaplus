"""One-time lossless curation; original captures remain in the ignored archive."""
import json
from pathlib import Path
from PIL import Image

root = Path('tests/fixtures/live')
paths = list(root.rglob('*.png'))
print('before', len(paths), sum(p.stat().st_size for p in paths))
gold = {e.parent / name for e in root.rglob('expected.json') for name in json.loads(e.read_text())}
p = root / 'awakening_cleanup/20261112T151952_268451.png'
e = p.parent / 'expected.json'
e.write_text(json.dumps({p.name: {
    'scene': 'AWAKENING',
    'locators': {'单人挑战/单人御魂觉醒': {'hit': True}},
    'review': 'Round 1 visually reviewed challenge return; explicit solo regression.',
}}, ensure_ascii=False, indent=2), encoding='utf-8')
gold.add(p)
# Repeated phase/transition frames add no distinct reviewed UI state. Keep the
# first fully annotated scene, both spirit selections, and every reward type.
redundant = {
    '20261112T151458_414935.png', '20261112T151919_589023.png',
    '20261112T153027_770223.png', '20261112T153620_087093.png',
    '20261112T151259_208037.png', '20261112T152312_087078.png',
    '20261112T152202_692349.png', '20261112T152957_990526.png',
    '20261112T152610_812017.png', '20261112T151102_141106.png',
    '20261112T151105_203732.png',
}
gold = {p for p in gold if p.name not in redundant}
for expected in root.rglob('expected.json'):
    data = json.loads(expected.read_text(encoding='utf-8'))
    data = {name: value for name, value in data.items() if name not in redundant}
    expected.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
for p in paths:
    destination = Path('.maaplus/captures/round1') / p.relative_to(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        destination.write_bytes(p.read_bytes())
    if p in gold:
        with Image.open(p) as im:
            im.convert('RGB').save(p, optimize=True, compress_level=9)
    else:
        p.unlink()
print('gold', len(gold), sum(p.stat().st_size for p in gold))
