"""Lookup helper for Round 2 live fixture references."""
from yys.ui import locator
from yys.handlers.raid import GuildCells, PersonalCells


def marker(reference):
    group, key = reference.split('/', 1)
    if group in ('PersonalCells', 'GuildCells'):
        return getattr(PersonalCells if group == 'PersonalCells' else GuildCells, key)
    return locator(group, key)
