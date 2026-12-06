import gc
import json
from pathlib import Path
from types import SimpleNamespace
from weakref import ref
import numpy as np
import pytest
from PIL import Image
from maa.controller import CustomController
from maa.pipeline import JCustomRecognition
from maa.tasker import Tasker
from maa.toolkit import Toolkit
from maaplus import Runtime, Tick, UI, locator_name, point
from yys.bootstrap import RESOURCE, load_resource
from yys.recognition import ColorTemplate, MultiColor, color_check, multi_color
from yys.ui import locator


def test_projection_caches_stay_with_the_recognition_resource(tmp_path):
    name = 'pattern.png'
    pixels = np.arange(4 * 5 * 3, dtype=np.uint8).reshape(4, 5, 3)
    Image.fromarray(pixels).save(tmp_path / name)
    first = ColorTemplate(tmp_path)
    second = ColorTemplate(tmp_path)
    shape = (32, 40)
    fixed = first._template_prefilter_projection(name, shape)
    dynamic = first._template_projection(name, shape)
    assert fixed is not None and dynamic is not None

    for width in range(40, 92):
        assert second._template_prefilter_projection(name, (32, width)) is not None
        assert second._template_projection(name, (32, width)) is not None

    assert first._template_prefilter_projection(name, shape) is fixed
    assert first._template_projection(name, shape) is dynamic
    reference = ref(first)
    del first
    gc.collect()
    assert reference() is None


def test_multicolor_rgb_bgr_offsets_and_roi_boundary():
    image=np.zeros((20,30,3),dtype=np.uint8)
    image[8,10]=(0,0,255)
    image[6,7]=(0,255,0)
    p={'first':'#ff0000','points':[[-3,-2,'#00ff00']], 'tolerance':0}
    assert multi_color(image,(10,8,1,1),p) == (10,8,20,12)
    assert multi_color(image,(11,8,1,1),p) is None
    image[6,7]=(0,254,0)
    assert multi_color(image,(10,8,1,1),p) is None
    p['tolerance']=1
    assert multi_color(image,(10,8,1,1),p) is not None


def test_negative_offsets_cannot_wrap_numpy_array():
    image=np.zeros((5,5,3),dtype=np.uint8)
    image[0,0]=(0,0,255)
    image[-1,-1]=(0,255,0)
    assert multi_color(image,(0,0,1,1),{'first':'#ff0000','points':[[-1,-1,'#00ff00']], 'tolerance':0}) is None


def test_multicolor_keeps_first_valid_anchor_with_offsets_outside_the_roi():
    image = np.zeros((5, 9, 4), dtype=np.uint8)
    image[1, [0, 3, 7], 2] = 255
    image[3, [1, 5], 1] = [254, 255]
    params = {'first': '#ff0000', 'points': [[-2, 2, '#00ff00']], 'tolerance': 1.5}

    assert multi_color(image, (0, 1, 9, 1), params) == (3, 1, 6, 4)
    params['tolerance'] = 0.5
    assert multi_color(image, (0, 1, 9, 1), params) == (7, 1, 2, 4)


def test_multicolor_scans_in_row_order_after_clipping_the_region():
    image = np.zeros((8, 10, 3), dtype=np.uint8)
    image[2, 5, 2] = image[4, 3, 2] = 255
    image[1, 5, 1] = image[3, 3, 1] = 255
    params = {'first': '#ff0000', 'points': [(0, -1, '#00ff00')], 'tolerance': 0}
    roi = (-2, 2, 9, 4)

    assert multi_color(image, roi, params) == (5, 2, 5, 6)
    image[1, 5, 1] = 0
    assert multi_color(image, roi, params) == (3, 4, 7, 4)


@pytest.mark.parametrize('dense_first_color', [False, True])
def test_multicolor_continues_past_rejected_anchors_and_reads_across_scan_bands(dense_first_color):
    from yys.recognition import _FIRST_MATCH_SCAN_ROWS

    boundary = 10 + _FIRST_MATCH_SCAN_ROWS
    image = np.zeros((boundary * 2, 180, 3), dtype=np.uint8)
    if dense_first_color:
        image[..., 2] = 255  # The first color fills the ROI, so the offset is the selective check.
    image[14, 50, 2] = image[boundary, 26, 2] = image[boundary + 1, 8, 2] = 255
    image[12, 3] = 0
    image[10, 5] = image[boundary - 2, 28] = image[boundary - 1, 10] = (0, 255, 0)
    params = {'first': '#ff0000', 'points': [(2, -2, '#00ff00')], 'tolerance': 0}
    roi = (0, 10, 180, boundary)

    assert multi_color(image, roi, params) == (26, boundary, 25, 25)
    image[12, 52] = (0, 255, 0)
    assert multi_color(image, roi, params) == (50, 14, 25, 25)


def test_multicolor_keeps_inclusive_bounds_at_byte_extremes():
    image = np.array([[(11, 20, 250), (5, 20, 244), (0, 25, 255), (10, 15, 245)]], dtype=np.uint8)
    params = {'first': '#fa1405', 'points': [], 'tolerance': 5}
    roi = (0, 0, 0, 0)

    assert multi_color(image, roi, params) == (2, 0, 2, 1)

    wide = image.astype(np.int16)
    wide[0, 0] = (-1, 20, 250)
    wide[0, 1] = (5, 20, 256)
    assert multi_color(wide, roi, params) == (2, 0, 2, 1)

    image[0, 2, 1] = 26
    assert multi_color(image, roi, params) == (3, 0, 1, 1)


@pytest.mark.parametrize('background_blue', [0, 250])
def test_wide_multicolor_preserves_scan_order_with_sparse_or_dense_first_channel(background_blue):
    from yys.recognition import _FIRST_MATCH_SCAN_ROWS

    boundary = 10 + _FIRST_MATCH_SCAN_ROWS
    image = np.zeros((250, 160, 3), dtype=np.uint8)
    image[..., 0] = background_blue
    image[10, 8] = (250, 0, 96)  # Only the narrowest channel agrees.
    image[14, 126] = image[boundary, 26] = image[boundary, 44] = (255, 62, 102)
    image[boundary - 2, [34, 52]] = (0, 255, 0)
    params = {'first': '#6044fa', 'points': [(8, -2, '#00ff00')], 'tolerance': 6}
    roi = (8, 10, 120, 220)

    assert multi_color(image, roi, params) == (26, boundary, 25, 25)
    image[12, 134] = (0, 255, 0)  # The first valid sample can sit outside the search area.
    assert multi_color(image, roi, params) == (126, 14, 25, 25)


