"""Read-only installation and optional device checks."""
from hashlib import sha256
from importlib import import_module
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import re
from shutil import disk_usage, which
import subprocess
import sys

from .adb import serial_key
from .settings import load
from .ui import SCREENS
from .ui.audit import audit_assets


def _adb_read(adb, *args):
    from .adb import run_command
    result = run_command([adb, *args], capture_output=True, text=True, encoding='utf-8',
                         errors='replace', timeout=10, check=True)
    return result.stdout.strip()


def _device_adb(matching, configured, requested, serials):
    from .console.discovery import parse_adb_devices_output
    from .emulators import installed_adbs

    def paths():
        yield from (str(device.adb_path) for device in matching if device.adb_path)
        if path := which(configured):
            yield path
        if configured != 'adb' and (path := which('adb')):
            yield path
        yield from map(str, installed_adbs())

    tried, addresses = set(), set()
    listed = False
    last_error = None
    for adb in paths():
        if adb in tried:
            continue
        tried.add(adb)
        try:
            connected = {row.address for row in parse_adb_devices_output(_adb_read(adb, 'devices', '-l'))}
        except (OSError, subprocess.SubprocessError) as error:
            last_error = error
            continue
        listed = True
        if requested in connected:
            return adb, requested
        if requested:
            aliases = [address for address in connected if serial_key(address) in serials]
            if len(aliases) == 1:
                return adb, aliases[0]
        if not requested and len(connected) == 1:
            return adb, connected.pop()
        addresses.update(connected)
        if not requested and addresses:
            break
    if not tried:
        raise ValueError('未找到 adb，请安装 platform-tools 或检查模拟器内置 adb.exe')
    if not listed and last_error:
        raise last_error
    raise ValueError(f'请指定已连接设备，当前 {sorted(addresses)}')


def _screen_orientation(read):
    from .adb import default_window_display, window_display_rotation
    try:
        value = re.search(r'SurfaceOrientation:\s*[0-3]\b', read('dumpsys', 'input'))
    except subprocess.CalledProcessError:
        value = None
    if value:
        return value.group()
    value = window_display_rotation(default_window_display(read('dumpsys', 'window', 'displays')))
    return value.group() if value else ''


def _print_rendering_history(workspace, *, serials=None, vendor='', engine=None):
    from .health_monitor import rendering_health
    from .paths import within_project

    try:
        inventory = within_project(workspace / '.maaplus/console/devices.json', workspace)
        if not inventory.is_file() or inventory.stat().st_size > 2 * 1024**2:
            return
        rows = json.loads(inventory.read_text('utf-8-sig')).get('devices', [])
    except (AttributeError, OSError, ValueError):
        print('[警告] 无法读取渲染体检的设备清单')
        return
    warnings = '\x1b[33m[警告]\x1b[0m' if sys.stdout.isatty() else '[警告]'
    for row in rows if isinstance(rows, list) else ():
        if (not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id']
                or serials is not None and serial_key(row.get('serial')) not in serials):
            continue
        report = rendering_health(workspace, row['id'], vendor=vendor, engine=engine)
        if not report['available']:
            continue
        name = row.get('name') or row['id']
        rate = report['recovery_rate']
        recovery = f'，已确认恢复 {report["recovered_7d"]} 次（{rate:.0%}）' if rate is not None else ''
        print(f'[通过] 渲染历史 · {name} · 近 7 天 3D 黑屏 {report["blackouts_7d"]} 次，'
              f'冻屏 {report["frozen_runs_7d"]} 次{recovery}')
        if report['warning']:
            print(f'{warnings} 渲染稳定性 · {name} · 近 24 小时黑屏或冻屏 {report["incidents_24h"]} 次。'
                  f'{report["suggestion"]}')


def _print_roster_audits(workspace, config, settings, *, serials=None):
    from .roster_audit import doctor_audits

    failed = False
    reported = set()
    try:
        for audit in doctor_audits(config, settings, workspace=workspace, serials=serials):
            for row in audit['rows']:
                for issue in row['issues']:
                    level = '失败' if issue['level'] == 'error' else '警告'
                    line = (f'[{level}] 队伍预设 · {audit["device_name"]} · {row["source"]} · '
                            f'{row["task"]} · {row["reference"]} · {issue["message"]}')
                    if line not in reported:
                        reported.add(line)
                        print(line)
            failed |= audit['errors'] > 0
    except (OSError, ValueError, TypeError) as exc:
        print(f'[警告] 无法读取队伍预设快照 · {exc}')
    return failed


