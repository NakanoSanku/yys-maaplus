from dataclasses import replace
from maaplus import App, CONTINUE, DONE, ExecutionContext, GuardResult, TaskFailedError, Tick
import pytest
from yys.guards import RecoveryGuard, fatal_guard, invitation_guard, popup_guard, register_guards
from yys.settings import Settings, GuardSettings
from yys.ui import GROUPS
from .fakes import FakeDevice, Frame, evidence


def make_tick(*pairs, clock=None, context=None):
    device = FakeDevice([Frame('frame', evidence(*pairs))], 'frame', clock)
    return Tick(device, device.screenshot(), context), device


@pytest.mark.parametrize('policy,jade,action', [('accept',False,'悬赏封印接受'), ('refuse',True,'悬赏封印拒绝'),
                                             ('jade_only',False,'悬赏封印拒绝'), ('jade_only',True,'悬赏封印接受')])
def test_invitation_policy(policy, jade, action):
    pairs = [('悬赏协作',key) for key in ('悬赏封印', '悬赏封印接受', '悬赏封印拒绝')]
    if jade:
        pairs.append(('悬赏协作','勾协图色'))
    tick, device = make_tick(*pairs)
    assert invitation_guard(tick, policy) is GuardResult.HANDLED
    assert device.actions[0][1] == GROUPS['悬赏协作'].CLICK_AREAS[action]


def test_fatal_guard_leaves_bounty_invitation_to_its_policy():
    tick,device=make_tick(('结算','guards/悬赏封印'),('悬赏协作','悬赏封印'),('悬赏协作','悬赏封印接受'))
    assert fatal_guard(tick) is GuardResult.IGNORE
    assert invitation_guard(tick,'accept') is GuardResult.HANDLED
    assert len(device.actions)==1


def test_battle_effect_matching_legacy_bounty_checkmark_does_not_abort():
    hits = evidence(('结算', 'guards/悬赏封印'), ('准备', '检测在战斗场景'))
    device = FakeDevice([Frame('battle', hits)], 'battle')
    handled = []
    with App.from_runtime(device) as app:
        register_guards(app, Settings())
        app.task('寮突', lambda tick: handled.append(tick) or DONE, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)
    assert len(handled) == 1
    assert not device.actions


def test_kicked_default_aborts_without_input():
    tick, device = make_tick(('监听游戏异常','账号被顶'))
    assert RecoveryGuard(Settings())(tick) is GuardResult.ABORT
    assert not device.actions


def test_kicked_auto_confirm_waits_and_has_deadline(fake_clock):
    cfg = Settings(guards=GuardSettings(auto_confirm_kicked=True, kick_delay_ms=1000, recovery_timeout_ms=2000))
    guard = RecoveryGuard(cfg)
    tick, device = make_tick(('监听游戏异常','账号被顶'), clock=fake_clock)
    context = tick.context
    assert guard(tick) is GuardResult.HANDLED
    assert not device.actions
    fake_clock[0] += 1
    assert guard(Tick(device, device.screenshot(), context)) is GuardResult.HANDLED
    assert len(device.actions) == 1
    fake_clock[0] += 3
    assert guard(Tick(device, device.screenshot(), context)) is GuardResult.ABORT
    assert len(device.actions) == 1


def test_maintenance_stops_reconnect():
    tick, device = make_tick(('监听游戏异常','断开游戏服务器'))
    assert RecoveryGuard(Settings(), is_maintenance=lambda: True)(tick) is GuardResult.ABORT
    assert not device.actions


def test_disconnected_battle_acknowledges_the_exact_dialog_once_without_restarting(fake_clock):
    reconnect = 'battle_reconnect_dialog'
    end = evidence((reconnect, '战斗断线'), (reconnect, '战斗已结束'), (reconnect, '战斗已结束确认'))
    device = FakeDevice([
        Frame('dialog', end, 'closing'), Frame('closing', end, after_captures=(1, 'challenge')),
        Frame('challenge', evidence((reconnect, '战斗已结束确认'))),
    ], 'dialog', fake_clock)
    guard = RecoveryGuard(Settings(guards=GuardSettings(auto_login=False, restart_on_disconnect=False)))
    context = ExecutionContext('御灵', started_monotonic=fake_clock[0])
    decisions = [guard(Tick(device, device.screenshot(), context)) for _ in range(3)]
    assert decisions == [GuardResult.HANDLED, GuardResult.HANDLED, GuardResult.IGNORE]
    assert [action for action, _ in device.actions] == ['dialog']
    assert context.state['battle_ended_offline']


