"""Screenshot of an idle device for the console preview.

While a task runs, the worker reuses that task's controller between ticks. With no task there is
no controller, so the preview takes one ADB screencap under the device lease (the caller holds
it), which keeps it from overlapping a CLI run or another alias of the same emulator.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .models import DeviceConfig
from .paths import validate_adb_path

PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
CAPTURE_TIMEOUT_SECONDS = 15


def adb_idle_capture(device: DeviceConfig, workspace_dir: Path, *, runner=subprocess.run) -> bytes:
    if not device.serial:
        raise RuntimeError('设备没有配置 ADB 地址')
    adb = validate_adb_path(device.adb_path or 'adb', workspace_dir)
    try:
        result = runner([adb, '-s', device.serial, 'exec-out', 'screencap', '-p'],
                        capture_output=True, timeout=CAPTURE_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError('ADB 截图超时') from error
    except OSError as error:
        raise RuntimeError(f'无法运行 adb：{error}') from error
    if result.returncode != 0:
        message = (result.stderr or b'').decode('utf-8', 'replace').strip()
        raise RuntimeError(f'ADB 截图失败：{message or result.returncode}')
    png = bytes(result.stdout or b'')
    if not png.startswith(PNG_SIGNATURE):
        raise RuntimeError('ADB 截图返回的不是 PNG 数据')
    return png
