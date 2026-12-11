"""Task-local policies, state and execution for dark_domain."""
from dataclasses import dataclass, field
from yys.dungeon_choices import DARK_DOMAINS as DOMAINS, DARK_ORDERS
from yys.handlers.common import HandlerResult, Status
from yys.navigation import Scene
from yys.steps import InputGate, settlement, prepare, withdraw_stable
from yys.steps import Withdrawal
from yys.ui.screens.dark_domain.dark_report import ReportUI, DOMAINS as REPORT_DOMAINS, TARGETS
from yys.steps import now
from yys.steps import region_box
from yys.steps import Outcome
from yys.ui import GROUPS, locator
from maaplus import CONTINUE, DONE


MODES = tuple(DARK_ORDERS)
QUOTAS = {'精英': 6, '副将': 4, '首领': 2}
NAMES = {'精英': ('精英1', '精英2', '精英3'), '副将': ('副将1', '副将2'), '首领': ('首领1',)}


@dataclass(frozen=True)
class Target:
    domain: str | None
    name: str
    snake_index: int = -1

    @property
    def kind(self):
        return '蛇魔' if self.snake_index >= 0 else self.name[:2]


def domains(first, second, *, fallback=True):
    return tuple(dict.fromkeys((first, second) + (DOMAINS if fallback else ())))


def normal_targets(mode, first='孔雀', second='白藏主', *, fallback=True):
    order = domains(first, second, fallback=fallback)
    types = ('首领', '副将', '精英') if mode.endswith('reverse') else ('精英', '副将', '首领')
    if mode.startswith('per_domain'):
        return [Target(d, name) for d in order for kind in types for name in NAMES[kind]]
    result = []
    for index, kind in enumerate(types):
        primary = order[:2][::-1] if index % 2 else order[:2]
        result.extend(Target(d, n) for d in primary + order[2:] for n in NAMES[kind])
    return result


def snake_targets(current=None, only=False, limit=20, *, order=DOMAINS, use_current=True):
    if current in order:
        index = order.index(current)
        order = order[index:] + order[:index]
    if only and use_current:
        order = (None,) + order
    return [Target(d, '蛇魔小怪', i) for d in order for i in range(limit)]


def skip_target(target, counts, snake_completed, sealed, unavailable):
    if target.domain in sealed:
        return True
    if target.kind == '蛇魔':
        return target.domain in unavailable or target.snake_index < snake_completed
    return counts[target.kind] >= QUOTAS[target.kind]


def current_domain(box, regions):
    if not box:
        return None
    y = box[1] + box[3] / 2
    return min(regions, key=lambda name: abs(y - (regions[name][1] + regions[name][3]) / 2))


@dataclass
class Run:
    progress_target = None  # times limits attacks across domains.
    phase: str = 'WAIT_ATTACK'
    since: float | None = None
    completed: int = 0
    attacks: int = 0
    counts: dict = field(default_factory=lambda: {'精英': 0, '副将': 0, '首领': 0})
    snake_completed: int = 0
    targets: list = field(default_factory=list)
    index: int = 0
    snake_prepared: bool = False
    current_domain: str | None = None
    selected_domain: str | None = None
    sealed: set = field(default_factory=set)
    unavailable: set = field(default_factory=set)
    defeated_reads: int = 0
    scan_reads: int = 0
    battle_started: float | None = None
    challenge_at: float | None = None
    victory_seen: bool = False
    failed: bool = False
    withdrawing: bool = False
    withdrawal: Withdrawal = Withdrawal.RETURN
    exit_at: float | None = None
    reason: str = ''
    result: HandlerResult | None = None
    outside_reads: int = 0
    close_pending: bool = False
    gate: InputGate = field(default_factory=InputGate)

    @property
    def target(self):
        return self.targets[self.index] if self.index < len(self.targets) else None

    def enter(self, phase, now):
        self.phase, self.since = phase, now

    def advance(self, now):
        self.index += 1
        self.gate.reset()
        self.selected_domain = None
        self.defeated_reads = self.scan_reads = 0
        self.battle_started = self.challenge_at = self.exit_at = None
        self.victory_seen = self.withdrawing = False
        self.withdrawal = Withdrawal.RETURN
        self.enter('OPEN_REPORT', now)


