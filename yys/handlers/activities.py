"""Task-local policies, state and execution for activities."""
from dataclasses import dataclass, field
from yys.steps.screen import InputGate, settlement, prepare, withdraw
from yys.steps.raid_battle import Withdrawal
from yys.ui.screens.qiling.qiling_map import QilingMapUI
import random
from yys.steps.common import now
from yys.steps.marking import Marking
from yys.steps.observed import region_box
from yys.steps.preset import optional_step
from yys.steps.settlement import Outcome
from yys.ui import locator
from maaplus import CONTINUE, DONE
from yys.ui.titles import title_marker


def count_return(key, active, victory, final, failed, summon_visible=False):
    if not active:
        return False
    if key == 'ultra':
        return final and summon_visible
    if key == 'duel':
        return final or victory  # source counts both win/loss; also accept skipped final win screen
    return not failed and (victory or final)


def should_stop(key, completed, times, failed, timed_exit=False):
    if completed >= times:
        return True
    return failed and key not in ('duel', 'dojo') and not timed_exit


@dataclass(frozen=True)
class Spec:
    group: str
    challenge: tuple
    success: tuple
    locked: tuple = ()
    unlocked: tuple = ()
    attempts: int = 5
    label: str = ''
    failure: tuple = ('失败结算通用',)


SPECS = {
    'investigation': Spec('探查', ('探查按钮',), ('探查结算',), ('探查上锁',), ('探查解锁',), 4, '契灵之境'),
    'duel': Spec('斗技', ('斗技挑战', '斗技挑战一'), ('斗技专用结算',), attempts=4, label='斗技', failure=()),
    'hyakki': Spec('准备', ('百鬼进入',), (), attempts=6, label='百鬼夜行'),
    'ultra': Spec('超鬼王', ('挑战',), (), attempts=6, label='超鬼王'),
    'dojo': Spec('寮突', ('道馆挑战',), ('reward',), attempts=6, label='道馆', failure=('fail', '藏金台阁失败')),
    'lbs': Spec('LBS现世', ('点击挑战',), ('加成结算_图色', '通用达摩奖励'), attempts=6, label='现世'),
    'monthly': Spec('活动', ('活动挑战一', '活动挑战二', '活动挑战三'),
                    ('活动结算', '活动获得奖励', '获得奖励通用图色', '活动结算蛇皮'),
                    ('阵容上锁', '阵容上锁一', '阵容上锁二'), ('阵容解锁', '阵容解锁一', '阵容解锁二')),
    'golden': Spec('活动二', ('挑战OR开启', '遭遇战', '支线', '主线'),
                   ('活动结算', '活动获得奖励', '活动结算蛇皮'), label='黄金之河'),
    # Legacy 活动二阶段 refers to a missing 首领挑战 key. Use the available challenge variants
    # only under the configured event title; document this compatibility deviation.
    'event_phase2': Spec('活动', ('活动挑战一', '活动挑战二', '活动挑战三'),
                         ('活动结算', '活动获得奖励', '活动结算蛇皮'),
                         ('阵容上锁', '阵容上锁一', '阵容上锁二'), ('阵容解锁', '阵容解锁一', '阵容解锁二')),
}


@dataclass
class Run:
    phase: str = 'PAGE'
    since: float | None = None
    completed: int = 0
    attacks: int = 0
    challenge_attempts: int = 0
    active: bool = False
    entered: bool = False
    victory_seen: bool = False
    failed: bool = False
    result_seen: bool = False
    result_absent: int = 0
    locked: bool = False
    marked: bool = False
    marker: object = None
    reminder_ticked: bool = False
    waiting_summon: bool = False
    summon_intent: bool = False
    timed_exit: bool = False
    withdrawal: Withdrawal = Withdrawal.RETURN
    battle_at: float | None = None
    reason: str = ''
    picked: bool = False
    ghost_slot: int | None = None
    gate: InputGate = field(default_factory=InputGate)

    def phase_to(self, name, now):
        if self.phase != name:
            self.phase, self.since = name, now

    def next_battle(self, now):
        self.active = self.entered = self.victory_seen = self.failed = self.result_seen = False
        self.result_absent = self.challenge_attempts = 0
        self.marked = self.timed_exit = False
        self.marker = None
        self.withdrawal = Withdrawal.RETURN
        self.battle_at = None
        self.gate.reset()
        self.phase_to('PAGE', now)


