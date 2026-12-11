"""Architecture and migration contracts for screen-owned recognition resources."""
import ast
import json
from pathlib import Path

import pytest
from maaplus import locator_name

from tools.render_ui_screens import render_screens, CUSTOM
from yys.ui import GROUPS, SCREENS, click, locator, owning_screen

ROOT = Path(__file__).resolve().parents[1]


def test_legacy_recognition_and_actions_match_pre_refactor_contract():
    from tools.ui_contract import CONTRACT
    from yys.ui.audit import contract, differences
    changes = list(differences(json.loads(CONTRACT.read_text('utf-8')), contract()))
    assert not changes, '\n' + '\n'.join(changes)


def test_recognition_assets_are_valid():
    from yys.ui.audit import audit_assets
    review = audit_assets(ROOT / 'resource')
    assert not review.errors, '\n' + '\n'.join(review.errors)
    assert not review.warnings['duplicate_locator'], review.warnings['duplicate_locator']


def test_recorded_locator_names_resolve_after_a_marker_becomes_shared():
    from yys.ui import locator_symbols
    names = locator_symbols()
    assert names['GuildActivitiesUI.返回'] is names['KirinUI.返回']
    assert names['SougenbiChallengeUI.业原火挑战'] is names['SougenbiChallengeUI.sougenbi_title']


