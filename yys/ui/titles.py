"""Task-to-page selection only. Title recognition is defined by the owning page."""
from .screens import SCREENS

TITLE_SCREENS = {'investigation': 'qiling_map', 'duel': 'duel_match', 'hyakki': 'hyakki_entry', 'ultra': 'ultra_challenge', 'dojo': 'dojo_challenge', 'lbs': 'lbs_room', 'monthly': 'monthly_challenge_1', 'golden': 'event_map', 'event_phase2': 'monthly_challenge_1'}


def title_marker(task_key, label):
    return SCREENS[TITLE_SCREENS[task_key]].title_marker(label, task_key=task_key)
