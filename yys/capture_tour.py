"""Collect real scene evidence using only reviewed menu and return routes."""

import json
from collections import deque
from copy import copy
from dataclasses import replace
from datetime import datetime
from html import escape
from io import BytesIO
from pathlib import Path
from struct import unpack_from
from time import monotonic, sleep

import numpy as np
from maaplus import ExecutionContext, Tick, point
from PIL import Image

from .atomic_io import atomic_write_bytes
from .navigation import LANTERNS, Scene, navigation_overlays
from .telemetry import CHINA, sample
from .ui import SCREENS, locator, matching_keys
from .viewport import VIEWPORT_BLACK, dark_viewport

TOUR_SCREENS = {
    'courtyard': (Scene.COURTYARD, 'courtyard'),
    'shop': (Scene.SHOP, 'shop_gifts'),
    'roster': (Scene.ROSTER, 'shikigami_list'),
    'soul_inventory': (Scene.SOUL_INVENTORY, 'soul_inventory'),
    'soul_cleanup': (Scene.SOUL_CLEANUP, 'soul_inventory'),
    'guild': (Scene.GUILD, 'guild'),
    'shrine': (Scene.SHRINE, 'shrine'),
    'barrier': (Scene.BARRIER, 'barrier'),
    'town': (Scene.TOWN, 'town'),
    'demon_hub': (Scene.DEMON_HUB, 'demon_encounter'),
    'demon_encounter': (Scene.DEMON_ENCOUNTER, 'demon_encounter'),
    'explore': (Scene.EXPLORE, 'explore'),
    'delegation': (Scene.DELEGATION, 'delegation'),
    'flower': (Scene.FLOWER, 'flower'),
}

_EXPECTED_MARKERS = {
    'courtyard': ('地域鬼王_庭院加成',),
    'explore': ('顶栏突破券图标', '顶栏体力图标', '六道之门入口'),
    'delegation': ('标题',),
    'demon_hub': ('大厅标题', '彼世入口', '现世入口'),
    'demon_encounter': ('标题', '探索', '现世进度', '挑战次数'),
    'guild': ('进入结界',),
    'flower': ('花合战返回',),
    'soul_inventory': ('御魂标题', '库容图标', '库容数值', '装配已选'),
    'soul_cleanup': ('御魂标题', '库容图标', '库容数值', '整理已选'),
    'shop': ('礼包屋',),
}

# Public maps and the guild hall have animated backgrounds and a rolling chat strip.
# Check the independently identified page on both frames and compare its fixed controls.
_STABLE_REGIONS = {
    Scene.COURTYARD: ((738, 21, 53, 23), (917, 20, 53, 26)),
    Scene.EXPLORE: ((12, 13, 106, 49), (472, 8, 553, 49)),
    Scene.DELEGATION: ((23, 16, 271, 49),),
    Scene.TOWN: ((738, 21, 53, 23), (917, 20, 53, 26)),
    Scene.DEMON_HUB: ((9, 12, 316, 48),),
    Scene.DEMON_ENCOUNTER: ((10, 11, 310, 51),),
    Scene.GUILD: ((31, 22, 38, 36),),
    Scene.GUILD_INFO: ((28, 20, 43, 42),),
    Scene.SHRINE: ((26, 16, 43, 40),),
    Scene.BARRIER: ((31, 22, 38, 36),),
    Scene.FLOWER: ((31, 22, 36, 34),),
    Scene.ROSTER: ((18, 18, 161, 47),),
    Scene.SOUL_INVENTORY: ((26, 19, 137, 43), (470, 24, 123, 30)),
    Scene.SOUL_CLEANUP: ((26, 19, 137, 43), (470, 24, 123, 30)),
    Scene.SHOP: ((25, 20, 43, 39),),
}

