"""Native synthetic OCR and safety negatives; these are not live foster evidence."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pytest
from maaplus import Tick
from yys.diagnostics import image_runtime
from yys.handlers.foster import parse_remaining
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


@pytest.mark.native
def test_native_foster_reads_the_real_countdown_from_the_share_followup():
    path = Path('tests/fixtures/live/foster/remaining-time.png')
    record = json.loads((path.parent / 'expected.json').read_text(encoding='utf-8'))[path.name]
    frame = Image.new('RGB', (1280, 720))
    with Image.open(path) as countdown:
        frame.paste(countdown, tuple(record['crop'][:2]))
    with image_runtime() as runtime:
        pixels = np.asarray(frame)[:, :, ::-1].copy()
        assert parse_remaining(remaining_text(Tick(runtime, pixels))) == 103


@pytest.mark.native
def test_foster_requires_a_loaded_detail_for_the_highlighted_row():
    from yys.handlers.foster import active_tab, read_reward, selected_slot

    folder = Path('tests/fixtures/live/foster')
    records = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))

    def frame(*regions):
        canvas = Image.new('RGB', (1280, 720))
        for region in ('list-header', 'friend-tab', *regions):
            name = region + '.png'
            with Image.open(folder / name) as image:
                canvas.paste(image, tuple(records[name]['crop'][:2]))
        return Tick(runtime, np.asarray(canvas)[..., ::-1].copy())

    with image_runtime() as runtime:
        first = frame('selected-first', 'selected-douyu')
        assert active_tab(first, 0) and not active_tab(first, 1)
        assert selected_slot(first) == 0 and read_reward(first) == '斗鱼134'

        loading = frame('selected-second', 'selected-douyu', 'list-loading')
        assert selected_slot(loading) == 1 and read_reward(loading) == '斗鱼134'
        assert not active_tab(loading, 0)

        second = frame('selected-second', 'selected-taiko')
        assert active_tab(second, 0)
        assert selected_slot(second) == 1 and read_reward(second) == '太鼓76'


@pytest.mark.native
def test_foster_batches_reward_templates_using_priority_and_reuses_a_previous_crop(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from maa.pipeline import JOr
    from yys.bootstrap import RESOURCE
    from yys.failure_images import FailureFrames
    from yys.handlers.foster import read_reward
    from yys.task_runtime import TaskRuntime
    from yys.ui import locator

    def rewards(*entries):
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        for key, x in entries:
            marker = locator('foster_card', key)
            with Image.open(RESOURCE / 'image' / marker.template[0]) as png:
                template = np.asarray(png.convert('RGB'))[..., ::-1]
            height, width = template.shape[:2]
            frame[418:418 + height, x:x + width] = template
        return frame

    first = rewards(('斗鱼92', 817), ('斗鱼118', 891))
    second = rewards(('斗鱼92', 817))
    with image_runtime() as native:
        assert all(native.match(locator('foster_card', key), first) for key in ('斗鱼92', '斗鱼118'))
        debug = FailureFrames(SimpleNamespace(assets_dir=tmp_path, run_id='foster-template-order'))
        runtime = TaskRuntime(tasker=native.tasker, controller=native.controller,
                              resource=native.resource, debug=debug, trace=None)
        recognize = runtime._recognizer.match
        batches = []

        def count(marker, image):
            if isinstance(marker, JOr):
                batches.append(image.shape)
            return recognize(marker, image)

        monkeypatch.setattr(runtime, '_recognizer', SimpleNamespace(match=count))
        for frame, expected in ((first, '斗鱼118'), (second, '斗鱼92'), (first.copy(), '斗鱼118'), (rewards(), None)):
            assert read_reward(Tick(native, frame)) == expected
            assert read_reward(Tick(runtime, frame)) == expected
        assert batches == [(48, 153, 3)] * 3


def test_settlement_keywords_are_resolvable():
    import ast
    from yys.steps import expand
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
    from yys.handlers.claims import claim_row
    from yys.handlers.courtyard_bonus import CourtyardBonusHandler
    from yys.handlers.signin import SigninHandler
    path = Path('tests/fixtures/live/round3_courtyard_agency/20261112T163000_486155.png')
    pixels = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    with image_runtime() as runtime:
        hit = Tick(runtime, pixels).match(OCR.agency_rows)
        observations = list(zip(hit.texts, hit.boxes))
        assert any('首抽' in text for text in hit.texts), hit.texts
        assert any('喂养' in text for text in hit.texts), hit.texts
        for allowed in (SigninHandler.allowed_rows, CourtyardBonusHandler.allowed_rows):
            assert claim_row(observations, observations, allowed) is None


@pytest.mark.native
def test_signed_in_row_requires_its_own_completion_stamp():
    from yys.handlers.claims import claim_row, completed_row
    from yys.handlers.signin import SigninHandler
    from yys.steps import boxes
    from yys.ui.screens.daily.agency import AgencyUI

    path = Path('tests/fixtures/live/round3_courtyard_agency/signin-completed.png')
    record = json.loads((path.parent / 'expected.json').read_text(encoding='utf-8'))[path.name]
    frame = Image.new('RGB', (1280, 720))
    with Image.open(path) as row:
        frame.paste(row, tuple(record['crop'][:2]))
    with image_runtime() as runtime:
        tick = Tick(runtime, np.asarray(frame)[:, :, ::-1].copy())
        hit = tick.match(AgencyUI.agency_rows)
        labels = list(zip(hit.texts, hit.boxes))
        stamps = boxes(tick.match(AgencyUI.事务已完成))
        assert completed_row(labels, stamps, SigninHandler.allowed_rows) == '每日一签'
        assert claim_row(labels, labels, SigninHandler.allowed_rows) is None
        assert completed_row(labels, [(985, 558, 111, 74)], SigninHandler.allowed_rows) is None
