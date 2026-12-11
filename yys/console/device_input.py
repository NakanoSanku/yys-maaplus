"""Validated manual gestures in the console's 1280×720 coordinate space."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .models import DeviceConfig

INPUT_WIDTH = 1280
INPUT_HEIGHT = 720
InputPoint = tuple[int, int]


@dataclass(frozen=True)
class TapInput:
    point: InputPoint


@dataclass(frozen=True)
class SwipeInput:
    points: tuple[InputPoint, ...]
    duration_ms: int


DeviceInput = TapInput | SwipeInput
IdleInputFn = Callable[[DeviceConfig, Path, DeviceInput], None]


class DeviceInputConflict(RuntimeError):
    pass


class DeviceInputRateLimited(RuntimeError):
    pass


def _input_point(x: Any, y: Any) -> InputPoint:
    if type(x) is not int or type(y) is not int or not (0 <= x < INPUT_WIDTH and 0 <= y < INPUT_HEIGHT):
        raise ValueError('坐标须为 1280×720 画面内的整数')
    return x, y


def parse_device_input(payload: dict[str, Any]) -> DeviceInput:
    if payload.get('type') == 'tap' and payload.keys() == {'type', 'x', 'y'}:
        return TapInput(_input_point(payload['x'], payload['y']))
    if payload.get('type') == 'swipe' and payload.keys() == {'type', 'points', 'duration_ms'}:
        points, duration = payload['points'], payload['duration_ms']
        if (not isinstance(points, list) or not 2 <= len(points) <= 16
                or any(not isinstance(point, list) or len(point) != 2 for point in points)):
            raise ValueError('滑动轨迹须包含 2 至 16 个坐标点')
        if type(duration) is not int or not 100 <= duration <= 3000:
            raise ValueError('滑动时长须为 100 至 3000 毫秒的整数')
        return SwipeInput(tuple(_input_point(*point) for point in points), duration)
    raise ValueError('输入须提供点击坐标，或滑动轨迹与时长')