@pytest.mark.parametrize('sample_color, expected', [
    ('#00ff00', [8, 29]),
    ('#000000', [8, 19, 29]),
])
def test_multicolor_mask_can_change_samples_of_anchors_outside_the_mask(sample_color, expected):
    from yys.recognition import _multi_color_results

    image = np.full((12, 40, 3), 255, dtype=np.uint8)
    image[3, [8, 19, 29]] = (0, 0, 255)
    if sample_color == '#000000':
        # Masking the first anchor zeroes the second anchor's sample at x=14.
        image[3, [3, 24]] = 0
    else:
        image[3, [3, 14, 24]] = (0, 255, 0)
    original = image.copy()
    params = {'first': '#ff0000', 'points': [(-5, 0, sample_color)], 'tolerance': 0,
              'macMax': 4, 'maskWidth': 10, 'maskHeight': 6, 'estimateWidth': 7, 'estimateHeight': 5}

    count, results = _multi_color_results(image, (6, 1, 31, 8), params)

    assert count == 4
    assert [item['box'] for item in results] == [(x, 3, 7, 5) for x in expected]
    assert np.array_equal(image, original)


def test_color_template_grid_ratio_and_single_first_color_search():
    template=np.full((12,12,3),[1,100,230],dtype=np.int16)
    image=np.zeros((30,30,3),dtype=np.uint8)
    image[5:17,6:18]=template
    assert color_check(image,template,(6,5,12,12),0,9,.7)
    image[5:17,6:18]=0
    image[7,8]=template[0,0]
    assert color_check(image,template,(6,5,12,12),0,1,.7)
    assert not color_check(image,template,(6,5,12,12),0,9,.7)


def test_color_template_checks_a_partial_grid_at_the_exact_ratio():
    template = np.full((11, 11, 3), [6, 110, 254], dtype=np.int16)
    image = np.zeros((20, 25, 3), dtype=np.uint8)
    left, top = 7, 4
    # The first five samples use all three columns of row one and two of row two.
    for dx, dy in ((3, 3), (8, 3), (5, 5)):
        image[top + dy, left + dx] = (12, 104, 248)
    image[top + 5, left + 8] = template[0, 0]  # This sixth point is outside the requested sample count.
    box = (left, top, 11, 11)
    assert color_check(image, template, box, tolerance=6, samples=5, ratio=.6)
    assert not color_check(image, template, box, tolerance=6, samples=5, ratio=.61)
    assert not color_check(image, template, box, tolerance=5, samples=5, ratio=.6)


class MemoryController(CustomController):
    """Native ABI test controller; no OS/device APIs, input forbidden."""
    def connect(self): return True
    def request_uuid(self): return 'yys-offline-fixture'
    def screencap(self): raise AssertionError('direct fixture recognition must not capture')
    def start_app(self,*a): raise AssertionError('input forbidden')
    stop_app=start_app
    click=start_app
    swipe=start_app
    touch_down=start_app
    touch_move=start_app
    touch_up=start_app
    click_key=start_app
    input_text=start_app
    key_down=start_app
    key_up=start_app


@pytest.fixture(scope='module')
def native_runtime():
    Toolkit.init_option(str(RESOURCE.parent/'.maaplus/native-tests'), {'save_on_error':True})
    controller=MemoryController()
    assert controller.post_connection().wait().succeeded
    resource=load_resource()
    tasker=Tasker()
    assert tasker.bind(resource,controller)
    runtime=Runtime(tasker=tasker,controller=controller,resource=resource)
    yield runtime
    runtime.stop()


def test_queue_resource_cache_reloads_if_a_bundle_file_changes(tmp_path, monkeypatch):
    from yys import bootstrap

    asset = tmp_path / 'image' / 'template.png'
    asset.parent.mkdir()
    asset.write_bytes(b'original')
    monkeypatch.setattr(bootstrap, 'load_resource', lambda path: object())

    cache = bootstrap.QueueResourceCache(tmp_path)
    original = cache()
    assert cache() is original
    asset.write_bytes(b'edited template')
    replacement = cache()
    assert replacement is not original
    assert cache() is replacement
    assert bootstrap.QueueResourceCache(tmp_path)() is not replacement


@pytest.mark.native
@pytest.mark.parametrize('group, key', [
    ('单人挑战', '御魂满'), ('监听游戏异常', '无体力'), ('监听游戏异常', '断开游戏服务器'),
    ('监听游戏异常', '战斗断线'), ('监听游戏异常', '继续战斗'), ('监听游戏异常', '正在连接'),
    ('login', '监听游戏异常_游戏登录界面'), ('account_kicked_dialog', '账号被顶'), ('监听游戏异常', '过场插画'),
    ('六道椒图', '购买万相赐福'), ('六道椒图', '是否购买'), ('契灵', '购买鸣契石'),
    ('soul_choice_dialog', '单人挑战_自选御魂'), ('soul_choice_dialog', 'guards_自选御魂'),
    ('team_auto_invite_dialog', 'guards_默认邀请'), ('settlement_error_dialog', '结算失败'),
    ('bounty_invitation', '悬赏封印'), ('bounty_invitation', 'guards_悬赏封印'),
    ('illustration_download_dialog', 'illustration_download_title'),
    ('battle_reminder_dialog', '单人挑战_不再提醒1'), ('battle_reminder_dialog', '单人挑战_不再提醒2'),
    ('qiling_invitation_dialog', '契灵邀请'), ('qiling_invitation_dialog', '契灵邀请1'),
])
def test_popup_prefilter_preserves_native_detections_at_the_search_boundary(native_runtime, tmp_path, group, key):
    from yys.failure_images import FailureFrames
    from yys.task_runtime import TaskRuntime

    marker = locator(group, key)
    with Image.open(RESOURCE / 'image' / marker.template[0]) as photo:
        template = np.asarray(photo.convert('RGB'))[..., ::-1]
    trace = SimpleNamespace(assets_dir=tmp_path, run_id='popup-projection')
    runtime = TaskRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                          resource=native_runtime.resource, debug=FailureFrames(trace), trace=None)
    with Image.open('tests/fixtures/live/courtyard/20261112T151027_589417.png') as photo:
        frame = np.asarray(photo.convert('RGB'))[..., ::-1].copy()
    expected_miss = native_runtime.match(marker, frame)
    assert runtime.template_miss(marker, frame)
    miss = runtime.match(marker, frame)
    assert not miss.hit and miss.detail.reco_id > 0
    assert (miss.box, miss.detail.raw_detail) == (expected_miss.box, expected_miss.detail.raw_detail)
    assert runtime.template_miss(marker, frame.copy())

    x, y, width, height = marker.roi
    template_height, template_width = template.shape[:2]
    x += width - template_width
    y += height - template_height
    # Account for the game drawing a partly dimmed popup after the background.
    dimmed = np.full_like(frame, 67)
    dimmed[y:y + template_height, x:x + template_width] = template.astype(np.float32) * .65 + 24
    expected = native_runtime.match(marker, dimmed)
    assert not runtime.template_miss(marker, dimmed)
    hit = runtime.match(marker, dimmed)
    assert expected.box == (x, y, template_width, template_height)
    assert hit.hit and hit.box == expected.box and hit.detail.reco_id > 0
    assert hit.score == pytest.approx(expected.score, abs=.001)


