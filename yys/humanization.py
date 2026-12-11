"""Seeded human-like input: bounded Gaussian taps, Fitts timing, tremor swipes and fatigue rhythm.

``off`` keeps the plain interaction defaults and allocates nothing here. Every sampled point stays
inside the same inner safe box the default resolver uses, and fatigue pauses happen only at queue
boundaries, never inside a battle wait.
"""
from __future__ import annotations

import hashlib
import math
import random
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta

LEVELS = ('off', 'subtle', 'standard')
SAFE_PADDING = .15  # same inner 70% box as the default random resolver
SCREEN = (1280, 720)
SESSION_IDLE_RESET_S = 15 * 60


@dataclass(frozen=True)
class Profile:
    sigma: float          # standard deviation as a fraction of the safe box size
    drift: float          # session-level aim offset as a fraction of the safe box size
    fitts_a: int          # Fitts intercept (ms)
    fitts_b: int          # Fitts slope (ms per bit)
    tremor_px: float      # peak swipe tremor amplitude
    rhythm: float         # extra action-interval stretch at full fatigue
    pause_chance: float   # chance of a natural pause at a queue boundary once fatigued


PROFILES = {
    'subtle': Profile(sigma=.22, drift=.05, fitts_a=30, fitts_b=25, tremor_px=.8, rhythm=.15, pause_chance=.10),
    'standard': Profile(sigma=.18, drift=.09, fitts_a=50, fitts_b=45, tremor_px=1.6, rhythm=.30, pause_chance=.20),
}


def safe_box(rect):
    x, y, width, height = rect
    if width <= 0 or height <= 0:
        raise ValueError('area must have positive width and height')
    pad_x, pad_y = int(width * SAFE_PADDING), int(height * SAFE_PADDING)
    return x + pad_x, y + pad_y, x + width - 1 - pad_x, y + height - 1 - pad_y


class _Session:
    __slots__ = ('started', 'last')

    def __init__(self, now):
        self.started = self.last = now


_sessions: dict[str, _Session] = {}
_sessions_lock = threading.Lock()


def session_elapsed(key, clock=time.monotonic):
    """Seconds of continuous activity for ``key``; an idle gap of 15 minutes starts a new session."""
    now = clock()
    with _sessions_lock:
        session = _sessions.get(key)
        if session is None or now - session.last > SESSION_IDLE_RESET_S:
            session = _sessions[key] = _Session(now)
        session.last = now
        return now - session.started


