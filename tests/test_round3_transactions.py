from dataclasses import replace
from types import SimpleNamespace
from datetime import datetime
import pytest
from maaplus import App, TaskStatus
from yys.handlers.common import HandlerResult, Status
from yys.handlers.weekly_shop import purchase_summary, WeeklyShopHandler
from yys.handlers.foster import schedule
from yys.persistence import Journal, FosterDeadline
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence


def test_shop_summary_groups_unavailable_items_by_page_and_displays_their_game_names():
    products = [{'page': '功勋商店', 'product': key, 'status': 'insufficient_funds'}
                for key in ('功勋_经验手札', '功勋_碎片礼包')]
    assert purchase_summary(products) == '本次购入 0 种，余额不足 功勋商店（经验手札·中、御行碎片礼包）'


def purchase_frames(*, page='特殊', title='御灵境之钥', currency='金币购买', multiple=True):
    product = {'特殊': '御灵门票', '勋章': '神秘符咒'}[page]
    tab = (1188, 98, 45, 34) if page == '特殊' else (1188, 399, 45, 37)
    category = evidence(('每周商店', '特殊'))
    category[id(locator('weekly_shop', '分类_' + page))] = tab
    selected = {id(locator('weekly_shop', '已选分类')): (1171, tab[1] + 18, 25, 25)}
    dialog = {id(locator('shop_purchase_dialog', '商品标题')): {'text': title},
              id(locator('shop_purchase_dialog', currency)): (604, 498, 35, 30)}
    card = evidence(('每周商店', product))
    all_dialog = dict(dialog)
    if multiple:
        card[id(locator('每周商店', product))] = (435, 420, 48, 38)
        card[id(locator('weekly_shop', '剩余购买次数'))] = {'text': '剩余购买次数：2', 'box': (388, 347, 155, 24)}
        count = id(locator('shop_purchase_dialog', '购买数量'))
        dialog[id(locator('shop_purchase_dialog', '全买'))] = (790, 428, 36, 28)
        all_dialog = dict(dialog)
        all_dialog[count] = {'text': '1', 'box': (588, 429, 21, 25)}
        dialog[count] = {'text': '2', 'box': (588, 429, 21, 25)}
    return [Frame('page', category, 'product'),
            Frame('product', category | selected | card, 'all' if multiple else 'buy'),
            Frame('all', all_dialog, 'buy'),
            Frame('buy', dialog, 'reward'),
            Frame('reward', evidence(('每周商店', '获得奖励')), 'grocery'),
            Frame('grocery', evidence(('每周商店', '特殊'), ('每周商店', '一键返回')), 'shop'),
            Frame('shop', evidence(('商店购买', '礼包屋'), ('商店购买', '返回')), 'home'),
            Frame('home', evidence(('庭院灯笼', '加成')))]


