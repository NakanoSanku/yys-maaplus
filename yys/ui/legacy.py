"""Old task/group names resolve to screen-owned objects; no UI definitions live here.

The raw Auto.js configuration is retained outside the UI package for older task
policies (settlement aliases, budgets, matrices). New recognition code should
import a screen class directly.
"""
from collections.abc import Mapping
from dataclasses import dataclass, field
import json
from pathlib import Path

from .screens import SCREENS


@dataclass
class LegacyGroup:
    LOCATORS: dict = field(default_factory=dict)
    CLICK_AREAS: dict = field(default_factory=dict)
    SETTLEMENTS: dict = field(default_factory=dict)
    DATA: dict = field(default_factory=dict)


def build_groups():
    from ..assets import resource_directory
    source = resource_directory() / 'legacy_ui_data.json'
    raw = json.loads(source.read_text(encoding='utf-8'))
    groups = {name: LegacyGroup(DATA=data) for name, data in raw.items()}
    owners = {}
    for screen_id, screen in SCREENS.items():
        for (group, key), value in getattr(screen, 'DATA', {}).items():
            groups[group].DATA[key] = value
        click_areas = getattr(screen, 'CLICK_AREAS', {})
        settlements = getattr(screen, 'SETTLEMENTS', {})
        for (group, key), attr in screen.LEGACY.items():
            if (group, key) in owners:
                raise ValueError(f'Duplicate UI owner: {group}/{key}')
            owners[group, key] = screen_id
            target = groups[group]
            if attr in screen.LOCATORS:
                target.LOCATORS[key] = screen.LOCATORS[attr]
            if attr in click_areas:
                target.CLICK_AREAS[key] = click_areas[attr]
            if attr in settlements:
                target.SETTLEMENTS[key.removeprefix('settlements/')] = settlements[attr]
    return groups, owners


_CACHE: tuple[dict, dict] | None = None


def _ensure_groups():
    global _CACHE
    if _CACHE is None:
        _CACHE = build_groups()
    return _CACHE


class _LazyGroups(Mapping):
    def __getitem__(self, key):
        return _ensure_groups()[0][key]

    def __iter__(self):
        return iter(_ensure_groups()[0])

    def __len__(self):
        return len(_ensure_groups()[0])

    def __contains__(self, key):
        return key in _ensure_groups()[0]


GROUPS = _LazyGroups()


def owning_screen(group, key):
    return SCREENS[_ensure_groups()[1][group, key]]