def doctor(device=None, config=None, *, workspace=None):
    from .bootstrap import RESOURCE
    report = audit_assets(RESOURCE)
    failed = bool(report.errors)
    print('离线诊断' if device is None else '只读设备诊断')
    for package in ('yys-maaplus', 'maaplus', 'maafw', 'numpy', 'pillow'):
        try:
            print(f'[通过] {package} {version(package)}')
        except PackageNotFoundError:
            print(f'[失败] 缺少安装元数据 {package}')
            failed = True
    try:
        crypto_version = version('cryptography')
        import_module('cryptography.hazmat.primitives.asymmetric.ed25519')
        print(f'[通过] cryptography {crypto_version}')
    except ImportError:
        print('[警告] cryptography 不可用，签名资源包及加密备份需要运行 uv sync 安装或修复依赖')
    print(f'UI screens={len(SCREENS)} locators={report.locators} missing_images={len(report.missing)}')
    for reason in report.errors:
        print(f'[失败] {reason}')
    for kind, findings in report.warnings.items():
        if findings:
            print(f'[警告] {kind} {len(findings)}')
    settings = None
    try:
        settings = load(config)
        print(f'[通过] 配置 {config or "config.toml"}')
    except (OSError, ValueError) as exc:
        print(f'[失败] 配置 {exc}')
        failed = True
    if workspace is None:
        base = Path(config).resolve().parent if config else Path.cwd()
        workspace = next((path for path in (base, *base.parents)
                          if (path / '.maaplus/console/devices.json').is_file()), base)
    workspace = Path(workspace).resolve()
    state = workspace / '.maaplus'
    try:
        free = disk_usage(state if state.exists() else workspace).free
        print(f'[{"通过" if free > 0 else "失败"}] {state} 所在磁盘剩余 {free / 2**30:.1f} GiB')
        failed |= free <= 0
    except OSError as error:
        print(f'[失败] 无法读取磁盘空间 {error}')
        failed = True
    model_dir = RESOURCE / 'model/ocr'
    try:
        for name, record in json.loads((model_dir / 'source.json').read_text('utf-8'))['files'].items():
            data = (model_dir / name).read_bytes()
            if name.endswith('.txt'):
                data = data.replace(b'\r\n', b'\n')
            valid = sha256(data).hexdigest() == record['sha256']
            print(f'[{"通过" if valid else "失败"}] OCR SHA-256 {name}')
            failed |= not valid
    except (KeyError, ValueError, OSError) as exc:
        print(f'[失败] OCR 校验清单 {exc}')
        failed = True
    if device is None:
        failed |= _print_roster_audits(workspace, config, settings)
        _print_rendering_history(workspace)
        return int(failed)

    from maa.define import MaaAdbScreencapMethodEnum
    from maa.toolkit import Toolkit
    from .console.discovery import _find_mumu_manager
    from .emulators import match_address

    requested = device or (settings.device.serial if settings else '')
    match = match_address(serial_key(requested), include_stopped=True) if requested else None
    serials = {serial_key(requested)} if requested else set()
    if match:
        serials.update(map(serial_key, match[1].addresses()))
    try:
        try:
            devices = Toolkit.find_adb_devices()
        except (OSError, RuntimeError, ValueError) as error:
            print(f'[警告] MaaFW 发现模拟器失败 {error}')
            devices = []
        manager = _find_mumu_manager()
        matching = [d for d in devices if not requested or serial_key(d.address) in serials]
        names = ', '.join(sorted({d.name for d in matching if d.name}))
        print(f'[{"通过" if names or manager else "警告"}] 模拟器 {names or manager or "未发现"}')
        adb, requested = _device_adb(matching, settings.device.adb_path if settings else 'adb', requested, serials)

        def read(*args):
            return _adb_read(adb, '-s', requested, 'shell', *args)

        print(f'[通过] ADB {adb} {requested}')
        for label, command in (('分辨率', ('wm', 'size')), ('DPI', ('wm', 'density'))):
            output = read(*command)
            print(f'[{"通过" if output else "警告"}] {label} {output or "未报告"}')
        orientation = _screen_orientation(read)
        print(f'[{"通过" if orientation else "警告"}] 屏幕方向 {orientation or "未报告"}')
        extras = any(serial_key(d.address) in (serials or {serial_key(requested)})
                     and d.screencap_methods & MaaAdbScreencapMethodEnum.EmulatorExtras
                     for d in matching)
        print(f'[{"通过" if extras else "警告"}] EmulatorExtras {"可用" if extras else "未报告支持"}')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f'[失败] 设备 {exc}')
        failed = True
    if requested:
        serials.add(serial_key(requested))
        match = match or match_address(serial_key(requested), include_stopped=True)
        vendor, engine = '', None
        if match:
            adapter, instance = match
            serials.update(map(serial_key, instance.addresses()))
            vendor = adapter.vendor
            try:
                graphics = adapter.graphics(instance.index)
            except (OSError, ValueError, RuntimeError) as error:
                print(f'[警告] 无法读取模拟器图形配置 · {instance.name} · {error}')
            else:
                engine = graphics['engine']
                fps, memory = graphics['fps_limit'], graphics['memory_mib']
                fields = [engine or '渲染后端未报告', f'帧率上限 {fps} FPS' if fps else '帧率上限未报告',
                          f'分配内存 {memory} MiB' if memory else '分配内存未报告']
                print(f'[{"通过" if all(graphics.values()) else "警告"}] 模拟器图形 · {instance.name} · ' + ' · '.join(fields))
        failed |= _print_roster_audits(workspace, config, settings, serials=serials)
        _print_rendering_history(workspace, serials=serials, vendor=vendor, engine=engine)
    return int(failed)