# A route must positively locate its own control. A hit may anchor an adjacent icon
# when the label itself sits outside the icon's tap area.
_MENU_CONTROLS = {
    (Scene.COURTYARD, Scene.EXPLORE): ('庭院灯笼', LANTERNS),
    (Scene.EXPLORE, Scene.COURTYARD): ('进入突破界面', ('返回庭院',)),
    (Scene.EXPLORE, Scene.DELEGATION): ('delegation', ('探索入口', '探索入口文字')),
    (Scene.DELEGATION, Scene.EXPLORE): ('delegation', ('返回',)),
    (Scene.COURTYARD, Scene.TOWN): ('courtyard', ('樱夜町中招牌',), (712, 277, 42, 44)),
    (Scene.TOWN, Scene.COURTYARD): ('town', ('庭院路标', '庭院路标文字', '町中返回')),
    (Scene.TOWN, Scene.DEMON_HUB): ('demon_encounter', ('町中入口', '旧版町中入口')),
    (Scene.DEMON_HUB, Scene.TOWN): ('demon_encounter', ('返回',)),
    (Scene.DEMON_PROLOGUE, Scene.DEMON_HUB): ('demon_encounter', ('彼世引导继续', '过场跳过')),
    (Scene.DEMON_HUB, Scene.DEMON_ENCOUNTER): ('demon_encounter', ('现世入口',)),
    (Scene.DEMON_UNLOCK_OVERLAY, Scene.DEMON_ENCOUNTER): ('demon_encounter', ('极挑战开启横幅',)),
    (Scene.DEMON_ENCOUNTER, Scene.DEMON_HUB): ('demon_encounter', ('返回',)),
    (Scene.COURTYARD, Scene.GUILD): ('courtyard', ('庭院事务_阴阳寮', '寄养_阴阳寮')),
    (Scene.GUILD, Scene.COURTYARD): ('guild', ('寮庭院返回',)),
    (Scene.GUILD, Scene.GUILD_INFO): ('每周商店', ('寮信息',)),
    (Scene.GUILD_INFO, Scene.GUILD): ('每周商店', ('一键返回',)),
    (Scene.GUILD, Scene.SHRINE): ('guild_activities', ('神社入口',), (878, 623, 45, 47)),
    (Scene.GUILD_INFO, Scene.SHRINE): ('每周商店', ('神社',)),
    (Scene.GUILD, Scene.BARRIER): ('guild_activities', ('结界入口',), (1069, 626, 47, 47)),
    (Scene.BARRIER, Scene.GUILD): ('barrier', ('结界返回',)),
    (Scene.SHRINE, Scene.GUILD): ('shrine', ('神社返回',)),
    (Scene.COURTYARD, Scene.FLOWER): ('courtyard', ('花合战文字',), (776, 622, 41, 39)),
    (Scene.FLOWER, Scene.COURTYARD): ('flower', ('花合战返回',)),
    (Scene.COURTYARD, Scene.ROSTER): ('courtyard', ('式神录入口', '式神录文字')),
    (Scene.ROSTER, Scene.COURTYARD): ('preset', ('式神录返回',)),
    (Scene.ROSTER, Scene.SOUL_INVENTORY): ('soul_inventory', ('式神录御魂轮盘', '整理入口', '御魂清理入口')),
    (Scene.SOUL_INVENTORY, Scene.ROSTER): ('soul_inventory', ('主页返回',)),
    (Scene.SOUL_INVENTORY, Scene.SOUL_CLEANUP): ('soul_inventory', ('整理灯笼',)),
    (Scene.SOUL_CLEANUP, Scene.SOUL_INVENTORY): ('soul_inventory', ('装配灯笼',)),
    (Scene.SOUL_CLEANUP, Scene.ROSTER): ('soul_inventory', ('主页返回',)),
    (Scene.COURTYARD, Scene.SHOP): ('courtyard', ('商店文字',), (661, 622, 44, 39)),
    (Scene.SHOP, Scene.COURTYARD): ('商店购买', ('返回庭院', '返回')),
}
ALLOWED_ROUTES = frozenset(_MENU_CONTROLS)
_COURTYARD_DOCK = frozenset((Scene.GUILD, Scene.FLOWER, Scene.ROSTER, Scene.SHOP))


def _menu_control(group, keys, area=None):
    def advance(tick):
        if key := next(matching_keys(tick, group, keys), None):
            hit = tick.match(locator(group, key))
            if hit:
                sent = tick.click_area(area) if area else hit.click()
                if sent:
                    return True
                raise RuntimeError(f'巡游菜单点击失败（{key}）')
        return False
    return advance


class TourInterrupted(RuntimeError):
    """The current screen requires the player to act."""


def _hard_blocker(tick):
    from .guards import PURCHASE_PROMPTS

    markers = {
        ('bounty_invitation', '悬赏封印'): '悬赏协作邀请',
        ('skin_promotion', 'skin_promotion'): '皮肤推广',
        ('shop_purchase_dialog', '限购弹窗分隔纹'): '购买确认',
        ('account_kicked_dialog', '账号被顶'): '登录中断',
        **{marker: '购买确认' for marker, _ in PURCHASE_PROMPTS},
    }
    return next((label for marker, label in markers.items() if tick.match(locator(*marker))), None)


def _raw_frame(data):
    if len(data) < 12:
        return None
    width, height, pixel_format = unpack_from('<3I', data)
    if (width, height) != (1280, 720) or pixel_format not in (1, 2):
        return None
    offset = len(data) - width * height * 4
    if offset not in (12, 16):
        return None
    pixels = np.frombuffer(data, dtype=np.uint8, offset=offset).reshape((height, width, 4))
    return pixels[:, :, 2::-1].copy()