def test_purchase_commits_only_after_reward_and_journals_before_buy(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',))
    journal = Journal('shop', tmp_path)
    frames = purchase_frames()
    device = FakeDevice(frames, 'page', fake_clock)
    original = device.click_area

    def checked(area, **kwargs):
        if device.current == 'buy':
            assert list(journal.read().values()) == ['intent: outcome unknown']
        return original(area, **kwargs)

    device.click_area = checked
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = WeeklyShopHandler(config, app.navigator, journal)
        app.task('shop', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details['products'][0]['status'] == 'purchased'
    assert list(journal.read().values()) == ['purchased']
    assert [action for action in device.actions if action[0] in ('all', 'buy')] == [
        ('all', (790, 428, 36, 28)), ('buy', (604, 498, 35, 30))]


def test_purchase_missing_reward_retains_intent_and_does_not_repeat(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',), wait_timeout_ms=4000)
    journal = Journal('shop', tmp_path)
    frames = purchase_frames()
    frames[3].next_click = None
    device = FakeDevice(frames, 'page', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('shop', WeeklyShopHandler(config, app.navigator, journal)).submit()
        with pytest.raises(RuntimeError, match='Purchase outcome unknown'):
            app.run(interval=0, raise_on_failure=True)
    assert list(journal.read().values()) == ['intent: outcome unknown']
    assert len([name for name, _ in device.actions if name == 'buy']) == 1


@pytest.mark.parametrize('retry_works', [True, False])
def test_missed_all_rechecks_dialog_quantity_before_spending(fake_clock, tmp_path, retry_works):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',), wait_timeout_ms=6500)
    frames = purchase_frames()
    frames[2].next_click = 'still_one'
    frames.append(Frame('still_one', frames[2].hits, 'buy' if retry_works else None))
    device = FakeDevice(frames, 'page', fake_clock)
    journal = Journal('shop', tmp_path)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('shop', WeeklyShopHandler(config, app.navigator, journal)).submit()
        if retry_works:
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(RuntimeError, match='全买数量未确认'):
                app.run(interval=0, raise_on_failure=True)
    assert all(area == (790, 428, 36, 28) for scene, area in device.actions if scene == 'still_one')
    assert any(scene == 'still_one' for scene, _ in device.actions)
    assert sum(scene == 'buy' for scene, _ in device.actions) == int(retry_works)
    assert list(journal.read().values()) == (['purchased'] if retry_works else [])


def test_bulk_dialog_with_only_a_neighbouring_shelf_limit_never_spends(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',))
    frames = purchase_frames()
    # The product is in column two; this remaining count belongs to column one.
    frames[1].hits[id(locator('weekly_shop', '剩余购买次数'))]['box'] = (168, 347, 153, 24)
    device = FakeDevice(frames, 'page', fake_clock)
    journal = Journal('shop', tmp_path)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('shop', WeeklyShopHandler(config, app.navigator, journal)).submit()
        with pytest.raises(RuntimeError, match='剩余购买次数'):
            app.run(interval=0, raise_on_failure=True)
    assert [scene for scene, _ in device.actions] == ['page', 'product']
    assert not journal.read()


def test_single_medal_talisman_bought_after_title_and_currency_match(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('勋章',))
    journal = Journal('shop', tmp_path)
    frames = purchase_frames(page='勋章', title='神秘的符咒', currency='勋章购买', multiple=False)
    device = FakeDevice(frames, 'page', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = WeeklyShopHandler(config, app.navigator, journal)
        app.task('shop', handler).submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.result.details['products'][0] == {'page': '勋章', 'product': '神秘符咒', 'status': 'purchased'}
    assert [action for action in device.actions if action[0] in ('all', 'buy')] == [('buy', (604, 498, 35, 30))]
    assert list(journal.read().values()) == ['purchased']


def test_soul_receipt_must_close_before_scanning_the_next_medal_product(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('勋章',))
    journal = Journal('shop', tmp_path)
    shelf = evidence(('每周商店', '特殊'), ('每周商店', '一键返回'))
    shelf[id(locator('weekly_shop', '分类_勋章'))] = (1188, 399, 45, 37)
    shelf[id(locator('weekly_shop', '已选分类'))] = (1171, 420, 25, 25)
    currency = evidence(('shop_purchase_dialog', '勋章购买'))
    title = id(locator('shop_purchase_dialog', '商品标题'))
    # The shelf remains visible behind the soul details, including the next ticket card.
    tickets = shelf | evidence(('每周商店', '式神挑战券'))
    receipt = tickets | evidence(('reward_dialog', '购买成功'))
    device = FakeDevice([
        Frame('soul', shelf | evidence(('每周商店', '随机六星御魂')), 'buy_soul'),
        Frame('buy_soul', currency | {title: {'text': '随机六星御魂'}}, 'receipt'),
        Frame('receipt', receipt, 'receipt_still_open'),
        Frame('receipt_still_open', receipt, 'transition'),
        Frame('transition', after_captures=(2, 'tickets')),
        Frame('tickets', tickets, 'buy_tickets'),
        Frame('buy_tickets', currency | {title: {'text': '式神挑战券'}}, 'ticket_reward'),
        Frame('ticket_reward', evidence(('每周商店', '获得奖励')), 'shelf'),
        Frame('shelf', shelf, 'shop'),
        Frame('shop', evidence(('商店购买', '礼包屋'), ('商店购买', '返回')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ], 'soul', fake_clock)
    device_match = device.match
    remaining = [locator('每周商店', product) for product in ('式神挑战券', '奉为达摩', '100体力')]

    def match(marker, image, **kwargs):
        if image['frame'] in ('receipt', 'receipt_still_open', 'transition'):
            assert all(marker is not product for product in remaining), 'scanned before the shelf returned'
        return device_match(marker, image, **kwargs)

    device.match = match
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = WeeklyShopHandler(config, app.navigator, journal)
        app.task('shop', handler).submit()
        app.run(interval=0, raise_on_failure=True)
    purchased = [row['product'] for row in handler.result.details['products'] if row['status'] == 'purchased']
    assert purchased == ['随机六星御魂', '式神挑战券']
    assert [name for name, _ in device.actions] == [
        'soul', 'buy_soul', 'receipt', 'receipt_still_open', 'tickets', 'buy_tickets', 'ticket_reward', 'shelf', 'shop']
    for _, (x, y, width, height) in device.actions[2:4]:
        # The detail's 强化 button is at the bottom right. Dismiss in the blank margin above it.
        assert x >= 1030 and y + height < 465
    assert {key.split('/')[-1]: value for key, value in journal.read().items()} == {
        '随机六星御魂': 'purchased', '式神挑战券': 'purchased'}


@pytest.mark.parametrize('receipt_returns', [False, True], ids=['clean-shelf', 'transient-shelf'])
def test_merit_receipt_waits_for_a_stable_shelf_and_throttles_retries(fake_clock, tmp_path, receipt_returns):
    from maaplus import script

    settings = Settings()
    shelf = evidence(('merit_shop', '货架标题'))
    receipt = shelf | evidence(('每周商店', '购买成功'))
    device = FakeDevice([
        Frame('receipt', receipt, 'shelf-flash' if receipt_returns else 'shelf'),
        Frame('shelf-flash', shelf, after_captures=(1, 'receipt-again')),
        Frame('receipt-again', receipt, 'shelf'),
        Frame('shelf', shelf),
    ], 'receipt', fake_clock)

    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = WeeklyShopHandler(settings.weekly_shop, app.navigator, Journal('shop', tmp_path))

        @script
        def run(s):
            yield from handler.return_to_shelf(s, '功勋商店', {'购买成功'})
            assert s.tick.image['frame'] == 'shelf'

        app.task('receipt', run).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.acted == ({1, 4} if receipt_returns else {1})
    assert device.captures == (6 if receipt_returns else 3)


@pytest.mark.parametrize('title,currency', [
    ('御灵境之钥碎片', '金币购买'),
    ('御灵门票', '金币购买'),
    ('御灵境之钥', '勋章购买'),
])
def test_weekly_purchase_rejects_wrong_title_or_currency(fake_clock, tmp_path, title, currency):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',), wait_timeout_ms=4000)
    journal = Journal('shop', tmp_path)
    device = FakeDevice(purchase_frames(title=title, currency=currency), 'page', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('shop', WeeklyShopHandler(config, app.navigator, journal)).submit()
        with pytest.raises(RuntimeError, match='Purchase dialog did not confirm'):
            app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == ['page', 'product']
    assert journal.read() == {}
    checked = {marker for _, marker in device.matches}
    assert id(locator('shop_purchase_dialog', '全买')) not in checked
    assert (id(locator('shop_purchase_dialog', '商品标题')) in checked) == (currency == '金币购买')


def test_weekly_reward_without_a_purchase_submission_is_not_committed(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',), wait_timeout_ms=4000)
    journal = Journal('shop', tmp_path)
    frames = purchase_frames()
    next(frame for frame in frames if frame.name == 'product').next_click = 'reward'
    device = FakeDevice(frames, 'page', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('shop', WeeklyShopHandler(config, app.navigator, journal)).submit()
        with pytest.raises(RuntimeError, match='Purchase dialog did not confirm'):
            app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == ['page', 'product']
    assert journal.read() == {}


def test_weekly_product_must_belong_to_the_selected_category(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',), wait_timeout_ms=4000)
    journal = Journal('shop', tmp_path)
    other_tab_selected = evidence(('每周商店', '特殊'), ('每周商店', '御灵门票'))
    other_tab_selected[id(locator('weekly_shop', '分类_特殊'))] = (1188, 98, 45, 34)
    other_tab_selected[id(locator('weekly_shop', '已选分类'))] = (1171, 420, 25, 25)
    device = FakeDevice([Frame('category_unchanged', other_tab_selected)], 'category_unchanged', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('shop', WeeklyShopHandler(config, app.navigator, journal)).submit()
        with pytest.raises(RuntimeError, match='选中'):
            app.run(interval=0, raise_on_failure=True)
    assert device.actions and all(area == (1188, 98, 45, 34) for _, area in device.actions)
    assert journal.read() == {}


@pytest.mark.parametrize('title,currency,total,expected', [
    ('功勋礼包', '功勋购买', 150, 'purchased'),
    ('风铃', '功勋购买', 150, '要购买「功勋礼包」'),
    ('风铃', '勋章购买', 150, '要购买「功勋礼包」'),
    ('功勋礼包', '勋章购买', 150, 'Purchase dialog did not confirm'),
    ('功勋礼包', '功勋购买', 210, '总价'),
])
def test_merit_bulk_purchase_checks_card_dialog_budget_and_total(fake_clock, tmp_path, title, currency, total, expected):
    from maaplus import script
    from yys.navigation import Scene

    shelf = evidence(('merit_shop', '货架标题')) | {id(locator('merit_shop', '余额')): {'text': '172'}}
    dialog = evidence(('merit_shop', '弹窗后货架标题'), ('每周商店', currency))
    dialog[id(locator('merit_shop', '购买标题'))] = {'text': title}
    dialog[id(locator('每周商店', '全买'))] = (765, 453, 40, 33)
    price, count = id(locator('merit_shop', '付款总价')), id(locator('shop_purchase_dialog', '购买数量'))
    device = FakeDevice([
        Frame('shelf', shelf, 'one'),
        Frame('one', dialog | {price: {'text': '30'}, count: {'text': '1', 'box': (594, 457, 12, 21)}}, 'five'),
        Frame('five', dialog | {price: {'text': str(total)}, count: {'text': '5', 'box': (589, 454, 22, 28)}}, 'reward'),
        Frame('reward', evidence(('每周商店', '获得奖励')), 'shelf'),
    ], 'shelf', fake_clock)
    original = device.match

    def match(marker, image, **kw):
        if marker is locator('merit_shop', '商品名称') and image['frame'] == 'shelf':
            return SimpleNamespace(texts=['功勋礼包', '本周剩余数量7', '30', '本周剩余数量5', '20'],
                                   boxes=[(549, 169, 109, 31), (530, 298, 148, 24), (598, 335, 33, 26),
                                          (756, 298, 147, 24), (822, 334, 35, 29)])
        return original(marker, image, **kw)

    device.match = match
    journal = Journal('shop', tmp_path)
    nav = SimpleNamespace(detect=lambda tick: Scene.MERIT_SHOP if tick.image['frame'] == 'shelf' else None)
    handler = WeeklyShopHandler(replace(Settings().weekly_shop, wait_timeout_ms=4000), nav, journal)
    logs = []
    handler.explain = lambda s, msg, **kw: logs.append((msg, kw))

    @script
    def run(s):
        assert (yield from handler.merit_product(s, '功勋_功勋礼包', 'day/功勋商店/功勋_功勋礼包')) == 'purchased'

    with App.from_runtime(device) as app:
        app.task('merit', run).submit()
        if expected == 'purchased':
            app.run(raise_on_failure=True)
            assert list(journal.read().values()) == ['purchased']
            assert [message for message, _ in logs] == ['购买待确认 · 功勋礼包 ×5，合计 150 功勋', '购买已确认 · 功勋礼包']
            assert [f for _, f in logs] == [dict(page='功勋商店', product='功勋_功勋礼包', currency='功勋购买',
                                               total_price=150, quantity=5)] * 2
            assert [name for name, _ in device.actions] == ['shelf', 'one', 'five', 'reward']
        else:
            with pytest.raises(RuntimeError, match=expected):
                app.run(raise_on_failure=True)
            assert not journal.read() and not logs
            assert all(name not in ('five', 'reward') for name, _ in device.actions)


def test_merit_scroll_waits_for_a_new_row_to_settle_before_scrolling_again(fake_clock, tmp_path):
    from maaplus import script

    shelf = evidence(('merit_shop', '货架标题'))
    device = FakeDevice([
        Frame('top', shelf, 'unchanged'),
        Frame('unchanged', shelf, 'moving'),
        Frame('moving', shelf, after_captures=(1, 'middle')),
        Frame('middle', shelf, 'bottom'),
        Frame('bottom', shelf),
    ], 'top')
    top = [('功勋礼包', (549, 169, 109, 31))]
    products = {
        'top': top,
        'unchanged': top,
        'moving': [('奉为达摩', (549, 300, 109, 31))],
        'middle': [('奉为达摩', (549, 179, 109, 31))],
        'bottom': [('皮肤券', (549, 181, 78, 31)), ('6级寮解锁', (526, 308, 124, 28))],
    }
    original_screenshot = device.screenshot
    original_match = device.match
    original_swipe = device.swipe
    swipes = []

    def screenshot():
        fake_clock[0] += 0.3
        return original_screenshot()

    def match(marker, image, **kwargs):
        if marker is locator('merit_shop', '商品名称'):
            texts, boxes = zip(*products[image['frame']])
            return SimpleNamespace(texts=texts, boxes=boxes)
        return original_match(marker, image, **kwargs)

    def swipe(points, *args, **kwargs):
        swipes.append((device.current, device.captures))
        return original_swipe(points, *args, **kwargs)

    device.screenshot, device.match, device.swipe = screenshot, match, swipe
    journal = Journal('shop', tmp_path)
    handler = WeeklyShopHandler(Settings().weekly_shop, None, journal)

    @script
    def scan(s):
        assert (yield from handler.merit_product(s, '功勋_皮肤券', 'day/功勋商店/功勋_皮肤券')) == 'locked'

    with App.from_runtime(device) as app:
        app.task('merit', scan).submit()
        app.run(interval=0, raise_on_failure=True)

    assert swipes == [('top', 1), ('unchanged', 6), ('middle', 9)]
    assert all(points == ((600, 510), (600, 140)) for _, points in device.actions)
    assert not journal.read()


@pytest.mark.parametrize('stock,balance,expected', [
    ('本周剩余数量7', '22', 'insufficient_funds'),
    ('6级寮解锁', '172', 'locked'),
    ('本周剩余数量0', '172', 'sold_out'),
])
def test_unavailable_merit_card_has_a_specific_outcome_before_opening_it(tmp_path, stock, balance, expected):
    readings = {
        id(locator('merit_shop', '货架标题')): True,
        id(locator('merit_shop', '商品名称')): SimpleNamespace(
            texts=['功勋礼包', stock, '30'], boxes=[(549, 169, 109, 31), (530, 298, 148, 24), (598, 335, 33, 26)]),
        id(locator('merit_shop', '余额')): SimpleNamespace(texts=[balance], boxes=[(984, 13, 44, 31)]),
    }
    tick = SimpleNamespace(match=lambda marker: readings[id(marker)])
    journal = Journal('shop', tmp_path)
    handler = WeeklyShopHandler(Settings().weekly_shop, None, journal)
    with pytest.raises(StopIteration) as end:
        next(handler.merit_product(SimpleNamespace(tick=tick), '功勋_功勋礼包', 'id'))
    assert end.value.value == expected
    assert not journal.read()


def test_foster_scheduler_uses_persisted_at_then_immediate_after(tmp_path, monkeypatch):
    import time
    deadline = FosterDeadline(tmp_path)
    calls = []
    handle = SimpleNamespace(
        at=lambda when: calls.append(('at', when)),
        after=lambda delay: calls.append(('after', delay)),
        cancel=lambda: calls.append(('cancel', None)), status=TaskStatus.FAILED)
    handler = SimpleNamespace(deadline=deadline, result=HandlerResult(Status.COMPLETED, 'existing foster countdown read'))
    app = SimpleNamespace(run=lambda **kwargs: calls.append(('run', kwargs)))
    deadline.save(time.time() + 3600, 'already fostering')
    schedule(app, handle, handler)
    assert calls[0][0] == 'at' and isinstance(calls[0][1], datetime)
    assert calls[0][1].tzinfo is not None
    calls.clear()
    deadline.save(time.time() - 10, 'already fostering')
    schedule(app, handle, handler)
    assert calls[0] == ('after', 0)


def test_foster_direct_hit_reuses_the_verified_row_after_a_missed_tap(fake_clock, tmp_path, monkeypatch):
    from maaplus import script
    from yys.handlers import foster

    board = evidence(('foster_friends', '列表已就绪'), ('foster_friends', '列表标题'),
                     ('foster_friends', '好友选中'))
    row_one = evidence(('foster_friends', '首行选中'))
    row_two = evidence(('foster_friends', '第二行选中'))
    frames = [
        Frame('first', board | row_one | evidence(('foster_card', '斗鱼134'))),
        Frame('loading', row_two | evidence(('foster_card', '太鼓76')),
              after_captures=(2, 'target')),
        Frame('target', board | row_two | evidence(('foster_card', '太鼓67'))),
    ]
    device = FakeDevice(frames, 'first', fake_clock)
    original_click = device.click_area

    def click_area(area, **kwargs):
        clicked = original_click(area, **kwargs)
        if len(device.actions) == 2:
            device.current, device.scene_captures = 'loading', 0
        return clicked

    device.click_area = click_area
    handler = foster.FosterHandler(Settings().foster, object(), foster.FosterDeadline(tmp_path))
    signature = (b'friend-names', b'scroll-position')
    monkeypatch.setattr(foster, 'page_signature', lambda _: signature)

    @script
    def scan(s):
        run = foster.FosterRun()
        choices = yield from handler.scan(s, run)
        assert choices == [foster.Candidate('太鼓67', 0, 0, 1)]
        assert run.candidate_pages == {(0, 0): signature}
        yield from handler.select(s, run, choices[0])

    with App.from_runtime(device) as app:
        app.task('scan', scan, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)

    # Both inputs target the second row. The default row, selected tab, and direct hit need no click.
    assert device.actions == [('first', (324, 319, 289, 16))] * 2


@pytest.mark.parametrize('returned_page', ['retained', 'changed', 'ignored'])
def test_foster_reuses_a_scanned_page_only_when_the_returned_tab_matches(fake_clock, tmp_path, monkeypatch, returned_page):
    from maaplus import script
    from yys.handlers import foster

    ready = evidence(('foster_friends', '列表标题'), ('foster_friends', '列表已就绪'), ('寄养', '寄养返回'))
    friends = ready | evidence(('foster_friends', '好友选中'))
    card = foster.Candidate('太鼓42', 0, 1, 0)
    selected = evidence(('foster_friends', '首行选中'), ('foster_card', card.reward))
    frames = [
        Frame('cross-region', ready | evidence(('foster_friends', '跨区选中')), 'foster'),
        Frame('retained-page', friends | selected, 'foster'),
        Frame('foster', evidence(('寄养', '寄养界面')), 'loading'),
        Frame('loading', evidence(('foster_friends', '列表标题')), after_captures=(2, 'first-page')),
        Frame('first-page', friends, 'target-page'),
        Frame('target-page', friends | selected),
    ]
    device = FakeDevice(frames, 'cross-region', fake_clock)
    original_click = device.click_area

    def click_area(area, **kwargs):
        switched_tab = device.current == 'cross-region' and area == foster.TAB_AREAS[0]
        result = original_click(area, **kwargs)
        if switched_tab:
            device.current = 'cross-region' if returned_page == 'ignored' else 'retained-page'
        return result

    device.click_area = click_area
    signature = (b'target-friends', b'scroll-position')
    same_page = {'target-page', 'retained-page'} if returned_page == 'retained' else {'target-page'}
    monkeypatch.setattr(foster, 'page_signature', lambda tick: signature if tick.image['frame'] in same_page
                        else (b'different-friends', b'scroll-position'))
    settings = Settings()
    run = foster.FosterRun(tab=1, page=0, candidate_pages={(card.tab, card.page): signature})

    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = foster.FosterHandler(settings.foster, app.navigator, foster.FosterDeadline(tmp_path))

        @script
        def select(s):
            yield from handler.select(s, run, card)

        app.task('select', select, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)

    names = [name for name, _ in device.actions]
    if returned_page == 'retained':
        assert device.actions == [('cross-region', foster.TAB_AREAS[0])]
        assert device.current == 'retained-page'
    else:
        back_from = 'cross-region' if returned_page == 'ignored' else 'retained-page'
        assert names == ['cross-region', back_from, 'foster', 'first-page']
        assert device.current == 'target-page'


@pytest.mark.parametrize('changes_reward', [True, False], ids=['slow-detail', 'stale-detail'])
def test_foster_highlight_alone_cannot_confirm_previous_rows_reward(fake_clock, tmp_path, changes_reward):
    from maaplus import script
    from yys.handlers import foster

    board = evidence(('foster_friends', '列表已就绪'), ('foster_friends', '列表标题'),
                     ('foster_friends', '好友选中'))
    old = evidence(('foster_card', '太鼓76'))
    row_two = evidence(('foster_friends', '第二行选中'))
    frames = [
        Frame('first', board | evidence(('foster_friends', '首行选中')) | old, next_click='stale'),
        Frame('stale', board | row_two | old, after_captures=(3, 'fresh') if changes_reward else None),
        Frame('fresh', board | row_two | evidence(('foster_card', '斗鱼134'))),
    ]
    device = FakeDevice(frames, 'first', fake_clock)
    handler = foster.FosterHandler(Settings().foster, object(), foster.FosterDeadline(tmp_path))

    @script
    def read(s):
        reward = yield from handler.row(s, 0, 1)
        assert reward == ('斗鱼134' if changes_reward else None)

    with App.from_runtime(device) as app:
        app.task('read', read, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)
    assert len(device.actions) == 1


def test_foster_persists_before_placement_by_default(fake_clock, tmp_path, monkeypatch):
    from yys.handlers.foster import FosterHandler
    from yys.handlers.foster import Candidate
    from yys.navigation import Scene
    from yys.ui import locator
    from yys.ui.ocr import OCR
    from maaplus import CONTINUE, NavigationState
    settings = Settings()
    chosen = Candidate('太鼓76', 0, 0, 0)
    deadline = FosterDeadline(tmp_path)

    def scan(self, s, run):
        yield CONTINUE
        return [chosen]

    def select(self, s, run, card):
        assert card == chosen
        yield CONTINUE

    class Navigator:
        def detect(self, tick):
            return Scene.COURTYARD if tick.runtime.current == 'home' else Scene.FOSTER_FRIEND

        def ensure(self, target, tick):
            if self.detect(tick) == target:
                return NavigationState.READY
            tick.click_area((10, 20, 30, 40))
            return NavigationState.WAITING

    monkeypatch.setattr(FosterHandler, 'scan', scan)
    monkeypatch.setattr(FosterHandler, 'select', select)
    confirm = evidence(('寄养', '结界卡确认'))
    confirm[id(OCR.cancel)] = (350, 500, 80, 30)
    confirm[id(locator('寄养', '结界卡确认'))] = (800, 500, 80, 30)
    frames = [Frame('foster', evidence(('寄养', '寄养界面')), 'list'),
              Frame('list', evidence(('寄养', '进入结界2'), ('寄养', '结界好友位')), 'confirm'),
              Frame('confirm', confirm, 'success'),
              Frame('success', evidence(('寄养', '寄养成功_友')), 'home'),
              Frame('home')]
    device = FakeDevice(frames, 'foster', fake_clock)
    original = device.click_area

    def checked(area, **kwargs):
        if device.current == 'confirm':
            assert tuple(area) == (800, 500, 80, 30)
            assert deadline.read()['reason'] == 'placement intent: outcome unknown'
        return original(area, **kwargs)

    device.click_area = checked
    with App.from_runtime(device) as app:
        handler = FosterHandler(settings.foster, Navigator(), deadline, clock=lambda: 1000)
        app.task('foster', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.COMPLETED
    assert device.current == 'home'
    assert sum(name == 'confirm' for name, _ in device.actions) == 1
    assert FosterDeadline(tmp_path).due() == 1000 + 6 * 3600
    assert deadline.read()['reason'] == 'placement confirmed'


@pytest.mark.parametrize('settles', [True, False])
def test_bounty_checks_return_after_settlement_or_wait_timeout(settles, fake_clock):
    from maaplus import DONE, TaskFailedError, script
    from yys.handlers.bounty import fight
    from yys.navigation import Scene
    from yys.steps import Outcome

    config = replace(Settings().bounty, wait_timeout_ms=1500)
    frames = [
        Frame('challenge', evidence(('悬赏封印', '式神碎片挑战')), 'battle'),
        Frame('battle', after_captures=(2, 'reward' if settles else 'returned')),
        Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'returned'),
        Frame('returned'),
    ]
    device = FakeDevice(frames, 'challenge', fake_clock)
    checks = []

    def detect(tick):
        checks.append((tick.image['frame'], tick.image['capture']))
        return Scene.EXPLORE if tick.image['frame'] == 'returned' else None

    @script
    def battle(s):
        assert (yield from fight(s, 'fragment', config, SimpleNamespace(detect=detect))) is Outcome.SUCCESS
        yield DONE

    with App.from_runtime(device) as app:
        app.task('bounty', battle).submit()
        if settles:
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='Bounty returned without settlement'):
                app.run(interval=0, raise_on_failure=True)

    assert len(checks) == 1
    assert checks[0][0] == 'returned'
    assert checks[0][1] > 4
    assert [name for name, _ in device.actions] == (['challenge', 'reward'] if settles else ['challenge'])


@pytest.mark.parametrize(('opening', 'claim_capture'), [('steady', 2), ('moving', 3), ('late', 4)])
def test_bounty_claim_checks_stable_button_before_the_settle_deadline(opening, claim_capture, fake_clock):
    from yys.handlers.bounty import BountyHandler

    settings = Settings()
    panel = evidence(('bounty_list', '悬赏封印界面'))
    claim = id(locator('bounty_list', '悬赏领取'))
    target = (372, 399, 80, 32)
    frames = [
        Frame('claim', {**panel, claim: target}, 'receipt'),
        Frame('receipt', evidence(('reward_dialog', '悬赏封印_获得奖励')), 'first'),
        Frame('first', panel, 'second'),
        Frame('second', panel, 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ]
    initial = 'claim'
    if opening == 'moving':
        frames.append(Frame('opening', {**panel, claim: (457, 399, 80, 32)}, after_captures=(1, 'claim')))
        initial = 'opening'
    elif opening == 'late':
        frames.append(Frame('opening', panel, after_captures=(3, 'claim')))
        initial = 'opening'

    class ClaimReplay(FakeDevice):
        def click_area(self, area, **kwargs):
            if not self.actions:
                assert self.captures == claim_capture
            return super().click_area(area, **kwargs)

    device = ClaimReplay(frames, initial, fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = BountyHandler(settings.bounty, app.navigator)
        app.task('bounty', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details['claimed'] == 1
    assert device.actions[0] == ('claim', target)
    assert [name for name, _ in device.actions] == ['claim', 'receipt', 'first', 'second']
    _, receipt_capture, swiped, closed = sorted(device.acted)
    assert closed - swiped == 4  # One 1.5-second settle window after the horizontal swipe.
    # Two empty viewports, each checked at opening and after settling.
    assert sum(capture > receipt_capture and locator_id == claim for capture, locator_id in device.matches) == 4
    progress = id(locator('bounty_list', '悬赏_自己进度已满'))
    assert all(locator_id != progress for _, locator_id in device.matches)


@pytest.mark.parametrize('response', ['steady', 'moving', 'blocked'])
def test_bounty_uses_fresh_location_evidence_after_swiping(fake_clock, response):
    from maaplus import DONE, TaskFailedError, script
    from yys.handlers.bounty import BountyHandler, BountyRun

    title = evidence(('bounty_locations', '发现地点'))
    forward = id(locator('bounty_locations', '前往'))
    fragment = id(locator('bounty_locations', '式神碎片'))
    target = (1050, 400, 94, 35)
    settled = {**title, forward: target, fragment: (650, 405, 70, 26)}
    device = FakeDevice([
        Frame('first', title, {'moving': 'moving', 'blocked': 'blocked'}.get(response, 'settled')),
        Frame('moving', {**title, forward: (1050, 335, 94, 35), fragment: (650, 340, 70, 26)},
              after_captures=(1, 'settled')),
        Frame('blocked', {**settled, **evidence(('bounty_locations', '现世'))}),
        Frame('settled', settled, 'fragment'),
        Frame('fragment', evidence(('悬赏封印', '式神碎片挑战'))),
    ], 'first', fake_clock)
    settings = Settings()
    handler = BountyHandler(replace(settings.bounty, max_scrolls=1), create_navigator(settings))

    @script
    def run(s):
        state = BountyRun()
        assert (yield from handler.select_location(s, state)) == handler.battle
        assert state.kind == 'fragment'
        return DONE

    with App.from_runtime(device) as app:
        app.task('悬赏发现地点', run, retries=0).submit()
        if response == 'blocked':
            with pytest.raises(TaskFailedError, match='Present-world/locked-clue bounty'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
    if response == 'blocked':
        assert [name for name, _ in device.actions] == ['first']
    else:
        assert device.actions[-1] == ('settled', target)
        assert sorted(device.acted) == [1, 3 if response == 'steady' else 4]


def test_bounty_one_battle_duplicate_rewards_count_once(fake_clock, monkeypatch):
    from yys.handlers.bounty import BountyCard
    from yys.handlers.bounty import BountyHandler
    settings = Settings()
    config = replace(settings.bounty, times=1)
    monkeypatch.setattr('yys.handlers.bounty.cards', lambda tick: [BountyCard(300, (200, 200, 80, 120))])
    monkeypatch.setattr('yys.handlers.bounty.destination', lambda tick: ('fragment', (10, 20, 30, 40)))
    frames = [Frame('panel', evidence(('悬赏封印', '悬赏封印界面')), 'location'),
              Frame('location', evidence(('悬赏封印', '发现地点'), ('悬赏封印', '前往')), 'challenge'),
              Frame('challenge', evidence(('悬赏封印', '式神碎片挑战')), 'battle'),
              Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'duplicate'),
              Frame('duplicate', evidence(('结算', 'settlements/通用达摩奖励')), 'return'),
              Frame('return', evidence(('悬赏封印', '式神碎片挑战'), ('悬赏封印', '发现地点关闭')), 'explore'),
              Frame('explore', evidence(('加成管理', '探索主界面加成'), ('进入突破界面', '返回庭院')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'panel', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        from yys.guards import register_guards
        register_guards(app, settings)
        handler = BountyHandler(config, app.navigator)
        app.task('bounty', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.last_run.attacks == handler.last_run.completed == 1
        assert handler.result.details['victories'] == 1
    assert device.current == 'home'
