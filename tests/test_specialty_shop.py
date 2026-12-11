from dataclasses import replace

import pytest

from yys.console.safety import active_safety_warnings
from yys.handlers.common import Status
from yys.handlers.specialty_shop import read_discount
from yys.persistence import Journal, journal_scope
from yys.settings import Settings
from yys.shop_choices import DEFAULT_SHOP_PAGES
from yys.tasks import task_run_settings
from yys.ui.screens.shop.specialty_shop import SpecialtyShopUI as UI
from .fakes import Frame, evidence
from .test_weekly_bosses import rows, run_task


BASE_SHOP = evidence(('商店购买', '礼包屋'), ('商店购买', '返回'))
GROCERY = evidence(('每周商店', '特殊'), ('每周商店', '一键返回'))
HOME = evidence(('庭院灯笼', '加成'))
TITLE = (220, 165, 95, 30)
PAYMENT = (213, 255, 110, 27)
CARD_DISCOUNT = (229, 218, 70, 27)


def shelf(page, name, currency, *, discount='7.5折', price=60):
    return {id(UI.货架标题): {'text': page},
            id(UI.商品清单): rows((name, TITLE), (discount, CARD_DISCOUNT), (f'{currency}{price}', PAYMENT)),
            id(UI.钱包): rows((f'{currency}1000', (900, 42, 110, 25)))}


def detail(name, currency, *, amount=60, quantity=1):
    return {id(UI.交易详情): rows((name, (440, 160, 150, 33)), (f'{currency}{amount}', (623, 405, 140, 35)),
                                (f'数量：{quantity}', (560, 455, 105, 30)), ('确认购买', (612, 514, 99, 34)))}


@pytest.mark.parametrize('page,product,currency', [('荣誉商店', '皮肤券', '荣誉'), ('魅力商店', '皮肤券', '魅力'),
                                              ('神秘商店', '御行达摩', '金币'), ('秘魂屋', '针女', '金币')])
def test_specialty_shop_register_purchase_returns_and_persists(page, product, currency, fake_clock, tmp_path, monkeypatch):
    monkeypatch.setattr('yys.handlers.weekly_shop.purchase_day', lambda: '2026-12-09')
    config = Settings()
    config = replace(config, weekly_shop=replace(config.weekly_shop, pages=(page,), products=(f'{page}/{product}',)))
    before = shelf(page, product, currency)
    after = before | evidence(('weekly_shop', '分类_特殊'), ('specialty_shop', '返回'))
    grocery = page in ('荣誉商店', '魅力商店')
    rail = {id(UI.页签): rows((page.removesuffix('商店'), (1153, 355, 86, 37)))} if grocery else {
        id(UI.门店入口): rows((page, (410, 633, 129, 32)))}
    frames = [Frame('entry', (GROCERY if grocery else BASE_SHOP) | rail, 'shelf'), Frame('shelf', before, 'details'),
              Frame('details', detail(product, currency), 'reward'), Frame('reward', evidence(('每周商店', '获得奖励')), 'back'),
              Frame('back', after, 'grocery' if grocery else 'shop'), Frame('grocery', GROCERY, 'shop'),
              Frame('shop', BASE_SHOP, 'home'), Frame('home', HOME)]
    with journal_scope(tmp_path):
        device, record = run_task('weekly_shop', config, frames, fake_clock)
        assert record.status is Status.COMPLETED and record.details['receipts'][0] == {
            'page': page, 'product': product, 'currency': currency + '购买', 'quantity': 1,
            'total_price': 60, 'status': 'purchased'}
        assert ('details', (612, 514, 99, 34)) in device.actions
        device, again = run_task('weekly_shop', config, [Frame('home', HOME)], fake_clock)
        assert not device.actions and again.details['products'][0]['status'] == 'already recorded: purchased'