def scene_keys(value):
    if value == 'all':
        return tuple(TOUR_SCREENS)
    if not isinstance(value, str):
        raise TypeError('巡游场景须用逗号分隔')
    keys = tuple(dict.fromkeys(key.strip() for key in value.split(',')))
    if any(key not in TOUR_SCREENS for key in keys):
        raise ValueError('未知巡游场景，请使用 all 或已登记的场景名')
    return keys


def _whitelisted_routes():
    routes = {}
    for (origin, target), control in _MENU_CONTROLS.items():
        routes.setdefault(origin, {})[target] = _menu_control(*control)
    return routes


def _menu_scanner(navigator, routes):
    """Recognize transit frames using the reviewed route graph. Verify inputs with the full navigator."""
    scenes = set(routes) | {scene for edges in routes.values() for scene in edges}
    scanner = copy(navigator)
    scanner._scenes = {scene: marker for scene, marker in navigator._scenes.items() if scene in scenes}
    scanner._scene_anchors = {scene: navigator._scene_anchors[scene] for scene in scanner._scenes}
    scanner._links = {scene: tuple(edges.items()) for scene, edges in routes.items()}
    scanner._last_scan = None
    return scanner


def next_hop(routes, origin, target):
    seen = {origin}
    candidates = deque((node, node) for node in routes.get(origin, ()))
    while candidates:
        node, first = candidates.popleft()
        if node is target:
            return first
        if node not in seen:
            seen.add(node)
            candidates.extend((neighbor, first) for neighbor in routes.get(node, ()) if neighbor not in seen)
    return None


