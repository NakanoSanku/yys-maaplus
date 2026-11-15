"""短按随机点、短延迟；滑动采用旧 actions.js 的小弯曲三次贝塞尔。"""
from __future__ import annotations

import math
import random
from maaplus import ClickConfig, InteractionConfig, SwipeConfig, point, timing


def human_path(rng=None, samples=40):
    rng = rng or random.Random()
    if samples < 2:
        raise ValueError('samples must be >= 2')

    def interpolate(points):
        result = []
        for start, end in zip(points, points[1:]):
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = math.hypot(dx, dy)
            if length == 0:
                result.extend((start, end))
                continue
            bend = rng.choice((-1, 1)) * min(22, max(3, length * rng.uniform(.012, .028)))
            control_start = (start[0] + dx * .27 - dy / length * bend, start[1] + dy * .27 + dx / length * bend)
            control_end = (start[0] + dx * .73 - dy / length * bend, start[1] + dy * .73 + dx / length * bend)
            for index in range(samples):
                progress = index / (samples - 1)
                progress = progress * progress * (3 - 2 * progress)
                position = tuple(round((1-progress)**3 * start[axis] + 3*(1-progress)**2*progress*control_start[axis] + 3*(1-progress)*progress*progress*control_end[axis] + progress**3*end[axis]) for axis in (0, 1))
                result.append((min(1279, max(0, position[0])), min(719, max(0, position[1]))))
        return tuple(result)
    return interpolate


def create_interaction():
    return InteractionConfig(
        click=ClickConfig(resolver=point.random(padding=.15), duration=timing.random(40, 90),
                          pre_delay=timing.random(50, 100), post_delay=timing.random(200, 400)),
        swipe=SwipeConfig(interpolation=human_path(), duration=timing.random(400, 650),
                          post_delay=timing.random(250, 450)),
        action_interval=timing.random(60, 120))