@pytest.mark.parametrize('day,expected', [('2026-12-09', True), ('2026-12-12', True), ('2026-12-10', False)])
def test_free_refresh_weekdays_and_paid_discount_skip(day, expected, fake_clock, tmp_path, monkeypatch):
    monkeypatch.setattr('yys.handlers.weekly_shop.purchase_day', lambda: day)
    config = Settings()
    config = replace(config, weekly_shop=replace(config.weekly_shop, pages=('神秘商店',), products=('神秘商店/御行达摩',),
                                                  free_refresh=True, max_discount_percent=70))
    current = shelf('神秘商店', '御行达摩', '金币', discount='9折') | evidence(('specialty_shop', '返回'))
    first = current | evidence(('specialty_shop', '免费刷新'))
    frames = [Frame('first', first, 'new' if expected else 'shop'),
              Frame('new', current | evidence(('specialty_shop', '刷新回执')), 'shop'), Frame('shop', BASE_SHOP, 'home'),
              Frame('home', HOME)]
    with journal_scope(tmp_path):
        _, receipt = run_task('weekly_shop', config, frames, fake_clock)
        assert receipt.details['products'][0]['status'] == ('discount_filtered' if expected else 'closed')
        assert (Journal('purchases').read().get(day + '/神秘商店/免费刷新') == 'refreshed') == expected


@pytest.mark.parametrize('change', ['wrong product', 'price increased', 'quantity increased'])
def test_dialog_changes_block_purchase_before_journal(change, fake_clock, tmp_path):
    config = Settings()
    config = replace(config, weekly_shop=replace(config.weekly_shop, pages=('荣誉商店',),
                wait_timeout_ms=3000, products=('荣誉商店/皮肤券',)))
    case = detail('御行达摩' if change == 'wrong product' else '皮肤券', '荣誉',
                  amount=61 if change == 'price increased' else 60, quantity=2 if change == 'quantity increased' else 1)
    frames = [Frame('shelf', shelf('荣誉商店', '皮肤券', '荣誉'), 'confirm'), Frame('confirm', case)]
    with journal_scope(tmp_path):
        with pytest.raises(Exception, match='未通过复核'):
            run_task('weekly_shop', config, frames, fake_clock)
        assert Journal('purchases').read() == {}


def test_daily_gift_other_tab_only_claims_free_card_and_verifies_stamp(fake_clock):
    config = Settings()
    config = replace(config, shop=replace(config.shop, gift_tabs=('限时',)))
    paid_daily = evidence(('shop_gifts', '首格每日礼包'), ('shop_gifts', '首格魂玉标价'),
                          ('商店购买', '返回庭院')) | {id(UI.页签): rows(('限时', (1140, 250, 87, 31)))}
    def gift(extra, stamp=False):
        return {id(UI.礼包页标题): rows(('限时', (120, 30, 110, 30))),
                id(UI.商品清单): rows(('庆典礼包', TITLE), (extra, PAYMENT), ('进阶礼包', (513, 165, 91, 30)),
                                       ('6魂玉', (513, 229, 92, 32)), ('免费', (513, 272, 90, 30)))} | (
                    evidence(('商店购买', '返回庭院')) if stamp else {})
    frames = [Frame('daily', paid_daily, 'limited'), Frame('limited', gift('免费领取'), 'claimed'),
              Frame('claimed', gift('已领取', True), 'last'), Frame('last', gift('已领取', True), 'home'), Frame('home', HOME)]
    device, record = run_task('shop', config, frames, fake_clock)
    assert record.status is Status.COMPLETED and record.details['extra_claims'] == [
        {'tab': '限时', 'product': '庆典礼包', 'receipt': 'stamp'}]
    assert '1 份免费礼包' in record.reason
    assert ('limited', PAYMENT) in device.actions
    assert not any(isinstance(box, tuple) and box[:2] == (513, 272) for _, box in device.actions)


def test_default_shop_and_jade_approval():
    config = Settings()
    assert config.weekly_shop.selected_pages == DEFAULT_SHOP_PAGES and config.shop.gift_tabs == ()
    saved, _ = task_run_settings(config, 'weekly_shop', 1, options={'selected_products': ['all']})
    assert saved.weekly_shop.selected_pages == DEFAULT_SHOP_PAGES
    chosen, _ = task_run_settings(config, 'weekly_shop', 1, options={'selected_products': ['荣誉商店/皮肤券']})
    assert chosen.weekly_shop.selected_pages == ('荣誉商店',)
    risky = replace(config, weekly_shop=replace(config.weekly_shop, mystery_allow_jade=True))
    assert 'weekly_shop.mystery_allow_jade' in {w['key'] for w in active_safety_warnings(risky, 'weekly_shop')}
    assert read_discount((('7.5折', TITLE),)) == 75