@pytest.mark.native
def test_exploration_settlement_prefilter_keeps_the_original_search_boundary(native_runtime, tmp_path):
    from yys.failure_images import FailureFrames
    from yys.steps import Outcome, step
    from yys.task_runtime import TaskRuntime
    from yys.ui import GROUPS

    marker = locator('结算', 'settlements/探索结算')
    calls = []
    clicks = []

    class RecordedRuntime(TaskRuntime):
        def _native_detail(self, candidate, image, region):
            calls.append(candidate)
            return super()._native_detail(candidate, image, region)

        def click_area(self, area, **kwargs):
            clicks.append(tuple(area))
            return True

    debug = FailureFrames(SimpleNamespace(assets_dir=tmp_path, run_id='exploration-settlement'))
    runtime = RecordedRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                              resource=native_runtime.resource, trace=None, debug=debug)
    frame = np.full((720, 1280, 3), 47, dtype=np.uint8)

    def recognize(image):
        runtime.observe_frame(image, '探索')
        return step(Tick(runtime, image), success=('探索结算',), failure=(), intermediate=(), choose=lambda areas: areas[0])

    assert not native_runtime.match(marker, frame)
    assert recognize(frame) is Outcome.NONE and not calls and not clicks

    title = native_runtime.resource.color_templates.template(marker.template[0])
    height, width = title.shape[:2]
    x, y, search_width, search_height = marker.roi
    x += search_width - width
    y += search_height - height
    frame[y:y + height, x:x + width] = title * .6 + 30
    assert native_runtime.match(marker, frame).box == (x, y, width, height)
    assert recognize(frame) is Outcome.SUCCESS and marker in calls
    assert clicks == [GROUPS['结算'].SETTLEMENTS['探索结算']['areas'][0]]


@pytest.mark.native
def test_exploration_boss_prefilter_preserves_target_priority_at_the_search_boundary(native_runtime, tmp_path):
    from yys.failure_images import FailureFrames
    from yys.handlers import exploration
    from yys.settings import Settings
    from yys.task_runtime import TaskRuntime

    boss, small = (locator('explore_map', key) for key in ('大怪', '小怪'))
    calls = []
    clicks = []

    class RecordedRuntime(TaskRuntime):
        def _native_detail(self, candidate, image, region):
            calls.append(candidate)
            return super()._native_detail(candidate, image, region)

        def click_area(self, area, *, resolver=None, **kwargs):
            clicks.append((tuple(area), resolver))
            return True

    runtime = RecordedRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                              resource=native_runtime.resource, trace=None,
                              debug=FailureFrames(SimpleNamespace(assets_dir=tmp_path, run_id='exploration-targets')))
    frame = np.random.default_rng(55).integers(24, 224, size=(720, 1280, 3), dtype=np.uint8)
    templates = native_runtime.resource.color_templates

    def place(marker, x, y):
        template = templates.template(marker.template[0])
        height, width = template.shape[:2]
        frame[y:y + height, x:x + width] = template * .65 + 24
        return x, y, width, height

    small_box = place(small, 206, 331)

    def search():
        calls.clear()
        clicks.clear()
        run = exploration.ExploreRun(phase=exploration.Phase.SEARCH)
        runtime.observe_frame(frame, '探索')
        exploration.step(Tick(runtime, frame), run, Settings().exploration)
        assert run.phase is exploration.Phase.STARTING and run.attacks == 1
        return run.progress.monster

    assert not native_runtime.match(boss, frame)
    assert search() is exploration.Monster.SMALL
    assert boss not in calls and clicks == [(small_box, point.center)]

    x, y, width, height = boss.roi
    boss_height, boss_width = templates.template(boss.template[0]).shape[:2]
    map_with_small = frame
    for left, top in ((x + 223, y + 111), (x + width - boss_width, y + height - boss_height)):
        frame = map_with_small.copy()
        boss_box = place(boss, left, top)
        assert native_runtime.match(boss, frame).box == boss_box
        assert search() is exploration.Monster.BOSS
        assert boss in calls and small not in calls and clicks == [(boss_box, None)]


@pytest.mark.native
def test_hyakki_bet_checks_the_ghost_strip_then_the_configured_search(native_runtime, tmp_path, monkeypatch):
    from yys.failure_images import FailureFrames
    from yys.task_runtime import TaskRuntime
    from yys.ui.screens.hyakki.hyakki_bet import HyakkiBetProbeUI, is_bet_selected

    marker = locator('准备', '百鬼押中')
    probe = HyakkiBetProbeUI.鬼王区域押中
    template = native_runtime.resource.color_templates.template(marker.template[0])
    height, width = template.shape[:2]
    calls = []

    class RecordedRuntime(TaskRuntime):
        def match(self, candidate, image, **kwargs):
            calls.append(candidate)
            return super().match(candidate, image, **kwargs)

    runtime = RecordedRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                              resource=native_runtime.resource, trace=None,
                              debug=FailureFrames(SimpleNamespace(assets_dir=tmp_path, run_id='hyakki-bet')))

    def selected(position=None):
        calls.clear()
        image = np.zeros((720, 1280, 3), dtype=np.uint8)
        if position is not None:
            x, y = position
            image[y:y + height, x:x + width] = template
        image.setflags(write=False)
        runtime.observe_frame(image, '百鬼夜行')
        return is_bet_selected(Tick(runtime, image))

    assert selected((628, 370)) and calls == [probe]
    assert selected((1280 - width, 720 - height)) and calls == [probe, marker]
    assert not selected() and calls == [probe, marker]

    # Workbench updates the existing locator in place.
    monkeypatch.setattr(marker, 'roi', (0, 0, 100, 100))
    assert not selected((628, 370)) and calls == [marker]
    assert selected((10, 10)) and calls == [marker]


