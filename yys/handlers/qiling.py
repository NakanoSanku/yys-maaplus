"""Task-local policies, state and execution for qiling."""
from dataclasses import dataclass, field

from maaplus import CONTINUE, NavigationState
from yys.ui import any_hit, click, click_any, GROUPS, locator
from yys.steps import now
from yys.steps import region_box, wait_for, require_transition, stable
from yys.handlers.dungeon import Hook, Phase, fight
from yys.ui.screens.qiling.qiling_map import QilingMapUI
from yys.navigation import Scene
from yys.decisions import QilingMapAction, parse_qiling_count, qiling_map, qiling_map_action
from yys.steps import Outcome
from yys.handlers.common import CountedHandler, HandlerRun, Status, navigate
from yys.handlers.dungeon import lock, challenge
from yys.steps import apply


def operation(tick):
    return any_hit(tick, '契灵', ('挑战', '契灵上锁', '契灵解锁', '求援', '组队挑战', '点击加号'))


def summon_page(tick):
    return any_hit(tick, 'qiling_summon', ('全部召唤', '鸣契召唤'))


def summon(s, config):
    if not config.auto_summon:
        click(s.tick, 'qiling_challenge', '契灵红叉')
        yield CONTINUE
        return False
    if not any_hit(s.tick, 'qiling_summon', ('鸣契召唤',)):
        yield from require_transition(s, '契灵', '全部召唤',
                                     lambda tick: any_hit(tick, 'qiling_summon', ('鸣契召唤',)))
    yield from require_transition(s, '契灵', '鸣契召唤', lambda tick: any_hit(
        tick, '契灵', ('确定', '购买鸣契石')) or not summon_page(tick))
    if any_hit(s.tick, 'qiling_stone_dialog', ('购买鸣契石',)):
        s.tick.click_area((925, 211, 215, 271))  # source backdrop, never purchase
        yield from s.sleep(800)
        click(s.tick, 'qiling_challenge', '契灵红叉')
        yield CONTINUE
        yield from wait_for(s, lambda tick: operation(tick) or any_hit(tick, 'qiling_map', ('契灵之境',)))
        return operation(s.tick)
    click(s.tick, 'battle_reminder_dialog', '契灵_确定')
    s.tick.state['qiling_summoned_at'] = now(s.tick)
    yield from s.sleep(5000)
    return True


class CaptureHook:
    def __init__(self, config):
        self.config = config
        self.compass_since = None
        self.intermediate_used = False
        self.stop_reason = ''

    def run(self, s, phase):
        if phase is Phase.START and operation(s.tick):
            return Hook.NONE
        if any_hit(s.tick, 'qiling_caught', ('捕获成功_图色',)):
            for _ in range(3):
                # Re-detect every click; a moving animation must not authorize stale input.
                if not any_hit(s.tick, 'qiling_caught', ('捕获成功_图色',)):
                    break
                s.tick.click_area((41, 533, 516, 170))
                yield from s.sleep(1000)
            self.compass_since = None
            return Hook.HANDLED
        if click(s.tick, 'qiling_challenge', '放弃结契'):
            yield CONTINUE
            return Hook.HANDLED
        if not self.intermediate_used and any_hit(s.tick, 'qiling_compass', ('中级罗盘_图色',)):
            if self.compass_since is None:
                self.compass_since = now(s.tick)
            elif now(s.tick) - self.compass_since >= 15000:
                if not self.config.intermediate_compass:
                    # 式盘 choice is left to the in-game 结契设置; the battle timeout still
                    # bounds a capture that never resolves.
                    return Hook.NONE
                s.tick.click_area(region_box(GROUPS['契灵'].DATA['中级罗盘点击区域']))
                self.intermediate_used = True
                yield CONTINUE
                return Hook.HANDLED
        return Hook.NONE


def team_room(tick):
    return any_hit(tick, 'qiling_team_room', ('组队挑战', '点击加号'))


def teammate(tick):
    return any_hit(tick, 'qiling_team_room', ('队友等级框',))