GHOSTS = ((225, 397, 285, 539), (595, 362, 690, 548), (963, 363, 1060, 491))
THROW = (555, 274, 1239, 511)


class Screens:
    def __init__(self, tick, run, settings, key, spec, title):
        self.tick, self.r, self.settings = tick, run, settings
        self.key, self.spec, self.title = key, spec, title

    def hit(self, key):
        return self.tick.match(locator(self.spec.group, key))

    def press(self, key, **kwargs):
        return self.r.gate.click(self.tick, self.spec.group, key, **kwargs)

    def label(self):
        # The generic challenge/lock/X artwork is insufficient. Pair with a page title.
        if self.key == 'investigation':
            return self.tick.match(QilingMapUI.qiling_title)
        return self.tick.match(self.title)

    def page(self):
        # OCR only on a candidate challenge page, never on every battle tick.
        return any(self.hit(k) for k in self.spec.challenge) and self.label()

    def phase(self, name):
        self.r.phase_to(name, now(self.tick))

    def stop(self, reason):
        self.r.reason = reason
        self.phase('LEAVE')

    def overlays(self):
        r = self.r
        if self.key in ('monthly', 'golden', 'event_phase2'):
            if self.hit('御魂满'):
                raise RuntimeError('御魂满：停止，不清理御魂')
            if self.hit('限购界面'):
                self.stop('tickets exhausted / purchase page; no purchase')
                return True
        if (self.key == 'duel' and any(self.hit(k) for k in ('名仕五角星', '斗技练习', '恭喜晋升'))
                and self.label()):
            if self.hit('名仕五角星') or self.hit('斗技练习'):
                self.stop('名仕 reached / duel closed')
                return True
            if self.hit('恭喜晋升'):
                self.press('红叉')
                return True
        if self.key == 'dojo' and self.hit('馆主') and self.label():
            self.stop('馆主 reached')
            return True
        if self.key == 'lbs' and self.hit('无次数'):
            self.stop('no attempts')
            return True
        if self.key == 'ultra' and self.hit('疲劳满'):
            # Source clicks this dialog; no fatigue recovery/premium purchase is implemented.
            self.stop('fatigue full')
            return True
        if self.key == 'investigation' and r.active:
            confirm = next((k for k in ('确定', '继续挑战') if self.hit(k)), None)
            if confirm and (self.hit('不再提醒1') or self.hit('不再提醒2') or r.reminder_ticked):
                if not r.reminder_ticked and self.hit('不再提醒1'):
                    if self.press('不再提醒1'):
                        r.reminder_ticked = True
                elif self.press(confirm):
                    r.reminder_ticked = False
                return True
        return False

    def results(self):
        r = self.r
        if not r.active:
            return False  # orphan rewards cannot become a newly completed battle
        if self.key == 'ultra':
            if self.hit('超鬼王结算'):
                if not r.entered:
                    r.entered = True
                    r.attacks += 1
                self.press('超鬼王结算')
                r.result_seen = True
                r.result_absent = 0
                self.phase('RESULT')
                return True
            if r.result_seen:
                r.result_absent += 1
                if r.result_absent < 2:
                    return True
        else:
            outcome = settlement(self.tick, r.gate, success=self.spec.success,
                                 failure=self.spec.failure, intermediate=('通用胜利结算',))
            if outcome is Outcome.BLOCKED:
                return True
            if outcome is not Outcome.NONE:
                # Fast fights can reach settlement without a battle screenshot.
                if not r.entered:
                    r.attacks += 1
                    r.entered = True
                r.failed |= outcome is Outcome.FAILURE
                r.victory_seen |= outcome in (Outcome.INTERMEDIATE, Outcome.SUCCESS)
                r.result_seen |= outcome in (Outcome.SUCCESS, Outcome.FAILURE)
                self.phase('RESULT')
                return True
        if not (r.result_seen or r.victory_seen):
            return False
        summon = self.key == 'ultra' and bool(self.hit('召唤鬼王')) and self.label()
        if not (self.page() or summon):
            return False
        counted = count_return(self.key, r.active, r.victory_seen, r.result_seen, r.failed, bool(summon))
        r.completed += int(counted)
        stop = should_stop(self.key, r.completed, self.settings.times, r.failed, r.timed_exit)
        reason = 'battle failed' if r.failed and not r.timed_exit else 'requested count reached'
        r.next_battle(now(self.tick))
        r.waiting_summon = r.summon_intent = False
        if stop:
            self.stop(reason)
        return True

    def battle(self):
        r = self.r
        if not r.active:
            return False
        if r.timed_exit and r.withdrawal is not Withdrawal.RESULT:
            r.withdrawal = withdraw(self.tick, r.withdrawal, r.gate)
            return True
        if self.key == 'dojo' and self.hit('道馆准备'):
            self.press('道馆准备')
            self.phase('BATTLE')
            return True
        if prepare(self.tick, r.gate):
            self.phase('BATTLE')
            return True
        if self.key == 'duel' and self.hit('斗技自动上阵'):
            self.press('斗技自动上阵')
            return True
        if not self.tick.match(locator('battle', '准备_检测在战斗场景')):
            return False
        if not r.entered:
            r.entered = True
            r.attacks += 1
        self.phase('BATTLE')
        if r.battle_at is None:
            r.battle_at = now(self.tick)
        if getattr(self.settings, 'timed_exit', False) and now(self.tick) - r.battle_at >= self.settings.timed_exit_ms:
            r.timed_exit = True
            return True
        if self.key == 'duel' and self.tick.match(locator('battle', '自动战斗_战斗界面鬼火8')):
            r.gate.click(self.tick, 'battle', '自动战斗_战斗界面鬼火8')
            return True
        if self.settings.mark and not r.marked:
            if self.key == 'lbs':
                if r.gate.click(self.tick, 'battle', '准备_检测在战斗场景', area=region_box(self.settings.mark_region)):
                    r.marked = True
            else:
                if r.marker is None:
                    r.marker = Marking(True, self.settings.mark_position)
                if r.marker.step(self.tick):
                    r.marked = True
        return True

    def entry(self):
        if self.key != 'investigation' or self.r.active or self.page():
            return False
        if self.hit('契灵之境入口') and self.hit('探索主界面加成'):
            self.press('契灵之境入口')
            return True
        return False

    def lobby(self):
        r = self.r
        candidates = {'ultra': ('召唤鬼王',), 'lbs': ('确定', '现世组队', '创建', '策划鼠'),
                      'golden': ('跳过', '跳过剧情', '跳过获得式神', '确认跳过')}
        if self.key not in candidates or not any(self.hit(k) for k in candidates[self.key]):
            return False
        if r.active and self.key != 'golden':
            return False
        if not self.label():
            return False
        if self.key == 'ultra' and not r.active and self.hit('召唤鬼王'):
            if not self.settings.auto_summon:
                self.stop('summoning disabled; select an existing boss manually')
            elif not r.summon_intent and self.press('召唤鬼王', limit=1):
                r.waiting_summon = r.summon_intent = True
                self.phase('SUMMON')
            return True
        if self.key == 'lbs' and not r.active:
            for key in ('确定', '现世组队', '创建', '策划鼠'):
                if self.hit(key):
                    if not self.settings.create_room:
                        self.stop('room creation disabled; start in an existing room')
                    else:
                        self.press(key, limit=6)
                    return True
        if self.key == 'golden':
            for key in ('跳过', '跳过剧情', '跳过获得式神', '确认跳过'):
                if self.hit(key):
                    self.press(key)
                    return True
        return False

    def challenge(self):
        r = self.r
        if not self.page():
            return False
        if r.phase == 'RESULT':
            return True  # result-return policy owns this transition
        if r.completed >= self.settings.times:
            self.stop('requested count reached')
            return True
        if not optional_step(self.tick, self.settings):
            return True
        if self.spec.locked and not r.locked:
            if any(self.hit(k) for k in self.spec.locked):
                r.locked = True
            else:
                for key in self.spec.unlocked:
                    if self.hit(key):
                        self.press(key)
                        break
                return True
        for key in self.spec.challenge:
            if self.hit(key):
                if r.challenge_attempts >= self.spec.attempts:
                    self.stop('challenge did not enter after bounded retries')
                    return True
                if self.press(key, limit=self.spec.attempts):
                    r.challenge_attempts += 1
                    r.active = True
                    self.phase('ENTER')
                return True
        return False

    def hyakki(self):
        r = self.r
        if r.phase == 'THROW':
            if self.hit('百鬼结束'):
                if self.press('百鬼结束'):
                    self.phase('GHOST_RETURN')
                return True
            if self.hit('百鬼无豆'):
                return True
            # This phase is entered only after observed 百鬼押中 + 开始. No blind throws on entry.
            # The game's moving targets are intentional here; a fixed throw area is the source policy.
            if now(self.tick) >= r.gate.next_at:
                self.tick.click_area(region_box(THROW))
                r.gate.next_at = now(self.tick) + random.randint(400, 3000)
            return True
        if r.phase == 'GHOST_RETURN':
            if self.page():
                r.completed += 1
                r.active = r.picked = False
                r.ghost_slot = None
                r.challenge_attempts = 0
                r.gate.reset()
                self.phase('PAGE')
                if r.completed >= self.settings.times:
                    self.stop('requested games reached')
            elif self.hit('百鬼结束'):
                self.press('百鬼结束')
            return True
        if self.hit('百鬼押中') and r.active:
            if self.press('百鬼开始'):
                r.attacks += 1
                r.gate.next_at = now(self.tick) + 5000
                self.phase('THROW')
            return True
        if r.phase == 'PICK':
            if self.page() and not self.hit('百鬼开始'):
                if self.press('百鬼进入', limit=6):
                    r.challenge_attempts += 1
                return True
            # Source only knows fixed king slots. Require the 百鬼 title + 开始 screen.
            if self.label() and self.hit('百鬼开始') and not r.picked:
                if r.ghost_slot is None:
                    r.ghost_slot = random.randrange(3)
                area = region_box(GHOSTS[r.ghost_slot])
                if self.press('百鬼开始', area=area):
                    r.picked = True
            return True
        if self.page():
            if r.completed >= self.settings.times:
                self.stop('requested games reached')
                return True
            if self.press('百鬼进入', limit=6):
                r.challenge_attempts += 1
                r.active = True
                self.phase('PICK')
            return True
        return False

    def leave(self):
        if self.key != 'investigation':
            return True  # legacy manual-entry tasks stay on their own page
        if self.hit('探索主界面加成') and self.hit('契灵之境入口'):
            return True
        if self.label():
            self.press('契灵返回')
        return False


