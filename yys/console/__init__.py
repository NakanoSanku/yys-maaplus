"""Web control console package for YYS MaaPlus."""
from .models import (
    DeviceConfig,
    DiscoveredAliasGroup,
    QueueItem,
    QueuePreset,
    ScheduleRule,
)
from .service import ConsoleService

__all__ = [
    'ConsoleService',
    'DeviceConfig',
    'DiscoveredAliasGroup',
    'QueueItem',
    'QueuePreset',
    'ScheduleRule',
]