def test_soul_full_stops_before_settlement_click():
    tick, device = make_tick(('单人挑战','御魂满'), ('结算','settlements/单人副本结算'))
    assert fatal_guard(tick) is GuardResult.ABORT
    assert not device.actions


def test_popup_click_area():
    tick, device = make_tick(('单人挑战','自选御魂'))
    assert popup_guard(tick) is GuardResult.HANDLED
    assert device.actions[0][1] == (1110,133,42,32)


def test_login_script_finishes_with_route_invalidation(fake_clock):
    frames = [Frame('login', evidence(('监听游戏异常','游戏登录界面')), 'home'),
              Frame('home', evidence(('庭院灯笼','加成')))]
    device = FakeDevice(frames, 'login', fake_clock)
    guard = RecoveryGuard(Settings())
    context = ExecutionContext('login')
    decisions = [guard(Tick(device, device.screenshot(), context)) for _ in range(4)]
    assert GuardResult.INVALIDATE in decisions
    assert context.state['recovered_to_home'] is True
    assert len(device.actions) == 1


def test_restart_uses_only_native_controller_jobs(fake_clock):
    settings = Settings(guards=replace(GuardSettings(), network_timeout_ms=500))
    settings = replace(settings, device=replace(settings.device, package='com.tencent.tmgp.yys.zqb'))
    device = FakeDevice([Frame('network', evidence(('监听游戏异常','正在连接'))),
                         Frame('login', evidence(('监听游戏异常','游戏登录界面'), ('login', '进入游戏')), 'home'),
                         Frame('home', evidence(('庭院灯笼','加成')))], 'network', fake_clock)
    guard, context = RecoveryGuard(settings), ExecutionContext('network')
    results = []
    for _ in range(14):
        if any(a[0] == 'start_app' for a in device.actions):
            device.current = 'login' if not any(a[0] == 'login' for a in device.actions) else 'home'
        results.append(guard(Tick(device, device.screenshot(), context)))
        if results[-1] is GuardResult.INVALIDATE:
            break
    assert [a[0] for a in device.actions][:2] == ['stop_app', 'start_app']
    assert [action[1] for action in device.actions[:2]] == ['com.tencent.tmgp.yys.zqb'] * 2
    assert GuardResult.INVALIDATE in results


def test_guard_is_global_even_during_continue_and_repeated_popup_fails():
    device = FakeDevice([Frame('popup', evidence(('单人挑战','自选御魂')))], 'popup')
    calls = []
    with App.from_runtime(device) as app:
        register_guards(app, Settings())
        app.task('blocked', lambda tick: calls.append(tick) or CONTINUE).submit()
        with pytest.raises(TaskFailedError):
            app.run(interval=0, max_duration=1000, raise_on_failure=True)
    assert calls == []
    assert len(device.actions) <= 7


def test_illustration_download_guard_ticks_once_then_cancels_never_downloads():
    from types import SimpleNamespace
    from maaplus import GuardResult
    from yys.guards import IllustrationDownloadGuard
    from yys.ui.live import LiveUI
    clicks = []
    visible = {id(LiveUI.illustration_download_title), id(LiveUI.illustration_download_cancel),
               id(LiveUI.illustration_download_unchecked)}

    def match(marker):
        hit = id(marker) in visible
        return SimpleNamespace(hit=hit, __bool__=lambda: hit,
                               click=lambda: clicks.append('cancel') or True) if hit else None

    tick = SimpleNamespace(match=match, click_area=lambda area: clicks.append(('area', area)) or True)
    guard = IllustrationDownloadGuard()
    assert guard(tick) is GuardResult.HANDLED
    # The unchecked look-alike still matches: never toggle twice, press 取消 instead.
    assert guard(tick) is GuardResult.HANDLED
    assert clicks == [('area', IllustrationDownloadGuard.CHECKBOX), 'cancel']
    visible.clear()
    assert guard(tick) is GuardResult.IGNORE
    assert guard.ticked is False


