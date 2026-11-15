"""A chest reward never increments battle/chapter counters."""
from enum import Enum, auto
from ..steps.settlement import Outcome, step as settlement_step
from ..ui import click, locator


class ChestState(Enum):
    FIND = auto()
    REWARD = auto()
    RETURN = auto()
    DONE = auto()


def decide(state, visible):
    if state is ChestState.FIND:
        return ChestState.REWARD if 'chest' in visible else ChestState.DONE
    if state is ChestState.REWARD and 'reward' in visible:
        return ChestState.RETURN
    if state is ChestState.RETURN and 'page' in visible:
        return ChestState.DONE
    return state


def reward_step(tick):
    return settlement_step(tick, success=('宝箱奖励',), failure=(), intermediate=())


def pickup(tick, in_map):
    return click(tick, '探索', '局内宝箱' if in_map else '宝箱')
