"""Public placement for each inventory category and verification against real screenshots."""
from dataclasses import replace
import json
from pathlib import Path

from maaplus import App, Tick
import numpy as np
from PIL import Image
import pytest

from tests.fakes import FakeDevice, Frame, evidence
from yys.handlers.barrier_card import BarrierCard, BarrierCardHandler, invite_count, is_public, read_card
from yys.handlers.common import Status
from yys.navigation import create_navigator
from yys.persistence import Journal
from yys.settings import Settings
from yys.ui import locator


CARDS = 'barrier_cards'
INVITES = 'barrier_invites'
EDIT = 'barrier_invite_edit'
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


def placement_frames(card, invites, receipt):
    base_panel = observed(CARDS, '标题', '配置选中', '关闭')
    panel = base_panel | observed(CARDS, '已筛' + card.card_type)
    empty = panel | observed(CARDS, '空卡槽', 库存数量='5/10000')
    draft = panel | observed(CARDS, '可激活', '公开选项', '自动邀请') | card_evidence(card, '卡槽')
    draft[id(locator(CARDS, '可激活'))] = ACTIVATE
    public = draft | observed(CARDS, '公开已选')
    modal = observed(INVITES, '标题', '编辑', '关闭')
    return [
        Frame('unfiltered', base_panel | observed(CARDS, '空卡槽', '打开卡种'), 'menu'),
        Frame('menu', base_panel | observed(CARDS, '空卡槽', '卡种菜单', '选' + card.card_type), 'open'),
        Frame('open', empty | observed(CARDS, '星级降序'), 'ascending'),
        Frame('ascending', empty | observed(CARDS, '星级升序'), 'inventory'),
        Frame('inventory', empty | observed(CARDS, '星级降序') | card_evidence(card, '首项'), 'draft'),
        Frame('draft', draft, 'public'),
        Frame('public', public, 'invite_list'),
        Frame('invite_list', modal, 'invite_editor'),
        Frame('invite_editor', observed(EDIT, '人数标题', '完成', 人数=f'{invites}/30'), 'invite_return'),
        Frame('invite_return', modal, 'ready'),
        Frame('ready', public, 'claim' if invites else 'active' if receipt else 'ready'),
        Frame('active', panel | card_evidence(card, '卡槽', running=True), 'claim'),
        Frame('claim', evidence(('寄养', '结界换肤'), ('寄养', '一键返回')), 'guild'),
        Frame('guild', evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ]


@pytest.mark.parametrize(('card', 'invites', 'receipt', 'expected'), [
    (TAIKO, 6, False, Status.SKIPPED),
    (TAIKO, 0, True, Status.COMPLETED),
    (TAIKO, 0, False, None),
    (DOUYU, 0, True, Status.COMPLETED),
    (UMBRELLA, 0, True, Status.COMPLETED),
    (MOON, 0, True, Status.COMPLETED),
    (SPECIAL, 0, True, Status.COMPLETED),
])
def test_highest_card_public_placement_is_single_and_observed(tmp_path, fake_clock, card, invites, receipt, expected):
    settings = Settings()
    navigator = create_navigator(settings)
    journal = Journal('barrier_card', tmp_path)
    device = FakeDevice(placement_frames(card, invites, receipt), 'unfiltered', fake_clock)
    original_click = device.click_area

    def click_area(area, **kwargs):
        if area == ACTIVATE:
            assert journal.read() == {'state': 'pending', **card.details()}
        return original_click(area, **kwargs)

    device.click_area = click_area
    handler = BarrierCardHandler(replace(settings.barrier_card, card_types=(card.card_type,)), navigator, journal)
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(raise_on_failure=expected is not None)
        if expected is None:
            assert app.failures
    if expected is not None:
        assert handler.result.status is expected and device.current == 'home'
    if invites:
        assert not journal.path.exists()
        assert handler.result.details == {'invite_count': invites}
    elif receipt:
        assert journal.read()['state'] == 'active'
        assert handler.result.details == {**card.details(), 'public': True}
    else:
        assert journal.read()['state'] == 'pending'
    assert device.actions.count(('ready', ACTIVATE)) == (0 if invites else 1)
    ticks = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
    assert ticks['open'] - ticks['menu'] == 2
    assert ticks['inventory'] - ticks['ascending'] == 2
    assert ticks['invite_editor'] - ticks['invite_list'] == 2


@pytest.mark.parametrize('moving', [False, True], ids=['steady', 'moving'])
def test_ascending_sort_uses_stock_frames_only_if_control_is_steady(tmp_path, fake_clock, moving):
    settings = Settings()
    navigator = create_navigator(settings)
    frames = placement_frames(TAIKO, 0, True)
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


def test_card_selection_waits_for_the_first_row_to_stop_moving(tmp_path, fake_clock):
    settings = Settings()
    navigator = create_navigator(settings)
    frames = placement_frames(TAIKO, 0, True)
    ascending = next(frame for frame in frames if frame.name == 'ascending')
    inventory = next(frame for frame in frames if frame.name == 'inventory')
    ascending.next_click = 'moving'
    moving = {**inventory.hits, id(locator(CARDS, '首项太鼓')): (240, 20, 30, 40)}
    frames.append(Frame('moving', moving, after_captures=(1, 'inventory')))
    device = FakeDevice(frames, 'unfiltered', fake_clock)
    handler = BarrierCardHandler(replace(settings.barrier_card, card_types=('太鼓',)), navigator,
                                 Journal('barrier_card', tmp_path))
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)

    assert handler.result.status is Status.COMPLETED
    ticks = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
    assert 'moving' not in ticks and ticks['inventory'] - ticks['ascending'] == 3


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
    frames.extend(placement_frames(fallback or TAIKO, 0, True))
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
        assert device.actions.count(('ready', ACTIVATE)) == 1
    else:
        assert handler.result.status is Status.SKIPPED
        assert handler.result.details == {'missing_card_types': list(priorities)}
        assert not journal.path.exists()
        assert not any(area == ACTIVATE for _, area in device.actions)