class ManualHandler:
    def __init__(self, spec, settings):
        self.spec, self.settings, self.last_run = spec, settings, None
        self.policy = SPECS[spec.key]
        label = settings.page_title or self.policy.label
        # Literal OCR page label; no regex supplied by config and no generic glyph marker.
        self.title = title_marker(spec.key, label)

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        if not getattr(self.settings, 'enabled', True):
            raise ValueError(f'{self.spec.key}: disabled event; set enabled=true explicitly')
        if self.spec.key in ('monthly', 'event_phase2') and not self.settings.page_title.strip():
            raise ValueError(f'{self.spec.key}.page_title is required: the legacy event has no unique page marker')
        r = tick.state.setdefault(self.spec.key, Run())
        self.last_run = r
        if r.since is None:
            r.since = now(tick)
        timeout = self.settings.battle_timeout_ms if r.phase in ('BATTLE', 'THROW') else self.settings.wait_timeout_ms
        if now(tick) - r.since > timeout:
            raise TimeoutError(f'{self.spec.name}: {r.phase} did not advance')
        screen = Screens(tick, r, self.settings, self.spec.key, self.policy, self.title)
        if r.phase == 'LEAVE':
            return DONE if screen.leave() else CONTINUE
        if screen.overlays():
            return CONTINUE
        if self.spec.key == 'hyakki':
            screen.hyakki()
            return CONTINUE
        for step in (screen.results, screen.battle, screen.entry, screen.lobby, screen.challenge):
            if step():
                break
        return CONTINUE