GROUP = '狭间暗域'
DATA = GROUPS[GROUP].DATA
class Screens:
    def __init__(self, tick, run, settings):
        self.tick, self.r, self.settings = tick, run, settings

    def hit(self, key):
        return self.tick.match(locator(GROUP, key))

    def press(self, key, **kwargs):
        return self.r.gate.click(self.tick, GROUP, key, **kwargs)

    def report_area(self, identity, area, limit):
        anchor = self.hit('当前图色')
        if not anchor:
            return False
        return self.r.gate.target(self.tick, identity, anchor.box, region_box(area), limit)

    def enter(self, phase):
        self.r.enter(phase, now(self.tick))

    def map(self):
        # Neither a generic X nor the shared challenge button classifies this page.
        return self.hit('战报') and (self.hit('进攻中图色') or self.hit('挑战结束'))

    def report(self):
        return self.hit('战报红叉图色') and self.hit('当前图色')

    def finish(self, reason):
        self.r.reason = reason
        self.enter('RETURN')

    def settlements(self):
        r = self.r
        if r.phase not in ('ENTER_BATTLE', 'BATTLE', 'RETURN'):
            return False
        result = settlement(self.tick, r.gate, success=('狭间暗域结算', '通用达摩奖励', 'reward'),
                      failure=('失败结算通用',), intermediate=('胜利结算',))
        if r.phase == 'ENTER_BATTLE' and result in (Outcome.FAILURE, Outcome.SUCCESS, Outcome.INTERMEDIATE):
            r.attacks += 1
            self.enter('BATTLE')
        if result is Outcome.FAILURE:
            if r.exit_at is None:
                r.failed = True
                self.finish('failure / challenge period ended')
            return True
        if result is Outcome.BLOCKED:
            return True
        if result in (Outcome.SUCCESS, Outcome.INTERMEDIATE):
            r.victory_seen = True
            r.battle_started = None
            return True
        if (r.victory_seen or r.exit_at is not None) and not r.failed and (self.map() or self.report()) and not self.hit('获得奖励'):
            # A victory followed by the map is success, even if the reward frame was skipped.
            if r.target.kind == '蛇魔':
                r.snake_completed += 1
            else:
                r.counts[r.target.kind] += 1
            r.completed += 1
            r.advance(now(self.tick))
            return True
        return False

    def overlays(self):
        r = self.r
        if self.hit('获得奖励'):
            self.press('获得奖励')
            return True
        if r.phase != 'RETURN' and self.hit('挑战结束'):
            self.finish('challenge period ended')
            return True
        if r.phase in ('ACTION', 'ENTER_BATTLE') and self.hit('无法获得奖励'):
            if self.press('无法获得奖励'):
                if r.target.kind == '蛇魔':
                    r.snake_completed = 20
                else:
                    r.counts[r.target.kind] = QUOTAS[r.target.kind]
                # Quota hint means rewards were already claimed; it is not a new battle.
                r.close_pending = True
                r.advance(now(self.tick))
            return True
        if r.close_pending:
            if self.report() or self.map():
                r.close_pending = False
            elif self.hit('红叉图色'):
                self.press('红叉图色')  # scoped to a previously observed challenge dialog
            return True
        if r.phase == 'MOVE' and self.hit('确定按钮'):
            self.press('确定按钮')
            return True
        return False

    def wait_attack(self):
        if self.map():
            self.enter('OPEN_REPORT')
            return True
        return False

    def open_report(self):
        r = self.r
        if r.attacks >= self.settings.times:
            self.finish('requested challenge count reached')
            return
        normal_done = self.settings.only_snake or all(r.counts[k] >= v for k, v in QUOTAS.items())
        if (r.target is None or normal_done) and not r.snake_prepared and (self.settings.enable_snake or self.settings.only_snake):
            order = domains(self.settings.first_domain, self.settings.second_domain, fallback=self.settings.fallback_domains)
            r.targets = r.targets[:r.index] + snake_targets(r.current_domain, self.settings.only_snake,
                                                           order=order, use_current=self.settings.fallback_domains)
            r.snake_prepared = True
        while r.target and skip_target(r.target, r.counts, r.snake_completed, r.sealed, r.unavailable):
            r.index += 1
        if r.target is None or (normal_done and (not self.settings.enable_snake and not self.settings.only_snake or r.snake_completed >= 20)):
            self.finish('quotas met or candidates exhausted')
            return
        if self.report():
            self.enter('SELECT')
        elif self.map():
            r.selected_domain = None
            self.press('战报')

    def select(self):
        r, target = self.r, self.r.target
        if not self.report():
            return
        current = current_domain(self.hit('当前图色').box, REPORT_DOMAINS)
        if current:
            r.current_domain = current
        if target.domain and self.tick.match(getattr(ReportUI, 'sealed_' + target.domain)):
            r.sealed.add(target.domain)
            r.advance(now(self.tick))
            return
        domain = target.domain or current
        if domain and r.selected_domain != domain:
            # 当前 marks the avatar's actual region, not the selected report tab.
            if self.report_area(('domain', domain), REPORT_DOMAINS[domain], 3):
                r.selected_domain = domain
                r.scan_reads = 0
            return
        snake_defeated = bool(self.tick.match(getattr(ReportUI, 'defeated_蛇魔小怪')))
        defeated = bool(self.tick.match(getattr(ReportUI, 'defeated_' + target.name)))
        r.scan_reads += 1
        r.defeated_reads = r.defeated_reads + 1 if (snake_defeated or defeated) else 0
        if r.defeated_reads >= 3:
            if snake_defeated:
                r.sealed.add(target.domain or r.current_domain)
                r.unavailable.add(target.domain)
            r.advance(now(self.tick))
            return
        if r.scan_reads < 3 or defeated or snake_defeated:
            return
        # Use a stable report anchor for legacy fixed target boxes, never an unscoped coordinate.
        if self.report_area(('target', target.domain, target.name), TARGETS[target.name], 2):
            self.enter('ACTION')

    def action(self):
        if self.hit('前往'):
            if self.press('前往', limit=5):
                self.enter('MOVE')
            return
        if self.hit('挑战'):
            if self.hit('狭间阵容解锁'):
                self.press('狭间阵容解锁')
            elif self.hit('狭间阵容上锁') and self.press('挑战', limit=3):
                self.r.challenge_at = now(self.tick)
                self.enter('ENTER_BATTLE')
            return
        if now(self.tick) - self.r.since >= 3000:
            target = self.r.target
            identity = ('target', target.domain, target.name)
            if self.report() and self.r.gate.attempts.get(identity, 0) < 2:
                if self.report_area(identity, TARGETS[target.name], 2):
                    self.r.since = now(self.tick)
                return
            if self.r.target.kind == '蛇魔':
                self.r.unavailable.add(self.r.target.domain)
            self.r.advance(now(self.tick))

    def move(self):
        if self.hit('挑战'):
            self.enter('ACTION')
        elif now(self.tick) - self.r.since > 20000:
            self.r.advance(now(self.tick))

    def enter_battle(self):
        r = self.r
        if self.hit('检测在战斗场景') or self.tick.match(locator('battle_prepare', '准备')) or self.tick.match(locator('battle_prepare', '准备一')):
            r.attacks += 1
            self.enter('BATTLE')
        elif now(self.tick) - r.challenge_at >= 3000 and self.hit('挑战'):
            if r.gate.attempts.get((GROUP, '挑战'), 0) >= 3:
                r.close_pending = True
                r.advance(now(self.tick))
            elif self.press('挑战', limit=3):
                r.challenge_at = now(self.tick)

    def battle(self):
        r = self.r
        if r.withdrawing:
            r.withdrawal = withdraw_stable(self.tick, r.withdrawal, r.gate)
            if r.withdrawal is Withdrawal.RESULT:
                r.withdrawing = False
                r.exit_at = now(self.tick)
            return
        if r.exit_at is not None:
            if now(self.tick) - r.exit_at > self.settings.wait_timeout_ms:
                raise TimeoutError('狭间暗域限时撤退后未确认返回地图或战报')
            return
        if prepare(self.tick, r.gate):
            return
        if not self.hit('检测在战斗场景'):
            return
        if r.battle_started is None:
            r.battle_started = now(self.tick)
        seconds = {'精英': self.settings.elite_seconds, '副将': self.settings.deputy_seconds,
                   '首领': self.settings.leader_seconds}.get(r.target.kind)
        if self.settings.timed_battle and seconds and now(self.tick) - r.battle_started >= seconds * 1000:
            r.withdrawing = True

    def leave(self):
        if self.hit('庭院加成') and not self.hit('战报'):
            return True
        if self.report():
            if self.press('战报红叉图色'):
                self.r.selected_domain = None
        elif self.map():
            self.press('返回庭院图色')
        return False


