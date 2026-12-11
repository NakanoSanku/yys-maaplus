"""Global policy installed once per App; no per-handler interruption calls."""

from functools import cache
import re
from . import game_maintenance
from .game_login import login_target, require_login_verification
from .login_channels import resolved_channel
from time import monotonic
from maaplus import DONE, GuardResult, script
from .logic import explain
from .steps import InputGate, clear_navigation_overlays, close_active_buffs, now, ocr_rows
from .ui import click, GROUPS, locator
from .ui.screens.battle.battle_reminder_dialog import qiling_stock_warning
from .ui.screens.courtyard.skin_promotion import SkinPromotionUI, close_skin_promotion
from .ui.screens.daily.illustration_download_dialog import IllustrationDownloadDialogUI
from .ui.screens.team.team_invitation_dialog import TEAM_INVITATION_KEYS
from .team_invites import accept_trusted


# ── 守卫 ────────────────────────────────────────────────────────

def maintenance_window():
    return game_maintenance.within_regular(game_maintenance.current_time())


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
    '首领退治', '阴阳寮宴会', '寮祈愿与捐献',
    '式神委派', '领取经验酒壶', '神龛返魂预览', '庭院免费奖励', '彼世逢魔',
    '真·八岐大蛇', '妖气封印', '六道进阶试炼', '活动爬塔',
    '组队战斗', '契灵', '英杰经验本', '英杰技能本', '地域鬼王', '秘闻副本', '六道椒图', '六道觉', '狭间暗域',
    '探查', '斗技', '百鬼夜行', '超鬼王', '自动道馆', 'LBS现世', '每月活动', '放置结界卡', '鬼王麒麟', '逢魔之时', '御魂整理',
    '读取队伍预设', '阴界之门', '领取每日免费礼包', '每周商店购买', '切换账号', '领取体力食盒', '对弈竞猜', '结界卡合成', '花合战领奖',
))

# Purchase prompts and the only tasks allowed to see them. Anywhere else the run stops with the
# dialog untouched: an unexpected purchase prompt is never answered.
PURCHASE_PROMPTS = (
    (('六道椒图', '购买万相赐福'), frozenset({'六道椒图', '六道觉', '六道进阶试炼'})),
    (('六道椒图', '是否购买'), frozenset({'六道椒图', '六道觉', '六道进阶试炼'})),
    (('契灵', '购买鸣契石'), frozenset({'契灵'})),
)


def purchase_prompt_guard(tick):
    task = tick.context.task_name
    for (group, key), owners in PURCHASE_PROMPTS:
        if task not in owners and _popup_present(tick, group, key):
            return GuardResult.ABORT
    return GuardResult.IGNORE


_OVERLAY_MARKERS = (('signin', '签文累计奖励'), ('chat_panel', '送信'), ('chat_panel', '频道系统'), ('chat_panel', '频道队伍'))
_COMMON_POPUPS = tuple(pair for pair, _ in PURCHASE_PROMPTS) + _OVERLAY_MARKERS + (
    ('监听游戏异常', '无体力'), ('单人挑战', '御魂满'), ('bounty_invitation', '悬赏封印'),
    ('soul_choice_dialog', '单人挑战_自选御魂'), ('soul_choice_dialog', 'guards_自选御魂'),
    ('settlement_error_dialog', '结算失败'), ('battle_reminder_dialog', '单人挑战_不再提醒1'),
    ('battle_reminder_dialog', '单人挑战_不再提醒2'), ('account_kicked_dialog', '账号被顶'),
    ('server_disconnected_dialog', '断开游戏服务器'), ('battle_reconnect_dialog', '战斗断线'),
    ('login', '监听游戏异常_游戏登录界面'), ('battle_reconnect_dialog', '继续战斗'),
    ('监听游戏异常', '正在连接'), ('监听游戏异常', '过场插画'),
    ('illustration_download_dialog', 'illustration_download_title'), ('team_auto_invite_dialog', 'guards_默认邀请'),
    ('collection_reward', '藏品获得'), ('battle_reminder_dialog', '单人挑战_确定'), ('team_create_dialog', '组队确认'),
)
_TEAM_POPUPS = tuple(('副本组队', key) for key in ('组队确认', '默认邀请', '不再提醒', *TEAM_INVITATION_KEYS))
_QILING_POPUPS = tuple(('契灵', key) for key in ('契灵邀请', '契灵邀请1', '不再提醒1', '不再提醒2', '继续挑战'))
_STATIC_POPUPS = _COMMON_POPUPS + _TEAM_POPUPS + _QILING_POPUPS
_POPUPS_BY_TASK = {
    task: tuple(pair for pair in _STATIC_POPUPS if pair in _COMMON_POPUPS or pair in extra)
    for task, extra in (('组队战斗', _TEAM_POPUPS), ('契灵', _QILING_POPUPS))
}


