"""Task-local policies, state and execution for qiling."""
from dataclasses import dataclass, field

from maaplus import CONTINUE, NavigationState, path
from yys.logic import explain
from yys.ui import any_hit, click, click_any, GROUPS, locator
from yys.steps import now
from yys.steps import boxes, region_box, wait_for, require_transition, stable
from yys.handlers.dungeon import Hook, Phase, fight
from yys.ui.screens.qiling.qiling_compass import QilingCompassUI
from yys.ui.screens.qiling.qiling_map import QilingMapUI, map_overlay_open
from yys.ui.screens.qiling.qiling_search_settings import search_settings_open
from yys.navigation import Scene
from yys.decisions import QilingMapAction, parse_qiling_count, qiling_map, qiling_map_action, steady_box
from yys.steps import Outcome
from yys.handlers.common import CountedHandler, HandlerRun, Status, navigate
from yys.handlers.dungeon import lock, challenge
from yys.steps import apply, CONTRACT_PRESET_ENTRY, INVESTIGATION_PRESET_ENTRY


def operation(tick):
    return any_hit(tick, '契灵', ('挑战', '契灵上锁', '契灵解锁', '求援', '组队挑战', '点击加号'))


def summon_page(tick):
    return any_hit(tick, 'qiling_summon', ('全部召唤', '鸣契召唤'))


def summon_destination(tick):
    if tick.match(locator('battle_reminder_dialog', '契灵_确定')) or summon_page(tick):
        return None
    if operation(tick):
        return None if tick.match(locator('preset', '结契预设滑块')) else Scene.CONTRACT
    if on_map(tick):
        return Scene.CONTRACT_SELECT
    return None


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
    stone_offer = locator('qiling_stone_dialog', '购买鸣契石')
    if not s.tick.match(stone_offer) and click(s.tick, 'battle_reminder_dialog', '契灵_确定'):
        yield CONTINUE
    deadline = now(s.tick) + config.wait_timeout_ms
    previous = None
    while not s.tick.match(stone_offer):
        destination = summon_destination(s.tick)
        if destination is not None and destination is previous:
            return True
        if now(s.tick) >= deadline:
            raise TimeoutError('鸣契后未确认返回地图或结契界面')
        previous = destination
        yield CONTINUE

    s.tick.click_area((925, 211, 215, 271))  # Dismiss the stone offer via its backdrop.
    yield CONTINUE
    timeout = min(config.wait_timeout_ms, 5000)
    close = locator('qiling_challenge', '契灵红叉')
    if not (yield from wait_for(s, lambda tick: not tick.match(stone_offer)
                               and (tick.match(close) or summon_destination(tick)), timeout)):
        raise TimeoutError('未确认购买鸣契石弹窗已关闭')
    if click(s.tick, 'qiling_challenge', '契灵红叉'):
        yield CONTINUE
        if not (yield from wait_for(s, lambda tick: not tick.match(stone_offer) and summon_destination(tick),
                                   timeout)):
            raise TimeoutError('退出召唤后未确认返回地图或结契界面')
    return summon_destination(s.tick) is Scene.CONTRACT


COMPASS_PORTRAITS = ((640, 145), (847, 292), (768, 535), (510, 535), (432, 291))
COMPASS_PATH = path.linear(16)


def compass_line(tick):
    start = 0
    if recommendation := tick.match(QilingCompassUI.连线推荐):
        x, y, width, height = recommendation.box
        center_x, center_y = x + width / 2, y + height / 2
        start = min(range(len(COMPASS_PORTRAITS)), key=lambda index: (
            (COMPASS_PORTRAITS[index][0] - center_x) ** 2 + (COMPASS_PORTRAITS[index][1] - center_y) ** 2))
    return tuple(COMPASS_PORTRAITS[(start + offset) % len(COMPASS_PORTRAITS)] for offset in range(3))


