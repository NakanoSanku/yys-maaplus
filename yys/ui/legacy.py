"""Old task/group names resolve to screen-owned objects; no UI definitions live here.

The raw Auto.js configuration is retained outside the UI package for older task
policies (settlement aliases, budgets, matrices). New recognition code should
import a screen class directly.
"""
from dataclasses import dataclass, field
import json
from pathlib import Path

from .screens import SCREENS


@dataclass
class LegacyGroup:
    LOCATORS: dict = field(default_factory=dict)
    CLICK_AREAS: dict = field(default_factory=dict)
    METADATA: dict = field(default_factory=dict)
    SETTLEMENTS: dict = field(default_factory=dict)
    DATA: dict = field(default_factory=dict)


def build_groups():
    source = Path(__file__).resolve().parents[2] / 'resource/legacy_ui_data.json'
    raw = json.loads(source.read_text(encoding='utf-8'))
    groups = {name: LegacyGroup(DATA=data) for name, data in raw.items()}
    owners = {}
    for screen_id, screen in SCREENS.items():
        for (group, key), value in getattr(screen, 'DATA', {}).items():
            groups[group].DATA[key] = value
        for (group, key), attr in screen.LEGACY.items():
            if (group, key) in owners:
                raise ValueError(f'Duplicate UI owner: {group}/{key}')
            owners[group, key] = screen_id
            target = groups[group]
            if attr in screen.LOCATORS:
                target.LOCATORS[key] = screen.LOCATORS[attr]
            if attr in screen.CLICK_AREAS:
                target.CLICK_AREAS[key] = screen.CLICK_AREAS[attr]
            if attr in screen.METADATA:
                target.METADATA[key] = screen.METADATA[attr]
            if attr in screen.SETTLEMENTS:
                target.SETTLEMENTS[key.removeprefix('settlements/')] = screen.SETTLEMENTS[attr]
    return groups, owners


GROUPS, OWNERS = build_groups()


def owning_screen(group, key):
    return SCREENS[OWNERS[group, key]]