@cache
def _squad_coordinator():
    # Import the optional console service after task registration has finished.
    from .console import squad
    return squad


def _popup_present(tick, group, key):
    runtime = getattr(tick, 'runtime', None)
    if hasattr(runtime, 'static_presence'):
        keys = _POPUPS_BY_TASK.get(tick.context.task_name, _COMMON_POPUPS)
        matched = runtime.static_presence(tick.image, keys) if (group, key) in keys else NotImplemented
        if matched is not NotImplemented:
            return (group, key) in matched
    marker = locator(group, key)
    prefilter = getattr(getattr(tick, 'runtime', None), 'template_miss', None)
    if prefilter is not None and prefilter(marker, tick.image):
        return False
    return bool(tick.match(marker))


class ResourceExhausted(RuntimeError):
    def __init__(self, resource, policy):
        self.resource = resource
        self.policy = policy
        super().__init__('致命弹窗 · ' + ('体力不足' if resource == 'stamina' else '御魂已满'))


def fatal_guard(tick, *, policy=None, cleanup=False):
    if _popup_present(tick, '监听游戏异常', '无体力'):
        resource = 'stamina'
    elif _popup_present(tick, '单人挑战', '御魂满'):
        if tick.context.task_name == '御魂整理':
            return GuardResult.IGNORE
        resource = 'soul_storage'
        if policy is not None:
            policy = 'cleanup_once' if cleanup else 'stop'
    else:
        return GuardResult.IGNORE
    if resource == 'stamina' and policy in ('skip_stamina_tasks', 'refill_from_stamina_box'):
        # Only the explicitly labeled cancel button belongs to this insufficient-stamina dialog.
        cancel = tick.match(locator('confirmation_dialog', 'cancel'))
        if cancel:
            cancel.click()
    close_active_buffs(getattr(tick, 'runtime', None))
    if policy is not None:
        raise ResourceExhausted(resource, policy)
    return GuardResult.ABORT


def invitation_guard(tick, policy, trusted_friends=()):
    if not _popup_present(tick, 'bounty_invitation', '悬赏封印'):
        if policy == 'jade_and_stamina' or trusted_friends:
            tick.state.pop('bounty_invitation_reading', None)
        return GuardResult.IGNORE
    accepted_reward = policy in ('jade_only', 'jade_and_stamina') and bool(tick.match(locator('bounty_invitation', '勾协图色')))
    if policy == 'jade_and_stamina' and not accepted_reward:
        accepted_reward = bool(tick.match(locator('bounty_invitation', '体力')))
    accept = policy == 'accept' or accepted_reward
    if policy == 'jade_and_stamina' or trusted_friends:
        sender = None
        if trusted_friends:
            names = []
            for text, _ in ocr_rows(tick.match(locator('bounty_invitation', '邀请来源'))):
                source = re.fullmatch(r'(?:邀请人[：:]\s*(.+)|(.+?)\s*邀请(?:你|您).*协作.*)', text.strip())
                if source:
                    names.append(next(name for name in source.groups() if name).strip())
            sender = names[0] if len(names) == 1 else None
            accept = accept and sender in trusted_friends
        reading = (sender, accept)
        previous = tick.state.get('bounty_invitation_reading')
        tick.state['bounty_invitation_reading'] = reading
        if previous != reading:
            return GuardResult.HANDLED
        tick.state.pop('bounty_invitation_reading', None)
    click(tick, '悬赏协作', '悬赏封印接受' if accept else '悬赏封印拒绝')
    return GuardResult.HANDLED


