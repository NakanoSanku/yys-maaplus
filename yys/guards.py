"""Global policy installed once per App; no per-handler interruption calls."""

from datetime import datetime, timedelta, timezone
from maaplus import DONE, GuardResult, script
from .logic import explain
from .steps import clear_navigation_overlays, now
from .ui import any_hit, click, GROUPS, locator
from .ui.screens.battle.battle_reminder_dialog import qiling_stock_warning
from .ui.screens.courtyard.skin_promotion import SkinPromotionUI, close_skin_promotion
from .ui.screens.daily.illustration_download_dialog import IllustrationDownloadDialogUI
from .ui.screens.team.team_invitation_dialog import TEAM_INVITATION_KEYS


# ── 守卫 ────────────────────────────────────────────────────────

def maintenance_window():
    china = datetime.now(timezone(timedelta(hours=8)))
    return china.weekday() == 2 and 7 * 60 <= china.hour * 60 + china.minute <= 9 * 60


# --- Confirmation policy: default deny -------------------------------------------------------
# Every task name must be in exactly one of the two sets below
# (tests/test_confirmation_policy.py enforces it), so a new task cannot inherit the generic
# 「不再提醒 → 确定」 click by omission.

# Tasks where the generic guard may tick 不再提醒 / press 确定 (the legacy 单人挑战 behaviour).
GENERIC_CONFIRM_TASKS = frozenset((
    '单人副本', '业原火', '御灵', '单人觉醒', '个人突破', '寮突', '探索', '悬赏封印',
    # Non-battle tasks with the legacy generic confirmation behaviour.
    '一键完成庭院事务', '一键领取邮箱奖励', '分享首领绘卷领取每日蓝票', '一键祝福吉闻', '寄养',
))
# Tasks whose own scoped guards/hooks decide every confirmation; the generic guard never clicks.
# 六道椒图's 购买万相赐福 prompt must be ticked and *cancelled* (Auto.js 六道椒图.js:1211-1216);
# the generic branch would buy it.
OWN_CONFIRM_TASKS = frozenset((
    '组队战斗', '契灵', '英杰经验本', '英杰技能本', '地域鬼王', '秘闻副本', '六道椒图', '六道觉', '狭间暗域',
    '探查', '斗技', '百鬼夜行', '超鬼王', '自动道馆', 'LBS现世', '每月活动', '放置结界卡',
    '读取队伍预设', '阴界之门', '领取每日免费礼包', '每周商店购买',
))

# Purchase prompts and the only tasks allowed to see them. Anywhere else the run stops with the
# dialog untouched: an unexpected purchase prompt is never answered.
PURCHASE_PROMPTS = (
    (('六道椒图', '购买万相赐福'), frozenset({'六道椒图', '六道觉'})),
    (('六道椒图', '是否购买'), frozenset({'六道椒图', '六道觉'})),
    (('契灵', '购买鸣契石'), frozenset({'契灵'})),
)


def purchase_prompt_guard(tick):
    task = tick.context.task_name
    for (group, key), owners in PURCHASE_PROMPTS:
        if task not in owners and _popup_present(tick, group, key):
            return GuardResult.ABORT
    return GuardResult.IGNORE


def _popup_present(tick, group, key):
    marker = locator(group, key)
    prefilter = getattr(getattr(tick, 'runtime', None), 'template_miss', None)
    if prefilter is not None and prefilter(marker, tick.image):
        return False
    return bool(tick.match(marker))


def fatal_guard(tick):
    # 自动奉纳会消耗资产，round 1 没有可验证的清理策略，明确停止。
    # The shared soul-capacity marker also covers the smaller settlement and hero search areas.
    if _popup_present(tick, '监听游戏异常', '无体力') or _popup_present(tick, '单人挑战', '御魂满'):
        return GuardResult.ABORT
    return GuardResult.IGNORE


