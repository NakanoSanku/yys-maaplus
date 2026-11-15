"""Small pure lifecycle policies, including 超鬼王's kill-not-battle counting."""


def count_return(key, active, victory, final, failed, summon_visible=False):
    if not active:
        return False
    if key == 'ultra':
        return final and summon_visible
    if key == 'duel':
        return final or victory  # source counts both win/loss; also accept skipped final win screen
    return not failed and (victory or final)


def should_stop(key, completed, times, attacks, budget, failed, timed_exit=False):
    if completed >= times or attacks >= budget:
        return True
    return failed and key not in ('duel', 'dojo') and not timed_exit