class CaptureHook:
    def __init__(self, config):
        self.config = config
        self.compass_since = None
        self.compass_wait_reported = False
        self.compass_selected = False
        self.intermediate_used = False
        self.line_submitted = False
        self.retry_at_count = 0
        self.captured = False
        self.capture_failed = False

    def run(self, s, phase):
        if phase is Phase.START and operation(s.tick):
            return Hook.NONE
        caught = locator('qiling_caught', '捕获成功_图色')
        if s.tick.match(caught):
            if not self.captured:
                explain(s.tick, f'捕获成功 · {self.config.target}')
                self.captured = True
            reward = locator('结算', 'settlements/契灵达摩结算')
            for _ in range(3):
                if not s.tick.match(caught):
                    break
                s.tick.click_area((41, 533, 516, 170))
                retry_at = now(s.tick) + 1000
                yield CONTINUE
                # The result can be visible behind a receipt that did not close.
                while now(s.tick) < retry_at:
                    if not s.tick.match(caught) and s.tick.match(reward):
                        break
                    yield CONTINUE
            self.compass_since = None
            return Hook.HANDLED
        if self.config.intermediate_compass and s.tick.match(QilingCompassUI.连线三名):
            if not self.line_submitted and (yield from stable(s, QilingCompassUI.连线三名, 3000)):
                if s.tick.swipe(compass_line(s.tick), duration=650, interpolation=COMPASS_PATH):
                    self.line_submitted = True
                    self.compass_selected = True
                    self.intermediate_used = True
                    explain(s.tick, '已输入中级式盘的三式神连线')
                yield CONTINUE
                return Hook.HANDLED
            return Hook.NONE
        if s.tick.match(locator('qiling_challenge', '放弃结契')):
            return (yield from self.rejected(s))
        if not self.compass_selected and any_hit(s.tick, 'qiling_compass', ('中级罗盘_图色',)):
            if self.compass_since is None:
                self.compass_since = now(s.tick)
            elif now(s.tick) - self.compass_since >= 15000:
                if not self.config.intermediate_compass:
                    if not self.compass_wait_reported:
                        self.compass_wait_reported = True
                        explain(s.tick, '等待选择式盘 · 自动使用中级式盘未开启')
                    return Hook.NONE
                if s.tick.click_area(region_box(GROUPS['契灵'].DATA['中级罗盘点击区域'])):
                    self.compass_selected = True
                    self.intermediate_used = True
                    yield CONTINUE
                    return Hook.HANDLED
        return Hook.NONE

    def rejected(self, s):
        if self.config.mode == 'single' and self.config.intermediate_compass and self.intermediate_used:
            again = s.tick.match(QilingCompassUI.再次结契)
            count = s.tick.match(QilingCompassUI.连续结契次数) if again else None
            if count and count.text:
                current, maximum = (int(part.strip().removesuffix('次')) for part in count.text.split('/'))
                if current < maximum:
                    if current > self.retry_at_count and again.click():
                        self.retry_at_count = current
                        self.compass_selected = self.line_submitted = False
                        self.compass_since = None
                        explain(s.tick, f'第 {current}/{maximum} 次结契失败，已点击再次结契')
                        yield CONTINUE
                        return Hook.HANDLED
                    return Hook.NONE
        if click(s.tick, 'qiling_challenge', '放弃结契'):
            self.capture_failed = True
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
SEARCH_CARDS_EXHAUSTED = '强力探查符已用完，当前开启五倍探查'


def on_map(tick):
    return (bool(tick.match(QilingMapUI.qiling_title)) and not search_settings_open(tick)
            and not map_overlay_open(tick) and not operation(tick))


def target_count(tick, index):
    hit = tick.match(getattr(QilingMapUI, f'qiling_count_{index}'))
    return parse_qiling_count(hit.text if hit else '')


def confirmed_target_count(tick, index):
    count = target_count(tick, index)
    if count or tick.match(getattr(QilingMapUI, f'qiling_empty_{index}')):
        return count
    return None


def start_search(s, confirmed=None):
    # Reuse the target only if the battle guards left the same frame current.
    if confirmed is not None and confirmed[0] is s.tick:
        target = confirmed[1]
    else:
        target = yield from stable(s, QilingMapUI.qiling_search, 3000)
    return target is not None and bool(s.tick.click_area(target))


