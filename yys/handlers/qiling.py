"""Task-local policies, state and execution for qiling."""
from dataclasses import dataclass
from enum import Enum, auto

from maaplus import CONTINUE, path
from yys.logic import explain
from yys.ui import any_hit, click, GROUPS, locator
from yys.steps import now
from yys.steps import boxes, ocr_rows, region_box, wait_for, require_transition, stable
from yys.handlers.dungeon import BattleResult, Hook, Phase, PRE_BATTLE, fight
from yys.ui.screens.battle.battle_reminder_dialog import BattleReminderDialogUI, qiling_stock_warning
from yys.ui.screens.qiling.qiling_challenge import QilingChallengeUI
from yys.ui.screens.qiling.qiling_compass import QilingCompassUI
from yys.ui.screens.qiling.qiling_compass_exchange import CLICK_AREAS as COMPASS_EXCHANGE_AREAS, QilingCompassExchangeUI
from yys.ui.screens.qiling.qiling_map import QilingMapUI, confirmed_target_count, map_overlay_open
from yys.ui.screens.qiling.qiling_search_settings import search_settings_open
from yys.ui.screens.qiling.qiling_team_room import team_room
from yys.navigation import Scene
from yys.decisions import QilingMapAction, qiling_map, qiling_map_action, steady_box
from yys.steps import Outcome
from yys.handlers.common import CountedHandler, HandlerRun, Status, navigate
from yys.handlers.dungeon import lock, challenge
from yys.presets import apply, CONTRACT_PRESET_ENTRY, INVESTIGATION_PRESET_ENTRY
from .investigation import SEARCH_CARDS_EXHAUSTED
from .team import (INVITE_ONLY_REQUIRED, RETURN_EXPLORE_PHASE, WAIT_INVITATION_PHASE, WAIT_TEAMMATES_PHASE,
                   InviteOnlyRoomRequired, invite_only, verify_invite_only, wait_for_invited_room)


def operation(tick):
    return any_hit(tick, '契灵', ('挑战', '契灵上锁', '契灵解锁', '求援', '组队挑战', '点击加号'))


def contract_target(tick):
    rows = ocr_rows(tick.match(QilingChallengeUI.契灵名称))
    return rows[0][0] if len(rows) == 1 else None


def verify_contract_target(tick, target):
    actual = contract_target(tick)
    if actual != target:
        raise RuntimeError(f'结契前未确认指定目标「{target}」，当前识别为「{actual or "未知"}」')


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
        if phase is Phase.START:
            if self.config.mode == 'single' and qiling_stock_warning(s.tick):
                return (yield from self.continue_challenge(s))
            if operation(s.tick):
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

    def continue_challenge(self, s):
        for _ in range(2):
            if not qiling_stock_warning(s.tick):
                break
            verify_contract_target(s.tick, self.config.target)
            click(s.tick, 'battle_reminder_dialog', '契灵_继续挑战')
            yield CONTINUE
            if (yield from wait_for(s, lambda tick: not tick.match(BattleReminderDialogUI.契灵_继续挑战)
                                    and not operation(tick), 4000)):
                explain(s.tick, '已按当前结契设置继续挑战')
                return Hook.HANDLED
        raise TimeoutError('点击「继续挑战」后未确认离开结契页')

    def rejected(self, s):
        if self.config.mode == 'single' and self.config.intermediate_compass and self.intermediate_used:
            again = s.tick.match(QilingCompassUI.再次结契)
            if again:
                count = s.tick.match(QilingCompassUI.连续结契次数)
                if not (count and count.text):
                    self.count_misses = getattr(self, 'count_misses', 0) + 1
                    if self.count_misses < 4:
                        yield CONTINUE
                        return Hook.HANDLED
                else:
                    self.count_misses = 0
                    current, maximum = (int(part.strip().removesuffix('次')) for part in count.text.split('/'))
                    if current < maximum:
                        retry_ready = (current > self.retry_at_count
                                       or (current == self.retry_at_count
                                           and now(s.tick) >= getattr(self, 'again_retry_at', 0)))
                        if retry_ready and again.click():
                            self.retry_at_count = current
                            self.again_retry_at = now(s.tick) + 3000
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


COMPASS_STOCK_REQUIRED = '式盘余量不足，本次未创建契灵队伍'


class RoomEntry(Enum):
    EXISTING = auto()
    CREATED = auto()
    COMPASS_LOW = auto()


