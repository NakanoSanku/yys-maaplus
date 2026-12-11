"""Render explicitly assigned screen resources; never infer a screen from a task name."""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
from pprint import pformat
import re

ROOT = Path(__file__).resolve().parents[1]
CUSTOM = '# BEGIN SCREEN CUSTOMIZATIONS\n'


def screen_path(screen, meta):
    scenario = meta.get('scenario', '')
    if not re.fullmatch(r'[a-z][a-z0-9_]*', scenario) or not re.fullmatch(r'[a-z][a-z0-9_]*', screen):
        raise ValueError(f'UI 场景目录缺失或无效: {screen}')
    return f'{scenario}/{screen}.py'


def catalog_files(paths, scenarios):
    """Keep screen IDs stable while their source files live in scenario packages."""
    modules = {Path(path).stem: Path(path).parent.as_posix() for path in paths}
    if len(modules) != len(paths):
        raise ValueError('UI 画面 ID 不能在不同场景重复')
    header = (
        '"""Screen catalog, grouped by task scenario; one file per screen (loaded on demand)."""\n'
        'from collections.abc import Mapping\n'
        'from importlib import import_module as _import_module\n\n\n'
        'class _LazyScreenCatalog(Mapping):\n'
        '    def __init__(self, modules):\n'
        '        self._modules = modules\n'
        '        self._loaded = {}\n\n'
        '    def __getitem__(self, key):\n'
        '        if key not in self._loaded:\n'
        '            self._loaded[key] = _import_module(self._modules[key], __name__)\n'
        '        return self._loaded[key]\n\n'
        '    def __iter__(self):\n'
        '        return iter(self._modules)\n\n'
        '    def __len__(self):\n'
        '        return len(self._modules)\n\n'
        '    def __contains__(self, key):\n'
        '        return key in self._modules\n\n\n'
        'SCREENS = _LazyScreenCatalog({\n'
    )
    return {
        '__init__.py': (header
            + ''.join(f'    {name!r}: {("." + folder + "." + name)!r},\n'
                      for name, folder in sorted(modules.items())) + '})\n'),
        **{f'{folder}/__init__.py': f'"""{scenarios[folder]}：一个文件对应一个画面或弹窗。"""\n'
           for folder in sorted(set(modules.values()))},
    }


def identifier(value):
    import keyword
    result = re.sub(r'\W', '_', value)
    return 'item_' + result if not result or result[0].isdigit() or keyword.iskeyword(result) else result