def invitation_guard(tick, policy):
    if not _popup_present(tick, 'bounty_invitation', '悬赏封印'):
        return GuardResult.IGNORE
    accept = policy == 'accept' or (policy == 'jade_only' and bool(tick.match(locator('bounty_invitation', '勾协图色'))))
    click(tick, '悬赏协作', '悬赏封印接受' if accept else '悬赏封印拒绝')
    return GuardResult.HANDLED


def popup_guard(tick):
    if clear_navigation_overlays(tick):
        return GuardResult.HANDLED
    if (_popup_present(tick, 'soul_choice_dialog', '单人挑战_自选御魂')
            and click(tick, 'soul_choice_dialog', '单人挑战_自选御魂')):
        return GuardResult.HANDLED
    if click(tick, 'collection_reward', '藏品获得'):
        return GuardResult.HANDLED
    if _popup_present(tick, 'soul_choice_dialog', 'guards_自选御魂'):
        if not tick.click_area(GROUPS['单人挑战'].CLICK_AREAS['自选御魂']):
            raise RuntimeError('关闭自选御魂窗口失败')
        return GuardResult.HANDLED
    if _popup_present(tick, 'settlement_error_dialog', '结算失败'):
        click(tick, 'settlement_error_dialog', '结算失败确认')
        return GuardResult.HANDLED
    # Default deny: only tasks that opted in get the generic confirmation (see the sets above).
    if tick.context.task_name not in GENERIC_CONFIRM_TASKS:
        return GuardResult.IGNORE
    # 不再提醒1 alone also matches the 「!」 icon on the 庭院事务 领取万华牌 row (live 2026-11-13,
    # clicked 7 times); the real checkbox sits in a dialog with a 确定 button.
    if (_popup_present(tick, 'battle_reminder_dialog', '单人挑战_不再提醒1')
            and tick.match(locator('battle_reminder_dialog', '单人挑战_确定'))):
        click(tick, 'battle_reminder_dialog', '单人挑战_不再提醒1')
        return GuardResult.HANDLED
    if _popup_present(tick, 'battle_reminder_dialog', '单人挑战_不再提醒2'):
        if click(tick, 'battle_reminder_dialog', '单人挑战_确定'):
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
        if _popup_present(tick, 'account_kicked_dialog', '账号被顶'):
            if not policy.auto_confirm_kicked or not policy.auto_login:
                return GuardResult.ABORT
            if 'script' in state:
                return GuardResult.ABORT if current - state['started'] > policy.recovery_timeout_ms else GuardResult.HANDLED
            state.setdefault('kicked_at', current)
            if current - state['kicked_at'] < policy.kick_delay_ms:
                return GuardResult.HANDLED
            click(tick, 'account_kicked_dialog', '账号被顶')
            state['script'] = make_recovery(self.settings)
            state.setdefault('started', current)
            return GuardResult.HANDLED
        state.pop('kicked_at', None)
        disconnected = _popup_present(tick, 'server_disconnected_dialog', '断开游戏服务器')
        if disconnected and policy.maintenance_check and self.is_maintenance():
            return GuardResult.ABORT
        battle_disconnected = _popup_present(tick, 'battle_reconnect_dialog', '战斗断线')
        if battle_disconnected and tick.match(locator('battle_reconnect_dialog', '战斗已结束')):
            first_seen = state.setdefault('battle_end_seen_at', current)
            if current - first_seen > policy.recovery_timeout_ms:
                return GuardResult.ABORT
            retry_at = state.get('battle_end_retry_at', 0)
            if current >= retry_at and click(tick, 'battle_reconnect_dialog', '战斗已结束确认'):
                state['battle_end_retry_at'] = current + 3000
                state.pop('script', None)
                state.pop('started', None)
                tick.state['battle_ended_offline'] = True
                explain(tick, '已确认游戏提示「断线期间战斗已结束」')
            return GuardResult.HANDLED
        if (first_seen := state.pop('battle_end_seen_at', None)) is not None:
            state.pop('battle_end_retry_at', None)
            tick.state.setdefault('network_resumed_from', state.pop('network_at', first_seen))
        if 'script' in state:
            if current - state['started'] > policy.recovery_timeout_ms:
                return GuardResult.ABORT
            if disconnected:
                if not policy.auto_login:
                    return GuardResult.ABORT
                if current >= state.get('disconnect_retry_at', 0):
                    click(tick, 'server_disconnected_dialog', '断开游戏服务器')
                    state['disconnect_retry_at'] = current + 3000
                return GuardResult.HANDLED
            if state['script'](tick) is DONE:
                recovered_to_home = bool(tick.state.get('recovered_to_home'))
                if not recovered_to_home:
                    tick.state.setdefault('network_resumed_from', state.get('network_at', state['started']))
                state.clear()
                return GuardResult.INVALIDATE if recovered_to_home else GuardResult.HANDLED
            return GuardResult.HANDLED
        if disconnected:
            if not policy.auto_login:
                return GuardResult.ABORT
            click(tick, 'server_disconnected_dialog', '断开游戏服务器')
            state.update(script=make_recovery(self.settings), started=current, disconnect_retry_at=current + 3000)
            return GuardResult.HANDLED
        if _popup_present(tick, 'login', '监听游戏异常_游戏登录界面'):
            if not policy.auto_login:
                return GuardResult.ABORT
            state.update(script=make_recovery(self.settings), started=current)
            return GuardResult.HANDLED
        if _popup_present(tick, 'battle_reconnect_dialog', '继续战斗'):
            state.update(script=make_recovery(self.settings), started=current)
            return GuardResult.HANDLED
        network = (_popup_present(tick, '监听游戏异常', '正在连接')
                   or _popup_present(tick, '监听游戏异常', '过场插画'))
        restart = battle_disconnected
        if network:
            state.setdefault('network_at', current)
            restart |= current - state['network_at'] >= policy.network_timeout_ms
            if not restart:
                return GuardResult.HANDLED
        elif (paused_at := state.pop('network_at', None)) is not None:
            tick.state.setdefault('network_resumed_from', paused_at)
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
        if not _popup_present(tick, 'illustration_download_dialog', 'illustration_download_title'):
            self.ticked = False
            return GuardResult.IGNORE
        if not self.ticked and tick.match(IllustrationDownloadDialogUI.illustration_download_unchecked):
            tick.click_area(self.CHECKBOX)
            self.ticked = True
            return GuardResult.HANDLED
        cancel = tick.match(IllustrationDownloadDialogUI.illustration_download_cancel)
        if cancel:
            cancel.click()
        return GuardResult.HANDLED


