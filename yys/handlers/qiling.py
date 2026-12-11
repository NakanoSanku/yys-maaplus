"""Qiling map entry, team creation and contract task execution."""

from dataclasses import dataclass, field, replace
from enum import Enum, auto

from maaplus import CONTINUE

from yys.console import squad
from yys.contract_regions import ContractRegion
from yys.decisions import QilingMapAction, qiling_map, qiling_map_action, steady_box
from yys.logic import explain
from yys.navigation import Scene
from yys.presets import apply, CONTRACT_PRESET_ENTRY, INVESTIGATION_PRESET_ENTRY
from yys.steps import InputGate, Outcome, boxes, now, region_box, require_transition, stable, wait_for
from yys.team_invites import FriendInvitation
from yys.ui import any_hit, click, locator
from yys.ui.screens.battle.battle_reminder_dialog import qiling_stock_warning
from yys.ui.screens.qiling.qiling_compass_exchange import QilingCompassExchangeUI
from yys.ui.screens.qiling.qiling_map import QilingMapUI, confirmed_target_count, map_overlay_open
from yys.ui.screens.qiling.qiling_search_settings import search_settings_open
from yys.ui.screens.qiling.qiling_team_room import team_room
from .common import CountedHandler, HandlerRun, Status, navigate
from .dungeon import BattleResult, Hook, Phase, PRE_BATTLE, challenge, fight, lock
from .investigation import observed_search_mode, SEARCH_CARDS_EXHAUSTED
from .qiling_capture import (
    COMPASS_PATH as COMPASS_PATH,
    COMPASS_PORTRAITS as COMPASS_PORTRAITS,
    COMPASS_STOCK_REQUIRED,
    CaptureHook,
    compass_line as compass_line,
    contract_target,
    dismiss_compass_warning,
    operation,
    verify_contract_target,
)
from .team import (INVITE_ONLY_REQUIRED, RETURN_EXPLORE_PHASE, WAIT_INVITATION_PHASE, WAIT_TEAMMATES_PHASE,
                   InviteOnlyRoomRequired, invite_only, verify_invite_only, wait_for_invited_room)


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


class RoomEntry(Enum):
    EXISTING = auto()
    CREATED = auto()
    COMPASS_LOW = auto()


def privacy_dialog(tick):
    return (any_hit(tick, 'qiling_team_create', ('不公开_未勾选', '不公开_已勾选'))
            and bool(tick.match(locator('qiling_team_create', '创建标题'))))


def teammate(tick):
    return any_hit(tick, 'qiling_team_room', ('队友等级框',))


def friend_panel_open(tick):
    return bool(tick.match(locator('qiling_friend_invite', '邀请')))


def check_team_start(tick):
    if not team_room(tick):
        return '已离开契灵组队房间，请通过邀请入队'
    if not invite_only(tick):
        return INVITE_ONLY_REQUIRED
    return None


def verify_team_challenge(tick):
    if reason := check_team_start(tick):
        raise RuntimeError(reason)
    if not teammate(tick):
        raise RuntimeError('开战前未确认契灵队友仍在房间')


def create(s, config):
    if team_room(s.tick):
        verify_invite_only(s.tick)
        return RoomEntry.EXISTING
    if not config.create_room:
        raise RuntimeError('Qiling room creation disabled')
    yield from require_transition(s, '契灵', '求援',
                                  lambda tick: privacy_dialog(tick) or qiling_stock_warning(tick))
    if not privacy_dialog(s.tick):
        return RoomEntry.COMPASS_LOW
    if not s.tick.match(locator('qiling_team_create', '不公开_已勾选')):
        yield from require_transition(s, '契灵', '不公开_未勾选',
            lambda tick: privacy_dialog(tick) and tick.match(locator('qiling_team_create', '不公开_已勾选')))
    yield from require_transition(s, '契灵', '不公开_已勾选', team_room)
    if not (yield from wait_for(s, invite_only, min(config.wait_timeout_ms, 5000))):
        raise InviteOnlyRoomRequired()
    return RoomEntry.CREATED


# 平安京 portraits, left to right: 镇墓兽, 火灵, 茨球, 小黑 (legacy click regions).
TARGET_REGIONS = ((220, 474, 272, 541), (429, 500, 474, 562), (677, 488, 717, 525), (939, 470, 982, 520))
MAX_OPEN_ATTEMPTS = 3