class MapEntry:
    """Bring the flow to the target's 结契 page, using 探查 while it has not been found."""

    def __init__(self, config, navigator, investigation=None):
        self.config = config
        self.navigator = navigator
        self.investigation = investigation
        self.searches = 0
        self.search_attacks = 0
        self.stop_reason = ''

    def run(self, s):
        in_heian, index = qiling_map(self.config.target)
        if not in_heian:
            self.stop_reason = '逢魔之原 targets need the new 地域 panel, which is not ported'
            return Status.NOT_PORTED
        started = now(s.tick)
        previous = (None, ())
        open_attempts = 0
        search_preset_ready = False
        while now(s.tick) - started < self.config.wait_timeout_ms:
            if operation(s.tick):
                return None
            if summon_page(s.tick):
                self.stop_reason = 'unexpected 召唤 page on the new map'
                return Status.FAILED
            if not on_map(s.tick):
                self.navigator.ensure(Scene.CONTRACT_SELECT, s.tick)
                previous = (None, ())
                search_preset_ready = False
                yield CONTINUE
                continue
            count = confirmed_target_count(s.tick, index)
            # Use the two count observations to check the search button's position as well.
            previous_count, previous_search = previous
            search_boxes = boxes(s.tick.match(QilingMapUI.qiling_search)) if count == 0 else ()
            previous = (count, search_boxes)
            if count is None or count != previous_count:
                yield CONTINUE
                continue
            action = qiling_map_action(count)
            if action is QilingMapAction.CONTRACT:
                if open_attempts >= MAX_OPEN_ATTEMPTS:
                    raise RuntimeError('Qiling target did not open its 结契 page')
                if open_attempts == 0 and self.search_attacks:
                    explain(s.tick, f'探查 {self.search_attacks} 次后找到「{self.config.target}」',
                            available=count, searches=self.search_attacks)
                s.tick.click_area(region_box(TARGET_REGIONS[index]))
                open_attempts += 1
                yield CONTINUE
                yield from wait_for(s, operation, 5000)
                continue
            if s.tick.match(QilingMapUI.五倍已选) and s.tick.match(QilingMapUI.强力探查符为零):
                self.stop_reason = SEARCH_CARDS_EXHAUSTED
                return Status.SKIPPED
            if self.investigation and self.investigation.preset_enabled and not search_preset_ready:
                yield from apply(s, self.investigation.preset, entry=INVESTIGATION_PRESET_ENTRY)
                if self.investigation.lock_team:
                    yield from lock(s, '探查', ('探查解锁',), ('探查上锁',), self.config.wait_timeout_ms)
                search_preset_ready = True
                previous = (None, ())
                started = now(s.tick)
                yield CONTINUE
                continue
            if self.search_attacks and self.search_attacks % 5 == 0:
                explain(s.tick, f'已探查 {self.search_attacks} 次，仍未发现「{self.config.target}」',
                        searches=self.search_attacks)
            confirmed = None
            if 'network_resumed_from' not in s.tick.state:
                target = steady_box(previous_search, search_boxes)
                if target is not None:
                    confirmed = (s.tick, target)
            result = yield from fight(s, self.config, page=on_map,
                                      start=lambda session: start_search(session, confirmed),
                                      success=('探查结算', '契灵达摩结算'),
                                      intermediate=('通用胜利结算',), hook=self.search_card_prompt, max_misses=4)
            self.search_attacks += int(result.entered)
            self.searches += int(result.entered)
            if result.outcome is not Outcome.SUCCESS:
                if self.stop_reason == SEARCH_CARDS_EXHAUSTED:
                    return Status.SKIPPED
                self.stop_reason = result.reason or 'search battle failed'
                return Status.FAILED
            previous = (None, ())
            started = now(s.tick)
        raise TimeoutError(f'无法确认「{self.config.target}」的地图数量或进入结契页')

    def search_card_prompt(self, s, phase):
        if phase is Phase.START and s.tick.match(QilingMapUI.强力探查符标题):
            self.stop_reason = SEARCH_CARDS_EXHAUSTED
            yield CONTINUE
            return Hook.STOP
        return Hook.NONE


@dataclass
class QilingRun(HandlerRun):
    completed: int = 0
    attacks: int = 0
    reason: str = ''
    status: Status = Status.COMPLETED
    preset_done: bool = False
    summoned_at: float | None = None
    invitation: Invite = field(default_factory=Invite)
    entry: MapEntry | None = None


class QilingHandler(CountedHandler):
    run_type = QilingRun

    def __init__(self, settings, navigator, investigation=None):
        super().__init__(settings, navigator)
        self.investigation = investigation

    def start(self, s, run):
        if run.entry is None:
            run.entry = MapEntry(self.settings, self.navigator, self.investigation)
            s.tick.state['team_finishing'] = False
        if run.completed >= self.settings.times:
            return self.cleanup
        if self.settings.mode == 'member':
            return self.battle
        s.tick.state.pop('battle_phase', None)
        yield CONTINUE
        return self.find_target

    def find_target(self, s, run):
        try:
            terminal = yield from run.entry.run(s)
        finally:
            if run.entry.search_attacks and self.investigation and self.investigation.preset_enabled:
                run.preset_done = False
            run.attacks += run.entry.search_attacks
            run.entry.search_attacks = 0
        if terminal is not None:
            run.reason = run.entry.stop_reason
            run.status = terminal
            return self.cleanup
        return self.prepare_battle

    def prepare_battle(self, s, run):
        config = self.settings
        if config.auto_summon and run.summoned_at is not None and now(s.tick) - run.summoned_at >= 1800000:
            run.summoned_at = now(s.tick)
            if click(s.tick, 'qiling_summon', '召唤按钮'):
                yield CONTINUE
                if (yield from wait_for(s, summon_page)):
                    if not (yield from summon(s, config)):
                        run.reason = 'no summoning stones/targets'
                        return self.cleanup
                    run.summoned_at = now(s.tick)
                    if on_map(s.tick):
                        return self.find_target
        if config.preset_enabled and not run.preset_done:
            yield from apply(s, config.preset, entry=CONTRACT_PRESET_ENTRY)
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
            run.status = Status.FAILED
            run.reason = result.reason or f'「{config.target}」结契战败'
            return self.cleanup
        if config.mode == 'single' and not capture.captured:
            run.status = Status.FAILED
            run.reason = (f'「{config.target}」战斗获胜，游戏提示结契失败' if capture.capture_failed
                          else f'「{config.target}」战斗已结算，未确认捕获成功')
            return self.cleanup
        run.completed += 1
        if capture.intermediate_used:
            run.reason = '已使用中级式盘并结算'
            return self.cleanup
        return self.start

    def cleanup(self, s, run):
        s.tick.state['team_finishing'] = True
        yield from navigate(s, self.navigator, Scene.EXPLORE, self.settings.wait_timeout_ms)
        return self.finish(run.status, run.reason,
                           completed=run.completed, attacks=run.attacks, searches=run.entry.searches,
                           target=self.settings.times)
