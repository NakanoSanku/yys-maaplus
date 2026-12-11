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
@pytest.mark.parametrize(('route', 'label'), [('fragment', '式神碎片'), ('secret', '秘闻')])
def test_bounty_pairs_a_visible_route_with_its_button_at_bottom_of_list(route, label):
    from yys.bootstrap import RESOURCE
    from yys.handlers.bounty import destination

    canvas = Image.new('RGB', (1280, 720))
    with Image.open(RESOURCE / 'image' / '悬赏' / f'{label}.png') as marker:
        canvas.paste(marker, (665, 560))
    with Image.open(RESOURCE / 'image' / '悬赏' / '前往.png') as button:
        canvas.paste(button, (1066, 558))
    frame = np.asarray(canvas)[..., ::-1].copy()
    with image_runtime() as runtime:
        assert destination(Tick(runtime, frame), route) == (route, (1066, 558, 77, 28))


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
@pytest.mark.parametrize(('name', 'minutes'), [('remaining-time.png', 103), ('noisy-live-countdown.png', 253)])
def test_native_foster_reads_only_the_real_countdown(name, minutes):
    path = Path('tests/fixtures/live/foster') / name
    record = json.loads((path.parent / 'expected.json').read_text(encoding='utf-8'))[path.name]
    frame = Image.new('RGB', (1280, 720))
    with Image.open(path) as countdown:
        frame.paste(countdown, tuple(record['crop'][:2]))
    with image_runtime() as runtime:
        pixels = np.asarray(frame)[:, :, ::-1].copy()
        assert parse_remaining(remaining_text(Tick(runtime, pixels))) == minutes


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
        assert batches.count((48, 153, 3)) == 3

        kinds = tuple(locator('foster_card', name) for name in ('未配置', '太鼓', '斗鱼'))
        taiko = kinds[1]
        with Image.open(RESOURCE / 'image' / taiko.template[0]) as png:
            title = np.asarray(png.convert('RGB'))[..., ::-1]
        height, width = title.shape[:2]
        out_of_roi = rewards()
        out_of_roi[280:280 + height, 780:780 + width] = title
        assert runtime.first_template_match(out_of_roi, kinds, label='寄养卡种') is None
        valid = rewards()
        x, y, _, _ = taiko.roi
        valid[y:y + height, x:x + width] = title
        assert all(not native.match(marker, valid) for marker in kinds[:1])
        assert native.match(taiko, valid)
        assert runtime.first_template_match(valid, kinds, label='寄养卡种') == 1
        last_batch = len(batches)
        assert runtime.first_template_match(valid.copy(), kinds, label='寄养卡种') == 1
        assert len(batches) == last_batch and batches[-1] == (181, 240, 3)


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

