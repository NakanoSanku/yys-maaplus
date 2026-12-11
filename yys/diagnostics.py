"""Read-only native recognition and deliberately single-step navigation."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
import time
from typing import TYPE_CHECKING, Literal, overload

import numpy as np
from PIL import Image
from maa.controller import CustomController
from maa.tasker import Tasker
from maa.toolkit import Toolkit
from maaplus import DONE, GuardResult, Runtime, Tick

from .bootstrap import ROOT, create_app, load_resource, resolution_guard
from .navigation import Scene, create_navigator, navigation_overlays
from .settings import Settings
from .ui import GROUPS, SCREENS, locator
from .ui.live import LiveUI

if TYPE_CHECKING:
    from .task_runtime import TaskRuntime


class ImageController(CustomController):
    """No device backend; even accidental input and capture are forbidden."""

    def connect(self):
        return True

    def request_uuid(self):
        return 'yys-offline-inspection'

    def forbidden(self, *args):
        raise RuntimeError('PNG inspection cannot send input or capture a device')

    screencap = forbidden
    start_app = forbidden
    stop_app = forbidden
    click = forbidden
    swipe = forbidden
    touch_down = forbidden
    touch_move = forbidden
    touch_up = forbidden
    click_key = forbidden
    input_text = forbidden
    key_down = forbidden
    key_up = forbidden


@overload
def image_runtime(*, native_dir=None, resource_loader=load_resource,
                  compact: Literal[True]) -> AbstractContextManager[TaskRuntime]: ...


@overload
def image_runtime(*, native_dir=None, resource_loader=load_resource,
                  compact: bool = False) -> AbstractContextManager[Runtime]: ...


@contextmanager
def image_runtime(*, native_dir=None, resource_loader=load_resource, compact: bool = False) -> Iterator[Runtime]:
    Toolkit.init_option(str(native_dir or ROOT / '.maaplus/native-inspect'), {'save_on_error': False})
    controller = ImageController()
    if not controller.post_connection().wait().succeeded:
        raise RuntimeError('Memory controller connection failed')
    resource = resource_loader()
    tasker = Tasker()
    if not tasker.bind(resource, controller):
        raise RuntimeError('Memory resource binding failed')
    if compact:
        from .task_runtime import TaskRuntime
        runtime = TaskRuntime(tasker=tasker, controller=controller, resource=resource, trace=None, debug=None)
    else:
        runtime = Runtime(tasker=tasker, controller=controller, resource=resource)
    try:
        yield runtime
    finally:
        runtime.stop()


@dataclass(frozen=True)
class ManualResumeCheck:
    reason: str = ''


def _inspection_image(png):
    with Image.open(BytesIO(png)) as source:
        if source.width * 9 != source.height * 16:
            return None
        rgb = source.convert('RGB')
        if rgb.size != (1280, 720):
            rgb = rgb.resize((1280, 720), Image.Resampling.BILINEAR)
        return np.asarray(rgb)[..., ::-1].copy()


def check_manual_resume(capture, *, resource_loader=load_resource) -> ManualResumeCheck:
    """Read fresh screenshots with a controller that cannot send game input."""
    from .game_login import LoginVerificationRequired, require_login_verification
    from .handlers.mail import mailbox_handoff_reason

    frame = capture()
    navigator = create_navigator(Settings())
    first_scene = None
    with image_runtime(native_dir=ROOT / '.maaplus/native', resource_loader=resource_loader) as runtime:
        for _ in range(2):
            image = _inspection_image(frame)
            if image is None:
                return ManualResumeCheck('画面比例无法识别，请将游戏切回横屏再核对')
            tick = Tick(runtime, image)
            try:
                require_login_verification(tick, 'auto')
            except LoginVerificationRequired as error:
                return ManualResumeCheck(str(error))
            if any(navigation_overlays(tick)):
                return ManualResumeCheck('游戏仍显示回执或加载画面，请等页面恢复后再核对')
            scene = navigator.detect(tick)
            if scene in (Scene.MAIL, Scene.CHAT_ORNAMENT_REWARD) and (reason := mailbox_handoff_reason(tick)):
                return ManualResumeCheck(reason)
            if scene is None or (first_scene is not None and scene is not first_scene):
                return ManualResumeCheck('暂未确认游戏已回到稳定画面，请等画面稳定后再核对')
            if not navigator._links.get(scene):
                return ManualResumeCheck(f'当前停留在「{scene.value}」，无法自动返回庭院，请先关闭该面板再核对')
            if first_scene is None:
                first_scene = scene
                time.sleep(0.2)
                frame = capture()
    return ManualResumeCheck()


def save_capture(image, scene):
    if image.shape[:2] != (720, 1280):
        raise ValueError(f'Expected 1280x720, got {image.shape}')
    if not scene or Path(scene).name != scene or scene in ('.', '..'):
        raise ValueError('scene 必须是单个目录名')
    directory = ROOT / '.maaplus/captures' / scene
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (datetime.now().strftime('%Y%m%dT%H%M%S_%f') + '.png')
    Image.fromarray(image[:, :, ::-1]).save(path, optimize=True)
    print(f'capture={path.relative_to(ROOT).as_posix()}', flush=True)
    return path


def inspect_tick(tick, settings, group=None, detect_scene=False):
    resolution_guard(tick)
    groups = {name: module.LOCATORS for name, module in SCREENS.items()}
    if group == 'LiveUI':
        groups = {group: LiveUI.locators()}
    elif group in GROUPS:
        groups = {group: GROUPS[group].LOCATORS}
    elif group:
        groups = {group: groups[group]}
    results = {}
    for group_name, markers in groups.items():
        for key, marker in markers.items():
            result = tick.match(marker)
            record = {'hit': bool(result), 'box': result.box, 'score': result.score}
            results[f'{group_name}/{key}'] = record
            print(json.dumps({'locator': f'{group_name}/{key}', **record}, ensure_ascii=False))
    if detect_scene:
        scene = create_navigator(settings).detect(tick)
        print(f'scene={scene.name if scene else "UNKNOWN"}')
    return results


def validate_live_settings(settings, spec, times, *, workspace=None):
    from .console.safety import LIVE_CHECK_FORBIDDEN, active_emulator_power, active_safety_warnings

    serial = settings.device.serial.strip()
    allowed = settings.device.live_check_serials or (serial,)
    if not serial or serial not in allowed:
        raise ValueError('--live-check 需要在 device.serial 指定设备，且地址须在配置的 live_check_serials 白名单内')
    if times is None or times < 1:
        raise ValueError('--live-check 必须显式指定正整数 --times')
    dangerous = [warning['key'] for warning in active_safety_warnings(settings, spec.key)
                 if warning['key'] in LIVE_CHECK_FORBIDDEN]
    if workspace is not None:
        dangerous.extend(active_emulator_power(workspace))
    if dangerous:
        raise ValueError('--live-check 要求关闭高风险配置：' + '、'.join(dangerous))
    guards = settings.guards
    from .tasks import ACTIVITY_KEYS, TEAM_PRESET_KEYS
    if spec.key in ACTIVITY_KEYS or spec.key == 'liudao':
        config = getattr(settings, spec.key)
        sensitive = {'liudao': ('double_chest', 'preset_enabled'),
                     'liudao_jue': ('shop_buy', 'summon_shop', 'double_chest', 'preset_enabled'),
                     'ultra': ('auto_summon', 'preset_enabled')}.get(spec.key, ('preset_enabled',))
        for key in sensitive:
            if getattr(config, key, False) and f'{spec.key}.{key}' not in settings.explicit_keys:
                raise ValueError(f'--live-check requires explicit [{spec.key}].{key}=true for this action')
    if guards.invitations != 'refuse' or guards.auto_login or guards.auto_confirm_kicked or guards.restart_on_disconnect:
        raise ValueError('--live-check 要求 refuse 邀请，关闭登录/重启/被顶恢复')
    if any(getattr(settings, task).buffs for task in ('solo', 'sougenbi', 'spirit', 'awakening')):
        raise ValueError('--live-check 要求所有 buffs=[]')
    # auto 复现旧版默认保级（会故意输），实机需显式写在配置里；手动 keep/drop 仍禁止。
    if settings.personal.strategy not in ('off', 'auto') or settings.exploration.fodder != 'off':
        raise ValueError('--live-check forbids manual keep/drop strategies and fodder replacement')
    if spec.key == 'bounty' and not settings.bounty.owned_only:
        raise ValueError('--live-check bounty requires owned-only')
    if spec.key in ('team', 'digui', 'secret', 'qiling', 'hero_experience', 'hero_skill'):
        config = getattr(settings, spec.key)
        if config.buffs:
            raise ValueError('--live-check requires buffs=[]')
        sensitive = ['preset_enabled']
        if spec.key == 'team':
            sensitive.append('create_room')
        if spec.key == 'qiling':
            sensitive = ['preset_enabled', 'intermediate_compass']
            if config.summon_enabled:
                sensitive.append('auto_summon')
            if config.mode == 'leader':
                sensitive.append('create_room')
        if spec.key == 'hero_skill':
            sensitive += ['upgrade_skill']
        if spec.key == 'hero_experience':
            sensitive += ['suppress_boost_reminder']
            if config.experience_mode != 'normal':
                raise ValueError('--live-check 英杰经验本要求使用普通倍率')
        for key in sensitive:
            if getattr(config, key) and f'{spec.key}.{key}' not in settings.explicit_keys:
                raise ValueError(f'--live-check requires explicit [{spec.key}].{key}=true for this action')
    for key in (spec.key,):
        if key in TEAM_PRESET_KEYS and getattr(settings, key).preset_enabled and f'{key}.preset_enabled' not in settings.explicit_keys:
            raise ValueError(f'--live-check requires explicit [{key}].preset_enabled=true')


def install_live_observer(app, spec):
    """Save each lifecycle phase before guards/actions, and fail closed on recovery/popups."""
    from .steps import expand

    previous = [None]
    captured_results = set()

    def observe(tick):
        active_spec = spec
        run = tick.state.get('battle')
        phase = run.phase.name.lower() if run else tick.state.get('battle_phase', 'navigation').lower()
        label = f'{active_spec.key}_{phase}'
        if label != previous[0]:
            save_capture(tick.image, label)
            previous[0] = label
        for name in active_spec.success + active_spec.failure + ('胜利结算',):
            for variant in expand(name):
                identity = (active_spec.key, getattr(run, 'attacks', run.completed) if run
                            else tick.state.get('battle_attacks', 0), variant)
                if identity not in captured_results and tick.match(locator('结算', 'settlements/' + variant)):
                    save_capture(tick.image, f'{active_spec.key}_result_{variant}')
                    captured_results.add(identity)
        stop_markers = (
            ('监听游戏异常', '继续战斗'), ('监听游戏异常', '游戏登录界面'),
            ('监听游戏异常', '断开游戏服务器'), ('监听游戏异常', '账号被顶'),
            ('单人挑战', '自选御魂'), ('监听游戏异常', '藏品获得'),
            ('监听游戏异常', '结算失败'),
        )
        # The battle 不再提醒 dialogs only matter for battle tasks; live 2026-11-13 不再提醒1
        # matched the 领取万华牌 row's "!" icon while 每日一签 scrolled the agency list.
        if active_spec.key in ('solo', 'sougenbi', 'spirit', 'awakening', 'personal', 'guild',
                               'exploration', 'bounty'):
            stop_markers += (('单人挑战', '不再提醒1'), ('单人挑战', '不再提醒2'))
        # Round 4 checkbox policies belong to scoped guards/hooks. Validation
        # already rejected inherited sensitive defaults before opening a device.
        if any(tick.match(locator(group, key)) for group, key in stop_markers):
            save_capture(tick.image, 'live_check_stopped')
            return GuardResult.ABORT
        return GuardResult.IGNORE

    app.guard('live verification observer', observe, priority=2500, cadence=0, max_consecutive=1)


def navigation_step(app, target):
    """One graph step on the App scheduler, after its global guards."""
    from maaplus import CONTINUE, NavigationState

    def overlay_guard(tick):
        # Round 3: the agency summary and connecting overlay left background
        # scene markers visible. Diagnostic navigation must not act behind them.
        if any(navigation_overlays(tick)):
            raise RuntimeError('Diagnostic navigation blocked by overlay; no graph input')
        return GuardResult.IGNORE

    attempts = [0]

    def step(tick):
        current = app.navigator.detect(tick)
        if current is None:
            raise RuntimeError('Unknown scene; no graph input')
        before_actions = len(getattr(tick.runtime, 'actions', ()))
        state = app.navigator.ensure(target, tick)
        attempts[0] += 1
        after_actions = len(getattr(tick.runtime, 'actions', ()))
        # Multi-observation links (StableLink) wait for two steady frames before clicking.
        if (state is NavigationState.WAITING and after_actions == before_actions
                and attempts[0] < 3
                and any(isinstance(k, tuple) and k and k[0] == 'route' for k in tick.state)):
            return CONTINUE
        print(f'before={current.name} target={target.name} state={state.name}', flush=True)
        return DONE

    app.guard('diagnostic overlay stop', overlay_guard, priority=3000, cadence=0)
    app.task('diagnostic graph step', step, timeout=15000).submit()
    app.run(interval=0, raise_on_failure=True)


def diagnostic_command(args, settings):
    if getattr(args, 'group', None) and args.group not in (*SCREENS, *GROUPS, 'LiveUI'):
        raise ValueError(f'未知 locator group: {args.group}')
    if getattr(args, 'image', None):
        with Image.open(args.image) as source:
            image = np.asarray(source.convert('RGB'))[:, :, ::-1].copy()
        with image_runtime() as runtime:
            inspect_tick(Tick(runtime, image), settings, args.group, args.scene)
        return 0
    # Diagnostic commands keep hit evidence without slowing each tick down.
    with create_app(settings, serial=args.serial, debug_images='hits') as app:
        runtime = app.scheduler.runtime
        tick = Tick(runtime, runtime.screenshot())
        resolution_guard(tick)
        navigator = app.navigator
        current = navigator.detect(tick)
        label = current.name.lower() if current else 'unknown'
        if args.command == 'capture':
            save_capture(tick.image, args.scene or label)
        elif args.command == 'inspect':
            save_capture(tick.image, label)
            inspect_tick(tick, settings, args.group, args.scene)
        else:
            target = next((scene for scene in Scene if args.target in (scene.name, scene.value)), None)
            if target is None:
                raise ValueError(f'未知场景: {args.target}')
            save_capture(tick.image, label)
            if current is None:
                raise RuntimeError('未知场景：已保存截图，不发送输入')
            navigation_step(app, target)
            after = Tick(runtime, runtime.screenshot())
            save_capture(after.image, 'transition')
            time.sleep(1.5)
            after = Tick(runtime, runtime.screenshot())
            detected = navigator.detect(after)
            save_capture(after.image, detected.name.lower() if detected else 'unknown')
            print(f'after={detected.name if detected else "UNKNOWN"}; one step only', flush=True)
    return 0
