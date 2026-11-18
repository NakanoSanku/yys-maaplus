from dataclasses import replace
import pytest
from maaplus import App, TaskStatus
from yys.navigation import create_navigator
from yys.settings import Settings, DailySettings
from yys.tasks import register_tasks
from yys.handlers.daily import DailyQueue
from yys.persistence import Journal
from yys.handlers.common import Status
from .fakes import Frame, FakeDevice, evidence


@pytest.mark.parametrize('case', ['ready', 'exp-marker-missing', 'late', 'empty', 'ignored', 'briefly-hidden'])
def test_flower_only_claims_once_and_waits_for_the_claim_to_clear(fake_clock, case):
    settings = Settings()
    settings = replace(settings, flower=replace(settings.flower, wait_timeout_ms=2000))
    home = evidence(('庭院灯笼', '加成'))
    heading = evidence(('flower', '花合战问号'))
    page = heading | evidence(('flower', '花合战经验图色'))
    claim = (heading if case == 'exp-marker-missing' else page) | evidence(('flower', '全部领取'))
    first = {'late': 'loading', 'empty': 'finished'}.get(case, 'claim')
    after_claim = {'ignored': None, 'briefly-hidden': 'hidden'}.get(case, 'reward')
    device = FakeDevice([
        Frame('heading', heading, first),
        Frame('loading', page, after_captures=(2, 'claim')),
        Frame('claim', claim, after_claim),
        Frame('hidden', page, after_captures=(1, 'still-claimable')),
        Frame('still-claimable', claim),
        Frame('reward', evidence(('reward_dialog', '一键每日_获得奖励')), 'finished'),
        Frame('finished', page, 'home'),
        Frame('home', home),
    ], 'heading', fake_clock)

    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['flower']
        handle.submit()
        if case in ('ignored', 'briefly-hidden'):
            with pytest.raises(RuntimeError, match='Reward did not return to a recognized page'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
            assert handler.result.reason == ('nothing claimable' if case == 'empty' else 'free tasks claimed')

    actions = [name for name, _ in device.actions]
    if case == 'empty':
        assert actions == ['heading', 'finished']
        assert sorted(device.acted)[1] - sorted(device.acted)[0] >= 4
    elif case in ('ignored', 'briefly-hidden'):
        assert actions == ['heading', 'claim']
    else:
        assert actions == ['heading', 'claim', 'reward', 'finished']
        assert sorted(device.acted)[1] - sorted(device.acted)[0] == (3 if case == 'late' else 1)


def test_mail_claim_only_then_graph_return(fake_clock):
    settings = Settings()
    home = evidence(('庭院灯笼', '加成'), ('领取邮箱', '邮箱入口图片'))
    frames = [Frame('home', home, 'mail'),
              Frame('mail', evidence(('领取邮箱', '一键领取')), 'confirm'),
              Frame('confirm', evidence(('领取邮箱', '全部领取确定')), 'reward'),
              Frame('reward', evidence(('领取邮箱', '获得奖励')), 'read'),
              Frame('read', evidence(('领取邮箱', '删除已读'), ('领取邮箱', '红叉')), 'done'),
              Frame('done', home)]
    device = FakeDevice(frames, 'home', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        from yys.guards import register_guards
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)['mail']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.result.status is Status.COMPLETED
        assert handler.result.details['claimed']
    assert [name for name, _ in device.actions] == ['home', 'mail', 'confirm', 'reward', 'read']


def test_mail_reward_popup_that_appears_late_is_dismissed_before_finishing(fake_clock):
    # Live 2026-11-15: 一键已读 was visible before the reward popup, the mailbox was closed and the
    # popup stayed over the courtyard, so the next task (每日一签) timed out.
    settings = Settings()
    home = evidence(('庭院灯笼', '加成'), ('领取邮箱', '邮箱入口图片'))
    frames = [Frame('mail', evidence(('领取邮箱', '一键领取')), 'confirm'),
              Frame('confirm', evidence(('领取邮箱', '全部领取确定')), 'read'),
              Frame('read', evidence(('领取邮箱', '一键已读'), ('领取邮箱', '红叉')), 'covered'),
              Frame('covered', evidence(('庭院灯笼', '加成'), ('领取邮箱', '获得奖励')), 'done'),
              Frame('done', home)]
    device = FakeDevice(frames, 'mail', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['mail']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.COMPLETED
    assert [name for name, _ in device.actions] == ['mail', 'confirm', 'read', 'covered']
    assert device.current == 'done' if hasattr(device, 'current') else True


def test_mail_handler_uses_fresh_phase_state_on_resubmission(fake_clock):
    settings = Settings()
    frames = [Frame('mail', evidence(('领取邮箱', '一键领取')), 'confirm'),
              Frame('confirm', evidence(('领取邮箱', '全部领取确定')), 'empty'),
              Frame('empty', evidence(('领取邮箱', '无邮件'), ('领取邮箱', '红叉')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成'), ('领取邮箱', '邮箱入口图片')), 'empty')]
    device = FakeDevice(frames, 'mail', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['mail']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details == {'claimed': True}

        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.result.details == {'claimed': False}
    assert [name for name, _ in device.actions] == ['mail', 'confirm', 'empty', 'home', 'empty']


@pytest.mark.parametrize(
    'stalled_on,phase,claimed,actions',
    [
        ('already_open', 'CHECK_MAIL', False, []),
        ('mail', 'WAIT_CONFIRM', False, ['mail']),
        ('confirm', 'WAIT_REWARD', None, ['mail', 'confirm']),
        ('still_claimable', 'WAIT_REWARD', None, ['mail', 'confirm']),
        ('transient_miss', 'WAIT_REWARD', None, ['mail', 'confirm']),
    ],
)
def test_mail_stops_when_screen_does_not_confirm_the_input(fake_clock, stalled_on, phase, claimed, actions):
    settings = Settings()
    settings = replace(settings, mail=replace(settings.mail, wait_timeout_ms=2_000))
    claim = evidence(('领取邮箱', '一键领取'))
    confirm = evidence(('领取邮箱', '全部领取确定'))
    inbox = evidence(('领取邮箱', '一键已读'), ('领取邮箱', '红叉'))
    home = evidence(('庭院灯笼', '加成'))
    confirm_target = {'still_claimable': 'still_claimable', 'transient_miss': 'transient_miss'}.get(stalled_on)
    frames = [
        Frame('mail', claim | (confirm if stalled_on == 'already_open' else {}),
              None if stalled_on == 'mail' else 'confirm'),
        Frame('confirm', confirm | inbox, confirm_target),
        Frame('still_claimable', inbox | claim, 'home'),
        Frame('transient_miss', inbox, 'home', after_captures=(1, 'still_claimable')),
        Frame('home', home),
    ]
    device = FakeDevice(frames, 'mail', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['mail']
        handle.submit()
        app.run(interval=0, raise_on_failure=False)
        assert handle.status is TaskStatus.FAILED
        assert handler.last_run.phase.name == phase
        assert handler.result.status is Status.FAILED
        assert handler.result.details == {'claimed': claimed}
        assert handler.completed == 0
        if phase == 'WAIT_REWARD':
            assert '领取结果未知' in handler.result.reason
    assert [name for name, _ in device.actions] == actions


def test_daily_runs_ordinary_tasks_once_and_resumes_after_interruption(fake_clock, tmp_path):
    settings = Settings()
    device = FakeDevice([Frame('mail', evidence(('领取邮箱', '无邮件'), ('领取邮箱', '红叉')), 'done'),
                         Frame('done', evidence(('庭院灯笼', '加成')))], 'mail', fake_clock)
    config = DailySettings(order=('mail',), signin=False, agency=False, digui=False)
    journal = Journal('daily', tmp_path)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        tasks = register_tasks(app, settings)
        state = DailyQueue(config, journal).run(app, tasks, interval=0, day='2026-11-12')
        assert state['results']['mail']['status'] == 'completed'
        actions = device.actions.copy()
        DailyQueue(config, journal).run(app, tasks, interval=0, day='2026-11-12')
        assert device.actions == actions


def test_free_row_waits_for_daily_tab_after_connection_overlay(fake_clock):
    from maaplus import DONE, script
    from yys.handlers.courtyard_bonus import CourtyardBonusHandler

    settings = Settings()
    navigator = create_navigator(settings)
    handler = CourtyardBonusHandler(settings.courtyard_bonus, navigator)
    frames = [Frame('special', evidence(('agency', '日常未点击')), 'connecting'),
              Frame('connecting', after_captures=(12, 'daily')),
              Frame('daily', evidence(('agency', '日常已点击')))]
    device = FakeDevice(frames, 'special', fake_clock)

    @script
    def open_daily(s):
        yield from handler.wait_for_daily_tab(s)
        assert s.tick.image['frame'] == 'daily'
        return DONE

    with App.from_runtime(device, navigator=navigator) as app:
        app.task('庭院加成页签', open_daily).submit()
        app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == ['special']


@pytest.mark.parametrize('samples,frames_after_swipe', [
    ((30, 60, 61), 2),
    ((30, 30, 30, 60, 61), 4),
    ((30, 60, 30, 62, 51, 45), 5),
])
def test_free_row_scroll_checks_movement_and_stability(fake_clock, monkeypatch, samples, frames_after_swipe):
    import numpy as np
    from maaplus import script
    from yys.handlers import claims
    from yys.handlers.courtyard_bonus import CourtyardBonusHandler

    class IntervalDevice(FakeDevice):
        def screenshot(self):
            started = self.clock[0]
            image = super().screenshot()
            self.clock[0] = started + 0.3
            return image

    def titles(tick):
        index = min(tick.image['capture'] - 1, len(samples) - 1)
        return np.full((1, 1), samples[index], dtype=np.int16)

    monkeypatch.setattr(claims, 'row_titles', titles)
    handler = CourtyardBonusHandler(Settings().courtyard_bonus, None)
    device = IntervalDevice([Frame('daily', evidence(('agency', '日常已点击')))], 'daily', fake_clock)

    @script
    def scroll(session):
        yield from handler.scroll_rows(session)

    with App.from_runtime(device) as app:
        app.task('滚动庭院事务', scroll).submit()
        app.run(interval=0, raise_on_failure=True)

    assert len(device.actions) == 1
    assert device.captures - min(device.acted) == frames_after_swipe


def test_free_row_scrolls_only_between_the_ten_scanned_pages(fake_clock, monkeypatch):
    from maaplus import script
    from yys.handlers import claims
    from yys.handlers.courtyard_bonus import CourtyardBonusHandler
    from yys.ui.screens.daily.agency import AgencyUI

    handler = CourtyardBonusHandler(Settings().courtyard_bonus, None)
    monkeypatch.setattr(claims, 'navigate', lambda *args: iter(()))
    device = FakeDevice([Frame('daily', evidence(('agency', '日常已点击')))], 'daily', fake_clock)

    @script
    def scan(session):
        result = yield from handler.select_row(session, None)
        assert result.status is Status.SKIPPED

    with App.from_runtime(device) as app:
        app.task('检查庭院事务', scan).submit()
        app.run(interval=0, raise_on_failure=True)

    assert len(device.actions) == 9
    assert sum(marker == id(AgencyUI.agency_rows) for _, marker in device.matches) == 10


def test_weekly_shop_scrolls_to_category_before_purchasing(fake_clock, tmp_path):
    from yys.handlers.weekly_shop import WeeklyShopHandler
    from yys.ui import locator
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',))
    tab = (1188, 98, 45, 34)
    category = evidence(('每周商店', '特殊')) | {id(locator('weekly_shop', '分类_特殊')): tab}
    product = category | evidence(('每周商店', '御灵门票'))
    product[id(locator('weekly_shop', '已选分类'))] = (1171, 116, 25, 25)
    product[id(locator('每周商店', '御灵门票'))] = (435, 420, 48, 38)
    product[id(locator('weekly_shop', '剩余购买次数'))] = {'text': '剩余购买次数：2', 'box': (388, 347, 155, 24)}
    dialog = evidence(('每周商店', '全买'), ('每周商店', '金币购买'))
    dialog[id(locator('每周商店', '全买'))] = (765, 439, 40, 33)
    dialog[id(locator('shop_purchase_dialog', '商品标题'))] = {'text': '御灵境之钥'}
    quantity = id(locator('shop_purchase_dialog', '购买数量'))
    frames = [Frame('scrolled', evidence(('每周商店', '勋章'), ('weekly_shop', '分类_勋章')), 'page'),
              Frame('page', category, 'product'),
              Frame('product', product, 'all'),
              Frame('all', dialog | {quantity: {'text': '1', 'box': (594, 444, 12, 22)}}, 'buy'),
              Frame('buy', dialog | {quantity: {'text': '2', 'box': (594, 444, 22, 22)}}, 'reward'),
              Frame('reward', evidence(('每周商店', '获得奖励')), 'grocery'),
              Frame('grocery', evidence(('每周商店', '特殊'), ('每周商店', '一键返回')), 'shop'),
              Frame('shop', evidence(('商店购买', '礼包屋'), ('商店购买', '返回')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'scrolled', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = WeeklyShopHandler(config, app.navigator, Journal('shop', tmp_path))
        handle = app.task('shop', handler)
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.COMPLETED
    assert [name for name, _ in device.actions[:6]] == ['scrolled', 'page', 'product', 'all', 'buy', 'reward']
    start, end = device.actions[0][1]
    assert start[0] > 1150 and end[0] > 1150 and start[1] < end[1]
    assert device.actions[1] == ('page', tab)
    assert list(Journal('shop', tmp_path).read().values()) == ['purchased']


def test_agency_bulk_completion_is_never_clicked_even_with_legacy_complete_marker(fake_clock):
    settings = Settings()
    frames = [Frame('agency', evidence(('庭院事务', '日常已点击'), ('庭院事务', '庭院事务完成'),
                                      ('庭院事务', '一键完成'), ('庭院事务', '返回')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'agency', fake_clock)
    from yys.ui import locator
    device.frames['agency'].hits[id(locator('庭院事务', '一键完成'))] = (1100, 600, 80, 80)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['agency']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.SKIPPED
        assert 'one_click = false' in handler.result.reason
    assert device.actions == [('agency', (10, 20, 30, 40))]


def test_agency_resumes_existing_reward_without_bulk_action(fake_clock):
    settings = Settings()
    frames = [Frame('reward', evidence(('庭院事务', '领取成功界面')), 'agency'),
              Frame('agency', evidence(('庭院事务', '日常已点击'), ('庭院事务', '返回')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'reward', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['agency']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details['reward_seen']
    assert [name for name, _ in device.actions] == ['reward', 'agency']


@pytest.mark.parametrize(('texts', 'offsets', 'minutes'), [
    (['1:46:24', '1:46:23'], [0, 1], 107),
    (['1:46:00', '1:45:59', '1:45:59'], [0, 1, 2], 106),
    (['1:46:00', '1:46:00', '1:45:59'], [0, 1, 2], 106),
    (['1:46:00', '1小时46分钟', '1:45:59'], [0, 1, 2], 106),
    (['1:46:00', '正在加载', '1:45:59'], [0, 1, 2], 106),
])
def test_existing_foster_two_readings_persist_and_graph_exit(fake_clock, tmp_path, monkeypatch, texts, offsets, minutes):
    settings = Settings()
    from yys.handlers.foster import FosterHandler
    from yys.persistence import FosterDeadline
    values = iter(texts)
    read_at = []
    saved_at = []

    def read(tick):
        read_at.append(tick.image['capture'])
        return next(values)

    monkeypatch.setattr('yys.handlers.foster.remaining_text', read)
    frames = [Frame('foster', evidence(('寄养', '寄养界面')), 'time'),
              Frame('time', evidence(('寄养', '剩余时间')), 'foster_return'),
              Frame('foster_return', evidence(('寄养', '寄养界面')), 'barrier'),
              Frame('barrier', evidence(('寄养', '结界换肤'), ('寄养', '一键返回')), 'guild'),
              Frame('guild', evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'foster', fake_clock)
    deadline = FosterDeadline(tmp_path)
    original_save = deadline.save

    def save(*args, **kwargs):
        saved_at.append(device.captures)
        return original_save(*args, **kwargs)

    monkeypatch.setattr(deadline, 'save', save)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = FosterHandler(settings.foster, app.navigator, deadline, clock=lambda: 1000)
        app.task('foster', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.COMPLETED
        assert FosterDeadline(tmp_path).due() == 1000 + minutes * 60
        assert deadline.read()['readings'] == [texts[0], texts[-1]]
    assert device.current == 'home'
    assert [capture - read_at[0] for capture in read_at] == offsets
    assert saved_at == [read_at[-1]]
    assert [name for name, _ in device.actions] == ['foster', 'time', 'foster_return', 'barrier', 'guild']
