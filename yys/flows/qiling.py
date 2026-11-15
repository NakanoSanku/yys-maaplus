from maaplus import CONTINUE, NavigationState
from .common import Flow, Status, navigate
from ..navigation import Scene
from ..steps.common import now
from ..steps.qiling import operation, summon_page, summon, CaptureHook
from ..steps.qiling_map import MapEntry, on_map
from ..steps.qiling_team import create, Invite, team_room
from ..steps.dungeon_setup import lock, challenge
from ..steps.dungeon_battle import fight
from ..steps.settlement import Outcome
from ..steps.preset import apply
from ..ui import any_hit, click


class QilingFlow(Flow):
    @property
    def completed(self):
        return self.result.details.get('completed', 0) if self.result else 0

    def run(self, s):
        self.result = None
        config = self.settings
        count = 0
        attacks = 0
        reason = ''
        failed = False
        preset_done = not config.preset_enabled
        summon_at = None
        invitation = Invite()
        entry = MapEntry(config, self.navigator)
        s.tick.state['team_finishing'] = False
        while count < config.times and attacks < config.max_attacks:
            if config.mode != 'member':
                entered = yield from entry.run(s)
                attacks += entry.search_attacks
                entry.search_attacks = 0
                if not entered:
                    reason = entry.stop_reason
                    break
                summon_at = s.tick.state.pop('qiling_summoned_at', summon_at)
                if config.auto_summon and summon_at is not None and now(s.tick) - summon_at >= 1800000:
                    if click(s.tick, '契灵', '召唤按钮'):
                        yield CONTINUE
                        from ..steps.observed import wait_for
                        if (yield from wait_for(s, summon_page)):
                            if not (yield from summon(s, config)):
                                reason = 'no summoning stones/targets'
                                break
                    summon_at = now(s.tick)
                if not preset_done:
                    yield from apply(s, config.preset)
                    preset_done = True
                if config.mode == 'leader':
                    yield from create(s, config)
                    yield from invitation.wait(s, config)
                else:
                    yield from lock(s, '契灵', ('契灵解锁',), ('契灵上锁',), config.wait_timeout_ms)
                if config.auto_summon and summon_at is None:
                    summon_at = now(s.tick)
            capture = CaptureHook(config)
            s.tick.state['battle_attacks'] = attacks
            result = yield from fight(s, config, page=lambda tick: operation(tick) or summon_page(tick)
                    or on_map(tick),
                start=lambda session: challenge(session, '契灵',
                    ('组队挑战',) if config.mode == 'leader' else ('挑战',)),
                success=('契灵达摩结算',), intermediate=('通用胜利结算',),
                hook=capture.run, max_misses=4, member=config.mode == 'member')
            attacks += int(result.entered)
            if result.outcome is not Outcome.SUCCESS:
                failed = True
                reason = result.reason or 'battle failed'
                break
            count += 1
            if capture.intermediate_used:
                reason = 'intermediate compass settled; stop as legacy'
                break
        s.tick.state['team_finishing'] = True
        yield from navigate(s, self.navigator, Scene.EXPLORE, config.wait_timeout_ms)
        if count < config.times and attacks >= config.max_attacks and not reason:
            reason = 'attack budget reached; target incomplete'
        return self.finish(Status.FAILED if failed else Status.COMPLETED, reason,
                           completed=count, attacks=attacks, searches=entry.searches,
                           target=config.times)