def popup_guard(tick):
    # Keep the previous dismiss-attempt reset when the sign-in card disappears.
    runtime = getattr(tick, 'runtime', None)
    overlays_possible = (not hasattr(runtime, 'static_presence') or
                         any(_popup_present(tick, group, key) for group, key in _OVERLAY_MARKERS))
    if not overlays_possible:
        tick.state.pop('signin_close_attempts', None)
    elif clear_navigation_overlays(tick):
        return GuardResult.HANDLED
    if (_popup_present(tick, 'soul_choice_dialog', '单人挑战_自选御魂')
            and click(tick, 'soul_choice_dialog', '单人挑战_自选御魂')):
        return GuardResult.HANDLED
    if _popup_present(tick, 'collection_reward', '藏品获得') and click(tick, 'collection_reward', '藏品获得'):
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
            and _popup_present(tick, 'battle_reminder_dialog', '单人挑战_确定')):
        click(tick, 'battle_reminder_dialog', '单人挑战_不再提醒1')
        return GuardResult.HANDLED
    if _popup_present(tick, 'battle_reminder_dialog', '单人挑战_不再提醒2'):
        if click(tick, 'battle_reminder_dialog', '单人挑战_确定'):
            return GuardResult.HANDLED
    return GuardResult.IGNORE


def recovery_time(tick):
    return monotonic() * 1000 if tick.state['recovery'].get('kick_recovery') else now(tick)


