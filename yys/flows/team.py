from maaplus import CONTINUE
from .common import Flow, Status, navigate
from ..navigation import Scene
from ..steps.common import now
from ..steps.dungeon_battle import fight
from ..steps.dungeon_setup import challenge, lock
from ..steps.observed import boxes
from ..steps.team_invite import invite_recent
from ..steps.buffs import switch_buffs
from ..steps.settlement import Outcome
from ..decisions.dungeons import team_ready
from ..ui import any_hit, locator

CHALLENGES = ('组队挑战', '组队挑战新版', '永生之海组队挑战')


def room(tick):
    return any_hit(tick, '副本组队', ('组队界面', '组队上锁', '组队解锁') + CHALLENGES)


def ready(tick, config):
    challenge_visible = any_hit(tick, '副本组队', CHALLENGES)
    if config.role != 'leader' or config.size == 2:
        return team_ready(config.role, config.size, challenge_visible, 0, True)
    count = len(boxes(tick.match(locator('副本组队', '队友等级框'))))
    empty = bool(tick.match(locator('副本组队', '第二队友空位')))
    return team_ready(config.role, config.size, challenge_visible, count, empty)


class TeamFlow(Flow):
    @property
    def completed(self):
        return self.result.details.get('completed', 0) if self.result else 0

    def run(self, s):
        self.result = None
        config = self.settings
        count = 0
        attacks = 0
        failed = False
        reason = ''
        s.tick.state['team_finishing'] = False
        yield from lock(s, '副本组队', ('组队解锁',), ('组队上锁',), config.wait_timeout_ms)
        yield from switch_buffs(s, config.buffs, True, config.wait_timeout_ms)
        if config.buffs and config.role == 'leader':
            yield from s.sleep(5000)
        while count < config.times and attacks < config.max_attacks:
            s.tick.state['battle_attacks'] = attacks
            if config.role == 'leader':
                yield from self.wait_teammates(s)
            result = yield from fight(s, config, page=room,
                start=lambda session: challenge(session, '副本组队', CHALLENGES),
                success=('组队专用结算',), max_misses=6, member=config.role == 'member')
            attacks += int(result.entered)
            if result.outcome is not Outcome.SUCCESS:
                failed = True
                reason = result.reason or 'battle failed'
                break
            count += 1
        s.tick.state['team_finishing'] = True
        yield from switch_buffs(s, config.buffs, False, config.wait_timeout_ms)
        yield from navigate(s, self.navigator, Scene.EXPLORE, config.wait_timeout_ms)
        if count < config.times and attacks >= config.max_attacks and not reason:
            reason = 'attack budget reached; target incomplete'
        return self.finish(Status.FAILED if failed else Status.COMPLETED, reason,
                           completed=count, attacks=attacks, target=config.times)

    def wait_teammates(self, s):
        started = now(s.tick)
        invites = 0
        next_invite = 0
        while now(s.tick) - started < 90000:
            if ready(s.tick, self.settings):
                return
            if self.settings.invite_friends and now(s.tick) >= next_invite and room(s.tick):
                if invites >= 8:
                    raise RuntimeError('Teammates absent after eight invitations')
                if (yield from invite_recent(s, self.settings)):
                    invites += 1
                next_invite = now(s.tick) + 7000
            yield CONTINUE
        raise TimeoutError('Team did not become ready in 90 seconds')