@pytest.mark.native
@pytest.mark.parametrize(('group', 'key'), [
    *(('六道椒图', key) for key in ('结算获得奖励', '确定', '放弃前行', '放弃弹窗', '御魂满',
                                  '一百奖励', '一百五奖励', '椒图开启', '椒图确定一', '椒图开启一')),
    *(('结算', f'settlements/{key}') for key in ('通用达摩奖励', '个突达摩结算', '寮突达摩结算',
                                              '业原火失败结算', '通关时间结算', '御灵胜利结算')),
    ('预设阵容', '预设滑块'),
    ('explore_chapter', '探索按钮'),
    ('每周商店', '友情页'),
    ('每周商店', '神社'),
    ('gallery', 'gallery_boss_label'),
    ('share', '绘卷微信按钮'),
    ('guild', '进入结界2'),
    ('shop_gifts', '免费礼包'),
    ('shop_purchase_dialog', '全买'),
    ('secret_challenge', '秘闻挑战'),
    ('foster_countdown', '剩余时间'),
    ('地域鬼王', '地鬼挑战按钮'),
    ('寄养', '结界好友位'),
    ('加成管理', '探索主界面加成'),
    ('bounty_list', '悬赏领取'),
    ('领取邮箱', '获得奖励'),
    *(('mail', key) for key in ('无邮件', '一键已读', '删除已读')),
    ('foster_placement', '寄养界面'),
])
def test_fixed_search_prefilter_keeps_native_positive_boxes(native_runtime, tmp_path, group, key):
    from yys.failure_images import FailureFrames
    from yys.task_runtime import TaskRuntime

    marker = locator(group, key)
    colors = native_runtime.resource.color_templates
    template = colors.template(marker.template[0])
    runtime = TaskRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                          resource=native_runtime.resource, trace=None,
                          debug=FailureFrames(SimpleNamespace(assets_dir=tmp_path, run_id='fixed-search-prefilter')))
    frame = np.full((720, 1280, 3), 62, dtype=np.uint8)
    expected = native_runtime.match(marker, frame)
    miss = runtime.match(marker, frame)
    assert not expected.hit and not miss.hit and miss.detail.reco_id == 0
    assert miss.box == expected.box and miss.boxes == expected.boxes

    x, y, width, height = marker.roi
    template_height, template_width = template.shape[:2]
    x += width - template_width
    y += height - template_height
    frame[y:y + template_height, x:x + template_width] = template * .65 + 24
    expected = native_runtime.match(marker, frame)
    hit = runtime.match(marker, frame)
    assert expected.box == (x, y, template_width, template_height)
    assert hit.hit and hit.detail.reco_id > 0 and hit.box == expected.box and hit.boxes == expected.boxes
    assert hit.score == pytest.approx(expected.score, abs=.001)


@pytest.mark.native
@pytest.mark.parametrize(('group', 'key', 'rows'), [('领取邮箱', '获得奖励', 112), ('预设阵容', '预设滑块', 96)])
def test_fixed_prefilter_keeps_matches_across_search_strip_boundaries(native_runtime, group, key, rows):
    marker = locator(group, key)
    colors = native_runtime.resource.color_templates
    template = colors.template(marker.template[0])
    height, width = template.shape[:2]
    left, top, search_width, search_height = marker.roi
    # These positions include the last origin in a strip and the first in its successor.
    for boundary in range(rows, search_height - height + 1, rows):
        for offset in (boundary - 1, boundary):
            frame = np.full((720, 1280, 3), 62, dtype=np.uint8)
            x, y = left + 5, top + offset
            frame[y:y + height, x:x + width] = template * .65 + 24
            assert native_runtime.match(marker, frame).box == (x, y, width, height)
            crop = frame[top:top + search_height, left:left + search_width]
            assert not colors.rejects_template(marker, crop, fixed_search=True)


@pytest.mark.native
def test_one_soul_capacity_guard_covers_the_shared_small_prompt(native_runtime):
    from maaplus import GuardResult
    from yys.guards import fatal_guard

    smaller = locator('结算', 'guards/御魂满')
    with Image.open(RESOURCE / 'image' / smaller.template[0]) as photo:
        title = np.asarray(photo.convert('RGB'))[..., ::-1]
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    x, y, _, _ = smaller.roi
    image[y:y + title.shape[0], x:x + title.shape[1]] = title
    assert native_runtime.match(smaller, image).hit
    assert fatal_guard(Tick(native_runtime, image)) is GuardResult.ABORT


@pytest.mark.native
def test_grouped_personal_stamps_preserve_priority_and_reuse_unchanged_cells(native_runtime, tmp_path):
    from maa.pipeline import JAnd
    from yys.failure_images import FailureFrames
    from yys.handlers.raid import Cell, read_cells
    from yys.task_runtime import TaskRuntime
    from yys.ui.screens.raid.personal_board import PersonalCells

    frame = np.zeros((720, 1280, 3), dtype=np.uint8)

    def place(marker, offset):
        template = native_runtime.resource.color_templates.template(marker.template[0])
        height, width = template.shape[:2]
        x, y, _, _ = marker.roi
        x += offset
        frame[y:y + height, x:x + width] = template

    place(PersonalCells.defeated_0, 1)
    place(PersonalCells.failed_0, 120)
    place(PersonalCells.failed_1, 1)
    assert native_runtime.match(PersonalCells.defeated_0, frame)
    assert native_runtime.match(PersonalCells.failed_0, frame)
    assert native_runtime.match(PersonalCells.failed_1, frame)
    reference = read_cells(Tick(native_runtime, frame))
    assert reference[:3] == (Cell.DEFEATED, Cell.FAILED, Cell.AVAILABLE)

    debug = FailureFrames(SimpleNamespace(assets_dir=tmp_path, run_id='personal-groups'))
    compact = TaskRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                          resource=native_runtime.resource, trace=None, debug=debug)
    calls = []
    real_match = compact._recognizer.match

    def match(marker, image):
        calls.append(marker)
        return real_match(marker, image)

    compact._recognizer = SimpleNamespace(match=match)

    def scan():
        compact.observe_frame(frame, '个人突破')
        return read_cells(Tick(compact, frame))

    assert scan() == reference
    assert len(calls) == 1 and isinstance(calls[0], JAnd) and len(calls[0].all_of) == 9
    frame[0, 0] = 31
    assert scan() == reference and len(calls) == 1
    x, y, width, height = PersonalCells.failed_1.roi
    frame[y:y + height, x:x + width] = 0
    updated = scan()
    assert updated[1] is Cell.AVAILABLE and updated[:1] + updated[2:] == reference[:1] + reference[2:]
    assert len(calls) == 2 and isinstance(calls[1], JAnd) and len(calls[1].all_of) == 1


