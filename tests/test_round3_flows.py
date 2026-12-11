from dataclasses import replace
import pytest
from maaplus import App, TaskFailedError, TaskStatus
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from yys.persistence import Journal
from yys.handlers.common import Status
from yys.ui.screens.mail.chat_ornament_reward import CLOSE_ENTRY as CHAT_ORNAMENT_CLOSE
from .fakes import Frame, FakeDevice, evidence


def mail_reward_evidence(reward):
    markers = evidence(reward)
    if reward == CHAT_ORNAMENT_CLOSE:
        markers.update(evidence(('chat_ornament_reward', '关闭')))
    return markers


@pytest.mark.parametrize('loading_toolbar', [False, True])
@pytest.mark.parametrize('reward', [('领取邮箱', '获得奖励'), CHAT_ORNAMENT_CLOSE])
def test_mail_claim_only_then_graph_return(fake_clock, loading_toolbar, reward):
    settings = Settings()
    home = evidence(('庭院灯笼', '加成'), ('领取邮箱', '邮箱入口图片'))
    toolbar = evidence(('mail', '一键已读'), ('mail', '删除已读'), ('mail', '红叉'))
    first = 'loading' if loading_toolbar else 'mail'
    mailbox = toolbar | evidence(('mail', '一键领取'), ('mail', '列表信封'))
    chat_ornament = reward == CHAT_ORNAMENT_CLOSE
    frames = [Frame('home', home, first),
              Frame('loading', toolbar, 'home', after_captures=(1, 'mail')),
              Frame('mail', mailbox, 'confirm'),
              Frame('confirm', evidence(('领取邮箱', '全部领取确定')), 'reward_title' if chat_ornament else 'reward'),
              Frame('reward_title', evidence(CHAT_ORNAMENT_CLOSE), after_captures=(2, 'reward_close')),
              Frame('reward_close', evidence(('chat_ornament_reward', '关闭')), after_captures=(2, 'reward')),
              Frame('reward', mail_reward_evidence(reward), 'read'),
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
        assert handler.result.details == {'claimed': True, 'receipt': 'chat_ornament_reward' if chat_ornament else 'reward'}
    assert [name for name, _ in device.actions] == ['home', 'mail', 'confirm', 'reward', 'read']
    if chat_ornament:
        assert dict(device.actions)['reward'] == (1195, 30, 57, 53)


@pytest.mark.parametrize('reward', [('领取邮箱', '获得奖励'), CHAT_ORNAMENT_CLOSE])
def test_mail_reward_popup_that_appears_late_is_dismissed_before_finishing(fake_clock, reward):
    # Live 2026-11-15: 一键已读 was visible before the reward popup, the mailbox was closed and the
    # popup stayed over the courtyard, so the next task (每日一签) timed out.
    settings = Settings()
    home = evidence(('庭院灯笼', '加成'), ('领取邮箱', '邮箱入口图片'))
    frames = [Frame('mail', evidence(('领取邮箱', '一键领取')), 'confirm'),
              Frame('confirm', evidence(('领取邮箱', '全部领取确定')), 'read'),
              Frame('read', evidence(('mail', '一键已读'), ('mail', '删除已读'), ('mail', '列表信封'), ('mail', '红叉')), 'covered'),
              Frame('covered', evidence(('庭院灯笼', '加成')) | mail_reward_evidence(reward), 'done'),
              Frame('done', home)]
    device = FakeDevice(frames, 'mail', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['mail']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.COMPLETED
    assert [name for name, _ in device.actions] == ['mail', 'confirm', 'read', 'covered']
    assert device.current == 'done' if hasattr(device, 'current') else True


@pytest.mark.parametrize('loaded_list', [False, True])
def test_mail_handler_uses_fresh_phase_state_on_resubmission(fake_clock, loaded_list):
    settings = Settings()
    inbox = evidence(('mail', '红叉'))
    if loaded_list:
        inbox.update(evidence(('mail', '一键已读'), ('mail', '删除已读'), ('mail', '列表信封')))
    else:
        inbox.update(evidence(('mail', '无邮件')))
    frames = [Frame('mail', evidence(('领取邮箱', '一键领取')), 'confirm'),
              Frame('confirm', evidence(('领取邮箱', '全部领取确定')), 'empty'),
              Frame('empty', inbox, 'home'),
              Frame('home', evidence(('庭院灯笼', '加成'), ('领取邮箱', '邮箱入口图片')), 'empty')]
    device = FakeDevice(frames, 'mail', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['mail']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details == {'claimed': True, 'receipt': 'mailbox'}

        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.result.details == {'claimed': False}
    assert [name for name, _ in device.actions] == ['mail', 'confirm', 'empty', 'home', 'empty']
    _, confirmed_at, left_after_claim, opened_again, left_empty = sorted(device.acted)
    assert left_after_claim - confirmed_at == 2
    assert left_empty - opened_again == (1 if loaded_list else 2)


@pytest.mark.parametrize(
    'stalled_on,phase,claimed,actions',
    [
        ('already_open', 'CHECK_MAIL', False, []),
        ('mail', 'WAIT_CONFIRM', False, ['mail']),
        ('confirm', 'WAIT_REWARD', None, ['mail', 'confirm', 'confirm']),
        ('still_claimable', 'WAIT_REWARD', None, ['mail', 'confirm']),
        ('transient_miss', 'WAIT_REWARD', None, ['mail', 'confirm']),
        ('partial_toolbar', 'WAIT_REWARD', None, ['mail', 'confirm']),
    ],
)
def test_mail_stops_when_screen_does_not_confirm_the_input(fake_clock, stalled_on, phase, claimed, actions):
    settings = Settings()
    settings = replace(settings, mail=replace(settings.mail, wait_timeout_ms=2_000))
    claim = evidence(('领取邮箱', '一键领取'))
    confirm = evidence(('领取邮箱', '全部领取确定'))
    toolbar = evidence(('mail', '一键已读'), ('mail', '红叉'))
    inbox = toolbar | evidence(('mail', '删除已读'), ('mail', '列表信封'))
    home = evidence(('庭院灯笼', '加成'))
    confirm_target = stalled_on if stalled_on in ('still_claimable', 'transient_miss', 'partial_toolbar') else None
    frames = [
        Frame('mail', claim | (confirm if stalled_on == 'already_open' else {}),
              None if stalled_on == 'mail' else 'confirm'),
        Frame('confirm', confirm | inbox, confirm_target),
        Frame('still_claimable', inbox | claim, 'home'),
        Frame('transient_miss', inbox, 'home', after_captures=(1, 'still_claimable')),
        Frame('partial_toolbar', toolbar, 'home'),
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


def test_mail_times_out_from_the_claim_click_when_confirmation_never_opens(fake_clock):
    settings = Settings()
    settings = replace(settings, mail=replace(settings.mail, confirm_wait_seconds=5))
    claim = evidence(('mail', '一键领取'))
    device = FakeDevice([Frame('claimable', claim)], 'claimable', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['mail']
        handle.submit()
        app.run(interval=0, raise_on_failure=False)
        assert handle.status is TaskStatus.FAILED
        assert handler.result.reason == '点击一键领取后 5 秒内未确认领取对话框'
    assert len(device.actions) == 1
    assert (device.captures - min(device.acted)) * .5 == pytest.approx(5.5)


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


def test_agency_times_out_without_receipt_after_one_submission(fake_clock):
    settings = Settings()
    settings = replace(settings, agency=replace(settings.agency, wait_timeout_ms=2_000))
    ready = evidence(('庭院事务', '日常已点击'), ('庭院事务', '庭院事务完成'),
                     ('庭院事务', '一键完成'), ('庭院事务', '返回'))
    frames = [Frame('agency', ready, 'waiting'), Frame('waiting', ready)]
    device = FakeDevice(frames, 'agency', fake_clock)
    from yys.ui import locator
    device.frames['agency'].hits[id(locator('庭院事务', '一键完成'))] = (1100, 600, 80, 80)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, _ = register_tasks(app, settings)['agency']
        handle.submit()
        with pytest.raises(TaskFailedError, match='庭院事务处理后未确认领取结果'):
            app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('agency', (1100, 600, 80, 80))]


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


def test_agency_closes_signin_then_confirms_the_new_reward_receipt(fake_clock):
    from yys.ui import locator
    settings = Settings()
    daily = evidence(('agency', '日常已点击'), ('agency', '返回'))
    ready = daily | evidence(('agency', '庭院事务完成')) | {id(locator('agency', '一键完成')): (1100, 600, 80, 80)}
    footer = evidence(('reward_dialog', '庭院事务领取关闭提示'))
    receipt = footer | evidence(('reward_dialog', '庭院事务领取成功标题'))
    device = FakeDevice([
        Frame('agency', ready, 'confirm'),
        Frame('confirm', evidence(('agency_confirm', '一键完成取消')), 'sign-in'),
        Frame('sign-in', footer | evidence(('庭院事务', '签到界面红叉')), 'receipt'),
        Frame('receipt', receipt, 'claimed'),
        Frame('claimed', daily, 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ], 'agency', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['agency']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details == {'reward_seen': True, 'cancels': 1, 'receipt': 'agency_success'}
    assert [name for name, _ in device.actions] == ['agency', 'confirm', 'sign-in', 'receipt', 'claimed']
    assert device.actions[3] == ('receipt', (570, 678, 140, 28))


@pytest.mark.parametrize('signin', [True, False])
def test_agency_reports_the_popup_that_remains_open(fake_clock, signin):
    from yys.ui import locator

    ready = evidence(('agency', '日常已点击'), ('agency', '庭院事务完成'), ('agency', '一键完成'))
    covered = evidence(('reward_dialog', '领取成功界面'))
    if signin:
        cross = (852, 89, 39, 40)
        covered.update(evidence(('signin', '签文累计奖励')))
        covered[id(locator('signin', '签文关闭红叉'))] = cross
        expected = [cross, (625, 55, 30, 12)]
        error = '签文弹窗未能关闭'
    else:
        expected = [(570, 678, 140, 28), (708, 55, 30, 12)] * 2
        error = '庭院事务领取成功弹窗未能关闭'
    device = FakeDevice([Frame('agency', ready, 'stalled'), Frame('stalled', covered)], 'agency', fake_clock)
    settings = Settings()
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, _ = register_tasks(app, settings)['agency']
        handle.submit()
        with pytest.raises(TaskFailedError, match=error):
            app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('agency', (10, 20, 30, 40)), *[('stalled', area) for area in expected]]
    assert device.captures <= 10


@pytest.mark.parametrize(('texts', 'offsets', 'seconds'), [
    (['1:46:24', '1:46:23'], [0, 1], 6384),
    (['1:46:00', '1:45:59', '1:45:59'], [0, 1, 2], 6360),
    (['1:46:00', '1:46:00', '1:45:59'], [0, 1, 2], 6360),
    (['1:46:00', '1小时46分钟', '1:45:59'], [0, 1, 2], 6360),
    (['1:46:00', '正在加载', '1:45:59'], [0, 1, 2], 6360),
    (['1小时46分钟', '1小时46分钟', '1小时46分钟'], [0, 1, 2], 6420),
])
def test_existing_foster_two_readings_persist_and_graph_exit(fake_clock, tmp_path, monkeypatch, texts, offsets, seconds):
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
        assert FosterDeadline(tmp_path).due() == 1000 + seconds
        assert deadline.read()['readings'] == [texts[0], texts[-1]]
    assert device.current == 'home'
    assert [capture - read_at[0] for capture in read_at] == offsets
    assert saved_at == [read_at[-1]]
    assert [name for name, _ in device.actions] == ['foster', 'time', 'foster_return', 'barrier', 'guild']


@pytest.mark.parametrize('disconnect', ['pending', 'claimed', None])
def test_mail_reward_recovers_from_lost_confirmation_or_relogin(fake_clock, disconnect):
    from maaplus import ExecutionContext, Tick
    from yys.handlers.mail import MailHandler
    settings = Settings()
    home = evidence(('庭院灯笼', '加成'), ('领取邮箱', '邮箱入口图片'))
    mailbox = evidence(('mail', '红叉'), ('mail', '一键领取'))
    confirm = mailbox | evidence(('mail_claim_confirm', '全部领取确定'))
    frames = [Frame('mail', mailbox, 'confirm'), Frame('confirm', confirm, 'stuck'),
              Frame('stuck', confirm, 'reward'), Frame('home', home, 'empty' if disconnect == 'claimed' else 'mail'),
              Frame('empty', evidence(('mail', '无邮件'), ('mail', '红叉')), 'done'),
              Frame('reward', mail_reward_evidence(('领取邮箱', '获得奖励')), 'read'),
              Frame('read', evidence(('mail', '删除已读'), ('mail', '红叉')), 'done'), Frame('done', home)]
    device = FakeDevice(frames, 'mail', fake_clock)
    context = ExecutionContext('邮箱')
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = MailHandler(settings.mail, app.navigator)
        for _ in range(20):
            handler(Tick(device, device.screenshot(), context))
            if disconnect and device.current == 'stuck':
                device.current = 'home'
                device.frames['confirm'].next_click = 'reward'
                context.state['recovered_to_home'] = True
            if handler.result:
                break
        assert handler.result.details == {'claimed': True, 'receipt': 'mailbox' if disconnect == 'claimed' else 'reward'}
    actions = [name for name, _ in device.actions]
    assert actions.count('stuck') == int(not disconnect)
    assert actions.count('home') == int(bool(disconnect))
