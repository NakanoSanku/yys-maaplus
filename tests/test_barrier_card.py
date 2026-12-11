"""Public placement for each inventory category and verification against real screenshots."""
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace

from maaplus import App, Tick
import numpy as np
from PIL import Image
import pytest

from tests.fakes import FakeDevice, Frame, evidence
from yys.handlers.barrier_card import BarrierCard, BarrierCardHandler, is_public, parse_card_countdown, read_card
from yys.handlers.common import Status
from yys.navigation import Scene, create_navigator
from yys.persistence import Journal
from yys.settings import Settings
from yys.ui import locator


CARDS = 'barrier_cards'
INVITES = 'barrier_invites'
ACTIVATE = (1010, 549, 160, 111)
TAIKO = BarrierCard('太鼓', '太鼓', 24, 2400, 8)
DOUYU = BarrierCard('斗鱼', '斗鱼', 24, 2400, 15)
UMBRELLA = BarrierCard('伞室内', '伞室内', 18, 2000, 6961)
MOON = BarrierCard('太阴符咒', '太阴符咒', 28, 2800)
SPECIAL = BarrierCard('特殊变异', '绵绵冰', 6, 4000, 1)


def observed(group, *keys, **texts):
    hits = evidence(*((group, key) for key in keys))
    hits.update({id(locator(group, key)): {'text': value} for key, value in texts.items()})
    return hits


def card_evidence(card, slot, *, running=False):
    names = (slot + '太鼓',) if card.card_type == '太鼓' else ()
    texts = {slot + '名称': card.name, slot + '经验': f'式神经验 +{card.experience_per_hour}/h'}
    texts['运行中' if running else slot + '时长'] = '05:59:57' if running else f'{card.hours}小时'
    if card.bonus_per_hour:
        label = {'太鼓': '勾玉', '斗鱼': '体力', '伞室内': '金币', '特殊变异': '随机奖励'}[card.card_type]
        texts[slot + '收益'] = f'{label}+{card.bonus_per_hour}/h'
    return observed(CARDS, *names, **texts)


