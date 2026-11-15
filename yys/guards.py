"""Global policy installed once per App; no per-handler interruption calls."""
from datetime import datetime, timezone, timedelta
from maaplus import DONE, GuardResult
from .recovery import make_recovery
from .steps.common import now
from .ui import click, click_any, locator


def maintenance_window():
    china = datetime.now(timezone(timedelta(hours=8)))
    return china.weekday() == 2 and 7 * 60 <= china.hour * 60 + china.minute <= 9 * 60


def fatal_guard(tick, settings=None):
    # 自动奉纳会消耗资产，round 1 没有可验证的清理策略，明确停止。
    if any(tick.match(locator(group, key)) for group, key in (
        ('监听游戏异常', '无体力'), ('单人挑战', '御魂满'), ('结算', 'guards/御魂满'),
        )):
        return GuardResult.ABORT
    hero_group = {'英杰经验本': '英杰经验本', '英杰技能本': '英杰技能本'}.get(tick.context.task_name)
    if hero_group and tick.match(locator(hero_group, '御魂满')):
        return GuardResult.ABORT
    default_invite = bool(tick.match(locator('结算', 'guards/默认邀请')))
    tick.state['default_invite_visible'] = default_invite
    if default_invite:
        from .team_guards import social_policy
        if settings is None or social_policy(tick, settings) is None:
            return GuardResult.ABORT
    # The same invitation may expose both the settlement-blocking title and accept button.
    # Let the policy guard handle that case instead of aborting before it can run.
    if tick.match(locator('结算', 'guards/悬赏封印')) and not tick.match(locator('悬赏协作', '悬赏封印')):
        return GuardResult.ABORT
    return GuardResult.IGNORE


def invitation_guard(tick, policy):
    if not tick.match(locator('悬赏协作', '悬赏封印')):
        return GuardResult.IGNORE
    accept = policy == 'accept' or (policy == 'jade_only' and bool(tick.match(locator('悬赏协作', '勾协图色'))))
    click(tick, '悬赏协作', '悬赏封印接受' if accept else '悬赏封印拒绝')
    return GuardResult.HANDLED


def popup_guard(tick):
    if click(tick, '单人挑战', '自选御魂') or click(tick, '监听游戏异常', '藏品获得'):
        return GuardResult.HANDLED
    if tick.match(locator('结算', 'guards/自选御魂')):
        from .ui import GROUPS
        if not tick.click_area(GROUPS['单人挑战'].CLICK_AREAS['自选御魂']):
            raise RuntimeError('关闭自选御魂窗口失败')
        return GuardResult.HANDLED
    if tick.match(locator('监听游戏异常', '结算失败')):
        click(tick, '监听游戏异常', '结算失败确认')
        return GuardResult.HANDLED
    # 六道椒图 owns its 不再提醒 dialogs: the 购买万相赐福 prompt must be ticked and *cancelled*
    # (Auto.js 六道椒图.js:1211-1216); the generic 不再提醒2 -> 确定 branch would buy it.
    if tick.context.task_name in ('组队战斗', '契灵', '英杰经验本', '英杰技能本', '地域鬼王', '秘闻副本', '六道椒图',
                                  '六道觉', '狭间暗域', '探查', '斗技', '百鬼夜行', '超鬼王',
                                  '自动道馆', 'LBS现世', '每月活动', '黄金之河', '活动二阶段'):
        # These task-specific confirmation policies are owned by their scoped
        # guards/hooks; a shared checkbox template must not override a setting.
        return GuardResult.IGNORE
    # 不再提醒1 alone also matches the 「!」 icon on the 庭院事务 领取万华牌 row (live 2026-11-13,
    # clicked 7 times); the real checkbox sits in a dialog with a 确定 button.
    if tick.match(locator('单人挑战', '不再提醒1')) and tick.match(locator('单人挑战', '确定')):
        click(tick, '单人挑战', '不再提醒1')
        return GuardResult.HANDLED
    if tick.match(locator('单人挑战', '不再提醒2')):
        click(tick, '单人挑战', '确定')
        return GuardResult.HANDLED
    return GuardResult.IGNORE


