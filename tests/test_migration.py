import json
from pathlib import Path
import pytest
from PIL import Image
from tools.migrate_legacy import expression, migrate, rect, resolve_extends, resolve_settlement
from yys.ui import GROUPS


@pytest.mark.parametrize('old,new', [([10,20,50,80], (10,20,40,60)), ([12,3], (12,3,1268,717)), (None,(0,0,1280,720))])
def test_regions(old, new):
    assert rect(old) == new


@pytest.mark.parametrize('value', [[1,2,3], [20,5,10,9], [0,0,0,2], [True,0,10,10], 'bad'])
def test_bad_regions_report(value):
    with pytest.raises(ValueError):
        rect(value)


def test_missing_image_and_unknown_shapes_are_not_silently_dropped(tmp_path):
    source, output = tmp_path/'legacy', tmp_path/'output'
    (source/'img').mkdir(parents=True)
    (source/'src/config').mkdir(parents=True)
    Image.new('RGB',(8,8),'red').save(source/'img/好.bmp')
    raw = {'正常': {'template':'./img/好.bmp','region':[1,2,8,9],'clickRegion':[9,10,12,13]},
           '缺失': {'template':'./img/no.bmp'}, '坏坐标': {'template':'./img/好.bmp','region':[1,2,3]},
           '派生': {'extends':'正常','clickRegion':[20,20,30,30]}, '数组': [1,2,3,4]}
    (source/'src/config/a.json').write_text(json.dumps(raw), encoding='utf-8')
    screen_map = {'scenarios': {'common': '公共'}, 'screens': {'sample_dialog': {'title': '测试弹窗', 'scenario': 'common'}},
                  'owners': {'a': {'正常': 'sample_dialog', '派生': 'sample_dialog'}}}
    report, _ = migrate(source, output, screen_map=screen_map)
    assert report['locators'] == 2
    assert report['images'] == 1
    assert len(report['skipped']) == 2
    assert 'missing image' in report['skipped'][0]['reason']
    assert (output/'resource/image/好.png').is_file()
    before = {p.relative_to(output): p.read_bytes() for p in output.rglob('*') if p.is_file()}
    migrate(source, output, screen_map=screen_map)
    assert before == {p.relative_to(output): p.read_bytes() for p in output.rglob('*') if p.is_file()}


def test_extends_cycles():
    with pytest.raises(ValueError, match='cycle'):
        resolve_extends({'a': {'extends':'b'}, 'b': {'extends':'a'}}, 'a')


def test_ocr_keeps_legacy_xywh_and_escapes_text():
    expr, kind = expression({'ocrFind':'a.b','region':[100,200,40,30]}, {})
    assert kind == 'ocr'
    assert '100, 200, 40, 30' in expr


def test_settlement_profiles_aliases_and_overrides():
    raw = GROUPS['结算'].DATA
    reco, action = resolve_settlement(raw, '通用胜利结算')
    assert reco['region'] == raw['settlementProfiles']['通用胜利区域']['region']
    assert reco['isColor'] is True
    assert action['areas'] == [[978,222,1189,496]]
    assert resolve_settlement(raw, 'fail') == resolve_settlement(raw, 'settleFail')
    assert raw['settlements']['通用胜利结算'].get('region') is None


def test_every_generated_locator_is_named_and_resource_exists():
    from maa.pipeline import JTemplateMatch, JCustomRecognition
    from maaplus import locator_name
    root = Path(__file__).resolve().parents[1]
    contract = json.loads((root/'tests/fixtures/ui_contract.json').read_text(encoding='utf-8'))
    contract = contract['groups']
    assert set(GROUPS) == set(contract) and len(contract) == 44
    for name, group in GROUPS.items():
        assert set(group.LOCATORS) == set(contract[name]['locators'])
    for module in GROUPS.values():
        for loc in module.LOCATORS.values():
            assert locator_name(loc)
            templates = loc.template if isinstance(loc, JTemplateMatch) else []
            if isinstance(loc, JCustomRecognition):
                assert loc.custom_recognition in ('LegacyMultiColor', 'LegacyColorTemplate')
                templates = loc.custom_recognition_param.get('templates', [])
            for template in templates:
                assert (root/'resource/image'/template).is_file()
