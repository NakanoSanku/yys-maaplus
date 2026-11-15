from datetime import datetime, timedelta, timezone
from maaplus import CONTINUE, NavigationState
from .common import Flow, Status, navigate
from ..navigation import Scene
from ..steps.digui_selection import Selection, available, difficulty
from ..steps.dungeon_battle import fight
from ..steps.dungeon_setup import challenge, lock
from ..steps.observed import stable, wait_for
from ..steps.preset import apply
from ..steps.settlement import Outcome
from ..steps.share_reward import share
from ..ui import any_hit
from ..ui.digui import marker
from ..decisions.dungeons import daily_target


def challenge_hour():
    return datetime.now(timezone(timedelta(hours=8))).hour >= 6


class DiguiFlow(Flow):
    @property
    def completed(self):
        return self.result.details.get('completed', 0) if self.result else 0

    def run(self, s):
        self.result = None
        if not challenge_hour():
            return self.finish(Status.SKIPPED, '地域鬼王 06:00–24:00 only', completed=0)
        config = self.settings
        remaining = yield from available(s)
        target = daily_target(config.times, remaining)
        selection = Selection(config.extreme)
        count = 0
        attacks = 0
        preset_done = not config.preset_enabled
        shared = False
        reason = ''
        failed = False
        while count < target and remaining > 0 and attacks < config.max_attacks:
            chosen = yield from self.select(s, selection)
            if chosen is None:
                reason = 'No challenge card after five selection passes'
                failed = True
                break
            page, index = chosen
            yield from difficulty(s, config.extreme)
            if not preset_done:
                yield from apply(s, config.preset)
                preset_done = True
            yield from lock(s, '地域鬼王', ('地鬼解锁',), ('地鬼上锁',), config.wait_timeout_ms)
            for retry in range(config.failure_retries + 1):
                if attacks >= config.max_attacks:
                    reason = 'attack budget reached'
                    break
                s.tick.state['battle_attacks'] = attacks
                result = yield from fight(s, config,
                    page=lambda tick: any_hit(tick, '地域鬼王', ('地鬼挑战按钮', '地鬼上锁')),
                    start=lambda session: challenge(session, '地域鬼王', ('地鬼挑战按钮',)),
                    success=('通用达摩奖励',), max_misses=3)
                attacks += int(result.entered)
                if result.outcome is Outcome.SUCCESS:
                    count += 1
                    if config.share_reward and not shared:
                        shared = yield from share(s, '地域鬼王', '分享战绩', config.wait_timeout_ms)
                    break
                if result.outcome is not Outcome.FAILURE or retry == config.failure_retries:
                    reason = result.reason or 'failure retry limit reached'
                    failed = True
                    break
            yield from navigate(s, self.navigator, Scene.DIGUI, config.wait_timeout_ms)
            if failed or count >= target:
                break
            old_remaining = remaining
            remaining = yield from available(s)
            if remaining >= old_remaining:
                selection.rejected.add(index)
        yield from navigate(s, self.navigator, Scene.COURTYARD, config.wait_timeout_ms)
        return self.finish(Status.FAILED if failed else Status.COMPLETED, reason,
                           completed=count, attacks=attacks, remaining=remaining, target=target)

    def select(self, s, selection):
        for _ in range(5):
            chosen = yield from selection.find(s)
            if chosen is None:
                continue
            page, index = chosen
            target = marker('challenge', page, index)
            for _ in range(3):
                box = yield from stable(s, target, 3000)
                if box is None:
                    continue
                s.tick.state['digui_target'] = target
                self.navigator.ensure(Scene.DIGUI_CHALLENGE, s.tick)
                yield CONTINUE
                if (yield from wait_for(s, lambda tick: any_hit(tick, '地域鬼王',
                        ('地鬼挑战按钮', '地鬼上锁', '地鬼解锁')), 3000)):
                    selection.selected.add(index)
                    if index in selection.bounties:
                        selection.bounty_checked = True
                    return chosen
            selection.rejected.add(index)
        return None