class CaptureTour:
    def __init__(self, runtime, navigator, *, capture=None, clock=monotonic, delay=sleep, menu_scan=False):
        self.runtime = runtime
        self.navigator = navigator
        self.capture = capture
        self.routes = _whitelisted_routes()
        self.scanner = _menu_scanner(navigator, self.routes) if menu_scan else navigator
        self.context = ExecutionContext(task_name='只读实机巡游')
        self.clock = clock
        self.delay = delay
        self.last_tick = None
        self.last_scene = None
        self.observed = {}
        self.unverified = {}
        self.targets = set()
        self.waiting_after_input = None
        self.input_origin = None
        self.pressed = set()

    def _frame(self):
        image = self.capture() if self.capture else self.runtime.screenshot()
        if getattr(image, 'shape', ()) != (720, 1280, 3):
            raise ValueError('实机巡游需要 1280×720 的游戏画面')
        self.runtime.observe_frame(image, self.context.task_name)
        return Tick(self.runtime, image, self.context)

    def _advance(self, tick, origin, target):
        if target in self.pressed:
            return
        if origin is Scene.COURTYARD and target in _COURTYARD_DOCK:
            if (not tick.match(locator('courtyard', '式神录入口'))
                    and not tick.match(locator('courtyard', '式神录文字'))
                    and (fold := tick.match(locator('courtyard', '收起的庭院卷轴')))):
                if 'dock' not in self.pressed:
                    self.pressed.add('dock')
                    if not fold.click():
                        raise RuntimeError('庭院卷轴点击失败')
                return
        if self.routes[origin][target](tick):
            self.pressed.add(target)
            self.waiting_after_input = origin

    def visit(self, destination, deadline):
        from .frame_stability import frames_are_stable
        previous, previous_scene = None, None
        self.last_tick, self.last_scene = None, None
        self.waiting_after_input = None
        pending = None
        edge_since = self.clock()
        while self.clock() < deadline:
            tick = self._frame()
            if blocker := _hard_blocker(tick):
                raise TourInterrupted(f'{blocker}挡住巡游，请先在游戏中处理')
            detected = self.scanner.detect(tick)
            if dark_viewport(tick.image):
                if previous is not None and dark_viewport(previous.image) and detected in (
                        Scene.COURTYARD, Scene.TOWN, Scene.BARRIER):
                    raise RuntimeError(VIEWPORT_BLACK)
            elif (detected is not None and previous is not None and previous_scene is detected
                  and frames_are_stable(previous.image, tick.image, regions=_STABLE_REGIONS.get(detected, ()))):
                verified = self.navigator.detect(tick) is detected
                if self.waiting_after_input is detected:
                    # A loading transition can leave the previous controls visible briefly.
                    # A repeat could activate a different control on the arriving page.
                    self.delay(.10)
                    previous, previous_scene = tick, detected
                    continue
                if verified and self.input_origin is not detected:
                    self.input_origin = detected
                    self.pressed.clear()
                    self.waiting_after_input = None
                if detected in self.targets and detected not in self.observed and verified:
                    self.observed[detected] = tick
                elif detected is destination and not verified:
                    self.unverified[detected] = tick
                if detected is destination and verified:
                    self.last_tick, self.last_scene = tick, detected
                    return tick
                if detected in self.routes:
                    upcoming = next_hop(self.routes, detected, destination)
                    if upcoming is None:
                        raise RuntimeError('没有通往目标的只读白名单路线')
                    edge = detected, upcoming
                    if edge != pending:
                        pending, edge_since = edge, self.clock()
                    if self.clock() - edge_since > 6:
                        raise TimeoutError(f'{detected.value}到{upcoming.value}没有通过识别复核')
                    if self.waiting_after_input is None and verified and not any(navigation_overlays(tick)):
                        self._advance(tick, detected, upcoming)
            previous, previous_scene = tick, detected
            self.delay(.10)
        observed = previous_scene.value if previous_scene is not None else '未知界面'
        raise TimeoutError(f'等待{destination.value}画面落稳超时（最后识别为{observed}）')

    def inspect(self, key, tick, output):
        started = self.clock()
        expected, group = TOUR_SCREENS[key]
        self.runtime.tasker.clear_cache()
        self.runtime.observe_frame(tick.image, self.context.task_name)
        detected = self.navigator.detect(tick)
        markers = {name: bool(tick.match(mark)) for name, mark in SCREENS[group].LOCATORS.items()}
        collisions = [scene.name for scene in self.navigator._scenes if scene is not expected
                      and self.navigator._has_scene_marker(scene, tick)]
        wallet = sample(tick)
        native_ms = round((self.clock() - started) * 1000, 2)
        filename = key + '.png'
        Image.fromarray(tick.image[:, :, ::-1]).save(output / filename)
        return {'key': key, 'scene': expected.value, 'detected': detected.name if detected else None,
                'status': 'captured' if detected is expected else 'mismatch', 'image': filename,
                'hits': [name for name, hit in markers.items() if hit], 'collisions': collisions,
                'misses': [name for name in _EXPECTED_MARKERS.get(key, ()) if not markers[name]],
                'unmatched': [name for name, hit in markers.items() if not hit],
                'wallet': wallet, 'native_ms': native_ms}

    def run(self, keys, output, *, timeout=90):
        start = self.clock()
        observations = []
        self.targets = {TOUR_SCREENS[key][0] for key in keys}
        self.observed.clear()
        self.unverified.clear()
        interrupted = None
        # Reserve time for the return edges, even if a menu was blocked.
        end = start + timeout - 1
        for key in keys:
            scene, _ = TOUR_SCREENS[key]
            if interrupted:
                observations.append({'key': key, 'scene': scene.value, 'status': 'blocked', 'reason': interrupted})
                continue
            if scene is Scene.DEMON_ENCOUNTER and not 17 <= datetime.now(CHINA).hour < 23:
                observations.append({'key': key, 'scene': scene.value, 'status': 'closed', 'reason': '开放时段 17:00–23:00'})
                continue
            try:
                stop = min(end - 9, self.clock() + 13)
                observations.append((key, self.observed.get(scene) or self.visit(scene, stop)))
            except TourInterrupted as error:
                interrupted = str(error)
                observations.append({'key': key, 'scene': scene.value, 'status': 'blocked', 'reason': interrupted})
            except (RuntimeError, TimeoutError, ValueError) as error:
                observations.append({'key': key, 'scene': scene.value, 'status': 'blocked', 'reason': str(error)})
        returned = False
        if not interrupted:
            try:
                self.visit(Scene.COURTYARD, end)
                returned = True
            except (RuntimeError, TimeoutError, ValueError):
                pass
        duration = round(self.clock() - start, 2)
        reviewed = {**self.unverified, **self.observed}
        observations = [(row['key'], reviewed[TOUR_SCREENS[row['key']][0]])
                        if isinstance(row, dict) and row['status'] == 'blocked'
                        and TOUR_SCREENS[row['key']][0] in reviewed else row for row in observations]
        rows = [row if isinstance(row, dict) else self.inspect(*row, output) for row in observations]
        return {'schema': 1, 'scenes': rows, 'returned_to_courtyard': returned,
                'duration_seconds': duration, 'inspection_seconds': round(self.clock() - start - duration, 2)}


