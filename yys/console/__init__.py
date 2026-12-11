"""Web control console package for YYS MaaPlus."""
from typing import TYPE_CHECKING

from .models import (
    DeviceConfig,
    DiscoveredAliasGroup,
    QueueItem,
    QueuePreset,
    ScheduleRule,
)

if TYPE_CHECKING:
    from .service import ConsoleService


def __getattr__(name):
    if name == 'ConsoleService':
        from .service import ConsoleService
        globals()[name] = ConsoleService
        return ConsoleService
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


__all__ = [
    'ConsoleService',
    'DeviceConfig',
    'DiscoveredAliasGroup',
    'QueueItem',
    'QueuePreset',
    'ScheduleRule',
]