def test_popup_guard_ignores_lone_bu_zai_ti_xing_icon():
    # Live 2026-11-13: 不再提醒1 matched the 领取万华牌 row's 「!」 icon on 庭院事务.
    from types import SimpleNamespace
    from maaplus import GuardResult
    from yys.guards import popup_guard
    from yys.ui import locator
    clicks = []

    def tick_with(*keys):
        visible = {id(locator(*key)) for key in keys}

        def match(marker):
            if id(marker) not in visible:
                return None
            return SimpleNamespace(box=(520, 335, 35, 31), click=lambda: clicks.append(marker) or True,
                                   __bool__=lambda: True)
        return SimpleNamespace(match=match, state={}, click_area=lambda area: True, click=lambda point: True,
                               context=SimpleNamespace(task_name='一键完成庭院事务'))

    assert popup_guard(tick_with(('单人挑战', '不再提醒1'))) is GuardResult.IGNORE
    assert clicks == []
    assert popup_guard(tick_with(('单人挑战', '不再提醒1'), ('单人挑战', '确定'))) is GuardResult.HANDLED
    assert len(clicks) == 1


def test_popup_guard_closes_signin_before_other_rewards():
    from yys.ui import locator

    cross = (852, 89, 39, 40)
    reward = evidence(('collection_reward', '藏品获得'))
    signin = reward | evidence(('signin', '签文累计奖励'))
    signin[id(locator('signin', '签文关闭红叉'))] = cross
    device = FakeDevice([Frame('signin', signin, 'reward'), Frame('reward', reward)], 'signin')
    context = ExecutionContext('每日一签')

    assert popup_guard(Tick(device, device.screenshot(), context)) is GuardResult.HANDLED
    assert device.actions == [('signin', cross)]
    assert popup_guard(Tick(device, device.screenshot(), context)) is GuardResult.HANDLED
    assert [name for name, _ in device.actions] == ['signin', 'reward']


def test_default_five_minute_kick_delay_preserves_three_minute_task_timeout(fake_clock, monkeypatch):
    import maaplus.scheduler
    monkeypatch.setattr(maaplus.scheduler, 'monotonic', lambda: fake_clock[0])
    settings = Settings(guards=GuardSettings(auto_confirm_kicked=True))
    frames = [Frame('kicked', evidence(('监听游戏异常', '账号被顶')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'kicked', fake_clock, max_captures=650)
    started = fake_clock[0]
    with App.from_runtime(device) as app:
        register_guards(app, settings)
        handle = app.task('每日任务', lambda tick: DONE, timeout=settings.mail.timeout_ms)
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert fake_clock[0] - started >= settings.guards.kick_delay_ms / 1000
    assert [name for name, _ in device.actions] == ['kicked']


def test_fatal_guard_closes_only_tracked_buffs_via_courtyard(fake_clock, monkeypatch):
    from yys import steps
    from yys.ui import locator
    monkeypatch.setattr(steps, 'sleep', lambda delay: None)
    label = {id(locator('加成管理', '御魂加成')): (356, 134, 90, 25)}
    panel_on = label | {id(steps.BuffRowsUI.ON_0): steps.ROWS[0][2]}
    panel_off = label | {id(steps.BuffRowsUI.OFF_0): steps.ROWS[0][2]}
    device = FakeDevice([
        Frame('full', evidence(('单人挑战', '御魂满'), ('单人挑战', '知道了')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成')), 'on'), Frame('on', panel_on, 'off'),
        Frame('off', panel_off, 'closed'), Frame('closed', evidence(('庭院灯笼', '加成'))),
    ], 'full', fake_clock)
    device.active_buffs = {'御魂加成'}
    result = fatal_guard(Tick(device, device.screenshot(), ExecutionContext('御魂')))
    assert result is GuardResult.ABORT and not device.active_buffs
    assert [name for name, _ in device.actions] == ['full', 'home', 'on', 'off']
