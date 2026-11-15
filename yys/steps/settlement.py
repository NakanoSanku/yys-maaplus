"""结算 v2 profiles/aliases/groups；每 tick 只点击一次，不在这里累计战斗次数。"""
from enum import Enum
import random
from ..ui import GROUPS, locator

SOURCE = GROUPS['结算']


class Outcome(Enum):
    NONE = 0
    BLOCKED = 1
    INTERMEDIATE = 2
    SUCCESS = 3
    FAILURE = 4


def expand(name, stack=()):
    name = SOURCE.DATA['aliases'].get(name, name)
    if name in stack:
        raise ValueError('settlement alias/group cycle')
    group = SOURCE.DATA['settlementGroups'].get(name)
    if group is not None:
        return tuple(child for member in group for child in expand(member, stack + (name,)))
    if name not in SOURCE.SETTLEMENTS:
        raise ValueError(f'未知结算: {name}')
    return (name,)


def step(tick, *, success, failure=('失败结算通用',), intermediate=('胜利结算',), choose=random.choice):
    for names, outcome in ((failure, Outcome.FAILURE), (success, Outcome.SUCCESS), (intermediate, Outcome.INTERMEDIATE)):
        for name in names:
            for variant in expand(name):
                if not tick.match(locator('结算', 'settlements/' + variant)):
                    continue
                # 同屏弹窗必须拦住结算区域点击；global guards 负责实际处理。
                if any(tick.match(locator('结算', 'guards/' + key)) for key in SOURCE.DATA['exitGuards']):
                    return Outcome.BLOCKED
                action = SOURCE.SETTLEMENTS[variant]
                area = choose(action['areas'])
                ok = tick.click_area(area) if action['method'] == 1 else tick.click(area)
                if not ok:
                    raise RuntimeError(f'结算点击失败: {variant}')
                return outcome
    return Outcome.NONE