@pytest.mark.native
def test_compact_runtime_color_matches_agree_with_the_native_callback(native_runtime, tmp_path):
    from yys.failure_images import FailureFrames
    from yys.narration import TaskTraceSession
    from yys.task_runtime import TaskRuntime

    params = {'first': '#ff0000', 'points': [], 'tolerance': 0, 'maskWidth': 15}

    class Colors(UI):
        single = JCustomRecognition('LegacyMultiColor', roi=(4, 4, 90, 90), custom_recognition_param=params)
        several = JCustomRecognition('LegacyMultiColor', roi=(4, 4, 90, 90),
                                     custom_recognition_param={**params, 'macMax': 3})
        shifted = JCustomRecognition('LegacyMultiColor', roi=(4, 4, 90, 90), roi_offset=(1, 1, 0, 0),
                                     custom_recognition_param=params)
        wide = JCustomRecognition('LegacyMultiColor', roi=(4, 4, 236, 150),
                                  custom_recognition_param={**params, 'points': [[250, 0, '#00ff00']]})

    blank = np.zeros((720, 1280, 3), dtype=np.uint8)
    marked = blank.copy()
    marked[16, [10, 49], 2] = 255
    with TaskTraceSession(tmp_path, emit=lambda **_: None) as trace:
        debug = FailureFrames(trace)
        compact = TaskRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                              resource=native_runtime.resource, debug=debug, trace=trace)
        for marker in (Colors.single, Colors.several):
            for frame in (marked, blank):
                reference = native_runtime.match(marker, frame)
                result = compact.match(marker, frame)
                assert result.detail.reco_id == 0
                assert (result.hit, result.box, result.boxes, result.detail.raw_detail) == (
                    reference.hit, reference.box, reference.boxes, reference.detail.raw_detail)
        assert compact.match(Colors.shifted, marked).detail.reco_id > 0

        marked[16, 260, 1] = 255
        compact.observe_frame(marked, '图色校验')
        wide = compact.match(Colors.wide, marked)
        assert wide.hit and wide.box == native_runtime.match(Colors.wide, marked).box
        fresh = marked.copy()
        compact.observe_frame(fresh, '图色校验')
        assert compact.match(Colors.wide, fresh).detail is wide.detail
        fresh[16, 260, 1] = 0  # The stencil reaches beyond the anchor ROI.
        compact.observe_frame(fresh, '图色校验')
        assert not compact.match(Colors.wide, fresh)


@pytest.mark.native
@pytest.mark.parametrize(('scalar_threshold', 'wide'), [(False, False), (True, False), (False, True)])
def test_compact_runtime_reuses_a_fixed_template_only_for_the_same_region(
        native_runtime, tmp_path, scalar_threshold, wide, monkeypatch):
    from dataclasses import replace
    from yys.failure_images import FailureFrames
    from yys.narration import TaskTraceSession
    from yys.task_runtime import TaskRuntime

    photos = Path(__file__).parent / 'fixtures/live/foster'
    records = json.loads((photos / 'expected.json').read_text(encoding='utf-8'))

    def frame(name):
        canvas = Image.new('RGB', (1280, 720))
        with Image.open(photos / name) as crop:
            canvas.paste(crop, tuple(records[name]['crop'][:2]))
        return np.asarray(canvas)[..., ::-1].copy()

    source = locator('foster_card', '斗鱼134')

    class Card(UI):
        reward = replace(source, roi=(490, 200, 680, 350) if wide else source.roi,
                         threshold=source.threshold[0] if scalar_threshold else source.threshold)

    marker = Card.reward
    selected = frame('selected-douyu.png')
    other_screen_change = selected.copy()
    other_screen_change[0, 0] = 255
    updated_card = frame('selected-taiko.png')

    with TaskTraceSession(tmp_path, emit=lambda **_: None) as trace:
        debug = FailureFrames(trace)
        compact = TaskRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                              resource=native_runtime.resource, debug=debug, trace=trace)
        native = compact._recognizer.match
        record_debug = debug.record_recognition
        crops, observations = [], []

        def recognize(region_marker, region, **kwargs):
            crops.append((region_marker.roi, region.shape))
            return native(region_marker, region, **kwargs)

        def record_frame(image, label, hit, box):
            assert image.shape == selected.shape
            observations.append((label, hit, box))
            return record_debug(image, label, hit, box)

        monkeypatch.setattr(compact, '_recognizer', SimpleNamespace(match=recognize))
        monkeypatch.setattr(debug, 'record_recognition', record_frame)
        first = Tick(compact, selected).match(marker, label='当前寄养收益')
        repeated = Tick(compact, other_screen_change).match(marker)
        updated = Tick(compact, updated_card).match(marker)
        repeated_miss = Tick(compact, updated_card.copy()).match(marker)
        assert first.hit and not updated.hit
        assert repeated.detail is first.detail
        assert repeated_miss.detail is updated.detail
        _, _, width, height = marker.roi
        assert crops == [((0, 0, width, height), (height, width, 3))] * 2
        assert observations == [
            ('当前寄养收益' if index == 0 else locator_name(marker), result.hit, result.box)
            for index, result in enumerate((first, repeated, updated, repeated_miss))
        ]

        for pixels, cached in ((other_screen_change, repeated), (updated_card, repeated_miss)):
            expected = native_runtime.match(marker, pixels)
            assert (cached.hit, cached.box, cached.detail.raw_detail) == (
                expected.hit, expected.box, expected.detail.raw_detail)
            assert cached.detail.all_results == expected.detail.all_results
            assert cached.detail.filtered_results == expected.detail.filtered_results
            assert cached.detail.best_result == expected.detail.best_result


@pytest.mark.native
def test_compact_color_template_preserves_the_first_color_window_outside_the_search_region(tmp_path):
    from yys.failure_images import FailureFrames
    from yys.narration import TaskTraceSession
    from yys.task_runtime import TaskRuntime

    template = (np.arange(27, dtype=np.uint8).reshape(3, 3, 3) * 4) + 10
    image_dir = tmp_path / 'image'
    image_dir.mkdir()
    Image.fromarray(template[..., ::-1]).save(image_dir / 'color.png')

    class Color(UI):
        marker = JCustomRecognition('LegacyColorTemplate', roi=(13, 11, 3, 3),
                                    custom_recognition_param={'templates': ['color.png'], 'thresholds': [.95],
                                                              'tolerance': 0, 'samples': 1, 'ratio': .7})

    absent = np.zeros((21, 23, 3), dtype=np.uint8)
    absent[11:14, 13:16] = template + 35
    present = absent.copy()
    present[20, 22] = template[0, 0]

    controller = MemoryController()
    assert controller.post_connection().wait().succeeded
    resource = load_resource(tmp_path)
    tasker = Tasker()
    assert tasker.bind(resource, controller)
    native = Runtime(tasker=tasker, controller=controller, resource=resource)
    try:
        with TaskTraceSession(tmp_path / 'runs', emit=lambda **_: None) as trace:
            compact = TaskRuntime(tasker=tasker, controller=controller, resource=resource,
                                  debug=FailureFrames(trace), trace=trace)
            for frame, expected_hit in ((present, True), (absent, False)):
                reference = native.match(Color.marker, frame)
                result = compact.match(Color.marker, frame)
                assert result.hit == reference.hit == expected_hit
                assert result.detail.reco_id == 0
                assert (result.box, result.detail.raw_detail) == (reference.box, reference.detail.raw_detail)
                outside = frame.copy()
                outside[0, 0] = 255
                assert compact.match(Color.marker, outside).detail is result.detail

            Color.marker.custom_recognition_param['tolerance'] = 40
            reference = native.match(Color.marker, absent)
            updated = compact.match(Color.marker, absent)
            assert updated.hit == reference.hit is True
            assert (updated.box, updated.detail.raw_detail) == (reference.box, reference.detail.raw_detail)
    finally:
        native.stop()


