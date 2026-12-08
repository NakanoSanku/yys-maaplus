"""Task-local policies, state and execution for team."""
from dataclasses import dataclass

from maaplus import CONTINUE

from yys.decisions import team_ready
from yys.dungeon_choices import TEAM_SOUL_DUNGEONS
from yys.handlers.common import CountedHandler, HandlerRun, Status, navigate
from yys.handlers.dungeon import challenge, fight, lock
from yys.navigation import Scene
from yys.steps import Outcome, boxes, now, switch_buffs, wait_for
from yys.ui import any_hit, locator
from yys.ui.screens.team.team_result import TeamResultLiveUI


CHALLENGES = ('组队挑战', '组队挑战新版', '永生之海组队挑战')
ROOM_MARKERS = ('组队界面', '组队上锁', '组队解锁')
INVITE_ONLY_REQUIRED = '组队战斗需要「不公开（仅邀请）」房间'
WAIT_INVITATION_PHASE = 'TEAM_WAIT_INVITATION'
WAIT_TEAMMATES_PHASE = 'TEAM_WAIT_TEAMMATES'
RETURN_EXPLORE_PHASE = 'TEAM_RETURN_EXPLORE'


class InviteOnlyRoomRequired(RuntimeError):
    def __init__(self):
        super().__init__(INVITE_ONLY_REQUIRED)


def room(tick):
    return any_hit(tick, '副本组队', ROOM_MARKERS + CHALLENGES)


def invite_only(tick):
    return bool(tick.match(locator('team_room', '仅邀请')))


def member_room(tick):
    # While waiting anywhere in the game, a challenge button alone is not room evidence.
    return (any_hit(tick, '副本组队', ROOM_MARKERS)
            or (invite_only(tick) and any_hit(tick, '副本组队', CHALLENGES)))


def friend_panel_open(tick):
    return any_hit(tick, 'team_friend_invite', ('组队最近', '组队邀请'))


def wait_for_invited_room(s, in_room, seconds):
    """Observe the room while the member handles an invitation in the game."""
    def joined(tick):
        return not tick.state.get('team_invitation_visible') and in_room(tick)

    s.state['waiting_for_team_invite'] = True
    try:
        return (yield from wait_for(s, joined, seconds * 1000))
    finally:
        s.state['waiting_for_team_invite'] = False


def room_permission_error(tick):
    if not room(tick):
        return '队伍已退出，未达到目标胜场'
    if not invite_only(tick):
        return INVITE_ONLY_REQUIRED
    return None


def verify_invite_only(tick):
    if not invite_only(tick):
        raise InviteOnlyRoomRequired()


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
    progress_target: int | None = None
    failure: str = ''
    buffs_active: bool = False