def render_screens(records, output, *, screen_map=None, customization_root=None):
    """Validate the complete ownership map before writing any UI modules.

    Each item has one owner. Original group/key pairs are aliases only. Native
    parameters and click regions are copied without normalization or deduplication.
    Hand-reviewed additions at the end of each screen survive regeneration.
    """
    if screen_map is None:
        screen_map = json.loads((ROOT / 'tools/ui_screen_map.json').read_text(encoding='utf-8'))
    owners, definitions = screen_map['owners'], screen_map['screens']
    scenarios = screen_map.get('scenarios', {})
    for screen, meta in definitions.items():
        screen_path(screen, meta)
        if meta['scenario'] not in scenarios:
            raise ValueError(f'未知 UI 场景: {meta["scenario"]}')
    entries = defaultdict(list)
    for group, record in records.items():
        for key in dict.fromkeys((*record['locators'], *record['CLICK_AREAS'])):
            screen = owners.get(group, {}).get(key)
            if not screen or screen not in definitions:
                raise ValueError(f'UI 画面归属缺失: {group}/{key}; 请先更新 tools/ui_screen_map.json')
            if not re.fullmatch(r'[a-z][a-z0-9_]*', screen):
                raise ValueError(f'Invalid screen module: {screen!r}')
            entries[screen].append((group, key))

    ui_dir = Path(output) / 'yys/ui/screens'
    customization_root = Path(customization_root or ui_dir)
    rendered = {}
    module_paths = defaultdict(set)
    for screen, pairs in sorted(entries.items()):
        meta = definitions[screen]
        relative_path = screen_path(screen, meta)
        cls = ''.join(s.title() for s in screen.split('_')) + 'UI'
        counts = Counter(identifier(key) for _, key in pairs)
        attrs = {(g, k): identifier(k) if counts[identifier(k)] == 1 else identifier(g + '_' + k)
                 for g, k in pairs}
        if len(set(attrs.values())) != len(attrs):
            raise ValueError(f'UI attribute collision: {screen}')
        declarations, aliases, areas, settlements = [], {}, {}, {}
        data = { (g, k): records[g]['DATA'][k]
                 for g, mapping in owners.items() if g in records
                 for k, owner in mapping.items()
                 if owner == screen and k in records[g]['DATA']
                 and k not in records[g]['locators'] and k not in records[g]['CLICK_AREAS'] }
        for group, key in pairs:
            record, attr = records[group], attrs[group, key]
            aliases[group, key] = attr
            if key in record['locators']:
                declarations.append(f'    {attr} = {record["locators"][key]}')
            if key in record['CLICK_AREAS']:
                areas[attr] = tuple(record['CLICK_AREAS'][key])
            if group == '结算' and key.startswith('settlements/'):
                action = record['SETTLEMENTS'][key.split('/', 1)[1]]
                settlements[attr] = {**action, 'areas': [tuple(area) for area in action['areas']]}
            module_paths[f'src/config/{group}.json'].add(f'yys/ui/screens/{relative_path}')
        content = f'"""{meta["title"]}。"""\n'
        content += 'from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR\nfrom maaplus import UI\n\n'
        content += f'SCREEN_ID = {screen!r}\nSCREEN_NAME = {meta["title"]!r}\n'
        content += f'SCENARIO = {meta["scenario"]!r}\nSCENARIO_NAME = {scenarios[meta["scenario"]]!r}\n'
        content += f'FIXTURES = {tuple(meta.get("fixtures", ()))!r}\n'
        content += f'\n\nclass {cls}(UI):\n' + ('\n'.join(declarations) or '    pass') + '\n\n'
        content += f'LOCATORS = {cls}.locators()\n'
        content += f'\nLEGACY = {pformat(aliases, width=110, sort_dicts=True)}\n'
        for name, value in [('CLICK_AREAS', areas), ('SETTLEMENTS', settlements), ('DATA', data)]:
            if value:
                content += f'\n{name} = {pformat(value, width=110, sort_dicts=True)}\n'
        previous = customization_root / relative_path
        custom = ''
        if previous.exists():
            old = previous.read_text(encoding='utf-8')
            if CUSTOM in old:
                custom = old.split(CUSTOM, 1)[1]
        content += '\n' + CUSTOM + custom
        rendered[relative_path] = content

    # Keep manually authored screens (e.g. a newly captured popup with no legacy entry).
    for previous in sorted(customization_root.rglob('*.py')):
        relative_path = previous.relative_to(customization_root).as_posix()
        if previous.name == '__init__.py' or relative_path in rendered:
            continue
        old = previous.read_text(encoding='utf-8')
        if 'SCREEN_ID =' in old:
            if previous.stem not in definitions or relative_path != screen_path(previous.stem, definitions[previous.stem]):
                raise ValueError(f'请先登记手写画面的场景: {relative_path}')
            rendered[relative_path] = old
    rendered.update(catalog_files(rendered, scenarios))
    ui_dir.mkdir(parents=True, exist_ok=True)
    for name, content in rendered.items():
        (ui_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (ui_dir / name).write_text(content, encoding='utf-8', newline='\n')
    legacy_data = Path(output) / 'resource/legacy_ui_data.json'
    legacy_data.parent.mkdir(parents=True, exist_ok=True)
    legacy_data.write_text(json.dumps({g:r['DATA'] for g,r in records.items()}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return {key:sorted(paths) for key,paths in module_paths.items()}