def test_confirm_free_refresh_then_purchase_newly_discounted_offer(fake_clock, tmp_path, monkeypatch):
    monkeypatch.setattr('yys.handlers.weekly_shop.purchase_day', lambda: '2026-12-12')
    config = Settings()
    config = replace(config, weekly_shop=replace(config.weekly_shop, pages=('神秘商店',), products=('神秘商店/御行达摩',),
                                                  free_refresh=True, max_discount_percent=70))
    old = shelf('神秘商店', '御行达摩', '金币', discount='9折') | evidence(('specialty_shop', '免费刷新'))
    refreshed = shelf('神秘商店', '御行达摩', '金币', discount='7折') | evidence(('specialty_shop', '刷新回执'), ('specialty_shop', '返回'))
    refresh_dialog = {id(UI.交易详情): rows(('本次免费', TITLE), ('确认刷新', PAYMENT))}
    frames = [Frame('old', old, 'free'), Frame('free', refresh_dialog, 'new'), Frame('new', refreshed, 'detail'),
              Frame('detail', detail('御行达摩', '金币'), 'reward'), Frame('reward', evidence(('每周商店', '购买成功')), 'back'),
              Frame('back', refreshed, 'shop'), Frame('shop', BASE_SHOP, 'home'), Frame('home', HOME)]
    with journal_scope(tmp_path):
        device, record = run_task('weekly_shop', config, frames, fake_clock)
    assert record.details['products'] == [{'page': '神秘商店', 'product': '御行达摩', 'status': 'purchased'}]
    assert ('free', PAYMENT) in device.actions


@pytest.mark.native
def test_observed_shelves_require_the_selected_tab_and_verify_soul_prices_without_input():
    from pathlib import Path

    from maaplus import Tick

    from yys.diagnostics import image_runtime
    from yys.handlers.specialty_shop import shelf_card, soul_refresh_quote, soul_shelf_prices
    from yys.navigation import Scene, create_navigator
    from yys.replay_device import load_frame

    directory = Path('tests/fixtures/live/specialty_shop')
    with image_runtime(compact=True) as runtime:
        navigator = create_navigator(Settings())
        soul = Tick(runtime, load_frame(directory / 'capture-wave5-soul-shop.png'))
        assert navigator.detect(soul) is Scene.SOUL_SHOP
        assert sorted(price for price, _ in soul_shelf_prices(soul)) == [120000] * 2 + [240000] * 6
        assert soul_refresh_quote(soul) == ('勾玉', 2948, 3)
        assert not soul.match(UI.免费刷新)
        assert shelf_card(soul, '秘魂屋', '珍珠', 100, False)[2:] == ('金币', 240000)
        assert shelf_card(soul, '秘魂屋', '破势', 100, False)[2:] == ('金币', 120000)
        for name, expected in (('honor', Scene.HONOR_SHOP), ('charm', Scene.CHARM_SHOP)):
            frame = Tick(runtime, load_frame(directory / f'capture-wave5-{name}-shop.png'))
            assert navigator.detect(frame) is expected
            assert not soul_shelf_prices(frame)
            assert soul_refresh_quote(frame) is None


def test_missing_purchase_receipt_is_not_retried(fake_clock, tmp_path):
    config = Settings()
    config = replace(config, weekly_shop=replace(config.weekly_shop, pages=('荣誉商店',), products=('荣誉商店/皮肤券',),
                                                  wait_timeout_ms=3000))
    frames = [Frame('shelf', shelf('荣誉商店', '皮肤券', '荣誉'), 'detail'), Frame('detail', detail('皮肤券', '荣誉'), 'empty'),
              Frame('empty', {})]
    with journal_scope(tmp_path):
        with pytest.raises(Exception, match='购买结果未知'):
            run_task('weekly_shop', config, frames, fake_clock)
        assert list(Journal('purchases').read().values()) == ['intent: outcome unknown']
        device, report = run_task('weekly_shop', config, [Frame('home', HOME)], fake_clock)
    assert not device.actions and 'outcome unknown' in report.details['products'][0]['status']