@pytest.mark.native
def test_victory_projection_skips_native_misses_and_still_checks_relocated_victory(native_runtime):
    marker = locator('结算', 'settlements/通用胜利结算')
    params = marker.custom_recognition_param
    callback = ColorTemplate(RESOURCE / 'image')
    native_calls = []

    def run_recognition(_algorithm, template_locator, pixels):
        native_calls.append(template_locator)
        return native_runtime.match(template_locator, pixels).detail

    context = SimpleNamespace(run_recognition_direct=run_recognition)
    source = Path(__file__).parent / 'fixtures/live/solo_battle/20261112T152057_586595.png'
    with Image.open(source) as photo:
        combat = np.asarray(photo.convert('RGB'))[..., ::-1].copy()

    def recognize(image, threshold):
        arguments = SimpleNamespace(image=image, roi=marker.roi, custom_recognition_param=json.dumps(
            {**params, 'thresholds': [threshold]},
        ))
        return callback.analyze(context, arguments)

    assert recognize(combat, .8) is None
    assert not native_calls
    recognize(combat, .01)
    assert len(native_calls) == 1  # The projected bound does not reject a low threshold.

    banner = np.clip(callback.template(params['templates'][0]) + 10, 0, 255).astype(np.uint8)
    height, width = banner.shape[:2]
    left, top, area_width, area_height = marker.roi
    # The smaller transform still includes both extreme placement windows.
    positions = ((left, top), (1024, 285), (left + area_width - width, top + area_height - height))
    for calls, (x, y) in enumerate(positions, start=2):
        victory = combat.copy()
        victory[y:y + height, x:x + width] = banner
        result = recognize(victory, .8)
        assert len(native_calls) == calls
        assert result is not None and result.box == (x, y, width, height)
        assert native_runtime.match(marker, victory).box == result.box


@pytest.mark.native
@pytest.mark.parametrize('boundary', ['alignment', 'tile'])
def test_victory_tiles_include_the_first_color_window_across_boundaries(native_runtime, boundary):
    from yys.recognition import SINGLE_COLOR_SAMPLE_SIZE, _VICTORY_TILE_ALIGNMENT, _VICTORY_TILE_SIZE

    marker = locator('结算', 'settlements/通用胜利结算')
    params = marker.custom_recognition_param
    callback = ColorTemplate(RESOURCE / 'image')
    template = callback.template(params['templates'][0]).astype(np.uint8)
    height, width = template.shape[:2]
    reach = SINGLE_COLOR_SAMPLE_SIZE - 1
    offset = _VICTORY_TILE_ALIGNMENT if boundary == 'alignment' else _VICTORY_TILE_SIZE
    x, y = (origin + offset - reach for origin in marker.roi[:2])
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    patch = frame[y:y + height, x:x + width]
    patch[:] = template
    patch[..., 0] += 60  # Preserves correlation while moving blue outside the color tolerance.
    calls = []

    def run_recognition(_algorithm, template_locator, pixels):
        calls.append(template_locator)
        return native_runtime.match(template_locator, pixels).detail

    context = SimpleNamespace(run_recognition_direct=run_recognition)
    arguments = SimpleNamespace(image=frame, roi=marker.roi, custom_recognition_param=json.dumps(params))
    assert callback.analyze(context, arguments) is None
    assert not calls

    patch[reach, reach] = template[0, 0]
    result = callback.analyze(context, arguments)
    assert result is not None and result.box == (x, y, width, height)
    assert len(calls) == 1


def test_victory_window_energy_is_exact_when_the_integral_wraps():
    from yys import recognition

    frame = np.full((192, 224, 3), 255, dtype=np.uint8)
    frame[70:144, 60:135] = np.random.default_rng(17).integers(0, 256, size=(74, 75, 3), dtype=np.uint8)
    shape = frame.shape[:2]
    normal = recognition._project_frame(frame, shape)
    packed = recognition._project_frame_with_packed_sums(frame, shape)
    # The integral's bottom-right corner has wrapped more than once.
    pixels = recognition._project_bgr(frame)
    mathematical_total = sum((int(value) ** 2 << recognition._MOMENT_SUM_BITS) + int(value) for value in pixels.flat)
    assert mathematical_total > 2 * (1 << 64)
    assert int(packed.pixel_sums[-1, -1]) == mathematical_total % (1 << 64)
    for height, width in ((1, 1), (66, 68), (63, 90)):
        assert height * width <= recognition._MOMENT_WINDOW_LIMIT
        np.testing.assert_array_equal(packed.window_energy(height, width), normal.window_energy(height, width))


