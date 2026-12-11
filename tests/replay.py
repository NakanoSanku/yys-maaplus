"""Replay fixtures, including test-only helpers for deriving forbidden input regions."""
from yys.replay_device import (
    Action, ForbiddenInput, Rect, ReplayDevice, Step, drop_frame, duplicate_frames, inside, load_frame,
)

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