def test_locator_audit_rejects_copied_specs_but_accepts_the_same_object(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from maa.pipeline import JOCR

    from yys.ui import audit

    title = JOCR(expected=['^标题$'])
    left = SimpleNamespace(LOCATORS={'label': title})
    right = SimpleNamespace(LOCATORS={'alias': title})
    monkeypatch.setattr(audit, 'SCREENS', {'left': left, 'right': right})
    assert audit.audit_assets(tmp_path).warnings['duplicate_locator'] == []
    right.LOCATORS['copy'] = JOCR(expected=['^标题$'])
    assert audit.audit_assets(tmp_path).warnings['duplicate_locator'] == [['left/label', 'right/alias', 'right/copy']]


def test_every_legacy_alias_has_exactly_one_page_owner():
    aliases = set()
    for screen_id, screen in SCREENS.items():
        assert Path(screen.__file__).stem == screen_id == screen.SCREEN_ID
        assert screen.SCREEN_NAME
        for path in screen.FIXTURES:
            assert (ROOT / path).is_file(), (screen_id, path)
        for marker in screen.LOCATORS.values():
            assert locator_name(marker)
        for pair, attr in screen.LEGACY.items():
            assert pair not in aliases
            aliases.add(pair)
            assert owning_screen(*pair) is screen
            if attr in screen.LOCATORS:
                assert locator(*pair) is screen.LOCATORS[attr]
            else:
                assert attr in screen.CLICK_AREAS  # An intentional action-only region.
    assert len(aliases) == sum(len(set(g.LOCATORS) | set(g.CLICK_AREAS)) for g in GROUPS.values())


def test_screens_live_in_their_registered_scenario_and_import_as_packages():
    from importlib import import_module
    mapping = json.loads((ROOT / 'tools/ui_screen_map.json').read_text(encoding='utf-8'))
    directory = ROOT / 'yys/ui/screens'
    assert set(SCREENS) == set(mapping['screens'])
    assert {p.name for p in directory.glob('*.py')} == {'__init__.py'}
    assert {p.resolve() for p in directory.rglob('*.py') if p.name != '__init__.py'} == {
        Path(module.__file__).resolve() for module in SCREENS.values()}
    for screen_id, module in SCREENS.items():
        scenario = mapping['screens'][screen_id]['scenario']
        assert module.SCENARIO == scenario
        assert module.SCENARIO_NAME == mapping['scenarios'][scenario]
        assert Path(module.__file__).relative_to(directory).as_posix() == f'{scenario}/{screen_id}.py'
        assert import_module(f'yys.ui.screens.{scenario}.{screen_id}') is module
        assert hasattr(import_module(f'yys.ui.screens.{scenario}'), '__path__')


def test_pages_separate_entry_challenge_confirmation_and_results():
    assert owning_screen('觉醒副本', '觉醒入口').SCREEN_ID == 'explore'
    assert owning_screen('觉醒副本', '选择火麒麟').SCREEN_ID == 'awakening_tower'
    assert owning_screen('觉醒副本', '觉醒挑战按钮').SCREEN_ID == 'awakening_challenge'
    assert owning_screen('领取邮箱', '一键领取').SCREEN_ID == 'mail'
    assert owning_screen('领取邮箱', '全部领取确定').SCREEN_ID == 'mail_claim_confirm'
    assert owning_screen('领取邮箱', '获得奖励').SCREEN_ID == 'reward_dialog'
    assert owning_screen('一键每日', '花合战问号').SCREEN_ID == 'flower'
    assert owning_screen('一键每日', '吉闻界面').SCREEN_ID == 'jiwen'
    assert owning_screen('六道椒图', '首领挑战').SCREEN_ID == 'liudao_boss'
    assert owning_screen('六道椒图', '商店柔风').SCREEN_ID == 'liudao_shop'


def test_screen_click_uses_click_region_instead_of_matched_title():
    from tests.fakes import FakeDevice, Frame, evidence
    from maaplus import Tick
    device = FakeDevice([Frame('tower', evidence(('觉醒副本', '选择火麒麟')))], 'tower')
    tick = Tick(device, device.screenshot())
    assert click(tick, 'awakening_tower', '选择火麒麟')
    assert device.actions == [('tower', GROUPS['觉醒副本'].CLICK_AREAS['选择火麒麟'])]


def test_ui_definitions_are_only_in_page_modules():
    constructors = {'JTemplateMatch', 'JOCR', 'JCustomRecognition', 'JColorMatch', 'JFeatureMatch'}
    for path in (ROOT / 'yys').rglob('*.py'):
        if path.is_relative_to(ROOT / 'yys/ui/screens'):
            continue
        if path in (ROOT / 'yys/recognition.py', ROOT / 'yys/event_template.py',
                    ROOT / 'yys/fixture_promotion.py', ROOT / 'yys/ui/shared_locators.py'):
            continue  # Shared definitions and recognition constructors that consume runtime parameters.
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in constructors, (path, node.lineno)
            if isinstance(node, ast.ClassDef):
                assert not any(isinstance(base, ast.Name) and base.id == 'UI' for base in node.bases), path
    assert not list((ROOT / 'yys/ui/generated').glob('*.py'))


def sample_records():
    return {'旧任务': {'locators': {'领取': 'JOCR(expected=["领取"])'},
                      'CLICK_AREAS': {'领取': (10, 20, 30, 40)}, 'METADATA': {},
                      'SETTLEMENTS': {}, 'DATA': {}}}


def test_importer_requires_explicit_screen_assignment(tmp_path):
    with pytest.raises(ValueError, match='画面归属缺失'):
        render_screens(sample_records(), tmp_path, screen_map={'screens': {}, 'owners': {}})
    assert not (tmp_path / 'yys/ui/screens').exists()


def test_regeneration_preserves_reviewed_screen_fixes(tmp_path):
    mapping = {'scenarios': {'mail': '邮箱'}, 'screens': {'mail': {'title': '邮箱列表', 'scenario': 'mail'}},
               'owners': {'旧任务': {'领取': 'mail'}}}
    render_screens(sample_records(), tmp_path, screen_map=mapping)
    page = tmp_path / 'yys/ui/screens/mail/mail.py'
    custom = '\n# Reviewed screenshot override\nLOCATORS["领取"].roi = (1, 2, 3, 4)\n'
    page.write_text(page.read_text(encoding='utf-8') + custom, encoding='utf-8', newline='\n')
    first = page.read_bytes()
    render_screens(sample_records(), tmp_path, screen_map=mapping)
    assert page.read_bytes() == first
    assert page.read_text(encoding='utf-8').split(CUSTOM)[1] == custom


def test_regeneration_preserves_nested_manual_screens_and_workbench_configuration(tmp_path):
    mapping = {'scenarios': {'mail': '邮箱', 'common': '公共'},
               'screens': {'mail': {'title': '邮箱', 'scenario': 'mail'},
                           'confirmation_dialog': {'title': '确认', 'scenario': 'common'}},
               'owners': {'旧任务': {'领取': 'mail'}}}
    render_screens(sample_records(), tmp_path, screen_map=mapping)
    directory = tmp_path / 'yys/ui/screens'
    manual = directory / 'common/confirmation_dialog.py'
    manual.parent.mkdir()
    content = "SCREEN_ID = 'confirmation_dialog'\n# Manual OCR definitions\n"
    manual.write_text(content, encoding='utf-8')
    mail = directory / 'mail/mail.py'
    block = ('\n# BEGIN WORKBENCH CONFIGURATION\nWORKBENCH_CONFIG = {}\n'
             'from yys.ui.configuration import apply_configuration as _apply_workbench_configuration\n'
             '_apply_workbench_configuration(globals(), WORKBENCH_CONFIG)\n# END WORKBENCH CONFIGURATION\n')
    mail.write_text(mail.read_text(encoding='utf-8') + block, encoding='utf-8')
    report = render_screens(sample_records(), tmp_path, screen_map=mapping)
    assert manual.read_text(encoding='utf-8') == content
    assert mail.read_text(encoding='utf-8').endswith(block)
    assert report['src/config/旧任务.json'] == ['yys/ui/screens/mail/mail.py']
    assert "'.common.confirmation_dialog'" in (directory / '__init__.py').read_text(encoding='utf-8')


@pytest.mark.native
def test_screen_inspection_uses_real_fixture_without_a_device(capsys):
    from yys.cli import main
    from tests.safe_config import SAFE_CONFIG
    fixture = 'tests/fixtures/live/courtyard/20261112T151027_589417.png'
    assert main(['inspect', '--image', fixture, '--config', str(SAFE_CONFIG), '--group', 'mail']) == 0
    output = capsys.readouterr().out
    assert 'mail/一键领取' in output
    assert 'mail_claim_confirm/' not in output