def register_guards(app, settings):
    from .handlers.ultra import observe_campaign_end

    guard = app.guard

    guard('致命弹窗', fatal_guard, priority=1000, cadence=0, max_consecutive=1)
    guard('意外购买弹窗', purchase_prompt_guard, priority=990, cadence=0, max_consecutive=1)
    guard('组队邀请需手动处理', lambda tick: team_dialog_guard(tick, settings), priority=950, cadence=0)
    # The activity-ended toast can disappear while the connection overlay blocks the task.
    guard('超鬼王结束提示', observe_campaign_end, priority=910, cadence=0)
    # Slow checks must still block every affected tick, so cadence=0 for modal conditions.
    # Recovery owns explicit deadlines; its waits legitimately exceed three ticks.
    guard('登录与网络恢复', RecoveryGuard(settings), priority=900, cadence=0, max_consecutive=None)
    guard('悬赏协作', lambda tick: invitation_guard(tick, settings.guards.invitations),
              priority=800, cadence=0, cooldown=0, max_consecutive=5)
    guard('插画下载', IllustrationDownloadGuard(), priority=750, cadence=0, cooldown=0, max_consecutive=4)
    guard('通用弹窗', popup_guard, priority=700, cadence=0, cooldown=0, max_consecutive=6)


# ── 卡住恢复 ────────────────────────────────────────────────────
# 有限恢复脚本。原生 app lifecycle API 是项目边界，不修改 MaaPlus。

def checked(job, label):
    if not job.wait().succeeded:
        raise RuntimeError(f'{label} 失败')