class DarkDomainHandler:
    def __init__(self, spec, settings, navigator=None):
        self.spec, self.settings, self.last_run = spec, settings, None
        self.navigator = navigator

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    @property
    def result(self):
        return self.last_run.result if self.last_run else None

    def __call__(self, tick):
        r = tick.state.setdefault('dark_domain', Run())
        self.last_run = r
        if r.since is None:
            r.since = now(tick)
            r.targets = [] if self.settings.only_snake else normal_targets(
                self.settings.order, self.settings.first_domain, self.settings.second_domain,
                fallback=self.settings.fallback_domains)
        timeout = 240000 if r.phase == 'WAIT_ATTACK' else self.settings.battle_timeout_ms if r.phase == 'BATTLE' else self.settings.wait_timeout_ms
        if now(tick) - r.since > timeout:
            raise TimeoutError(f'狭间暗域: {r.phase} did not advance')
        screen = Screens(tick, r, self.settings)
        if r.phase == 'WAIT_ATTACK':
            if not screen.wait_attack():
                outside = self.navigator and any(self.navigator.is_scene(scene, tick)
                                                 for scene in (Scene.COURTYARD, Scene.GUILD))
                r.outside_reads = r.outside_reads + 1 if outside else 0
                if r.outside_reads >= 2:
                    r.result = HandlerResult(Status.SKIPPED, '请先从阴阳寮进入狭间暗域地图',
                                             {'completed': 0, 'attacks': 0})
                    return DONE
            return CONTINUE
        if screen.settlements() or screen.overlays():
            return CONTINUE
        if r.phase == 'RETURN':
            if not screen.leave():
                return CONTINUE
            if r.failed:
                raise RuntimeError(r.reason)
            return DONE
        method = {'OPEN_REPORT': 'open_report', 'SELECT': 'select',
                  'ACTION': 'action', 'MOVE': 'move', 'ENTER_BATTLE': 'enter_battle', 'BATTLE': 'battle'}[r.phase]
        getattr(screen, method)()
        return CONTINUE
