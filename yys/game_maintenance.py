"""Game-server maintenance signals and bounded, account-neutral reopening probes."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from math import ceil
import re
from time import monotonic, sleep

from maaplus import ExecutionContext, Tick

from .game_login import login_target, require_login_verification
from .login_channels import resolved_channel
from .steps import clear_navigation_overlays
from .ui import click, locator
from .ui.screens.common.chat_panel import chat_panel_visible
from .ui.screens.common.server_disconnected_dialog import MaintenanceDialogUI
from .ui.screens.courtyard.skin_promotion import SkinPromotionUI, close_skin_promotion
from .ui.screens.daily.signin import signin_card_visible
from .viewport import dark_viewport


CHINA = timezone(timedelta(hours=8))
_clock = ContextVar('game_maintenance_clock', default=None)
REGULAR = '周三例行维护'
TEMPORARY = '游戏服务器维护'
ACTIVE = re.compile(r'(?:服务器|游戏|全服|本服)[^。！；]{0,12}(?:正在维护|维护中|停服维护)|正在进行(?:停服|例行|临时)?维护|停服维护中')
SCHEDULED = re.compile(r'维护预告|(?:将于|将进行|将开始)[^。！；]{0,24}维护|维护已(?:完成|结束)|已经开服')
OPEN_TIME = re.compile(r'(?:预计|延长至|延迟至|延至|开服时间)[^。！；]{0,16}?(?:(\d{1,2}):(\d{2})|(\d{1,2})点(?:(\d{1,2})分?)?)')
ONLINE_PROBE_SECONDS = 5
PROBE_INTERVAL = 0.35
STOP_POLL_INTERVAL = 0.025


@contextmanager
def supervising(clock):
    token = _clock.set(clock)
    try:
        yield
    finally:
        _clock.reset(token)


def current_time():
    clock = _clock.get()
    return (clock() if clock else datetime.now(CHINA)).astimezone(CHINA)


def within_regular(now):
    local = now.astimezone(CHINA)
    return local.weekday() == 2 and 420 <= local.hour * 60 + local.minute < 540


class MaintenanceDetected(RuntimeError):
    def __init__(self, record):
        self.record = record
        super().__init__(f"检测到{record['reason']}，预计 {record['expected_at'][11:16]} 自动重连续跑")


def record(now, text='', *, regular=False):
    local = now.astimezone(CHINA)
    clean = ''.join(text.split()).replace('：', ':')
    if not regular and (not ACTIVE.search(clean) or SCHEDULED.search(clean)):
        return None
    expected = local.replace(hour=9, minute=0, second=0, microsecond=0) if regular else local + timedelta(minutes=5)
    if found := OPEN_TIME.search(clean):
        hour, minute = int(found[1] or found[3]), int(found[2] or found[4] or 0)
        if hour < 24 and minute < 60:
            estimate = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if estimate < local - timedelta(hours=12):
                estimate += timedelta(days=1)
            if estimate > local:
                expected = estimate
    first_probe = max(local + timedelta(minutes=2), expected - timedelta(minutes=2))
    return {'reason': REGULAR if regular else TEMPORARY, 'expected_at': expected.isoformat(timespec='seconds'),
            'next_probe_at': first_probe.isoformat(timespec='seconds'), 'attempts': 0}


def observed(tick, *, disconnected=False, regular=False, force=False):
    state = tick.state
    wall = monotonic()
    if not force and not disconnected and wall < state.get('maintenance_text_poll_at', 0):
        return None
    state['maintenance_text_poll_at'] = wall + 30
    hit = tick.match(MaintenanceDialogUI.维护提示)
    text = ''.join(hit.texts or ([hit.text] if hit.text else [])) if hit else ''
    if text:
        timing = tick.match(MaintenanceDialogUI.开服时间)
        if timing:
            text += ''.join(timing.texts or ([timing.text] if timing.text else []))
    return record(current_time(), text, regular=disconnected and regular)


def interrupt(signal):
    if _clock.get() is not None:
        raise MaintenanceDetected(signal)


def retry(wait, now, latest=None):
    attempts = int(wait.get('attempts', 0)) + 1
    next_at = now.astimezone(CHINA) + timedelta(minutes=2 if attempts == 1 else 5)
    updated = dict(wait, attempts=attempts)
    if latest and latest['expected_at'] > wait['expected_at']:
        updated.update(expected_at=latest['expected_at'], reason=latest['reason'])
        next_at = max(next_at, datetime.fromisoformat(latest['next_probe_at']))
    updated['next_probe_at'] = next_at.isoformat(timespec='seconds')
    return updated


def _probe_ticks(runtime, duration, delay, stopping, context):
    deadline = monotonic() + duration
    for _ in range(ceil(duration / PROBE_INTERVAL)):
        if stopping() or monotonic() >= deadline:
            return
        tick = Tick(runtime, runtime.screenshot(), context)
        if stopping():
            return
        yield tick
        remaining = min(PROBE_INTERVAL, deadline - monotonic())
        for offset in range(ceil(remaining / STOP_POLL_INTERVAL)):
            if stopping():
                return
            delay(min(STOP_POLL_INTERVAL, remaining - offset * STOP_POLL_INTERVAL))


def _probe_overlay(tick, can_input):
    if tick.match(SkinPromotionUI.skin_promotion):
        if can_input():
            close_skin_promotion(tick)
        return True
    visible = signin_card_visible(tick) or chat_panel_visible(tick)
    if visible and can_input():
        clear_navigation_overlays(tick)
    return visible


def _probe_phase(runtime, duration, auto_login, channel, delay, stopping, *, reconnect_grace=0):
    disconnect = ('server_disconnected_dialog', '断开游戏服务器')
    login = ('login', '监听游戏异常_游戏登录界面')
    courtyard = locator('courtyard', '庭院灯笼_加成')
    clicked_disconnect = clicked_login = seen_home = disconnected = saw_disconnect = False
    context = ExecutionContext('维护开服探测')

    def can_input():
        return auto_login and not stopping()

    def frames():
        yield from _probe_ticks(runtime, duration, delay, stopping, context)
        if reconnect_grace and (clicked_login or (saw_disconnect and not disconnected)):
            yield from _probe_ticks(runtime, reconnect_grace, delay, stopping, context)

    for tick in frames():
        disconnected = bool(tick.match(locator(*disconnect)))
        saw_disconnect |= disconnected
        # A generic disconnect is common just before reopening. An explicit notice always wins.
        if notice := observed(tick, disconnected=disconnected, force=True):
            return False, notice, saw_disconnect

        home = False
        if disconnected:
            if not clicked_disconnect and can_input():
                clicked_disconnect = click(tick, *disconnect)
        elif not _probe_overlay(tick, can_input):
            login_visible = bool(tick.match(locator(*login)))
            home = not login_visible and bool(tick.match(courtyard)) and not dark_viewport(tick.image)
            if not home:
                require_login_verification(tick, channel)
            if login_visible and not clicked_login and can_input() and (area := login_target(tick, channel)):
                if not tick.click_area(area):
                    raise RuntimeError('维护恢复时未能点击进入游戏')
                clicked_login = True
        if home and seen_home and not stopping():
            return True, None, False
        seen_home = home
    return False, None, saw_disconnect


def probe(runtime, config, clock, *, delay=sleep, stopping=lambda: False, restart_grace_seconds=45):
    """Probe online first, then allow at most one authorized cold start and two healthy home frames."""
    policy = config.guards
    package = config.device.package or getattr(runtime, 'game_package', '')
    channel = resolved_channel(config, package)
    with supervising(clock):
        ready, notice, saw_disconnect = _probe_phase(runtime, ONLINE_PROBE_SECONDS, policy.auto_login, channel, delay,
                                                      stopping, reconnect_grace=restart_grace_seconds)
        if ready or notice or not (saw_disconnect and policy.auto_login and policy.restart_on_disconnect and package):
            return ready, notice
        if stopping():
            return False, None
        from .guards import checked
        checked(runtime.controller.post_stop_app(package), '停止维护中的游戏')
        if stopping():
            return False, None
        checked(runtime.controller.post_start_app(package), '重新启动游戏')
        ready, notice, _ = _probe_phase(runtime, restart_grace_seconds, policy.auto_login, channel, delay, stopping)
        return ready, notice
