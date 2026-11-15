"""Replay of ordered real screenshots through real MaaFramework recognition.

`ReplayDevice` stands where the device runtime normally is: screenshots come from a list of
PNG frames, recognition is delegated to the offline native runtime (`yys.diagnostics.image_runtime`),
and every input is recorded instead of sent. Nothing here can reach ADB.

A sequence is a list of `Step`s. Each step says how the screen moves on:
  - advance='click'      the next frame appears after a click (optionally only inside `click_in`)
  - advance=('captures', n)  the next frame appears after n screenshots (time passing, e.g. a battle)
  - advance='hold'       the frame stays (last frame)
`forbid` lists rectangles that must never be touched while that frame is on screen.

Fault injection is a transformation of the step list or a device option:
  duplicate_frames(steps, n)  every frame is seen n extra times before it can advance (slow device)
  drop_frame(steps, i)        frame i never appears (missed screenshot / fast transition)
  ReplayDevice(ignored_clicks=k)  the first k advancing clicks have no effect (lost input)
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from PIL import Image
from maaplus.runtime import MatchResult

Rect = tuple[int, int, int, int]


def load_frame(path) -> np.ndarray:
    image = np.asarray(Image.open(path).convert('RGB'))[:, :, ::-1].copy()
    assert image.shape[:2] == (720, 1280), f'{path}: replay needs full 1280x720 frames, got {image.shape}'
    return image


def inside(point, rect: Rect) -> bool:
    x, y, w, h = rect
    return x <= point[0] < x + w and y <= point[1] < y + h


@dataclass(frozen=True)
class Step:
    path: Path | str
    advance: object = 'click'
    click_in: Rect | None = None
    forbid: tuple[Rect, ...] = ()
    min_captures: int = 0  # screenshots that must be taken on this frame before a click can advance it


@dataclass
class Action:
    kind: str
    frame: int
    path: str
    point: tuple[int, int] | None
    area: Rect | None = None
    advanced: bool = False


class ForbiddenInput(AssertionError):
    pass


def duplicate_frames(steps, extra: int):
    """Slow device: each frame must be captured `extra` more times before it reacts to input."""
    return [replace(step, min_captures=step.min_captures + extra) for step in steps]


def drop_frame(steps, index: int):
    return [step for i, step in enumerate(steps) if i != index]


@dataclass
class ReplayDevice:
    native: object                      # yys.diagnostics.image_runtime() result: real recognition only
    steps: list
    clock: list | None = None           # tests' fake_clock; advanced on every screenshot
    seconds_per_capture: float = 0.5
    ignored_clicks: int = 0
    max_captures: int = 400
    index: int = 0
    captures: int = 0
    frame_captures: int = 0
    actions: list = field(default_factory=list)
    _cache: dict = field(default_factory=dict)

    # App.from_runtime looks for these.
    tasker = None
    controller = None

    @property
    def step(self) -> Step:
        return self.steps[self.index]

    @property
    def finished(self) -> bool:
        return self.index == len(self.steps) - 1

    def _image(self, step: Step) -> np.ndarray:
        key = str(step.path)
        if key not in self._cache:
            self._cache[key] = load_frame(step.path)
        return self._cache[key]

    def screenshot(self) -> np.ndarray:
        self.captures += 1
        assert self.captures <= self.max_captures, (
            f'replay did not terminate: stuck on frame {self.index} ({self.step.path}); '
            f'actions={[(a.kind, a.frame, a.point) for a in self.actions[-6:]]}')
        if self.clock is not None:
            self.clock[0] += self.seconds_per_capture
        advance = self.step.advance
        if isinstance(advance, tuple) and advance[0] == 'captures' and self.frame_captures >= advance[1]:
            self._next()
        self.frame_captures += 1
        return self._image(self.step)

    def _next(self) -> None:
        if self.index < len(self.steps) - 1:
            self.index += 1
            self.frame_captures = 0

    def match(self, locator, image, *, label=None):
        result = self.native.match(locator, image, label=label)
        # Same recognition detail, but a click goes to the recorder instead of a controller.
        return MatchResult(result.detail, self.click_area)

    def draw(self, *args, **kwargs):
        return None

    def _input(self, kind: str, point, area=None) -> bool:
        step = self.step
        point = (int(point[0]), int(point[1]))
        action = Action(kind, self.index, str(step.path), point, area)
        self.actions.append(action)
        for rect in step.forbid:
            if inside(point, rect):
                raise ForbiddenInput(f'{kind} at {point} is inside forbidden zone {rect} on {step.path}')
        if step.advance == 'click' and (step.click_in is None or inside(point, step.click_in)):
            if self.frame_captures < step.min_captures + 1:
                return True  # the screen has not reacted yet
            if self.ignored_clicks > 0:
                self.ignored_clicks -= 1
                return True  # lost input
            action.advanced = True
            self._next()
        return True

    def click_area(self, area, resolver=None, duration=None, **kwargs) -> bool:
        x, y, w, h = area
        return self._input('click', (x + w // 2, y + h // 2), tuple(area))

    def click(self, point, *args, **kwargs) -> bool:
        return self._input('click', point)

    def swipe(self, points, *args, **kwargs) -> bool:
        return self._input('swipe', points[0])

    def stop(self) -> None:
        pass

    def close(self) -> None:
        pass


def match_box(native, path, group: str, key: str) -> Rect:
    """Where real recognition finds a locator on a frame: forbidden zones are derived, not typed in."""
    from maaplus import Tick
    from yys.ui import locator
    hit = Tick(native, load_frame(path)).match(locator(group, key))
    assert hit, f'{group}/{key} not found on {path}'
    return tuple(hit.box)


def padded(rect: Rect, margin: int = 12) -> Rect:
    x, y, w, h = rect
    return (x - margin, y - margin, w + 2 * margin, h + 2 * margin)