class TeamHandler(CountedHandler):
    run_type = TeamRun

    @property
    def current_phase(self):
        if self.last_run:
            phase = self.last_run.phase
            if phase == self.start and self.settings.role == 'member':
                return WAIT_INVITATION_PHASE
            return {
                self.check_room: 'TEAM_VERIFY_ROOM',
                self.wait_teammates: WAIT_TEAMMATES_PHASE,
                self.cleanup: RETURN_EXPLORE_PHASE,
            }.get(phase)

    def start(self, s, run):
        config = self.settings
        run.progress_target = config.times
        if config.role == 'member':
            if not (yield from wait_for_invited_room(s, member_room, config.teammate_wait_seconds)):
                return self.finish(Status.SKIPPED,
                                   f'等候组队邀请超过 {config.teammate_wait_seconds} 秒，请手动接受指定队友的邀请',
                                   completed=0, attacks=0, target=config.times)
        elif friend_panel_open(s.tick):
            return self.finish(Status.SKIPPED, '请在游戏内完成手动邀请后再次启动',
                               completed=0, attacks=0, target=config.times)
        elif not room(s.tick):
            return self.finish(Status.SKIPPED, '请先创建「不公开（仅邀请）」房间，并手动邀请指定队友',
                               completed=0, attacks=0, target=config.times)
        return self.check_room

    def check_room(self, s, run):
        config = self.settings
        created = s.tick.state.get('team_create_submitted')
        if not (yield from wait_for(s, invite_only, config.wait_timeout_ms)):
            if created:
                run.failure = INVITE_ONLY_REQUIRED
                return self.cleanup
            return self.finish(Status.FAILED, INVITE_ONLY_REQUIRED, completed=0, attacks=0, target=config.times)
        if created:
            difficulty = TEAM_SOUL_DUNGEONS[config.dungeon]
            if not (yield from wait_for(s, lambda tick: tick.match(locator('team_room', '御魂目标'))
                                        and tick.match(locator('team_room', difficulty)), config.wait_timeout_ms)):
                run.failure = f'建房后未确认目标为御魂{difficulty}'
                return self.cleanup
            self.explain(s, '已确认不公开御魂房间的关卡', dungeon=difficulty)
        if config.lock_team:
            yield from lock(s, '副本组队', ('组队解锁',), ('组队上锁',), config.wait_timeout_ms)
        yield from switch_buffs(s, config.buffs, True, config.wait_timeout_ms)
        run.buffs_active = bool(config.buffs)
        return self.wait_teammates if config.role == 'leader' else self.battle

    def battle(self, s, run):
        config = self.settings
        s.tick.state['battle_attacks'] = run.attacks
        result = yield from fight(s, config, page=lambda tick: room(tick) or self.navigator.is_scene(Scene.EXPLORE, tick),
            start=lambda session: challenge(session, '副本组队', CHALLENGES, verify=verify_invite_only),
            success=('组队专用结算',), defeat_marker=TeamResultLiveUI.战败标题, member=config.role == 'member',
            check_start=room_permission_error)
        run.attacks += int(result.entered)
        if result.outcome is not Outcome.SUCCESS:
            run.failure = '组队战败' if result.outcome is Outcome.FAILURE else (result.reason or '组队战斗未完成')
            return self.cleanup
        run.completed += 1
        if run.completed >= config.times:
            return self.cleanup
        if self.navigator.is_scene(Scene.EXPLORE, s.tick):
            run.failure = '队伍已退出，未达到目标胜场'
            return self.cleanup
        return self.wait_teammates if config.role == 'leader' else self.battle

    def cleanup(self, s, run):
        config = self.settings
        if run.buffs_active:
            yield from switch_buffs(s, config.buffs, False, config.wait_timeout_ms)
        yield from navigate(s, self.navigator, Scene.EXPLORE, config.wait_timeout_ms)
        return self.finish(Status.FAILED if run.failure else Status.COMPLETED, run.failure,
                           completed=run.completed, attacks=run.attacks, target=config.times)

    def wait_teammates(self, s, run):
        config = self.settings
        confirm_room = run.buffs_active and run.attacks == 0
        started = now(s.tick)
        room_seen = False
        while True:
            if (paused_at := s.tick.state.pop('network_resumed_from', None)) is not None:
                started += max(0, now(s.tick) - max(started, paused_at))
                room_seen = False
            if now(s.tick) - started >= config.teammate_wait_seconds * 1000:
                break
            if friend_panel_open(s.tick):
                yield CONTINUE
                continue
            if confirm_room:
                # Confirm the lobby on consecutive frames after closing the buff panel.
                visible = room(s.tick)
                if not (visible and room_seen):
                    room_seen = visible
                    yield CONTINUE
                    continue
                confirm_room = False
            if not invite_only(s.tick):
                if room(s.tick):
                    run.failure = INVITE_ONLY_REQUIRED
                    return self.cleanup
                yield CONTINUE
                continue
            if ready(s.tick, config):
                return self.battle
            yield CONTINUE
        run.failure = f'等候队友超过 {config.teammate_wait_seconds} 秒，请手动邀请指定队友'
        if friend_panel_open(s.tick):
            return self.finish(Status.FAILED, run.failure, completed=run.completed, attacks=run.attacks,
                               target=config.times)
        return self.cleanup