def create(s, config):
    if team_room(s.tick):
        return
    if not config.create_room:
        raise RuntimeError('Qiling room creation disabled')
    yield from require_transition(s, '契灵', '求援',
        lambda tick: any_hit(tick, 'qiling_team_create', ('不公开_未勾选', '不公开_已勾选')))
    if any_hit(s.tick, 'qiling_team_create', ('不公开_未勾选',)):
        yield from require_transition(s, '契灵', '不公开_未勾选',
            lambda tick: any_hit(tick, 'qiling_team_create', ('不公开_已勾选',)))
    yield from require_transition(s, '契灵', '不公开_已勾选', team_room)


class Invite:
    def __init__(self):
        self.preferred = '好友'

    def wait(self, s, config):
        attempts = 0
        while attempts < 5:
            if (yield from wait_for(s, teammate, 15000)):
                return
            if not config.invite_friends:
                raise RuntimeError('Qiling teammate absent; invitations disabled')
            # Source confirms absence three times before opening the invitation UI.
            joined = False
            for _ in range(3):
                if teammate(s.tick):
                    joined = True
                    break
                yield from s.sleep(300)
            if joined:
                return
            yield from require_transition(s, '契灵', '点击加号',
                lambda tick: any_hit(tick, 'qiling_friend_invite', ('邀请',)))
            tabs = (self.preferred, '跨区' if self.preferred == '好友' else '好友')
            sent = False
            for tab in tabs:
                if not any_hit(s.tick, 'qiling_friend_invite', ('邀请',)):
                    break
                s.tick.click_area(GROUPS['契灵'].CLICK_AREAS[tab])
                yield from s.sleep(1000)
                if (yield from stable(s, locator('qiling_friend_invite', '最近组队'), 2000)) is None:
                    continue
                click(s.tick, 'qiling_friend_invite', '最近组队')
                yield CONTINUE
                click(s.tick, 'qiling_friend_invite', '邀请')
                yield CONTINUE
                self.preferred = tab
                sent = True
                attempts += 1
                break
            if not sent:
                # Source closes via the Invite control; no selected friend exists here.
                click(s.tick, 'qiling_friend_invite', '邀请')
                yield CONTINUE
                raise RuntimeError('No recent teammate in either invitation tab')
        raise RuntimeError('Qiling teammate absent after five invitations')


# 平安京 portraits, left to right: 镇墓兽, 火灵, 茨球, 小黑 (legacy click regions).
TARGET_REGIONS = ((220, 474, 272, 541), (429, 500, 474, 562), (677, 488, 717, 525), (939, 470, 982, 520))
MAX_OPEN_ATTEMPTS = 3


def on_map(tick):
    return bool(tick.match(QilingMapUI.qiling_title)) and not operation(tick)


def target_count(tick, index):
    hit = tick.match(getattr(QilingMapUI, f'qiling_count_{index}'))
    return parse_qiling_count(hit.text if hit else '')


def start_search(s):
    target = yield from stable(s, QilingMapUI.qiling_search, 3000)
    if target is None:
        return False
    return bool(s.tick.click_area(target))


class MapEntry:
    """Bring the flow to the target's 结契 page, using 探查 while it has not been found."""

    def __init__(self, config, navigator):
        self.config = config
        self.navigator = navigator
        self.searches = 0
        self.search_attacks = 0
        self.stop_reason = ''

    def run(self, s):
        in_heian, index = qiling_map(self.config.target)
        if not in_heian:
            self.stop_reason = '逢魔之原 targets need the new 地域 panel, which is not ported'
            return False
        started = now(s.tick)
        previous_count = None
        open_attempts = 0
        while now(s.tick) - started < self.config.wait_timeout_ms:
            if operation(s.tick):
                return True
            if summon_page(s.tick):
                self.stop_reason = 'unexpected 召唤 page on the new map'
                return False
            if not on_map(s.tick):
                self.navigator.ensure(Scene.CONTRACT_SELECT, s.tick)
                previous_count = None
                yield CONTINUE
                continue
            count = target_count(s.tick, index)
            # Act on a count read the same way twice: the label can be mid-animation.
            if count != previous_count:
                previous_count = count
                yield CONTINUE
                continue
            action = qiling_map_action(count)
            if action is QilingMapAction.CONTRACT:
                if open_attempts >= MAX_OPEN_ATTEMPTS:
                    raise RuntimeError('Qiling target did not open its 结契 page')
                s.tick.click_area(region_box(TARGET_REGIONS[index]))
                open_attempts += 1
                yield CONTINUE
                yield from wait_for(s, operation, 5000)
                continue
            result = yield from fight(s, self.config, page=on_map, start=start_search,
                                      success=('契灵达摩结算',), intermediate=('通用胜利结算',), max_misses=4)
            self.search_attacks += int(result.entered)
            self.searches += 1
            if result.outcome is not Outcome.SUCCESS:
                self.stop_reason = result.reason or 'search battle failed'
                return False
            previous_count = None
            started = now(s.tick)
        raise TimeoutError('Qiling map did not reach the target 结契 page')