def placement_frames(card, receipt=True):
    base_panel = observed(CARDS, '标题', '配置选中', '关闭')
    panel = base_panel | observed(CARDS, '已筛' + card.card_type)
    empty = panel | observed(CARDS, '空卡槽', '自动邀请', 库存数量='5/10000')
    draft = panel | observed(CARDS, '可激活', '公开选项', '自动邀请') | card_evidence(card, '卡槽')
    draft[id(locator(CARDS, '可激活'))] = ACTIVATE
    public = draft | observed(CARDS, '公开已选')
    stocked = empty | observed(CARDS, '星级降序') | card_evidence(card, '首项')
    return [
        Frame('unfiltered', base_panel | observed(CARDS, '空卡槽', '打开卡种'), 'menu'),
        Frame('menu', base_panel | observed(CARDS, '空卡槽', '卡种菜单', '选' + card.card_type), 'open'),
        Frame('open', empty | observed(CARDS, '星级降序'), 'ascending'),
        Frame('ascending', empty | observed(CARDS, '星级升序'), 'inventory'),
        Frame('inventory', stocked, 'draft'),
        Frame('draft', draft, 'ready'),
        Frame('ready', public, 'active' if receipt else 'ready'),
        Frame('active', panel | card_evidence(card, '卡槽', running=True), 'claim'),
        Frame('claim', evidence(('寄养', '结界换肤'), ('寄养', '一键返回')), 'guild'),
        Frame('guild', evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ]


@pytest.mark.parametrize(('card', 'receipt'), [
    (TAIKO, True),
    (TAIKO, False),
    (DOUYU, True),
    (UMBRELLA, True),
    (MOON, True),
    (SPECIAL, True),
])
def test_highest_card_public_placement_is_single_and_observed(tmp_path, fake_clock, card, receipt):
    settings = Settings()
    navigator = create_navigator(settings)
    journal = Journal('barrier_card', tmp_path)
    device = FakeDevice(placement_frames(card, receipt), 'unfiltered', fake_clock)
    original_click = device.click_area

    def click_area(area, **kwargs):
        if area == ACTIVATE:
            assert journal.read() == {'state': 'pending', **card.details()}
        return original_click(area, **kwargs)

    device.click_area = click_area
    handler = BarrierCardHandler(replace(settings.barrier_card, card_types=(card.card_type,)), navigator, journal,
                                 clock=lambda: 1000)
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(raise_on_failure=receipt)
        if not receipt:
            assert app.failures
    if receipt:
        assert handler.result.status is Status.COMPLETED and device.current == 'home'
        assert journal.read()['state'] == 'active'
        countdown = {'next_due': 22598, 'readings': ['05:59:57', '05:59:57']}
        assert journal.read() == {'state': 'active', **countdown}
        assert handler.result.details == {**card.details(), 'public': True, 'card_stock': {card.card_type: 5},
                                          **countdown}
    else:
        assert journal.read()['state'] == 'pending'
    assert device.actions.count(('ready', ACTIVATE)) == 1
    assert not any(marker == id(locator(CARDS, '自动邀请')) for _, marker in device.matches)
    ticks = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
    assert ticks['unfiltered'] == 2
    assert ticks['menu'] - ticks['unfiltered'] == 1
    assert ticks['open'] - ticks['menu'] == 2
    assert ticks['ascending'] - ticks['open'] == 1
    assert ticks['inventory'] - ticks['ascending'] == 2


def test_placement_closes_an_open_nonempty_invite_panel_and_activates(tmp_path, fake_clock):
    settings = Settings()
    navigator = create_navigator(settings)
    journal = Journal('barrier_card', tmp_path)
    frames = placement_frames(TAIKO)
    close = (931, 56, 44, 44)
    listing = observed(INVITES, '标题', '编辑', '首位好友卡框', 首位好友名='示例好友')
    listing[id(locator(INVITES, '关闭'))] = close
    frames.append(Frame('invite_list', listing, 'unfiltered'))
    device = FakeDevice(frames, 'invite_list', fake_clock)
    handler = BarrierCardHandler(settings.barrier_card, navigator, journal)
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, context=Scene.BARRIER_CARDS, retries=0).submit()
        app.run(raise_on_failure=True)

    assert handler.result.status is Status.COMPLETED
    assert [action for action in device.actions if action[0] == 'invite_list'] == [('invite_list', close)]
    assert not any(marker == id(locator(INVITES, '首位好友名')) for _, marker in device.matches)
    assert device.actions.count(('ready', ACTIVATE)) == 1
    assert device.current == 'home' and journal.read()['next_due'] == handler.result.details['next_due']


@pytest.mark.parametrize(('text', 'seconds'), [
    ('剩余时间：23小时59分', 24 * 3600),
    ('23小时59分钟30秒', 23 * 3600 + 59 * 60 + 31),
    ('1分05秒', 66),
    ('0:00:00', 0),
    ('0小时0分', 60),
    ('12小时60分', None),
    ('1分60秒', None),
    ('式神经验+2400/h', None),
])
def test_card_countdown_formats(text, seconds):
    assert parse_card_countdown(text) == seconds


@pytest.mark.parametrize(('text', 'expected'), [('00:03:18', 1199), ('模糊', None)])
def test_reads_existing_card_without_activating(tmp_path, fake_clock, text, expected):
    settings = Settings()
    frames = placement_frames(TAIKO)
    active = next(frame for frame in frames if frame.name == 'active')
    active.hits.update(observed(CARDS, 运行中=text))
    device = FakeDevice(frames, 'active', fake_clock)
    navigator = create_navigator(settings)
    handler = BarrierCardHandler(settings.barrier_card, navigator, Journal('barrier_card', tmp_path),
                                 clock=lambda: 1000)
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.result.status is Status.SKIPPED
    assert handler.result.details.get('next_due') == expected
    assert not any(area == ACTIVATE for _, area in device.actions)