def make_recovery(settings, restart=False):
    timeout = settings.guards.recovery_timeout_ms

    def _dismiss_recovery_overlays(tick):
        if clear_navigation_overlays(tick):
            return True
        if tick.match(SkinPromotionUI.skin_promotion):
            return bool(close_skin_promotion(tick))
        return False

    def _wait_any_clearing(session, *markers):
        started = now(session.tick)
        while now(session.tick) - started <= timeout:
            for mark in markers:
                if session.tick.match(mark):
                    return mark
            _dismiss_recovery_overlays(session.tick)
            yield
        raise TimeoutError('登录或断线恢复等待目标画面超时')

    def _click_until_gone(session, group, key, marker):
        started = now(session.tick)
        next_click = 0.0
        while now(session.tick) - started <= timeout:
            if not session.tick.match(marker):
                return
            current = now(session.tick)
            if current >= next_click:
                click(session.tick, group, key)
                next_click = current + 4000
            yield
        raise TimeoutError(f'{group}/{key}: 恢复点击后弹窗未消失')

    @script(default_timeout=timeout)
    def recover(session):
        if restart:
            checked(session.tick.runtime.controller.post_stop_app(settings.device.package), '停止游戏')
            yield
            yield from session.sleep(1500)
            checked(session.tick.runtime.controller.post_start_app(settings.device.package), '启动游戏')
            yield
        home = locator('courtyard', '庭院灯笼_加成')
        login = locator('login', '监听游戏异常_游戏登录界面')
        continuation = locator('battle_reconnect_dialog', '继续战斗')
        battle = locator('battle', '准备_检测在战斗场景')
        chosen = yield from _wait_any_clearing(session, home, continuation, battle, login)
        if chosen is login:
            yield from _click_until_gone(session, 'login', '监听游戏异常_游戏登录界面', login)
            # 旧项目无第二登录页标识：只在已确认登录页消失后有限点击进入区域。
            for _ in range(3):
                if any(session.tick.match(mark) for mark in (home, continuation, battle)):
                    break
                if _dismiss_recovery_overlays(session.tick):
                    yield
                    continue
                area = GROUPS['监听游戏异常'].CLICK_AREAS['登录后进入游戏']
                if not session.tick.click_area(area):
                    raise RuntimeError('进入游戏点击失败')
                yield
                yield from session.sleep(4000)
            chosen = yield from _wait_any_clearing(session, home, continuation, battle)
        if chosen is continuation:
            yield from _click_until_gone(session, 'battle_reconnect_dialog', '继续战斗', continuation)
            chosen = yield from _wait_any_clearing(session, battle, home)
        session.state['recovered_to_home'] = chosen is home
    return recover


# ── 组队守卫 ────────────────────────────────────────────────────
def team_dialog_guard(tick, settings):
    if _popup_present(tick, 'team_auto_invite_dialog', 'guards_默认邀请'):
        return GuardResult.ABORT
    if tick.state.get('battle_phase') == 'BATTLE':
        return GuardResult.IGNORE

    name = tick.context.task_name
    if name == '组队战斗':
        member = settings.team.role == 'member'
        group = '副本组队'
        invite_keys = TEAM_INVITATION_KEYS
        confirm = (tick.match(locator('副本组队', '组队确认'))
                   and any_hit(tick, '副本组队', ('默认邀请', '不再提醒')))
    elif name == '契灵':
        member = settings.qiling.mode == 'member'
        group = '契灵'
        invite_keys = ('契灵邀请', '契灵邀请1')
        confirm = (settings.qiling.mode != 'single' and
                   any(_popup_present(tick, group, key) for key in ('不再提醒1', '不再提醒2'))
                   and not qiling_stock_warning(tick))
    else:
        return GuardResult.IGNORE
    if confirm:
        return GuardResult.ABORT
    invitation = any(_popup_present(tick, group, key) for key in invite_keys)
    tick.state['team_invitation_visible'] = invitation
    # A member's first phase only observes the room. Let the player use the prompt.
    if invitation and not (member and tick.state.get('waiting_for_team_invite', True)):
        return GuardResult.ABORT
    return GuardResult.IGNORE
