"""Task-local policies, state and execution for team."""
from dataclasses import dataclass
from maaplus import CONTINUE
from yys.ui import GROUPS, click, locator, any_hit
from yys.steps import boxes, stable, require_transition, wait_for
from yys.handlers.common import CountedHandler, HandlerRun, Status, navigate
from yys.navigation import Scene
from yys.steps import now
from yys.handlers.dungeon import fight
from yys.handlers.dungeon import challenge, lock
from yys.steps import switch_buffs
from yys.steps import Outcome
from yys.decisions import team_ready


def invite_recent(s, config):
    if not config.invite_friends or config.role != 'leader':
        return False
    # Source uses the right-hand empty slot even for a two-player team.
    if not (yield from stable(s, locator('team_room', '第二队友空位'), 2000)):
        return False
    yield from require_transition(s, '副本组队', '第二队友空位',
        lambda tick: any_hit(tick, 'team_friend_invite', ('组队最近', '组队邀请')))
    click(s.tick, 'team_friend_invite', '组队最近')
    yield from s.sleep(1000)
    for index in range(1, config.size):
        if not (yield from stable(s, locator('team_friend_invite', '组队邀请'))):
            raise RuntimeError('Invitation panel did not stabilize')
        s.tick.click_area(GROUPS['副本组队'].CLICK_AREAS[f'最近好友位{index}'])
        yield CONTINUE
        if not (yield from wait_for(s, lambda tick: len(boxes(tick.match(
                locator('team_friend_invite', '组队对勾')))) >= index, 2500)):
            s.tick.click_area((438, 543, 134, 67))
            yield CONTINUE
            return False
    if not click(s.tick, 'team_friend_invite', '组队邀请'):
        return False
    yield CONTINUE
    room_seen = False

    def returned(tick):
        nonlocal room_seen
        visible = not any_hit(tick, 'team_friend_invite', ('组队最近', '组队邀请')) and room(tick)
        confirmed = room_seen and visible
        room_seen = visible
        return confirmed

    if not (yield from wait_for(s, returned, config.wait_timeout_ms)):
        raise TimeoutError('提交组队邀请后未确认返回房间')
    return True


CHALLENGES = ('组队挑战', '组队挑战新版', '永生之海组队挑战')


def room(tick):
    return any_hit(tick, '副本组队', ('组队界面', '组队上锁', '组队解锁') + CHALLENGES)


def ready(tick, config):
    challenge_visible = any_hit(tick, '副本组队', CHALLENGES)
    if config.role != 'leader' or config.size == 2:
        return team_ready(config.role, config.size, challenge_visible, 0, True)
    count = len(boxes(tick.match(locator('team_room', '队友等级框'))))
    empty = bool(tick.match(locator('team_room', '第二队友空位')))
    return team_ready(config.role, config.size, challenge_visible, count, empty)


@dataclass
class TeamRun(HandlerRun):
    completed: int = 0
    attacks: int = 0
    failure: str = ''


class TeamHandler(CountedHandler):
    run_type = TeamRun

    def start(self, s, run):
        config = self.settings
        s.tick.state['team_finishing'] = False
        yield from lock(s, '副本组队', ('组队解锁',), ('组队上锁',), config.wait_timeout_ms)
        yield from switch_buffs(s, config.buffs, True, config.wait_timeout_ms)
        return self.battle

    def battle(self, s, run):
        config = self.settings
        if run.completed >= config.times:
            return self.cleanup
        s.tick.state['battle_attacks'] = run.attacks
        if config.role == 'leader':
            yield from self.wait_teammates(s, confirm_room=bool(config.buffs) and run.attacks == 0)
        result = yield from fight(s, config, page=room,
            start=lambda session: challenge(session, '副本组队', CHALLENGES),
            success=('组队专用结算',), max_misses=6, member=config.role == 'member')
        run.attacks += int(result.entered)
        if result.outcome is not Outcome.SUCCESS:
            run.failure = result.reason or 'battle failed'
            return self.cleanup
        run.completed += 1
        return self.battle

    def cleanup(self, s, run):
        config = self.settings
        s.tick.state['team_finishing'] = True
        yield from switch_buffs(s, config.buffs, False, config.wait_timeout_ms)
        yield from navigate(s, self.navigator, Scene.EXPLORE, config.wait_timeout_ms)
        return self.finish(Status.FAILED if run.failure else Status.COMPLETED, run.failure,
                           completed=run.completed, attacks=run.attacks, target=config.times)

    def wait_teammates(self, s, *, confirm_room=False):
        started = now(s.tick)
        invites = 0
        next_invite = 0
        room_seen = False
        while now(s.tick) - started < 90000:
            if confirm_room:
                # Confirm the lobby on consecutive frames after closing the buff panel.
                visible = room(s.tick)
                if not (visible and room_seen):
                    room_seen = visible
                    yield CONTINUE
                    continue
                confirm_room = False
            if ready(s.tick, self.settings):
                return
            if self.settings.invite_friends and now(s.tick) >= next_invite and room(s.tick):
                if invites >= 8:
                    raise RuntimeError('Teammates absent after eight invitations')
                if (yield from invite_recent(s, self.settings)):
                    invites += 1
                    if ready(s.tick, self.settings):
                        return
                next_invite = now(s.tick) + 7000
            yield CONTINUE
        raise TimeoutError('Team did not become ready in 90 seconds')