@pytest.mark.parametrize('case', ['claimed', 'slow_claim', 'missing_reward', 'still_expired', 'pending_activation'])
def test_expired_card_rewards_are_claimed_before_placing_another(tmp_path, fake_clock, case):
    settings = Settings()
    claim = (874, 134, 92, 91)
    expired = observed(CARDS, '标题', '配置选中', '关闭', 运行中='00:00:00')
    own_barrier = evidence(('寄养', '结界换肤'), ('barrier', '结界卡入口'))
    reward = {} if case == 'missing_reward' else {id(locator('barrier', '结界卡奖励')): claim}
    success = case in ('claimed', 'slow_claim')
    return_panel = 'updating_slot' if case in ('slow_claim', 'still_expired') else 'unfiltered'
    frames = placement_frames(TAIKO) + [
        Frame('expired', expired, 'reward_available'),
        Frame('reward_available', own_barrier | reward, 'reward_receipt'),
        Frame('reward_receipt', own_barrier, return_panel),
        Frame('updating_slot', expired, after_captures=(2, 'unfiltered') if case == 'slow_claim' else None),
    ]
    device = FakeDevice(frames, 'expired', fake_clock)
    navigator = create_navigator(settings)
    journal = Journal('barrier_card', tmp_path)
    if case == 'pending_activation':
        journal.write({'state': 'pending', **TAIKO.details()})

    original_click = device.click_area

    def click_area(area, **kwargs):
        if device.current == 'inventory':
            assert journal.read() == {'state': 'empty'}
        return original_click(area, **kwargs)

    device.click_area = click_area
    handler = BarrierCardHandler(settings.barrier_card, navigator, journal, clock=lambda: 1000)
    errors = {'missing_reward': '未能稳定识别到期结界卡奖励入口',
              'still_expired': '未能稳定识别领取后的空结界卡槽',
              'pending_activation': '上次结界卡激活结果待核对，请检查自己的结界卡'}
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(interval=0, raise_on_failure=success)
        if not success:
            assert str(app.failures[0].error) == errors[case]

    assert device.actions.count(('reward_available', claim)) == (success or case == 'still_expired')
    assert device.actions.count(('ready', ACTIVATE)) == success
    if success:
        assert device.current == 'home' and handler.result.status is Status.COMPLETED
        assert handler.result.details['next_due'] == 22598
    elif case == 'pending_activation':
        assert not device.actions and journal.read()['state'] == 'pending'


@pytest.mark.parametrize('moving', [False, True], ids=['steady', 'moving'])
def test_ascending_sort_uses_stock_frames_only_if_control_is_steady(tmp_path, fake_clock, moving):
    settings = Settings()
    navigator = create_navigator(settings)
    frames = placement_frames(TAIKO)
    menu = next(frame for frame in frames if frame.name == 'menu')
    ascending = next(frame for frame in frames if frame.name == 'ascending')
    menu.next_click = 'ascending'
    if moving:
        displaced = {**ascending.hits, id(locator(CARDS, '星级升序')): (60, 20, 30, 40)}
        frames.append(Frame('sort_moving', displaced, after_captures=(1, 'ascending')))
        menu.next_click = 'sort_moving'
    device = FakeDevice(frames, 'unfiltered', fake_clock)
    handler = BarrierCardHandler(replace(settings.barrier_card, card_types=('太鼓',)), navigator,
                                 Journal('barrier_card', tmp_path))
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)

    assert handler.result.status is Status.COMPLETED
    ticks = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
    assert 'sort_moving' not in ticks and 'open' not in ticks
    assert ticks['ascending'] - ticks['menu'] == (3 if moving else 2)


