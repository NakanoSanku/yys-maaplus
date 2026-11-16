"""Native synthetic OCR and safety negatives; these are not live foster evidence."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pytest
from maaplus import Tick
from yys.diagnostics import image_runtime
from yys.flows.foster import parse_remaining
from yys.ui.ocr import remaining_text


@pytest.mark.native
def test_native_foster_ocr_on_synthetic_countdown():
    font_path = Path('C:/Windows/Fonts/msyh.ttc')
    if not font_path.exists():
        pytest.skip('Chinese font unavailable for native synthetic OCR')
    canvas = Image.new('RGB', (1280, 720), 'white')
    ImageDraw.Draw(canvas).text((455, 390), '剩余时间1小时45分钟', fill='black',
                               font=ImageFont.truetype(str(font_path), 28))
    pixels = np.asarray(canvas)[:, :, ::-1].copy()
    with image_runtime() as runtime:
        assert parse_remaining(remaining_text(Tick(runtime, pixels))) == 105


def test_settlement_keywords_are_resolvable():
    import ast
    from yys.steps.settlement import expand
    for path in Path('yys').rglob('*.py'):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if not isinstance(node, ast.Call):
                continue
            for keyword in node.keywords:
                if keyword.arg not in ('success', 'failure', 'intermediate'):
                    continue
                try:
                    value = ast.literal_eval(keyword.value)
                except (ValueError, TypeError):
                    continue
                if isinstance(value, tuple):
                    for key in value:
                        expand(key)


@pytest.mark.native
def test_real_agency_summon_and_feed_rows_are_never_free_claim_candidates():
    from yys.ui.ocr import OCR
    from yys.flows.claims import claim_row
    from yys.flows.claims import FREE_ROWS
    path = Path('tests/fixtures/live/round3_courtyard_agency/20261112T163000_486155.png')
    pixels = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    with image_runtime() as runtime:
        hit = Tick(runtime, pixels).match(OCR.agency_rows)
        observations = list(zip(hit.texts, hit.boxes))
        assert any('首抽' in text for text in hit.texts), hit.texts
        assert any('喂养' in text for text in hit.texts), hit.texts
        for allowed in FREE_ROWS.values():
            assert claim_row(observations, observations, allowed) is None
