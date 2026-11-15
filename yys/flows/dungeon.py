"""Secret and hero dungeons: same combat lifecycle, explicit per-game hooks."""
from maaplus import CONTINUE
from .common import Flow, Status, navigate
from ..navigation import Scene
from ..steps.buffs import switch_buffs
from ..steps.dungeon_battle import fight
from ..steps.dungeon_setup import challenge, lock
from ..steps.settlement import Outcome
from ..steps.preset import apply
from ..steps.share_reward import share
from ..steps.marking import Marking
from ..ui import any_hit
from .dungeon_hooks import SecretHook, HeroHook


class DungeonFlow(Flow):
    def __init__(self, settings, navigator, spec):
        super().__init__(settings, navigator)
        self.spec = spec

    @property
    def completed(self):
        return self.result.details.get('completed', 0) if self.result else 0

    def run(self, s):
        self.result = None
        count = 0
        attempts = 0
        clicks = 0
        reason = ''
        failed = False
        spec = self.spec
        config = self.settings
        if config.preset_enabled:
            yield from apply(s, config.preset)
        yield from lock(s, spec.group, spec.unlocked, spec.locked, config.wait_timeout_ms,
                        allow_missing=spec.key == 'secret')
        yield from switch_buffs(s, config.buffs, True, config.wait_timeout_ms)
        while count < config.times and attempts < config.max_attacks:
            s.tick.state['battle_attacks'] = attempts
            marking = Marking(config.mark, config.mark_position)
            hook = SecretHook(marking) if spec.key == 'secret' else HeroHook(spec.key, config)
            result = yield from fight(
                s, config, page=lambda tick: any_hit(tick, spec.group, spec.challenges + spec.locked),
                start=lambda session: challenge(session, spec.group, spec.challenges),
                success=spec.success, hook=hook.run,
                max_misses=4 if spec.key == 'hero_skill' else 6)
            attempts += int(result.entered)
            clicks += result.attempts
            if result.outcome is Outcome.SUCCESS:
                count += 1
            else:
                failed = result.outcome is Outcome.FAILURE or not hook.stop_reason
                reason = hook.stop_reason or result.reason or 'battle failed'
                break
            yield from s.sleep(800)
        yield from switch_buffs(s, config.buffs, False, config.wait_timeout_ms)
        if spec.key == 'secret' and config.share_reward and count and not failed:
            yield from share(s, spec.group, '分享', config.wait_timeout_ms)
        yield from navigate(s, self.navigator, Scene.EXPLORE, config.wait_timeout_ms)
        if count < config.times and attempts >= config.max_attacks and not reason:
            reason = 'attack budget reached; target incomplete'
        return self.finish(Status.FAILED if failed else Status.COMPLETED, reason,
                           completed=count, attacks=attempts, challenge_clicks=clicks, target=config.times)