def on_map(tick):
    return (bool(tick.match(QilingMapUI.qiling_title)) and not search_settings_open(tick)
            and not map_overlay_open(tick) and not operation(tick))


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
        self.search_limit = config.search_attack_limit if config.mode == 'single' and config.target_policy == 'search' else 0
        self.search_battle: BattleResult | None = None
        self.search_entry_timed_out = False
        self.stop_reason = ''
        self.available = None
        self.targets = config.targets or (config.target,)
        self.target = self.targets[0]
        self.region = ContractRegion()
        self.cross_region = any(not qiling_map(target)[0] for target in self.targets)
        self.mode_gate = InputGate()

    @property
    def search_limit_reached(self):
        return self.search_limit > 0 and self.searches >= self.search_limit

    def run(self, s):
        candidate = 0
        scan_complete = len(self.targets) == 1
        self.target = self.targets[0]
        started = now(s.tick)
        previous = (None, ())
        open_attempts = 0
        search_preset_ready = False
        while True:
            if (paused_at := s.tick.state.pop('network_resumed_from', None)) is not None:
                started += max(0, now(s.tick) - max(started, paused_at))
                previous = (None, ())
                self.region = ContractRegion()
            if now(s.tick) - started >= self.config.wait_timeout_ms:
                break
            if self.config.mode == 'single' and qiling_stock_warning(s.tick):
                verify_contract_target(s.tick, self.target)
                return None
            if operation(s.tick):
                if self.config.mode == 'leader' and team_room(s.tick):
                    return None
                active = contract_target(s.tick)
                if active == self.target:
                    explain(s.tick, f'已确认结契目标「{active}」', target=active)
                    return None
                if active is not None or team_room(s.tick):
                    self.navigator.ensure(Scene.CONTRACT_SELECT, s.tick)
                    previous = (None, ())
                    search_preset_ready = False
                yield CONTINUE
                continue
            if summon_page(s.tick):
                self.stop_reason = 'unexpected 召唤 page on the new map'
                return Status.FAILED
            in_heian, index = qiling_map(self.target)
            map_visible = on_map(s.tick)
            if not map_visible and not s.tick.match(QilingMapUI.地域页标题):
                self.navigator.ensure(Scene.CONTRACT_SELECT, s.tick)
                previous = (None, ())
                search_preset_ready = False
                yield CONTINUE
                continue
            if self.cross_region or self.region.current or self.region.submitted or self.region.observed(s.tick) or s.tick.match(QilingMapUI.地域页标题):
                if not self.region.select(s.tick, '平安京' if in_heian else '逢魔之原', map_visible=map_visible):
                    previous = (None, ())
                    yield CONTINUE
                    continue
            count = confirmed_target_count(s.tick, index)
            # Use the two count observations to check the search button's position as well.
            previous_count, previous_search = previous
            searching = count == 0 and scan_complete and self.config.target_policy == 'search' and not self.search_limit_reached
            search_boxes = boxes(s.tick.match(QilingMapUI.qiling_search)) if searching else ()
            previous = (count, search_boxes)
            # Opening an available target costs no stamina. The detail name must match.
            # Empty slots still need two observations before starting a search battle.
            if count is None or (count == 0 and count != previous_count):
                yield CONTINUE
                continue
            if count == 0 and not scan_complete:
                candidate += 1
                if candidate == len(self.targets):
                    scan_complete = True
                    candidate = 0
                self.target = self.targets[candidate]
                previous = (None, ())
                started = now(s.tick)
                continue
            if count == 0 and not searching:
                self.available = 0
                labels = '、'.join(self.targets)
                self.stop_reason = (f'已达探查上限 {self.search_limit} 场，地图暂无可结契的「{labels}」'
                                    if self.search_limit_reached else f'地图暂无可结契的「{labels}」')
                return Status.SKIPPED
            action = qiling_map_action(count)
            if action is QilingMapAction.CONTRACT:
                if open_attempts >= MAX_OPEN_ATTEMPTS:
                    raise RuntimeError('Qiling target did not open its 结契 page')
                if open_attempts == 0 and self.search_attacks:
                    explain(s.tick, f'探查 {self.search_attacks} 次后找到「{self.target}」',
                            available=count, searches=self.search_attacks)
                s.tick.click_area(region_box(TARGET_REGIONS[index]))
                open_attempts += 1
                yield CONTINUE
                yield from wait_for(s, operation, 5000)
                continue
            mode, toggle = observed_search_mode(s.tick)
            requested = self.config.search_mode
            if (requested == 'fivefold' or (requested == 'current' and mode == 'fivefold')) and s.tick.match(QilingMapUI.强力探查符为零):
                self.stop_reason = SEARCH_CARDS_EXHAUSTED
                return Status.SKIPPED
            if requested != 'current' and requested != mode:
                if toggle is not None:
                    self.mode_gate.target(s.tick, ('探查倍率', mode), toggle, limit=2)
                previous = (None, ())
                yield CONTINUE
                continue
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
                explain(s.tick, f'已探查 {self.search_attacks} 次，仍未发现「{self.target}」',
                        searches=self.search_attacks)
            confirmed = None
            if 'network_resumed_from' not in s.tick.state:
                target = steady_box(previous_search, search_boxes)
                if target is not None:
                    confirmed = (s.tick, target)
            result = BattleResult()
            if self.config.mode == 'single':
                self.search_battle = result
            try:
                result = yield from fight(s, self.config, page=on_map,
                                          start=lambda session: start_search(session, confirmed),
                                          success=('探查结算', '契灵达摩结算'),
                                          intermediate=('通用胜利结算',), hook=self.search_card_prompt, max_misses=4,
                                          progress=result,
                                          entry_timeout_ms=self.config.wait_timeout_ms if self.search_limit else 0)
            finally:
                self.search_battle = None
                self.search_attacks += int(result.entered)
                self.searches += int(result.entered)
            if result.outcome is not Outcome.SUCCESS:
                if self.stop_reason == SEARCH_CARDS_EXHAUSTED:
                    return Status.SKIPPED
                self.search_entry_timed_out = result.entry_timed_out
                self.stop_reason = (f'提交探查后 {self.config.wait_timeout_ms / 1000:g} 秒内未确认入战'
                                    if result.entry_timed_out else result.reason or '探查战斗未完成')
                return Status.FAILED
            previous = (None, ())
            candidate = 0
            self.target = self.targets[0]
            scan_complete = len(self.targets) == 1
            started = now(s.tick)
        raise TimeoutError(f'无法确认「{self.target}」的地图数量或进入结契页')

    def search_card_prompt(self, s, phase):
        if phase in PRE_BATTLE and s.tick.match(QilingMapUI.强力探查符标题):
            self.stop_reason = SEARCH_CARDS_EXHAUSTED
            yield CONTINUE
            return Hook.STOP
        return Hook.NONE