def test_invite_check_waits_for_a_moving_done_button_before_leaving(tmp_path, fake_clock):
    settings = Settings()
    navigator = create_navigator(settings)
    frames = placement_frames(TAIKO, 6, False)
    next(frame for frame in frames if frame.name == 'invite_list').next_click = 'moving_done'
    editor = next(frame for frame in frames if frame.name == 'invite_editor')
    displaced = {**editor.hits, id(locator(EDIT, '完成')): (220, 20, 30, 40)}
    frames.append(Frame('moving_done', displaced, after_captures=(1, 'invite_editor')))
    device = FakeDevice(frames, 'unfiltered', fake_clock)
    handler = BarrierCardHandler(settings.barrier_card, navigator, Journal('barrier_card', tmp_path))
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('放置结界卡', handler, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)
    ticks = {name: capture for (name, _), capture in zip(device.actions, sorted(device.acted), strict=True)}
    assert 'moving_done' not in ticks and ticks['invite_editor'] - ticks['invite_list'] == 3
    assert handler.result.status is Status.SKIPPED
    assert not any(area == ACTIVATE for _, area in device.actions)


@pytest.mark.native
def test_real_card_categories_public_permission_and_invite_count():
    from yys.diagnostics import image_runtime
    root = Path('tests/fixtures/live/barrier_cards')
    records = json.loads((root / 'expected.json').read_text(encoding='utf-8'))

    def frame(*names):
        image = Image.new('RGB', (1280, 720))
        for name in names:
            path = name + '.png'
            with Image.open(root / path) as crop:
                image.paste(crop, tuple(records[path]['crop'][:2]))
        return np.asarray(image)[..., ::-1].copy()

    with image_runtime() as runtime:
        assert read_card(Tick(runtime, frame('inventory-first')), '首项', '太鼓') == TAIKO
        selected = Tick(runtime, frame('taiko-preview', 'public-checked', 'activation-ready'))
        assert read_card(selected, '卡槽', '太鼓') == TAIKO and is_public(selected)
        assert selected.match(locator(CARDS, '可激活'))
        assert not Tick(runtime, frame('activation-disabled')).match(locator(CARDS, '可激活'))
        assert invite_count(Tick(runtime, frame('invite-count', 'invite-edit-done'))) == 6

        for fixture, card in (('douyu', DOUYU), ('umbrella', UMBRELLA), ('moon', MOON), ('special', SPECIAL)):
            first = Tick(runtime, frame(fixture + '-inventory'))
            tray = Tick(runtime, frame(fixture + '-preview'))
            assert read_card(first, '首项', card.card_type) == card
            assert read_card(tray, '卡槽', card.card_type) == card
            assert read_card(tray, '卡槽', '太鼓') is None