@dataclass
class QilingRun(HandlerRun):
    completed: int = 0
    attacks: int = 0
    reason: str = ''
    failed: bool = False
    preset_done: bool = False
    summoned_at: float | None = None
    invitation: Invite = field(default_factory=Invite)
    entry: MapEntry | None = None


class QilingHandler(CountedHandler):
    run_type = QilingRun

    def start(self, s, run):
        config = self.settings
        if run.entry is None:
            run.entry = MapEntry(config, self.navigator)
            s.tick.state['team_finishing'] = False
        if run.completed >= config.times:
            return self.cleanup
        if config.mode == 'member':
            return self.battle
        entered = yield from run.entry.run(s)
        run.attacks += run.entry.search_attacks
        run.entry.search_attacks = 0
        if not entered:
            run.reason = run.entry.stop_reason
            return self.cleanup
        return self.prepare_battle

    def prepare_battle(self, s, run):
        config = self.settings
        run.summoned_at = s.tick.state.pop('qiling_summoned_at', run.summoned_at)
        if config.auto_summon and run.summoned_at is not None and now(s.tick) - run.summoned_at >= 1800000:
            if click(s.tick, 'qiling_summon', '召唤按钮'):
                yield CONTINUE
                if (yield from wait_for(s, summon_page)):
                    if not (yield from summon(s, config)):
                        run.reason = 'no summoning stones/targets'
                        return self.cleanup
            run.summoned_at = now(s.tick)
        if config.preset_enabled and not run.preset_done:
            yield from apply(s, config.preset)
            run.preset_done = True
        if config.mode == 'leader':
            yield from create(s, config)
            yield from run.invitation.wait(s, config)
        else:
            yield from lock(s, '契灵', ('契灵解锁',), ('契灵上锁',), config.wait_timeout_ms)
        if config.auto_summon and run.summoned_at is None:
            run.summoned_at = now(s.tick)
        return self.battle

    def battle(self, s, run):
        config = self.settings
        capture = CaptureHook(config)
        s.tick.state['battle_attacks'] = run.attacks
        result = yield from fight(s, config, page=lambda tick: operation(tick) or summon_page(tick)
                or on_map(tick),
            start=lambda session: challenge(session, '契灵',
                ('组队挑战',) if config.mode == 'leader' else ('挑战',)),
            success=('契灵达摩结算',), intermediate=('通用胜利结算',),
            hook=capture.run, max_misses=4, member=config.mode == 'member')
        run.attacks += int(result.entered)
        if result.outcome is not Outcome.SUCCESS:
            run.failed = True
            run.reason = result.reason or 'battle failed'
            return self.cleanup
        run.completed += 1
        if capture.intermediate_used:
            run.reason = 'intermediate compass settled; stop as legacy'
            return self.cleanup
        return self.start

    def cleanup(self, s, run):
        s.tick.state['team_finishing'] = True
        yield from navigate(s, self.navigator, Scene.EXPLORE, self.settings.wait_timeout_ms)
        return self.finish(Status.FAILED if run.failed else Status.COMPLETED, run.reason,
                           completed=run.completed, attacks=run.attacks, searches=run.entry.searches,
                           target=self.settings.times)
