"""Compare the public locator contract and inspect bundled recognition assets."""
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
from pathlib import Path

from maa.pipeline import JCustomRecognition, JTemplateMatch
from . import GROUPS, SCREENS


def contract():
    groups = {name: {
        'locators': {key: {'type': type(marker).__name__, **asdict(marker)}
                     for key, marker in group.LOCATORS.items()},
        'click_areas': group.CLICK_AREAS, 'settlements': group.SETTLEMENTS, 'data': group.DATA,
    } for name, group in GROUPS.items()}
    screens = {screen: {
        'locators': {key: {'type': type(marker).__name__, **asdict(marker)}
                     for key, marker in module.LOCATORS.items()},
        'click_areas': getattr(module, 'CLICK_AREAS', {}),
    } for screen, module in SCREENS.items()}
    return json.loads(json.dumps({'schema': 2, 'groups': groups, 'screens': screens}, ensure_ascii=False))


def differences(expected, actual, path=''):
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(expected.keys() | actual.keys()):
            node = f'{path}.{key}' if path else key
            if key not in expected:
                yield f'{node} added'
            elif key not in actual:
                yield f'{node} removed'
            else:
                yield from differences(expected[key], actual[key], node)
    elif isinstance(expected, list) and isinstance(actual, list) and len(expected) == len(actual):
        for idx, (left, right) in enumerate(zip(expected, actual)):
            yield from differences(left, right, f'{path}[{idx}]')
    elif expected != actual or type(expected) is not type(actual):
        yield f'{path}: {expected!r} -> {actual!r}'


@dataclass
class AssetAudit:
    locators: int = 0
    missing: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    warnings: dict = field(default_factory=dict)


def _nested_templates(condition):
    if not isinstance(condition, dict) or not isinstance(recognition := condition.get('recognition'), dict):
        return
    kind, params = recognition.get('type'), recognition.get('param', {})
    if kind == 'TemplateMatch':
        yield from params.get('template', ())
    elif kind == 'Custom':
        yield from params.get('custom_recognition_param', {}).get('templates', ())
    elif kind in ('And', 'Or'):
        for child in params.get('all_of' if kind == 'And' else 'any_of', ()):
            yield from _nested_templates(child)


def audit_assets(resource: Path):
    image_dir = resource / 'image'
    files = {p.relative_to(image_dir).as_posix(): p for p in image_dir.rglob('*.png')}
    referenced = set()
    specs = defaultdict(lambda: defaultdict(list))
    report = AssetAudit()
    for screen, module in SCREENS.items():
        for key, marker in module.LOCATORS.items():
            name = f'{screen}/{key}'
            params = asdict(marker)
            spec = type(marker).__name__, json.dumps(params, ensure_ascii=False, sort_keys=True)
            specs[spec][id(marker)].append(name)
            report.locators += 1
            if isinstance(marker, JTemplateMatch):
                if not isinstance(marker.threshold, (tuple, list)):
                    report.errors.append(f'{name} threshold must be a list')
                referenced.update(marker.template)
            elif isinstance(marker, JCustomRecognition):
                referenced.update(marker.custom_recognition_param.get('templates', []))
            else:
                for key in ('all_of', 'any_of'):
                    for condition in params.get(key, ()):
                        referenced.update(_nested_templates(condition))
    report.missing = sorted(referenced - files.keys())
    report.errors.extend(f'missing template {name}' for name in report.missing)
    report.errors.extend(f'compiled file in resources: {p}' for p in resource.rglob('*.pyc'))
    if (resource.parent / '.git').exists():
        from shutil import which
        import subprocess
        if git := which('git'):
            try:
                tracked = subprocess.run([git, '-C', str(resource.parent), 'ls-files', '-z', '--', '*.pyc'],
                                         check=True, capture_output=True, timeout=8,
                                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
                report.errors.extend(f'tracked bytecode: {p}' for p in tracked.decode(errors='replace').split('\0') if p)
            except (OSError, subprocess.SubprocessError) as error:
                report.errors.append(f'git ls-files failed: {error}')
    hashes = defaultdict(list)
    for name, path in files.items():
        hashes[sha256(path.read_bytes()).digest()].append(name)
    report.warnings = {
        'unreferenced_png': sorted(files.keys() - referenced),
        'duplicate_png': sorted(sorted(paths) for paths in hashes.values() if len(paths) > 1),
        'duplicate_locator': sorted(
            sorted(name for names in instances.values() for name in names)
            for instances in specs.values() if len(instances) > 1
        ),
    }
    return report
