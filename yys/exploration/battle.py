"""Exploration battle-only decisions, with explicit small/boss accounting."""
from dataclasses import dataclass, field
from enum import Enum
from ..steps.common import StableButton
from ..steps.raid_battle import fight


class Monster(Enum):
    SMALL = 'small'
    BOSS = 'boss'


@dataclass
class BattleProgress:
    monster: Monster = Monster.SMALL
    entered: bool = False  # map left after the click: the battle has started
    prepare: StableButton = field(default_factory=StableButton)
    auto: StableButton = field(default_factory=StableButton)


def counts(monster, victory):
    if not victory:
        return (0, 0)
    return (1, 1 if monster is Monster.BOSS else 0)


def step(tick, progress, stable_ms):
    fight(tick, progress, stable_ms)
