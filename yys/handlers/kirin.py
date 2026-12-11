"""周一至周四的阴阳寮麒麟狩猎战。"""
from ..decisions import KIRIN_CLOSE_HOUR, KIRIN_OPEN_HOUR, KIRIN_WEEKDAYS, KIRIN_WINDOW_LABEL
from ..navigation import Scene
from ..steps import Outcome, stable_reading
from ..ui.screens.guild.kirin_challenge import KirinUI, challenge_open
from .common import Handler, Status, navigate
from .weekly_boss import challenge_boss, game_time


BOSSES = ('火麒麟', '风麒麟', '水麒麟', '雷麒麟')


class KirinHandler(Handler):
    def start(self, s, run):
        moment = game_time()
        day = moment.weekday()
        if day not in KIRIN_WEEKDAYS or not KIRIN_OPEN_HOUR <= moment.hour < KIRIN_CLOSE_HOUR:
            return self.finish(Status.SKIPPED, f'麒麟狩猎战开放时间为 {KIRIN_WINDOW_LABEL}')
        boss = BOSSES[day]
        config = self.settings
        yield from navigate(s, self.navigator, Scene.KIRIN, config.wait_timeout_ms)
        def ready(tick):
            name = tick.match(KirinUI.首领竖牌).text or tick.match(KirinUI.首领标题).text or ''
            name = name.removeprefix('鬼王').strip('·・ ')
            return name == boss and challenge_open(tick) and bool(tick.match(KirinUI.挑战))
        if not (yield from stable_reading(s, lambda tick: True if ready(tick) else None, config.wait_timeout_ms)):
            raise RuntimeError(f'当日首领应为「{boss}」，当前挑战页未确认')
        preset = config.preset if config.preset_enabled else config.weekday_presets[day]
        preset_key = '狩猎队伍预设' if s.tick.match(KirinUI.狩猎血条) else '阵容预设'
        result = yield from challenge_boss(s, config, 'kirin_challenge', '挑战', ready,
                                          lambda tick: ready(tick) or tick.match(KirinUI.狩猎战标题),
                                          boss, preset, preset_key=preset_key)
        yield from navigate(s, self.navigator, Scene.COURTYARD, config.wait_timeout_ms)
        won = result is Outcome.SUCCESS
        return self.finish(Status.COMPLETED if won else Status.FAILED, f'{boss}狩猎战' + ('已获胜' if won else '失败'),
                           boss=boss, attacks=1, completed=int(won), preset=preset)