def write_report(output, report):
    atomic_write_bytes(output / 'tour-report.json', (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode())
    statuses = {'captured': '已采集', 'mismatch': '识别不符', 'blocked': '未采集', 'closed': '时段未开放'}
    rows = []
    for row in report['scenes']:
        picture = f'<a href="{escape(row["image"], quote=True)}">实拍</a>' if 'image' in row else ''
        rows.append(f'<tr class="{escape(row["status"], quote=True)}">' + ''.join(f'<td>{escape(str(value))}</td>' for value in (
            row['scene'], statuses.get(row['status'], row['status']),
            row.get('detected', row.get('reason', '')), row.get('native_ms', ''),
            '、'.join(row.get('hits', ())), '、'.join(row.get('misses', ())), '、'.join(row.get('collisions', ())),
            '、'.join(f'{name} {value[0]:,}' for name, value in row.get('wallet', {}).items()),
        )) + f'<td>{picture}</td></tr>')
    captured = sum(row['status'] == 'captured' for row in report['scenes'])
    returned = '已回到庭院' if report['returned_to_courtyard'] else '等待确认当前位置'
    summary = f'已采集 {captured}/{len(rows)} 个界面 · 导航 {report["duration_seconds"]:.2f} 秒 · {returned}'
    html = ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>实机巡游报告</title>'
            '<style>:root{color-scheme:light dark}body{font:16px system-ui;margin:2rem}'
            'table{border-collapse:collapse;width:100%}td,th{padding:.6rem;border:1px solid #aaa;'
            'text-align:left;vertical-align:top}th,td:nth-child(-n+2){white-space:nowrap}'
            '.captured td:nth-child(2){background:#d7efdc;color:#163827}'
            '.blocked td:nth-child(2),.mismatch td:nth-child(2){background:#ffe1d1;color:#5c2514}</style>'
            '<h1>实机巡游报告</h1><p>' + escape(summary) + '</p>'
            '<table><tr><th>场景</th><th>状态</th><th>识别结果</th><th>毫秒</th>'
            '<th>命中</th><th>预期控件漏检</th><th>场景碰撞</th><th>顶栏资源</th><th>图片</th></tr>' + ''.join(rows) + '</table></html>')
    atomic_write_bytes(output / 'tour-report.html', html.encode())


def capture_tour(settings, *, serial, scenes, out, workspace=None):
    from .adb import adb_result
    from .bootstrap import create_app, foreground_package
    from .login_channels import package_channel
    if not isinstance(serial, str) or not serial.strip():
        raise ValueError('请为只读巡游指定 ADB 设备')
    keys = scene_keys(scenes)
    output = Path(out).resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('请指定空目录保存新巡游报告')
    settings = replace(settings, device=replace(settings.device, serial=serial, auto_start_emulator=False,
                                                 auto_repair_display=False),
                       guards=replace(settings.guards, auto_login=False, close_buffs_on_abort=False))
    with create_app(settings, serial=serial, debug_images='on_failure', workspace_dir=workspace) as connected:
        if connected is None:
            raise RuntimeError('未连接到巡游设备')
        # Do not start the scheduler. Its normal guards may perform non-tour actions.
        runtime = connected.scheduler.runtime
        runtime.interaction = replace(runtime.interaction, click=replace(runtime.interaction.click,
                                      resolver=point.center, duration=50, pre_delay=0, post_delay=0))
        adb_path, address = runtime.controller.transport
        package = foreground_package(address, adb_path)
        if package_channel(package) == 'auto' or (settings.device.package and package != settings.device.package):
            raise RuntimeError('请先将目标阴阳师客户端打开在前台')
        use_raw = True

        def read_frame():
            # This lease already owns the device. Capture directly through ADB to avoid
            # waiting for MuMu's native high-speed backend to retry an expired connection.
            nonlocal use_raw
            command = [adb_path, '-s', address, 'exec-out', 'screencap']
            image = None
            if use_raw:
                image = _raw_frame(adb_result(command, timeout=3, action='实机巡游截图', binary=True))
                use_raw = image is not None
            if image is None:
                png = adb_result([*command, '-p'], timeout=3, action='实机巡游截图', binary=True)
                with Image.open(BytesIO(png)) as source:
                    if source.format != 'PNG' or source.size != (1280, 720):
                        raise ValueError('实机巡游需要完整的 1280×720 PNG')
                    image = np.asarray(source.convert('RGB'))[:, :, ::-1].copy()
            if not runtime.tasker.clear_cache():
                raise RuntimeError('清理巡游识别历史失败')
            image.setflags(write=False)
            return image

        output.mkdir(parents=True, exist_ok=True)
        report = CaptureTour(runtime, connected.navigator, capture=read_frame, menu_scan=True).run(keys, output)
    write_report(output, report)
    return report