class RecoveryGuard:
    def __init__(self, settings, is_maintenance=maintenance_window):
        self.settings = settings
        self.is_maintenance = is_maintenance

    def __call__(self, tick):
        policy = self.settings.guards
        state = tick.state.setdefault('recovery', {})
        current = now(tick)
        if tick.match(locator('监听游戏异常', '账号被顶')):
            if not policy.auto_confirm_kicked:
                return GuardResult.ABORT
            if 'script' in state:
                return GuardResult.ABORT if current - state['started'] > policy.recovery_timeout_ms else GuardResult.HANDLED
            state.setdefault('kicked_at', current)
            if current - state['kicked_at'] < policy.kick_delay_ms:
                return GuardResult.HANDLED
            click(tick, '监听游戏异常', '账号被顶')
            state['script'] = make_recovery(self.settings)
            state.setdefault('started', current)
            return GuardResult.HANDLED
        state.pop('kicked_at', None)
        disconnected = bool(tick.match(locator('监听游戏异常', '断开游戏服务器')))
        if disconnected and policy.maintenance_check and self.is_maintenance():
            return GuardResult.ABORT
        if 'script' in state:
            if current - state['started'] > policy.recovery_timeout_ms:
                return GuardResult.ABORT
            if state['script'](tick) is DONE:
                state.clear()
                return GuardResult.INVALIDATE if tick.state.get('recovered_to_home') else GuardResult.HANDLED
            return GuardResult.HANDLED
        if disconnected:
            if not policy.auto_login:
                return GuardResult.ABORT
            click(tick, '监听游戏异常', '断开游戏服务器')
            state.update(script=make_recovery(self.settings), started=current)
            return GuardResult.HANDLED
        if tick.match(locator('监听游戏异常', '游戏登录界面')):
            if not policy.auto_login:
                return GuardResult.ABORT
            state.update(script=make_recovery(self.settings), started=current)
            return GuardResult.HANDLED
        if tick.match(locator('监听游戏异常', '继续战斗')):
            state.update(script=make_recovery(self.settings), started=current)
            return GuardResult.HANDLED
        network = any(tick.match(locator('监听游戏异常', key)) for key in ('正在连接', '过场插画'))
        restart = bool(tick.match(locator('监听游戏异常', '战斗断线')))
        if network:
            state.setdefault('network_at', current)
            restart |= current - state['network_at'] >= policy.network_timeout_ms
            if not restart:
                return GuardResult.HANDLED
        else:
            state.pop('network_at', None)
        if restart:
            if not policy.restart_on_disconnect or not policy.auto_login:
                return GuardResult.ABORT
            state.update(script=make_recovery(self.settings, restart=True), started=current)
            return GuardResult.HANDLED
        return GuardResult.IGNORE


class IllustrationDownloadGuard:
    """「下载插画」(~40 MB purchased illustrations) when entering 图鉴.

    User decision 2026-11-13: tick 「30天内不再提示」 and cancel; never download. Auto.js
    (一键每日.js:810-850) ticked and pressed 下载. The checkbox is ticked at most once per
    appearance so a look-alike checked state can never toggle it back.
    """

    CHECKBOX = (537, 385, 24, 24)

    def __init__(self):
        self.ticked = False

    def __call__(self, tick):
        from .ui.live import LiveUI
        if not tick.match(LiveUI.illustration_download_title):
            self.ticked = False
            return GuardResult.IGNORE
        if not self.ticked and tick.match(LiveUI.illustration_download_unchecked):
            tick.click_area(self.CHECKBOX)
            self.ticked = True
            return GuardResult.HANDLED
        cancel = tick.match(LiveUI.illustration_download_cancel)
        if cancel:
            cancel.click()
        return GuardResult.HANDLED


def register_guards(app, settings):
    from .team_guards import team_dialog_guard
    app.guard('致命弹窗', lambda tick: fatal_guard(tick, settings), priority=1000, cadence=0, max_consecutive=1)
    app.guard('组队邀请策略', lambda tick: team_dialog_guard(tick, settings),
              priority=950, cadence=0, max_consecutive=10)
    # Slow checks must still block every affected tick, so cadence=0 for modal conditions.
    # Recovery owns explicit deadlines; its waits legitimately exceed three ticks.
    app.guard('登录与网络恢复', RecoveryGuard(settings), priority=900, cadence=0, max_consecutive=None)
    app.guard('悬赏协作', lambda tick: invitation_guard(tick, settings.guards.invitations),
              priority=800, cadence=0, cooldown=0, max_consecutive=5)
    app.guard('插画下载', IllustrationDownloadGuard(), priority=750, cadence=0, cooldown=0, max_consecutive=4)
    app.guard('通用弹窗', popup_guard, priority=700, cadence=0, cooldown=0, max_consecutive=6)