@pytest.mark.parametrize('change', ['position', 'details'])
def test_card_selection_waits_for_a_consistent_first_row(tmp_path, fake_clock, change):
    settings = Settings()
    navigator = create_navigator(settings)
    frames = placement_frames(TAIKO)
    ascending = next(frame for frame in frames if frame.name == 'ascending')
    inventory = next(frame for frame in frames if frame.name == 'inventory')
    ascending.next_click = 'changing-row'
    first_row = inventory.hits.copy()
    if change == 'position':
        first_row[id(locator(CARDS, '首项太鼓'))] = (240, 20, 30, 40)
    else:
        first_row.update(card_evidence(replace(TAIKO, bonus_per_hour=7), '首项'))
    frames.append(Frame('changing-row', first_row, after_captures=(1, 'inventory')))
    device = FakeDevice(frames, 'unfiltered', fake_clock)
    handler = BarrierCardHandler(replace(settings.barrier_card, card_types=('太鼓',)), navigator,
                                 Journal('barrier_card', tmp_path))
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)

    assert handler.result.status is Status.COMPLETED
    ticks = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
    assert 'changing-row' not in ticks and ticks['inventory'] - ticks['ascending'] == 3


@pytest.mark.parametrize('surface', ['at_top', 'thumb_only', 'moved_row', 'large_inventory'])
def test_descending_inventory_reuses_only_a_confirmed_top_row(tmp_path, fake_clock, surface):
    settings = Settings()
    navigator = create_navigator(settings)
    frames = placement_frames(TAIKO)
    initial = next(frame for frame in frames if frame.name == 'open')
    menu = next(frame for frame in frames if frame.name == 'menu')
    stock = initial.hits | card_evidence(TAIKO, '首项') | observed(CARDS, '库存滑块到顶')
    if surface != 'thumb_only':
        stock.update(observed(CARDS, '库存首行对齐'))
    if surface == 'large_inventory':
        stock.update(observed(CARDS, 库存数量='10000/10000'))
    initial.hits = stock
    if surface == 'at_top':
        initial.next_click = 'draft'
    elif surface == 'moved_row':
        shifted = stock | {id(locator(CARDS, '首项太鼓')): (260, 20, 30, 40)}
        frames.append(Frame('shifted', shifted, after_captures=(1, 'open')))
        menu.next_click = 'shifted'
    device = FakeDevice(frames, 'unfiltered', fake_clock)
    handler = BarrierCardHandler(settings.barrier_card, navigator, Journal('barrier_card', tmp_path))

    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)

    assert handler.result.status is Status.COMPLETED
    inputs = [page for page, _ in device.actions]
    assert ('ascending' in inputs) == (surface != 'at_top')
    assert 'shifted' not in inputs and inputs.count('ready') == 1
    if surface == 'at_top':
        ticks = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
        assert ticks['open'] - ticks['menu'] == 2


@pytest.mark.parametrize(('fallback', 'moving_arrow'), [(DOUYU, False), (DOUYU, True), (None, False)],
                         ids=['first-in-stock', 'moving-arrow', 'all-out-of-stock'])