class RecoveryGuard:
    def __init__(self, settings, is_maintenance=maintenance_window):
        self.settings = settings
        self.is_maintenance = is_maintenance

    def __call__(self, tick):
        squad = _squad_coordinator()
        result = self._recover(tick)
        if squad.bound():
            squad.hold('network', enabled=result in (GuardResult.HANDLED, GuardResult.INVALIDATE))
        return result

    def _recover(self, tick):
        state = tick.state.setdefault('recovery', {})
        policy = self.settings.guards
        target = self.settings.account_switch
        checking = getattr(tick.context, 'task_name', '') == '切换账号'
        login = _popup_present(tick, 'login', '监听游戏异常_游戏登录界面')
        disconnected = _popup_present(tick, 'server_disconnected_dialog', '断开游戏服务器')
        viewport_active = tick.state.get('viewport_recovery') is not None
        if policy.maintenance_check and (signal := self.maintenance_notice(tick, disconnected, force=login or viewport_active)):
            game_maintenance.interrupt(signal)
            return GuardResult.ABORT
        current = now(tick)
        if login or disconnected or (not checking and current >= state.get('verify_login_at', 0)):
            channel = resolved_channel(self.settings, getattr(tick.runtime, 'game_package', ''))
            require_login_verification(tick, channel)
            state['verify_login_at'] = current + 1000
        if viewport_active:
            # The viewport script owns the cold start; dismiss a disconnect without starting a second script.
            if disconnected:
                if current - state.setdefault('viewport_disconnected_at', current) > policy.recovery_timeout_ms:
                    return GuardResult.ABORT
                return self._dismiss_disconnect(tick, state, current)
            state.pop('viewport_disconnected_at', None)
            return GuardResult.IGNORE
        if checking and login:
            return GuardResult.IGNORE
        if (target.role and not checking and (state.get('account_check') or
                (tick.state.get('recovered_to_home') and not state.get('account_checked')))):
            if 'account_check' not in state:
                from .handlers.account_switch import AccountSwitchHandler
                from .navigation import create_navigator
                state['account_check'] = AccountSwitchHandler(target, create_navigator(self.settings))
                tick.runtime.account_verification_pending = True
            if state['account_check'](tick) is DONE:
                state.pop('account_check')
                state['account_checked'] = True
                tick.state['recovered_to_home'] = True
                tick.runtime.account_verification_pending = False
                return GuardResult.INVALIDATE
            return GuardResult.HANDLED
        if not tick.state.get('recovered_to_home'):
            state.pop('account_checked', None)
        if state.get('kick_recovery'):
            wall = monotonic()
            tick.context.resume_timeout(wall)
            # The scheduler resumes the clock before each capture. Exclude that active
            # portion as well, without charging time already excluded by a scheduler pause.
            elapsed = tick.context.elapsed_ms(wall) - state['kick_active_ms']
            if elapsed > 0:
                tick.context.suspend_timeout(wall - elapsed / 1000)
                tick.context.resume_timeout(wall)
        result = self.recover(tick, state, disconnected)
        if state.get('kick_recovery') and result is GuardResult.HANDLED:
            tick.context.suspend_timeout(monotonic())
        return result

    def maintenance_notice(self, tick, disconnected=None, *, force=False):
        if disconnected is None:
            disconnected = _popup_present(tick, 'server_disconnected_dialog', '断开游戏服务器')
        return game_maintenance.observed(tick, disconnected=disconnected, regular=disconnected and self.is_maintenance(),
                                         force=force)

    def _dismiss_disconnect(self, tick, state, current):
        if not self.settings.guards.auto_login:
            return GuardResult.ABORT
        if current >= state.get('disconnect_retry_at', 0):
            click(tick, 'server_disconnected_dialog', '断开游戏服务器')
            state['disconnect_retry_at'] = current + 3000
        return GuardResult.HANDLED

    def recover(self, tick, state, disconnected):
        policy = self.settings.guards
        if _popup_present(tick, 'account_kicked_dialog', '账号被顶'):
            if not policy.auto_confirm_kicked or not policy.auto_login:
                return GuardResult.ABORT
            if 'script' not in state:
                state['kick_recovery'] = True
                state.setdefault('kick_active_ms', tick.context.elapsed_ms(monotonic()))
            current = recovery_time(tick)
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
        if 'script' not in state:
            state.pop('kick_recovery', None)
            state.pop('kick_active_ms', None)
        current = recovery_time(tick)
        battle_disconnected = _popup_present(tick, 'battle_reconnect_dialog', '战斗断线')
        if battle_disconnected and tick.match(locator('battle_reconnect_dialog', '战斗已结束')):
            wall_time = monotonic() * 1000
            first_seen = state.setdefault('battle_end_seen_at', wall_time)
            state.setdefault('battle_end_active_at', now(tick))
            if wall_time - first_seen > policy.recovery_timeout_ms:
                return GuardResult.ABORT
            retry_at = state.get('battle_end_retry_at', 0)
            if wall_time >= retry_at and click(tick, 'battle_reconnect_dialog', '战斗已结束确认'):
                state['battle_end_retry_at'] = wall_time + 3000
                recovery = state.pop('script', None)
                if pending := state.pop('generator', None):
                    pending.close()
                    if recovery is not None:
                        recovery(tick)  # Let MaaPlus unregister this finished script's cleanup.
                state.pop('started', None)
                tick.state['battle_ended_offline'] = True
                explain(tick, '已确认游戏提示「断线期间战斗已结束」')
            return GuardResult.HANDLED
        if (first_seen := state.pop('battle_end_seen_at', None)) is not None:
            state.pop('battle_end_retry_at', None)
            tick.state.setdefault('network_resumed_from', state.pop('network_at', state.pop('battle_end_active_at', first_seen)))
        if 'script' in state:
            if current - state['started'] > policy.recovery_timeout_ms:
                return GuardResult.ABORT
            if disconnected:
                return self._dismiss_disconnect(tick, state, current)
            if state['script'](tick) is DONE:
                recovered_to_home = bool(tick.state.get('recovered_to_home'))
                if not recovered_to_home and not state.get("kick_recovery"):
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
    from .viewport_recovery import ViewportRecovery

    guard = app.guard

    guard('致命弹窗', lambda tick: fatal_guard(tick, policy=settings.guards.on_no_stamina,
                                            cleanup=settings.guards.auto_cleanup_on_soul_full),
          priority=1000, cadence=0, max_consecutive=1)
    guard('意外购买弹窗', purchase_prompt_guard, priority=990, cadence=0, max_consecutive=1)
    guard('组队邀请需手动处理', lambda tick: team_dialog_guard(tick, settings), priority=950, cadence=0, max_consecutive=None)
    # The activity-ended toast can disappear while the connection overlay blocks the task.
    guard('超鬼王结束提示', observe_campaign_end, priority=910, cadence=0)
    if getattr(app, 'navigator', None) is not None:
        viewport = ViewportRecovery(settings, app.navigator,
                                    restart=lambda cfg: make_recovery(cfg, restart=True, require_rendered=True),
                                    squad_bound=lambda: _squad_coordinator().bound())
        guard('3D 视口恢复', viewport, priority=900, cadence=0, max_consecutive=None)
    # Slow checks must still block every affected tick, so cadence=0 for modal conditions.
    # Recovery owns explicit deadlines; its waits legitimately exceed three ticks.
    guard('登录与网络恢复', RecoveryGuard(settings), priority=905, cadence=0, max_consecutive=None)
    guard('悬赏协作', lambda tick: invitation_guard(tick, settings.guards.invitations, settings.guards.bounty_trusted_friends),
              priority=800, cadence=0, cooldown=0, max_consecutive=5)
    guard('插画下载', IllustrationDownloadGuard(), priority=750, cadence=0, cooldown=0, max_consecutive=4)
    guard('通用弹窗', popup_guard, priority=700, cadence=0, cooldown=0, max_consecutive=6)


