"""Identical 六道 settlement/chest/prompt policies, with caller-owned recognition/input."""
from ..decisions.liudao import settle


def finish_rating(run, rating_ji):
    rating = settle(rating_ji, run.low_streak, already_low=run.round.low_recorded)
    run.settlements += 1
    run.low_streak = rating.low_streak
    run.stop_pending |= rating.stop
    run.completed += int(rating.counted)
    run.reset_round()


def chest(tick, run, settings, hit, press, *, eligible=True):
    if not hit(tick, '双倍宝箱使用'):
        return False
    use = eligible and settings.double_chest and not run.round.abandoned
    press(tick, '双倍宝箱使用' if use else '双倍宝箱取消')
    run.round.boss_started = None
    run.round.boss_attempts = 0
    return True