def test_card_priority_only_tries_requested_types(tmp_path, fake_clock, fallback, moving_arrow):
    priorities = ('太鼓', '斗鱼') if fallback else ('太阴符咒', '伞室内')
    settings = Settings()
    navigator = create_navigator(settings)
    journal = Journal('barrier_card', tmp_path)
    panel = observed(CARDS, '标题', '配置选中', '关闭', '空卡槽', '打开卡种')
    frames = [Frame('stock_start', panel, 'stock_menu_0')]
    for index, name in enumerate(priorities if fallback is None else priorities[:1]):
        next_scene = 'menu' if fallback else 'stock_menu_1' if index == 0 else 'claim'
        empty = panel | observed(CARDS, '已筛' + name, 库存数量='0/10000')
        if moving_arrow:
            displaced = {**empty, id(locator(CARDS, '打开卡种')): (220, 20, 30, 40)}
            frames.append(Frame('moving_arrow', displaced, after_captures=(1, f'empty_{index}')))
        frames.extend([
            Frame(f'stock_menu_{index}', panel | observed(CARDS, '卡种菜单', '选' + name),
                  'moving_arrow' if moving_arrow else f'empty_{index}'),
            Frame(f'empty_{index}', empty, next_scene),
        ])
    frames.extend(placement_frames(fallback or TAIKO))
    device = FakeDevice(frames, 'stock_start', fake_clock)
    handler = BarrierCardHandler(replace(settings.barrier_card, card_types=priorities), navigator, journal)
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(raise_on_failure=True)

    assert device.current == 'home'
    ticks = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
    assert 'moving_arrow' not in ticks
    assert ticks['empty_0'] - ticks['stock_menu_0'] == (3 if moving_arrow else 2)
    if fallback:
        assert handler.result.status is Status.COMPLETED
        assert handler.result.details['card_type'] == '斗鱼'
        assert list(handler.result.details['card_stock'].items()) == [('太鼓', 0), ('斗鱼', 5)]
        assert device.actions.count(('ready', ACTIVATE)) == 1
    else:
        assert handler.result.status is Status.SKIPPED
        assert handler.result.details == {'missing_card_types': list(priorities), 'card_stock': dict.fromkeys(priorities, 0)}
        assert not journal.path.exists()
        assert not any(area == ACTIVATE for _, area in device.actions)


def test_card_slot_is_rechecked_on_the_frame_that_confirms_the_first_row(tmp_path, fake_clock):
    settings = Settings()
    navigator = create_navigator(settings)
    journal = Journal('barrier_card', tmp_path)
    frames = placement_frames(TAIKO)
    inventory = next(frame for frame in frames if frame.name == 'inventory')
    inventory.after_captures = (1, 'changed_slot')
    changed = inventory.hits | card_evidence(TAIKO, '卡槽', running=True)
    del changed[id(locator(CARDS, '空卡槽'))]
    frames.append(Frame('changed_slot', changed, 'draft'))
    device = FakeDevice(frames, 'unfiltered', fake_clock)
    handler = BarrierCardHandler(settings.barrier_card, navigator, journal)
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(interval=0)
        assert str(app.failures[0].error) == '准备选卡时，结界卡库存首项或卡槽已变化'
    assert not journal.path.exists()
    assert not {'inventory', 'changed_slot', 'draft', 'ready'}.intersection(name for name, _ in device.actions)


@pytest.fixture
def card_frame():
    root = Path('tests/fixtures/live/barrier_cards')
    records = json.loads((root / 'expected.json').read_text(encoding='utf-8'))

    def frame(*names):
        image = Image.new('RGB', (1280, 720))
        for name in names:
            path = name + '.png'
            with Image.open(root / path) as crop:
                image.paste(crop, tuple(records[path]['crop'][:2]))
        return np.asarray(image)[..., ::-1].copy()
    return frame


@pytest.mark.native
def test_real_card_categories_and_public_permission(card_frame):
    from yys.diagnostics import image_runtime
    with image_runtime() as runtime:
        assert read_card(Tick(runtime, card_frame('inventory-first')), '首项', '太鼓') == TAIKO
        selected = Tick(runtime, card_frame('taiko-preview', 'public-checked', 'activation-ready'))
        assert read_card(selected, '卡槽', '太鼓') == TAIKO and is_public(selected)
        assert selected.match(locator(CARDS, '可激活'))
        assert not Tick(runtime, card_frame('activation-disabled')).match(locator(CARDS, '可激活'))

        for fixture, card in (('douyu', DOUYU), ('umbrella', UMBRELLA), ('moon', MOON), ('special', SPECIAL)):
            first = Tick(runtime, card_frame(fixture + '-inventory'))
            tray = Tick(runtime, card_frame(fixture + '-preview'))
            assert read_card(first, '首项', card.card_type) == card
            assert read_card(tray, '卡槽', card.card_type) == card
            assert read_card(tray, '卡槽', '太鼓') is None


