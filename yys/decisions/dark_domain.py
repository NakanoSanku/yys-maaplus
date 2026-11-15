"""狭间暗域.js target ordering, fallback domains, quotas and current-area snake rotation."""
from dataclasses import dataclass

DOMAINS = ('孔雀', '白藏主', '神龙', '黑豹')
MODES = ('per_domain_forward', 'per_domain_reverse', 'type_forward', 'type_reverse')
QUOTAS = {'精英': 6, '副将': 4, '首领': 2}
NAMES = {'精英': ('精英1', '精英2', '精英3'), '副将': ('副将1', '副将2'), '首领': ('首领1',)}


@dataclass(frozen=True)
class Target:
    domain: str | None
    name: str
    snake_index: int = -1

    @property
    def kind(self):
        return '蛇魔' if self.snake_index >= 0 else self.name[:2]


def domains(first, second):
    return tuple(dict.fromkeys((first, second) + DOMAINS))


def normal_targets(mode, first='孔雀', second='白藏主'):
    order = domains(first, second)
    types = ('首领', '副将', '精英') if mode.endswith('reverse') else ('精英', '副将', '首领')
    if mode.startswith('per_domain'):
        return [Target(d, name) for d in order for kind in types for name in NAMES[kind]]
    result = []
    for index, kind in enumerate(types):
        primary = order[:2][::-1] if index % 2 else order[:2]
        result.extend(Target(d, n) for d in primary + order[2:] for n in NAMES[kind])
    return result


def snake_targets(current=None, only=False, limit=20):
    order = DOMAINS
    if current in order:
        index = order.index(current)
        order = order[index:] + order[:index]
    if only:
        order = (None,) + order
    return [Target(d, '蛇魔小怪', i) for d in order for i in range(limit)]


def skip_target(target, counts, snake_completed, sealed, unavailable):
    if target.domain in sealed:
        return True
    if target.kind == '蛇魔':
        return target.domain in unavailable or target.snake_index < snake_completed
    return counts[target.kind] >= QUOTAS[target.kind]


def current_domain(box, regions):
    if not box:
        return None
    y = box[1] + box[3] / 2
    return min(regions, key=lambda name: abs(y - (regions[name][1] + regions[name][3]) / 2))