def dismiss_compass_warning(s):
    exchange = QilingCompassExchangeUI.万象式盘标题
    # 获取式盘 opens the exchange panel. Dismiss its backdrop without using the exchange button.
    if qiling_stock_warning(s.tick):
        yield from require_transition(s, 'battle_reminder_dialog', '契灵_获取式盘',
                                      lambda tick: tick.match(exchange), attempts=1)
    if s.tick.match(exchange):
        if not s.tick.click_area(COMPASS_EXCHANGE_AREAS['关闭面板背景']):
            raise RuntimeError('未能关闭万象式盘兑换面板')
        yield CONTINUE
        if not (yield from wait_for(s, lambda tick: not tick.match(exchange) and not qiling_stock_warning(tick)
                                   and contract_target(tick) is not None, 5000)):
            raise TimeoutError('关闭式盘余量提示后未确认返回结契页')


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

    @property
    def search_limit_reached(self):
        return self.search_limit > 0 and self.searches >= self.search_limit

    def run(self, s):
        in_heian, index = qiling_map(self.config.target)
        if not in_heian:
            self.stop_reason = '逢魔之原 targets need the new 地域 panel, which is not ported'
            return Status.NOT_PORTED
        started = now(s.tick)
        previous = (None, ())
        open_attempts = 0
        search_preset_ready = False
        while True:
            if (paused_at := s.tick.state.pop('network_resumed_from', None)) is not None:
                started += max(0, now(s.tick) - max(started, paused_at))
                previous = (None, ())
            if now(s.tick) - started >= self.config.wait_timeout_ms:
                break
            if self.config.mode == 'single' and qiling_stock_warning(s.tick):
                verify_contract_target(s.tick, self.config.target)
                return None
            if operation(s.tick):
                if self.config.mode == 'leader' and team_room(s.tick):
                    return None
                active = contract_target(s.tick)
                if active == self.config.target:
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
            if not on_map(s.tick):
                self.navigator.ensure(Scene.CONTRACT_SELECT, s.tick)
                previous = (None, ())
                search_preset_ready = False
                yield CONTINUE
                continue
            count = confirmed_target_count(s.tick, index)
            # Use the two count observations to check the search button's position as well.
            previous_count, previous_search = previous
            searching = count == 0 and self.config.target_policy == 'search' and not self.search_limit_reached
            search_boxes = boxes(s.tick.match(QilingMapUI.qiling_search)) if searching else ()
            previous = (count, search_boxes)
            # Opening an available target costs no stamina. The detail name must match.
            # Empty slots still need two observations before starting a search battle.
            if count is None or (count == 0 and count != previous_count):
                yield CONTINUE
                continue
            if count == 0 and not searching:
                self.available = 0
                self.stop_reason = (f'已达探查上限 {self.search_limit} 场，地图暂无可结契的「{self.config.target}」'
                                    if self.search_limit_reached else f'地图暂无可结契的「{self.config.target}」')
                return Status.SKIPPED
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
            started = now(s.tick)
        raise TimeoutError(f'无法确认「{self.config.target}」的地图数量或进入结契页')

    def search_card_prompt(self, s, phase):
        if phase in PRE_BATTLE and s.tick.match(QilingMapUI.强力探查符标题):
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
        if run.completed >= config.times:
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
            if config.mode == 'member':
                return self.battle
            if config.preset_enabled and not run.preset_done:
                run.status, run.reason = Status.FAILED, '请在求援建房前应用契灵预设'
                return self.contract_result(run)
            return self.wait_teammate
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
            if friend_panel_open(tick) or not team_room(tick):
                return False
            verify_invite_only(tick)
            return teammate(tick)

        try:
            if (yield from wait_for(s, joined, self.settings.teammate_wait_seconds * 1000)):
                return self.battle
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
        config = self.settings
        capture = CaptureHook(config)
        if config.mode == 'single':
            def verify(tick):
                verify_contract_target(tick, config.target)
        else:
            verify = verify_team_challenge
        s.tick.state['battle_attacks'] = run.attacks
        result = yield from fight(s, config, page=lambda tick: operation(tick) or summon_page(tick)
                or on_map(tick) or (config.mode != 'single' and team_room(tick)),
            start=lambda session: challenge(session, '契灵',
                ('组队挑战',) if config.mode == 'leader' else ('挑战',), verify=verify),
            success=('契灵达摩结算',), intermediate=('通用胜利结算',),
            hook=capture.run, max_misses=4, member=config.mode == 'member',
            check_start=check_team_start if config.mode != 'single' else None)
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
        yield from navigate(s, self.navigator, Scene.EXPLORE, self.settings.wait_timeout_ms)
        return self.contract_result(run)

    def contract_result(self, run):
        details = {
            'completed': run.completed, 'attacks': run.attacks, 'searches': run.entry.searches, 'target': self.settings.times,
        }
        if run.entry.search_limit:
            details['search_attack_limit'] = run.entry.search_limit
        if run.entry.available is not None:
            details.update(target_name=self.settings.target, available=run.entry.available)
        if self.settings.mode != 'single':
            details.update(invite_only_room=run.room_verified, rooms_created=run.rooms_created,
                           teammate_wait_seconds=self.settings.teammate_wait_seconds)
        return self.finish(run.status, run.reason, **details)