@pytest.mark.native
def test_expired_reward_matches_both_gold_ring_highlights(tmp_path):
    from yys.bootstrap import RESOURCE
    from yys.diagnostics import image_runtime

    marker = locator('barrier', '结界卡奖励')
    with image_runtime(native_dir=tmp_path / 'native') as runtime:
        for name in ('own_barrier_card_reward_ring.png', 'own_barrier_card_reward_ring_alternate.png'):
            with Image.open(RESOURCE / 'image' / 'live' / name) as template:
                ring = np.array(template.convert('RGB'))
            ring[(ring == (0, 255, 0)).all(axis=-1)] = (45, 24, 52)
            x, y = 874, 134
            height, width = ring.shape[:2]
            image = np.zeros((720, 1280, 3), dtype=np.uint8)
            image[y:y + height, x:x + width] = ring[..., ::-1]
            assert runtime.match(marker, image).box == (x, y, width, height), name


@pytest.mark.native
def test_real_card_ocr_batch_reuses_field_details_and_preserves_misses(card_frame, tmp_path, monkeypatch):
    from maa.pipeline import JAnd, JOCR, JTemplateMatch
    from yys.diagnostics import image_runtime
    from yys.failure_images import FailureFrames
    from yys.task_runtime import TaskRuntime

    frame = card_frame('inventory-first')
    frame.setflags(write=False)
    bonus = locator(CARDS, '首项收益')

    with image_runtime() as native:
        def record_runtime():
            debug = FailureFrames(SimpleNamespace(assets_dir=tmp_path, run_id='card-ocr'))
            runtime = TaskRuntime(tasker=native.tasker, controller=native.controller, resource=native.resource,
                                  trace=None, debug=debug)
            calls = []
            match = runtime._recognizer.match

            def recorded(marker, image):
                calls.append(type(marker))
                return match(marker, image)

            runtime._recognizer = SimpleNamespace(match=recorded)
            runtime.observe_frame(frame, '放置结界卡')
            return runtime, calls

        runtime, calls = record_runtime()
        assert read_card(Tick(runtime, frame), '首项', '太鼓') == TAIKO
        assert calls == [JTemplateMatch, JAnd]
        expected = Tick(native, frame).match(bonus)
        cached = Tick(runtime, frame).match(bonus)
        assert (cached.text, cached.box, cached.detail.raw_detail) == (expected.text, expected.box, expected.detail.raw_detail)

        assert read_card(Tick(runtime, frame), '首项', '太鼓') == TAIKO
        assert calls == [JTemplateMatch, JAnd]

        monkeypatch.setattr(bonus, 'expected', ['从未出现在卡片上的文字'])
        assert read_card(Tick(runtime, frame), '首项', '太鼓') is None
        assert calls == [JTemplateMatch, JAnd, JOCR]
        fresh, attempts = record_runtime()
        assert read_card(Tick(fresh, frame), '首项', '太鼓') is None
        assert attempts == [JTemplateMatch, JAnd]


@pytest.mark.parametrize(('bridge', 'expected'), [(True, 'b'), (False, None)])
def test_wait_stable_can_bridge_misses_of_a_cycling_highlight(bridge, expected):
    # 2026-12-06 05:37 live: the expired-card reward ring alternated hit/miss every read.
    from yys.handlers import barrier_card
    reads = iter(['a', None, 'b', None] * 3)
    clock = iter(range(0, 10_000, 100))
    tick = SimpleNamespace(context=SimpleNamespace(elapsed_ms=lambda _: next(clock)))
    steps = barrier_card.wait_stable(SimpleNamespace(tick=tick), lambda _: next(reads), '奖励',
                                     timeout=1_000, agrees=lambda a, b: True, bridge_misses=bridge)
    try:
        while True:
            next(steps)
    except StopIteration as done:
        assert done.value == expected
    except TimeoutError:
        assert expected is None