# ── 卡住恢复 ────────────────────────────────────────────────────
# 有限恢复脚本。原生 app lifecycle API 是项目边界，不修改 MaaPlus。

def checked(job, label):
    from .adb import wait_job
    if not wait_job(job).succeeded:
        raise RuntimeError(f'{label} 失败')


def make_recovery(settings, restart=False, *, require_rendered=False):
    timeout = settings.guards.recovery_timeout_ms
    home = locator('courtyard', '庭院灯笼_加成')

    def _matches(tick, marker):
        if not tick.match(marker):
            return False
        if require_rendered and marker is home:
            from .viewport import dark_viewport
            return not dark_viewport(tick.image)
        return True

    def _dismiss_recovery_overlays(tick):
        if clear_navigation_overlays(tick):
            return True
        if tick.match(SkinPromotionUI.skin_promotion):
            return bool(close_skin_promotion(tick))
        return False

    def _wait_any_clearing(session, *markers):
        started = recovery_time(session.tick)
        while recovery_time(session.tick) - started <= timeout:
            for mark in markers:
                if _matches(session.tick, mark):
                    return mark
            require_login_verification(session.tick, resolved_channel(settings, getattr(session.tick.runtime, 'game_package', '')))
            _dismiss_recovery_overlays(session.tick)
            yield
        raise TimeoutError('登录或断线恢复等待目标画面超时')

    def _click_until_gone(session, group, key, marker):
        started = recovery_time(session.tick)
        next_click = 0.0
        while recovery_time(session.tick) - started <= timeout:
            if not session.tick.match(marker):
                return
            current = recovery_time(session.tick)
            if current >= next_click:
                click(session.tick, group, key)
                next_click = current + 4000
            yield
        raise TimeoutError(f'{group}/{key}: 恢复点击后弹窗未消失')

    def recover(session):
        if restart:
            checked(session.tick.runtime.controller.post_stop_app(settings.device.package), '停止游戏')
            yield
            yield from session.sleep(1500)
            checked(session.tick.runtime.controller.post_start_app(settings.device.package), '启动游戏')
            yield
        login = locator('login', '监听游戏异常_游戏登录界面')
        continuation = locator('battle_reconnect_dialog', '继续战斗')
        battle = locator('battle', '准备_检测在战斗场景')
        chosen = yield from _wait_any_clearing(session, home, continuation, battle, login)
        if chosen is login:
            channel = resolved_channel(settings, getattr(session.tick.runtime, 'game_package', ''))
            started = recovery_time(session.tick)
            entered = False
            while recovery_time(session.tick) - started <= timeout:
                chosen = next((mark for mark in (home, continuation, battle) if _matches(session.tick, mark)), None)
                if chosen is not None:
                    break
                require_login_verification(session.tick, channel)
                if not _dismiss_recovery_overlays(session.tick) and not entered and (area := login_target(session.tick, channel)):
                    if not session.tick.click_area(area):
                        raise RuntimeError('进入游戏点击失败')
                    entered = True
                yield
            else:
                raise TimeoutError('登录后未确认游戏画面')
        if chosen is continuation:
            yield from _click_until_gone(session, 'battle_reconnect_dialog', '继续战斗', continuation)
            chosen = yield from _wait_any_clearing(session, battle, home)
        session.state['recovered_to_home'] = chosen is home
    @script(default_timeout=timeout)
    def run(session):
        generator = session.state['recovery']['generator'] = recover(session)
        yield from generator

    return run


