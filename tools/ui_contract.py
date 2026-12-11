"""Compare or deliberately refresh the field-level legacy UI contract."""
import argparse
import json
from pathlib import Path

from yys.assets import resource_directory
from yys.ui.audit import audit_assets, contract, differences


CONTRACT = Path(__file__).resolve().parents[1] / 'tests/fixtures/ui_contract.json'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update', action='store_true')
    parser.add_argument('--check-assets', action='store_true', help='Fail on asset errors or duplicate definitions')
    args = parser.parse_args(argv)
    current = contract()
    if args.update:
        CONTRACT.write_text(json.dumps(current, ensure_ascii=False, indent=2, sort_keys=True) + '\n',
                            encoding='utf-8', newline='\n')
        return 0
    changes = list(differences(json.loads(CONTRACT.read_text('utf-8')), current))
    for change in changes:
        print(change)
    if args.check_assets:
        report = audit_assets(resource_directory())
        problems = [*report.errors, *(f'unreferenced PNG: {path}' for path in report.warnings['unreferenced_png']),
                    *(f'duplicate PNGs: {paths}' for paths in report.warnings['duplicate_png']),
                    *(f'duplicate locator definitions: {names}' for names in report.warnings['duplicate_locator'])]
        for problem in problems:
            print(problem)
        changes.extend(problems)
    return int(bool(changes))


if __name__ == '__main__':
    raise SystemExit(main())