class Humanizer:
    def __init__(self, level, *, seed=0, session_key='', fatigue_after_minutes=90, clock=time.monotonic):
        if level not in PROFILES:
            raise ValueError(f'humanization level must be one of {LEVELS[1:]}')
        self.profile = PROFILES[level]
        # Input timing, not security: a seedable PRNG is what makes runs reproducible.
        self.rng = random.Random(seed) if seed else random.Random()  # noqa: S311
        self.session_key = session_key
        self.fatigue_after_s = fatigue_after_minutes * 60
        self.clock = clock
        self.drift = (self.rng.uniform(-1, 1) * self.profile.drift, self.rng.uniform(-1, 1) * self.profile.drift)
        self.last_point = None
        self.pending_move_ms = None

    # ── taps ────────────────────────────────────────────────
    def resolve(self, rect):
        """Truncated 2D Gaussian inside the safe box, centred on a small per-session drift."""
        left, top, right, bottom = safe_box(rect)
        width, height = right - left + 1, bottom - top + 1
        mean_x = left + (width - 1) * (.5 + self.drift[0])
        mean_y = top + (height - 1) * (.5 + self.drift[1])
        for _ in range(32):
            px = round(self.rng.gauss(mean_x, max(.5, width * self.profile.sigma)))
            py = round(self.rng.gauss(mean_y, max(.5, height * self.profile.sigma)))
            if left <= px <= right and top <= py <= bottom:
                break
        else:
            px, py = min(right, max(left, round(mean_x))), min(bottom, max(top, round(mean_y)))
        self.pending_move_ms = self.fitts_ms((px, py), min(width, height))
        self.last_point = (px, py)
        return px, py

    resolve.__name__ = 'humanized_gaussian'

    def fitts_ms(self, target, width):
        if self.last_point is None:
            return self.profile.fitts_a
        distance = math.dist(self.last_point, target)
        return round(self.profile.fitts_a + self.profile.fitts_b * math.log2(distance / max(1, width) + 1))

    def click_pre_delay(self):
        move = self.pending_move_ms
        self.pending_move_ms = None
        base = self.rng.randint(40, 80)
        return base + (move if move is not None else self.rng.randint(10, 30))

    def click_duration(self):
        return min(110, max(40, round(self.rng.gauss(68, 12))))

    def click_post_delay(self):
        return self.rng.randint(200, 400)

    # ── swipes ──────────────────────────────────────────────
    def swipe_duration(self, points):
        """Fitts-scaled swipe time from the path length, bounded to the default 400..900 ms band."""
        length = sum(math.dist(a, b) for a, b in zip(points, points[1:], strict=False))
        bits = math.log2(length / 40 + 1)
        return min(900, max(400, round(320 + self.profile.fitts_b * 2.2 * bits + self.rng.uniform(-30, 30))))

    def interpolate(self, points, samples=40):
        from .bootstrap import human_path
        path = human_path(self.rng, samples)(points)
        amplitude = self.profile.tremor_px
        if amplitude <= 0 or len(path) < 3:
            return path
        phase, wobble = self.rng.uniform(0, math.tau), self.rng.uniform(2.5, 4.5)
        result = [path[0]]
        last = len(path) - 1
        for index in range(1, last):
            # A slow sine tremor that fades to zero at both ends keeps the path smooth and the endpoints exact.
            progress = index / last
            envelope = math.sin(math.pi * progress)
            offset = amplitude * envelope * math.sin(phase + wobble * math.tau * progress)
            x, y = path[index]
            result.append((min(SCREEN[0] - 1, max(0, round(x + offset))),
                           min(SCREEN[1] - 1, max(0, round(y - offset)))))
        result.append(path[-1])
        return tuple(result)

    # ── fatigue ─────────────────────────────────────────────
    def fatigue(self):
        """0 until ``fatigue_after_minutes`` of continuous running, rising to 1 over the same span again."""
        if not self.session_key or self.fatigue_after_s <= 0:
            return 0.0
        elapsed = session_elapsed(self.session_key, self.clock)
        return min(1.0, max(0.0, (elapsed - self.fatigue_after_s) / self.fatigue_after_s))

    def action_interval(self):
        base = self.rng.randint(60, 120)
        return round(base * (1 + self.profile.rhythm * self.fatigue() * abs(self.rng.gauss(0, 1))))

    def boundary_pause_s(self):
        """An occasional 3–12 s break, only between queue items and only once fatigued."""
        fatigue = self.fatigue()
        if fatigue <= 0 or self.rng.random() >= self.profile.pause_chance * fatigue:
            return 0
        return self.rng.randint(3, 12)


def create_humanizer(settings, session_key=''):
    """Return a Humanizer for the configured level, or ``None`` when humanization is off."""
    config = settings.humanization
    if config.level == 'off':
        return None
    return Humanizer(config.level, seed=config.seed, session_key=session_key,
                     fatigue_after_minutes=config.fatigue_after_minutes)


def boundary_pause(settings):
    """Seconds to rest before the next queue item on this device; 0 when off or not fatigued."""
    if settings.humanization.level == 'off' or not settings.device.serial:
        return 0
    from .adb import serial_key
    humanizer = create_humanizer(settings, session_key=serial_key(settings.device.serial))
    return humanizer.boundary_pause_s() if humanizer else 0


def interaction_for(humanizer):
    from maaplus import ClickConfig, InteractionConfig, SwipeConfig
    return InteractionConfig(
        click=ClickConfig(resolver=humanizer.resolve, duration=humanizer.click_duration,
                          pre_delay=humanizer.click_pre_delay, post_delay=humanizer.click_post_delay),
        swipe=SwipeConfig(interpolation=humanizer.interpolate, duration=lambda: humanizer.rng.randint(400, 650),
                          post_delay=lambda: humanizer.rng.randint(250, 450)),
        action_interval=humanizer.action_interval)


# ── schedule jitter ─────────────────────────────────────────
def schedule_delay(rule_id: str, nominal: datetime, jitter_minutes: int, *, limit: datetime | None = None) -> datetime:
    """Delay ``nominal`` by a stable 0..jitter_minutes offset that never reaches ``limit``.

    Jitter only ever delays: an earlier run would let the next computation find the same nominal
    occurrence again and fire it twice. The offset is derived from the rule and the nominal time, so
    recomputing the same occurrence always gives the same answer.
    """
    if jitter_minutes <= 0:
        return nominal
    ceiling = jitter_minutes * 60
    if limit is not None:
        ceiling = min(ceiling, int((limit - nominal).total_seconds()) - 60)
    if ceiling <= 0:
        return nominal
    digest = hashlib.sha256(f'{rule_id}@{nominal.isoformat()}'.encode()).digest()
    return nominal + timedelta(seconds=int.from_bytes(digest[:8], 'big') % (ceiling + 1))
