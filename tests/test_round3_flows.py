from dataclasses import replace
from maaplus import App, TaskStatus
from yys.navigation import create_navigator
from yys.settings import Settings, DailySettings
from yys.tasks import register_tasks
from yys.daily import DailyQueue
from yys.persistence import Journal
from yys.handlers.common import Status
from .fakes import Frame, FakeDevice, evidence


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


def test_weekly_default_purchases_without_read_only_switch(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, pages=('特殊',))
    frames = [Frame('page', evidence(('每周商店', '特殊')), 'product'),
              Frame('product', evidence(('每周商店', '特殊'), ('每周商店', '御灵门票')), 'all'),
              Frame('all', evidence(('每周商店', '全买'), ('每周商店', '金币购买')), 'buy'),
              Frame('buy', evidence(('每周商店', '全买'), ('每周商店', '金币购买')), 'reward'),
              Frame('reward', evidence(('每周商店', '获得奖励')), 'grocery'),
              Frame('grocery', evidence(('每周商店', '特殊'), ('每周商店', '一键返回')), 'shop'),
              Frame('shop', evidence(('商店购买', '礼包屋'), ('商店购买', '返回')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'page', fake_clock)
    from yys.handlers.shop import WeeklyShopHandler
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = WeeklyShopHandler(config, app.navigator, Journal('shop', tmp_path))
        handle = app.task('shop', handler)
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.COMPLETED
    assert [name for name, _ in device.actions].count('buy') == 1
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


def test_existing_foster_two_readings_persist_and_graph_exit(fake_clock, tmp_path, monkeypatch):
    settings = Settings()
    from yys.handlers.foster import FosterHandler
    from yys.persistence import FosterDeadline
    values = iter(['剩余时间1小时46分钟', '剩余时间1小时45分钟'])
    monkeypatch.setattr('yys.handlers.foster.remaining_text', lambda tick: next(values))
    frames = [Frame('foster', evidence(('寄养', '寄养界面')), 'time'),
              Frame('time', evidence(('寄养', '剩余时间')), 'foster_return'),
              Frame('foster_return', evidence(('寄养', '寄养界面')), 'barrier'),
              Frame('barrier', evidence(('寄养', '结界换肤'), ('寄养', '一键返回')), 'guild'),
              Frame('guild', evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'foster', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = FosterHandler(settings.foster, app.navigator, FosterDeadline(tmp_path), clock=lambda: 1000)
        app.task('foster', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.COMPLETED
        assert FosterDeadline(tmp_path).due() == 1000 + 106 * 60
    assert device.current == 'home'
    assert [name for name, _ in device.actions] == ['foster', 'time', 'foster_return', 'barrier', 'guild']