# ── 组队守卫 ────────────────────────────────────────────────────
def team_dialog_guard(tick, settings):
    squad = _squad_coordinator()
    default_prompt = _popup_present(tick, 'team_auto_invite_dialog', 'guards_默认邀请')
    if not default_prompt and tick.state.get('battle_phase') == 'BATTLE':
        return GuardResult.IGNORE

    name = tick.context.task_name
    if name == '组队战斗':
        config = settings.team
        member = settings.team.role == 'member'
        group = '副本组队'
        invite_keys = TEAM_INVITATION_KEYS
        confirm = (_popup_present(tick, group, '组队确认')
                   and any(_popup_present(tick, group, key) for key in ('默认邀请', '不再提醒')))
    elif name == '契灵':
        config = settings.qiling
        member = settings.qiling.mode == 'member'
        group = '契灵'
        invite_keys = ('契灵邀请', '契灵邀请1')
        confirm = (settings.qiling.mode != 'single' and
                   any(_popup_present(tick, group, key) for key in ('不再提醒1', '不再提醒2'))
                   and not (_popup_present(tick, group, '继续挑战') and qiling_stock_warning(tick)))
    else:
        return GuardResult.ABORT if default_prompt else GuardResult.IGNORE
    if confirm or default_prompt:
        if squad.bound() and squad.state()[0] != 'ready':
            return GuardResult.ABORT
        current = now(tick)
        if (submitted := tick.state.get('default_invite_submitted_at')) is not None:
            return GuardResult.HANDLED if current - submitted <= 3000 else GuardResult.ABORT
        if current - tick.state.setdefault('default_invite_seen_at', current) > 3000:
            return GuardResult.ABORT
        sent = tick.state.get('team_invited_nicknames', set())
        private_party = len(sent) == getattr(config, 'size', 2) - 1 and sent.issubset(config.trusted_friends)
        if member or not config.auto_invite or not private_party or not _popup_present(tick, 'team_create_dialog', '组队确认'):
            return GuardResult.ABORT
        gate = tick.state.setdefault('trusted_default_invite', InputGate())
        if gate.click(tick, 'team_create_dialog', '组队确认', limit=1):
            tick.state.pop('team_invited_nicknames', None)
            tick.state['default_invite_submitted_at'] = current
        return GuardResult.HANDLED
    tick.state.pop('default_invite_submitted_at', None)
    tick.state.pop('default_invite_seen_at', None)
    tick.state.pop('trusted_default_invite', None)
    invitation = any(_popup_present(tick, group, key) for key in invite_keys)
    tick.state['team_invitation_visible'] = invitation
    # A member's first phase only observes the room. Let the player use the prompt.
    if invitation and not (member and tick.state.get('waiting_for_team_invite', True)):
        return GuardResult.ABORT
    if (invitation and member and config.accept_invites == 'auto_trusted'
            and (not squad.bound() or (squad.state()[0] == 'ready' and squad.room_ready()))):
        if name == '组队战斗':
            kind = next((key for key in ('觉醒', '日轮', '永生之海') if config.dungeon.startswith(key)), '御魂')
            invite_keys = ('御魂邀请', '御魂邀请1') if kind == '御魂' else (kind + '邀请',)
        if accept_trusted(tick, config, group, invite_keys):
            return GuardResult.HANDLED
    elif not invitation:
        tick.state.pop('trusted_invite_accepted', None)
        tick.state.pop('trusted_invite_input', None)
    return GuardResult.IGNORE
