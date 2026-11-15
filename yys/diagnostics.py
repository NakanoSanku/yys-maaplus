"""Read-only native recognition and deliberately single-step navigation."""
from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image
from maa.controller import CustomController
from maa.tasker import Tasker
from maa.toolkit import Toolkit
from maaplus import DONE, GuardResult, Runtime, Tick

from .bootstrap import ROOT, create_app, load_resource, resolution_guard
from .navigation import Scene, create_navigator
from .ui import GROUPS, locator
from .ui.live import LiveUI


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


@contextmanager
def image_runtime():
    Toolkit.init_option(str(ROOT / '.maaplus/native-inspect'), {'save_on_error': True})
    controller = ImageController()
    if not controller.post_connection().wait().succeeded:
        raise RuntimeError('Memory controller connection failed')
    resource = load_resource()
    tasker = Tasker()
    if not tasker.bind(resource, controller):
        raise RuntimeError('Memory resource binding failed')
    runtime = Runtime(tasker=tasker, controller=controller, resource=resource)
    try:
        yield runtime
    finally:
        runtime.stop()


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
    groups = {name: module.LOCATORS for name, module in GROUPS.items()}
    groups['LiveUI'] = LiveUI.locators()
    if group:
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


def validate_live_settings(settings, spec, times):
    if settings.device.serial != '127.0.0.1:16384':
        raise ValueError('--live-check requires the authorized 127.0.0.1:16384 address')
    if times is None or not 1 <= times <= 3:
        raise ValueError('--live-check 必须显式指定 --times 1..3')
    guards = settings.guards
    from .tasks import ACTIVITY_KEYS
    if spec.key in ACTIVITY_KEYS:
        config = getattr(settings, spec.key)
        sensitive = {'liudao_jue': ('shop_buy', 'summon_shop', 'double_chest'),
                     'ultra': ('auto_summon', 'preset_enabled'),
                     'lbs': ('create_room', 'preset_enabled')}.get(spec.key, ('preset_enabled',))
        for key in sensitive:
            if getattr(config, key, False) and f'{spec.key}.{key}' not in settings.explicit_keys:
                raise ValueError(f'--live-check requires explicit [{spec.key}].{key}=true for this action')
        if spec.key in ('golden', 'event_phase2') and f'{spec.key}.enabled' not in settings.explicit_keys:
            raise ValueError(f'--live-check requires explicit [{spec.key}].enabled=true')
    if guards.invitations != 'refuse' or guards.auto_login or guards.auto_confirm_kicked or guards.restart_on_disconnect:
        raise ValueError('--live-check 要求 refuse 邀请，关闭登录/重启/被顶恢复')
    if any(getattr(settings, task).buffs for task in ('solo', 'sougenbi', 'spirit', 'awakening')):
        raise ValueError('--live-check 要求所有 buffs=[]')
    # auto 复现旧版默认保级（会故意输），实机需显式写在配置里；手动 keep/drop 仍禁止。
    if settings.personal.strategy not in ('off', 'auto') or settings.exploration.fodder != 'off':
        raise ValueError('--live-check forbids manual keep/drop strategies and fodder replacement')
    if spec.key == 'guild' and times > 2:
        raise ValueError('--live-check guild is limited to two attacks')
    if spec.key == 'exploration' and times != 1:
        raise ValueError('--live-check exploration is limited to one chapter / three battles')
    if not settings.shop.read_only or not settings.weekly_shop.read_only or not settings.foster.read_only:
        raise ValueError('--live-check requires read-only shops and foster')
    if spec.key == 'bounty' and (times > 2 or not settings.bounty.owned_only):
        raise ValueError('--live-check bounty requires owned-only and at most two battles')
    if spec.key == 'daily' and (settings.daily.bounty or settings.daily.exploration or settings.daily.digui):
        raise ValueError('--live-check daily excludes combat; run bounded battles separately')
    if spec.key in ('team', 'digui', 'secret', 'qiling', 'hero_experience', 'hero_skill'):
        config = getattr(settings, spec.key)
        if config.buffs:
            raise ValueError('--live-check requires buffs=[]')
        sensitive = ['preset_enabled']
        if spec.key == 'team':
            sensitive += ['create_room', 'invite_friends', 'accept_invites']
            if config.role == 'leader':
                sensitive.append('auto_invite')
        if spec.key == 'qiling':
            sensitive += ['auto_summon', 'intermediate_compass']
            if config.mode == 'leader':
                sensitive += ['create_room', 'invite_friends', 'auto_invite']
            if config.mode == 'member':
                sensitive += ['accept_invites']
        if spec.key == 'hero_skill':
            sensitive += ['upgrade_skill']
        if spec.key == 'hero_experience':
            sensitive += ['suppress_boost_reminder']
        for key in sensitive:
            if getattr(config, key) and f'{spec.key}.{key}' not in settings.explicit_keys:
                raise ValueError(f'--live-check requires explicit [{spec.key}].{key}=true for this action')
    if spec.key == 'scroll' and times != 1:
        raise ValueError('--live-check scroll is limited to one round (3 exploration, 1 personal, 1 guild attacks)')
    raid_keys = ('personal', 'guild') if spec.key == 'scroll' else (spec.key,)
    for key in raid_keys:
        if key in ('personal', 'guild') and getattr(settings, key).preset_enabled and f'{key}.preset_enabled' not in settings.explicit_keys:
            raise ValueError(f'--live-check requires explicit [{key}].preset_enabled=true')


def install_live_observer(app, spec):
    """Save each lifecycle phase before guards/actions, and fail closed on recovery/popups."""
    from .ui import locator
    from .steps.settlement import expand

    previous = [None]
    captured_results = set()

    def observe(tick):
        active_spec = spec
        if spec.key in ('daily', 'scroll'):
            from .tasks import find_task
            try:
                active_spec = find_task(tick.context.task_name)
            except ValueError:
                pass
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
    def overlay_guard(tick):
        # Round 3: the agency summary and connecting overlay left background
        # scene markers visible. Diagnostic navigation must not act behind them.
        blocked = (('庭院事务', '领取成功界面'), ('一键每日', '获得奖励'),
                   ('监听游戏异常', '正在连接'), ('监听游戏异常', '过场插画'))
        if any(tick.match(locator(group, key)) for group, key in blocked):
            raise RuntimeError('Diagnostic navigation blocked by overlay; no graph input')
        return GuardResult.IGNORE

    def step(tick):
        current = app.navigator.detect(tick)
        if current is None:
            raise RuntimeError('Unknown scene; no graph input')
        state = app.navigator.ensure(target, tick)
        print(f'before={current.name} target={target.name} state={state.name}', flush=True)
        return DONE

    app.guard('diagnostic overlay stop', overlay_guard, priority=3000, cadence=0)
    app.task('diagnostic graph step', step, timeout=5000).submit()
    app.run(interval=0, raise_on_failure=True)


def diagnostic_command(args, settings):
    if getattr(args, 'group', None) and args.group not in (*GROUPS, 'LiveUI'):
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