@pytest.mark.native
def test_dense_victory_colors_keep_native_confirmation_with_one_sampled_scan(native_runtime, monkeypatch):
    from yys import recognition

    marker = locator('结算', 'settlements/通用胜利结算')
    params = marker.custom_recognition_param
    callback = ColorTemplate(RESOURCE / 'image')
    template = callback.template(params['templates'][0]).astype(np.uint8)
    height, width = template.shape[:2]
    frame = np.empty((720, 1280, 3), dtype=np.uint8)
    frame[:] = template[0, 0]
    x, y = 507, 219
    frame[y:y + height, x:x + width] = template
    checked_shapes = []
    original_match = recognition._matching_pixels

    def observe_color(image, color, tolerance):
        checked_shapes.append(image.shape[:2])
        return original_match(image, color, tolerance)

    monkeypatch.setattr(recognition, '_matching_pixels', observe_color)
    context = SimpleNamespace(run_recognition_direct=lambda _, target, crop: native_runtime.match(target, crop).detail)
    arguments = SimpleNamespace(image=frame, roi=marker.roi, custom_recognition_param=json.dumps(params))
    result = callback.analyze(context, arguments)
    assert result is not None and result.box == (x, y, width, height)
    stride = recognition._VICTORY_TILE_SAMPLE_STEP
    assert checked_shapes == [((marker.roi[3] - height) // stride + 1, (marker.roi[2] - width) // stride + 1)]


@pytest.mark.native
def test_preparation_variants_share_only_the_same_projected_pixels(native_runtime, monkeypatch):
    from yys import recognition

    markers = [locator('准备', key) for key in ('准备', '准备一')]
    callback = ColorTemplate(RESOURCE / 'image')
    original = recognition._project_frame
    projections = []

    def counted(image, fft_shape):
        projections.append(image.shape)
        return original(image, fft_shape)

    monkeypatch.setattr(recognition, '_project_frame', counted)
    context = SimpleNamespace(run_recognition_direct=lambda _type, marker, image: native_runtime.match(marker, image).detail)

    def recognize(marker, frame):
        args = SimpleNamespace(image=frame, roi=marker.roi,
                               custom_recognition_param=json.dumps(marker.custom_recognition_param))
        return callback.analyze(context, args)

    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    small = callback.template(markers[0].custom_recognition_param['templates'][0]).astype(np.uint8)
    small_height, small_width = small.shape[:2]
    frame[320:320 + small_height, 690:690 + small_width] = small
    marker = markers[1]
    banner = callback.template(marker.custom_recognition_param['templates'][0]).astype(np.uint8)
    height, width = banner.shape[:2]
    x, y = 980, 333
    frame[y:y + height, x:x + width] = banner
    assert recognize(markers[0], frame).box == (690, 320, small_width, small_height)
    frame[0, 0] = 255  # A change outside the crop is irrelevant.
    assert recognize(marker, frame.copy()).box == (x, y, width, height)
    assert len(projections) == 1

    frame[300, 674] = 255
    assert recognize(marker, frame).box == (x, y, width, height)
    assert len(projections) == 2  # The crop now contains a new observation.


@pytest.mark.native
def test_large_preparation_skips_projection_only_when_the_color_samples_cannot_match(native_runtime, monkeypatch):
    from yys import recognition

    marker = locator('准备', '准备一')
    callback = ColorTemplate(RESOURCE / 'image')
    banner = callback.template(marker.custom_recognition_param['templates'][0]).astype(np.uint8)
    height, width = banner.shape[:2]
    left, top, search_width, search_height = marker.roi
    x, y = left + search_width - width, top + search_height - height
    projected = callback._project_preparation_frame
    calls = []

    def count_projection(image, shape):
        calls.append(shape)
        return projected(image, shape)

    monkeypatch.setattr(callback, '_project_preparation_frame', count_projection)
    matcher = lambda marker, crop: native_runtime.match(marker, crop).detail
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    assert not callback.match_fixed(frame, marker, '准备一', marker.roi, matcher).hit
    assert not calls

    dx, dy = recognition._sample_offsets(width, height, 9)
    banner[dy[:4], dx[:4]] = np.where(banner[dy[:4], dx[:4]] < 128, 255, 0)
    frame[y:y + height, x:x + width] = banner
    result = callback.match_fixed(frame, marker, '准备一', marker.roi, matcher)
    assert result.hit and result.box == (x, y, width, height)
    assert len(calls) == 1


@pytest.mark.native
@pytest.mark.parametrize(('folder', 'filename', 'group', 'key'), [
    ('barrier_cards', 'inventory-first.png', 'barrier_cards', '首项时长'),
    ('foster', 'remaining-time.png', 'foster_countdown', 'foster_time'),
])
def test_compact_ocr_keeps_text_and_boxes_and_reuses_unchanged_regions(
        native_runtime, tmp_path, monkeypatch, folder, filename, group, key):
    from dataclasses import replace
    from yys.failure_images import FailureFrames
    from yys.narration import TaskTraceSession
    from yys.task_runtime import TaskRuntime

    photos = Path(__file__).parent / 'fixtures/live' / folder
    record = json.loads((photos / 'expected.json').read_text(encoding='utf-8'))[filename]
    canvas = Image.new('RGB', (1280, 720))
    with Image.open(photos / filename) as photo:
        canvas.paste(photo, tuple(record['crop'][:2]))
    image = np.asarray(canvas)[..., ::-1].copy()
    source = locator(group, key)

    class Text(UI):
        marker = replace(source, expected=list(source.expected))

    marker = Text.marker
    reference = native_runtime.match(marker, image)
    assert reference.hit

    with TaskTraceSession(tmp_path, emit=lambda **_: None) as trace:
        compact = TaskRuntime(tasker=native_runtime.tasker, controller=native_runtime.controller,
                              resource=native_runtime.resource, debug=FailureFrames(trace), trace=trace)
        recognize = compact._recognizer.match
        x, y, width, height = marker.roi
        calls = []

        def recognize_crop(local_marker, pixels):
            assert local_marker.roi == (0, 0, width, height)
            assert pixels.shape == (height, width, 3)
            calls.append(local_marker)
            return recognize(local_marker, pixels)

        monkeypatch.setattr(compact, '_recognizer', SimpleNamespace(match=recognize_crop))
        result = compact.match(marker, image)
        assert result.hit
        assert result.box == reference.box
        assert result.detail.raw_detail == reference.detail.raw_detail
        assert result.detail.all_results == reference.detail.all_results
        assert result.detail.filtered_results == reference.detail.filtered_results
        elsewhere = image.copy()
        elsewhere[0, 0, 0] ^= 255
        assert compact.match(marker, elsewhere).detail is result.detail
        assert len(calls) == 1

        blank = image.copy()
        blank[y:y + height, x:x + width] = 0
        miss = compact.match(marker, blank)
        assert not miss.hit
        assert compact.match(marker, blank.copy()).detail is miss.detail
        assert len(calls) == 2

        assert compact.match(marker, image).hit
        marker.expected[:] = ['^__no_matching_text__$']
        assert not compact.match(marker, image).hit
        assert len(calls) == 4
        assert result.detail.best_result == reference.detail.best_result


@pytest.mark.native
def test_shared_recognition_regions_use_the_observed_frame_digest(native_runtime, tmp_path, monkeypatch):
    from dataclasses import replace
    from yys import task_runtime
    from yys.failure_images import FailureFrames
    from yys.narration import TaskTraceSession
    from yys.ui import locator

    source = locator('觉醒副本', '觉醒挑战界面')

    class Markers(UI):
        title = replace(source)
        alias = replace(source)
        alternate = replace(source, threshold=[0.79])
        whole_frame = replace(source, roi=(0, 0, 0, 0))

    path = Path('tests/fixtures/live/awakening/20261112T151418_551378.png')
    with Image.open(path) as photo:
        frame = np.asarray(photo.convert('RGB'))[..., ::-1].copy()
    hashes = []
    digest = task_runtime.sha256

    def record_hash(pixels):
        hashes.append(pixels.nbytes)
        return digest(pixels)

    monkeypatch.setattr(task_runtime, 'sha256', record_hash)
    with TaskTraceSession(tmp_path, emit=lambda **_: None) as trace:
        runtime = task_runtime.TaskRuntime(
            tasker=native_runtime.tasker, controller=native_runtime.controller,
            resource=native_runtime.resource, debug=FailureFrames(trace), trace=trace,
        )
        runtime.observe_frame(frame, '单人觉醒')
        _, _, width, height = source.roi
        results = []
        for marker in (Markers.title, Markers.alias, Markers.alternate, Markers.whole_frame):
            result = runtime.match(marker, frame)
            expected = native_runtime.match(marker, frame)
            assert result.hit and (result.box, result.detail.raw_detail) == (expected.box, expected.detail.raw_detail)
            results.append(result.detail)
        assert results[0] is results[1]
        assert results[0] is not results[2]
        assert results[0] is not results[3]
        assert hashes == [width * height * 3]

        latest = frame.copy()
        runtime.observe_frame(latest, '单人觉醒')
        assert runtime.match(Markers.title, latest).detail is results[0]
        assert hashes == [width * height * 3]

        latest.fill(0)
        runtime.observe_frame(latest, '单人觉醒')
        assert not runtime.match(Markers.whole_frame, latest)
        assert not runtime.match(Markers.title, latest)
        assert not runtime.match(Markers.alias, latest)
        assert hashes == [width * height * 3] * 2


def test_cached_native_bundle_rebinds_after_closing_a_task_app(tmp_path, monkeypatch):
    from yys import bootstrap
    from yys.narration import TaskTraceSession
    from yys.settings import Settings

    class CaptureController(MemoryController):
        def screencap(self):
            return image

    def memory_connection(settings, *, serial=None):
        controller = CaptureController()
        assert controller.post_connection().wait().succeeded
        return controller, 'offline', 'adb'

    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    monkeypatch.setattr(bootstrap, 'connect_device', memory_connection)
    monkeypatch.setattr(bootstrap, 'resolve_package', lambda settings, *_: settings)
    cache = bootstrap.QueueResourceCache()
    loc = locator('六道椒图', '唤息')
    with Image.open(RESOURCE / 'image' / loc.template[0]) as im:
        template = np.asarray(im.convert('RGB'))[..., ::-1]
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    y, x = loc.roi[1] + 2, loc.roi[0] + 2
    image[y:y + template.shape[0], x:x + template.shape[1]] = template

    runtimes = []
    for policy in ('on_failure', 'hits'):
        with TaskTraceSession(tmp_path, emit=lambda **_: None) as trace:
            app, _, _ = bootstrap._build_app(Settings(), trace=trace, debug_images=policy, resource_loader=cache)
            with app:
                active = app.scheduler.runtime
                runtimes.append(active)
                matched = Tick(active, active.screenshot()).match(loc)
                assert matched.box[:2] == (x, y)
                previous = matched.detail.reco_id
                assert active.tasker.get_recognition_detail(previous) is not None
                next_frame = active.screenshot()
                assert active.tasker.get_recognition_detail(previous) is None
                assert matched.box[:2] == (x, y)
                assert Tick(active, next_frame).match(loc).box[:2] == (x, y)
    first, second = runtimes
    assert first.resource is second.resource is cache()
    assert first.tasker is not second.tasker
    assert first.controller is not second.controller
    assert first.debug is not second.debug


@pytest.mark.parametrize('group,key,position', [
    ('单人挑战', '单人御魂觉醒', None),
    ('准备', '准备', None),
    ('寄养', '结界换肤', (126, 486)),
    ('寄养', '结界换肤', (180, 464)),
    ('寄养', '寄养界面', (793, 78)),
    ('foster_friends', '好友寄养界面', (763, 36)),
])
@pytest.mark.native
def test_native_maafw_template_and_color_callback_with_synthetic_fixture(native_runtime, tmp_path, group, key, position):
    loc=locator(group,key)
    path=loc.template[0] if hasattr(loc,'template') else loc.custom_recognition_param['templates'][0]
    with Image.open(RESOURCE/'image'/path) as im:
        template=np.asarray(im.convert('RGB'))[:,:,::-1]
    height,width=template.shape[:2]
    x, y = position or (loc.roi[0] + 2, loc.roi[1] + 2)
    image=np.zeros((720,1280,3),dtype=np.uint8)
    image[y:y+height,x:x+width]=template
    # Keep an inspectable fixture on disk, explicitly synthetic (not a real game screenshot).
    fixture=tmp_path/'synthetic.png'
    Image.fromarray(image[:,:,::-1]).save(fixture)
    tick=Tick(native_runtime,image)
    hit=tick.match(loc)
    assert hit, locator_name(loc)
    assert hit.box[:2] == (x,y)
    assert tick.match(loc) is hit
    assert not Tick(native_runtime,np.zeros_like(image)).match(loc)


@pytest.mark.native
def test_native_multicolor_registered_and_traceable(native_runtime):
    class SyntheticUI(UI):
        DOTS=JCustomRecognition(roi=(0,0,100,100),custom_recognition='LegacyMultiColor',
                               custom_recognition_param={'first':'#ff0000','points':[[2,3,'#00ff00']], 'tolerance':0})
    image=np.zeros((720,1280,3),dtype=np.uint8)
    image[20,30]=(0,0,255)
    image[23,32]=(0,255,0)
    hit=Tick(native_runtime,image).match(SyntheticUI.DOTS)
    assert hit and hit.box==(30,20,25,25)
    assert locator_name(SyntheticUI.DOTS)=='SyntheticUI.DOTS'


@pytest.mark.native
def test_native_multicolor_multiple_results_are_available_through_tick(native_runtime):
    loc=JCustomRecognition(roi=(0,0,200,100),custom_recognition='LegacyMultiColor',
                          custom_recognition_param={'first':'#ff0000','points':[[2,3,'#00ff00']],
                              'tolerance':0,'macMax':3,'maskWidth':30,'maskHeight':18,
                              'estimateWidth':20,'estimateHeight':10})
    image=np.zeros((720,1280,3),dtype=np.uint8)
    for x in (30,100):
        image[20,x]=(0,0,255)
        image[23,x+2]=(0,255,0)
    original=image.copy()
    hit=Tick(native_runtime,image).match(loc)
    assert hit.boxes==((30,20,20,10),(100,20,20,10))
    assert np.array_equal(image,original)