@dataclass
class QilingRun(HandlerRun):
    invitation: FriendInvitation = field(default_factory=FriendInvitation)
    completed: int = 0
    capture_failures: int = 0
    attacks: int = 0
    reason: str = ''
    status: Status = Status.COMPLETED
    preset_done: bool = False
    summoned_at: float | None = None
    rooms_created: int = 0
    room_verified: bool = False
    entry: MapEntry | None = None


class QilingHandler(CountedHandler):
    run_type = QilingRun

    def __init__(self, settings, navigator, investigation=None):
        super().__init__(settings, navigator)
        self.investigation = investigation

    @property
    def current_phase(self):
        run = self.last_run
        if run is None:
            return None
        phase = run.phase
        if phase == self.cleanup:
            return RETURN_EXPLORE_PHASE
        if self.settings.mode != 'single':
            if phase == self.start and self.settings.mode == 'member':
                return WAIT_INVITATION_PHASE
            return WAIT_TEAMMATES_PHASE if phase == self.wait_teammate else None
        if phase == self.find_target and run.entry and run.entry.search_battle:
            return {
                Phase.START: 'QILING_SEARCH_PREPARE',
                Phase.STARTING: 'QILING_SEARCH_ENTER',
                Phase.BATTLE: 'QILING_SEARCH_BATTLE',
                Phase.RESULT: 'QILING_SEARCH_RESULT',
            }[run.entry.search_battle.phase]
        return {
            self.start: 'QILING_ENTRY',
            self.find_target: 'QILING_MAP',
            self.prepare_battle: 'QILING_CONTRACT_PREPARE',
            self.battle: 'QILING_CONTRACT',
        }.get(phase)

    def start(self, s, run):
        config = self.settings
        if run.entry is None:
            run.entry = MapEntry(config, self.navigator, self.investigation)
        if run.completed + run.capture_failures >= config.times:
            return self.cleanup
        if squad.bound():
            status, _ = yield from squad.round_boundary()
            if status != 'ready':
                run.status, run.reason = Status.FAILED, '成员已完成或无法继续，小队已结束'
                return self.cleanup
        s.tick.state.pop('battle_phase', None)
        if config.mode == 'member' and not (yield from wait_for_invited_room(s, team_room, config.teammate_wait_seconds)):
            run.status = Status.SKIPPED
            run.reason = f'等候契灵邀请超过 {config.teammate_wait_seconds} 秒，请手动接受指定队友的邀请'
            return self.contract_result(run)
        if config.mode == 'leader' and friend_panel_open(s.tick):
            run.status, run.reason = Status.SKIPPED, '请在游戏内完成手动邀请后再次启动'
            return self.contract_result(run)
        if config.mode != 'single' and team_room(s.tick):
            if not invite_only(s.tick):
                run.status, run.reason = Status.FAILED, INVITE_ONLY_REQUIRED
                return self.contract_result(run)
            run.room_verified = True
            if config.preset_enabled and not run.preset_done:
                entry = ('team_room', '队伍预设')
                if not s.tick.match(locator(*entry)):
                    run.status, run.reason = Status.FAILED, '未识别到队伍预设入口，请在求援建房前应用契灵预设'
                    return self.contract_result(run)
                yield from apply(s, config.preset, entry=entry)
                run.preset_done = True
            return self.battle if config.mode == 'member' else self.wait_teammate
        if config.mode == 'leader' and not config.create_room:
            run.status, run.reason = Status.SKIPPED, '请先创建或通过邀请进入契灵房间'
            return self.contract_result(run)
        if config.mode == 'leader' and (qiling_stock_warning(s.tick)
                                        or s.tick.match(QilingCompassExchangeUI.万象式盘标题)):
            return self.stock_unavailable
        if not (operation(s.tick) or on_map(s.tick)):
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
            run.status = (Status.COMPLETED if terminal is Status.SKIPPED and run.entry.search_limit_reached
                          and run.completed else terminal)
            if run.entry.search_entry_timed_out:
                return self.contract_result(run)
            return self.cleanup
        return self.prepare_battle

    def prepare_battle(self, s, run):
        config = self.settings
        if config.mode == 'leader' and qiling_stock_warning(s.tick):
            return self.stock_unavailable
        if config.mode == 'single' and qiling_stock_warning(s.tick):
            if config.preset_enabled and not run.preset_done:
                raise RuntimeError('未应用本次任务的结契预设，请退出式盘余量提示后重试')
            return self.battle
        if config.summon_enabled and run.summoned_at is not None and now(s.tick) - run.summoned_at >= 1800000:
            if click(s.tick, 'qiling_summon', '召唤按钮'):
                run.summoned_at = now(s.tick)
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
            try:
                entry = yield from create(s, config)
            except InviteOnlyRoomRequired:
                run.status, run.reason = Status.FAILED, INVITE_ONLY_REQUIRED
                return self.cleanup
            if entry is RoomEntry.COMPASS_LOW:
                return self.stock_unavailable
            created = entry is RoomEntry.CREATED
            run.rooms_created += int(created)
            run.room_verified = True
            self.explain(s, '已确认契灵仅邀请房间，等候队长手动邀请指定队友', created=created)
            if config.summon_enabled and run.summoned_at is None:
                run.summoned_at = now(s.tick)
            return self.wait_teammate
        else:
            if config.lock_team:
                yield from lock(s, '契灵', ('契灵解锁',), ('契灵上锁',), config.wait_timeout_ms)
        if config.summon_enabled and run.summoned_at is None:
            run.summoned_at = now(s.tick)
        return self.battle

    def wait_teammate(self, s, run):
        def joined(tick):
            if friend_panel_open(tick):
                run.invitation.step(tick, self.settings, qiling=True, panel=True)
                return False
            if not team_room(tick):
                return False
            verify_invite_only(tick)
            squad.room_ready(publish=True)
            if teammate(tick):
                return True
            run.invitation.step(tick, self.settings, qiling=True)
            return False

        try:
            remaining = self.settings.teammate_wait_seconds * 1000
            while remaining > 0:
                status, generation = yield from squad.round_boundary()
                if status != 'ready':
                    run.status, run.reason = Status.FAILED, '成员已完成或无法继续，小队已结束'
                    return self.cleanup
                if generation != s.state.get('squad_invite_generation', 0):
                    run.invitation.sent.clear()
                    s.state['squad_invite_generation'] = generation
                if joined(s.tick):
                    run.invitation = FriendInvitation()
                    return self.battle
                before = now(s.tick)
                yield CONTINUE
                remaining -= max(0, now(s.tick) - before)
        except InviteOnlyRoomRequired:
            run.status, run.reason = Status.FAILED, INVITE_ONLY_REQUIRED
            return self.cleanup
        run.status = Status.SKIPPED
        run.reason = f'等候契灵队友超过 {self.settings.teammate_wait_seconds} 秒，请手动邀请指定队友'
        if friend_panel_open(s.tick):
            return self.contract_result(run)
        return self.cleanup

    def stock_unavailable(self, s, run):
        yield from dismiss_compass_warning(s)
        run.status, run.reason = Status.SKIPPED, COMPASS_STOCK_REQUIRED
        return self.cleanup

    def battle(self, s, run):
        config = replace(self.settings, target=run.entry.target)
        if squad.bound():
            status, _ = yield from squad.round_boundary()
            if status != 'ready':
                run.status, run.reason = Status.FAILED, '成员已完成或无法继续，小队已结束'
                return self.cleanup
        capture = CaptureHook(config)
        if config.mode == 'single':
            def verify(tick):
                verify_contract_target(tick, config.target)
        else:
            verify = verify_team_challenge
        s.tick.state['battle_attacks'] = run.attacks
        result = yield from fight(s, config, page=lambda tick: operation(tick) or summon_page(tick)
                or on_map(tick) or (config.mode != 'single' and team_room(tick))
                or (config.mode == 'member' and self.navigator.is_scene(Scene.EXPLORE, tick)),
            start=lambda session: challenge(session, '契灵',
                ('组队挑战',) if config.mode == 'leader' else ('挑战',), verify=verify),
            success=('契灵达摩结算',), intermediate=('通用胜利结算',),
            hook=capture.run, max_misses=4, member=config.mode == 'member',
            check_start=check_team_start if config.mode != 'single' else None)
        run.attacks += int(result.entered)
        if result.outcome is not Outcome.SUCCESS:
            if squad.bound() and result.recovered_to_home and not result.entered:
                return self.start
            if (not result.entered and config.mode == 'member' and config.accept_invites == 'auto_trusted'
                    and self.navigator.is_scene(Scene.EXPLORE, s.tick)):
                return self.start
            run.status = Status.FAILED
            run.reason = result.reason or f'「{config.target}」结契战败'
            return self.cleanup
        if config.mode == 'single' and not capture.captured:
            if not capture.capture_failed:
                run.status = Status.FAILED
                run.reason = f'「{config.target}」战斗已结算，未确认捕获成功'
                return self.cleanup
            run.capture_failures += 1
            run.reason = f'「{config.target}」战斗获胜，游戏提示结契失败'
            self.explain(s, run.reason, capture_failures=run.capture_failures)
            if config.stop_on_capture_fail:
                run.status = Status.COMPLETED if run.completed else Status.SKIPPED
                return self.cleanup
            return self.start
        run.completed += 1
        run.reason = ''
        return self.start

    def cleanup(self, s, run):
        yield from navigate(s, self.navigator, Scene.EXPLORE, self.settings.wait_timeout_ms)
        return self.contract_result(run)

    def contract_result(self, run):
        details = {
            'completed': run.completed, 'attacks': run.attacks, 'searches': run.entry.searches, 'target': self.settings.times,
        }
        if run.entry.search_limit:
            details['search_attack_limit'] = run.entry.search_limit
        if run.entry.available is not None:
            details.update(target_name=run.entry.target, available=run.entry.available)
        if run.capture_failures:
            details['capture_failures'] = run.capture_failures
        if self.settings.mode != 'single':
            details.update(invite_only_room=run.room_verified, rooms_created=run.rooms_created,
                           teammate_wait_seconds=self.settings.teammate_wait_seconds)
        status = Status.COMPLETED if run.status is Status.SKIPPED and run.completed else run.status
        return self.finish(status, run.reason, **details)
