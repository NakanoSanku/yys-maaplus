"""Keep documented commands, settings and retained screenshots reproducible."""
from dataclasses import fields
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit
from PIL import Image

from tools.render_doc_shots import load_spec
from yys.settings import Settings, load
from yys.tasks import ALL_TASKS


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'\]\((?:<([^>]+)>|([^\s)]+))')


def test_repository_markdown_file_links_exist():
    files = subprocess.check_output(['git', 'ls-files', '-co', '--exclude-standard', '-z', '--', '*.md'], cwd=ROOT)
    invalid = []
    for item in sorted(set(files.decode('utf-8').split('\0')) - {''}):
        path = ROOT / item
        if not path.is_file():
            continue
        for line_no, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            for angle, plain in LINK.findall(line):
                link = angle or plain
                if not link.startswith('#') and not urlsplit(link).scheme:
                    linked = path.parent / unquote(link.split('#', 1)[0])
                    if not linked.resolve().exists():
                        invalid.append((item, line_no, link))
    assert not invalid


def test_each_task_has_a_linked_document():
    index = ROOT / 'docs/tasks/README.md'
    rows = re.findall(r'^\| `([a-z0-9_]+)` \|[^|]+\|\s*\[[^\]]+\]\(([^)]+)\)',
                      index.read_text(encoding='utf-8'), flags=re.M)
    assert {name for name, _ in rows} == {spec.key for spec in ALL_TASKS}
    for _, target in rows:
        assert (index.parent / target).is_file()


def test_settings_example_documents_every_section_and_field():
    path = ROOT / 'config.example.toml'
    load(path)
    sections: dict[str, set[str]] = {}
    current = ''
    for line in path.read_text(encoding='utf-8').splitlines():
        if section := re.match(r'^\s*(?:#\s*)?\[([\w]+)\]\s*(?:#.*)?$', line):
            current = section[1]
            sections.setdefault(current, set())
        elif option := re.match(r'^\s*(?:#\s*)?(\w+)\s*=', line):
            sections.setdefault(current, set()).add(option[1])
    defaults = Settings()
    expected = {f.name: {option.name for option in fields(getattr(defaults, f.name))}
                for f in fields(defaults) if f.init}
    missing = {name: sorted(options - sections.get(name, set())) for name, options in expected.items()
               if name not in sections or options - sections[name]}
    assert not missing


def test_documentation_screenshots_use_retained_fixtures():
    fixture_root = ROOT / 'tests/fixtures/live'
    retained = set()
    for script in (ROOT / 'tools/doc_shots').glob('*.py'):
        for name, source, _ in load_spec(script.stem):
            path = (ROOT / source).resolve()
            assert path.is_relative_to(fixture_root) and path.is_file(), (script.name, name, source)
            retained.add(path)
    sources = set((fixture_root / 'doc_reference').iterdir())
    assert sources <= retained
    for path in sources:
        with Image.open(path) as image:
            image.verify()
