"""Source 狭间暗域.js phases, using scoped report ROIs and fresh observations."""
from copy import deepcopy
from maaplus import UI
from ..decisions.dark_domain import QUOTAS, current_domain, skip_target, snake_targets
from ..steps.common import now
from ..steps.observed import region_box
from ..steps.raid_battle import Withdrawal
from ..steps.settlement import Outcome
from ..steps.screen import settlement, prepare, withdraw
from ..ui import GROUPS, locator

GROUP = '狭间暗域'
DATA = GROUPS[GROUP].DATA
DOMAINS = DATA['暗域区域']
TARGETS = DATA['目标区域']


def roi_marker(key, region, pad):
    marker = deepcopy(locator(GROUP, key))
    x1, y1, x2, y2 = region
    marker.roi = region_box((max(0, x1-pad), max(0, y1-pad), min(1280, x2+pad), min(720, y2+pad)))
    return marker


ReportUI = type('DarkReportUI', (UI,), {
    **{f'defeated_{name}': roi_marker('已击破图色', region, 8) for name, region in TARGETS.items()},
    **{f'sealed_{name}': roi_marker('封印红达摩图色', region, 40) for name, region in DOMAINS.items()},
})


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
        if result is Outcome.FAILURE:
            r.failed = True
            self.finish('failure / challenge period ended')
            return True
        if result in (Outcome.SUCCESS, Outcome.INTERMEDIATE):
            if r.phase == 'ENTER_BATTLE':
                r.attacks += 1
                self.enter('BATTLE')
            r.victory_seen = True
            r.battle_started = None
            return True
        if r.victory_seen and not r.failed and (self.map() or self.report()) and not self.hit('获得奖励'):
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

    def open_report(self):
        r = self.r
        if r.attacks >= self.settings.times:
            self.finish('actual challenge budget reached')
            return
        normal_done = self.settings.only_snake or all(r.counts[k] >= v for k, v in QUOTAS.items())
        if (r.target is None or normal_done) and not r.snake_prepared and (self.settings.enable_snake or self.settings.only_snake):
            r.targets = r.targets[:r.index] + snake_targets(r.current_domain, self.settings.only_snake)
            r.snake_prepared = True
        while r.target and skip_target(r.target, r.counts, r.snake_completed, r.sealed, r.unavailable):
            r.index += 1
        if r.target is None or (normal_done and (not self.settings.enable_snake and not self.settings.only_snake or r.snake_completed >= 20)):
            self.finish('quotas met or candidates exhausted')
            return
        if self.report():
            self.enter('SELECT')
        elif self.map():
            self.press('战报')

    def select(self):
        r, target = self.r, self.r.target
        if not self.report():
            return
        current = current_domain(self.hit('当前图色').box, DOMAINS)
        if current:
            r.current_domain = current
        if target.domain and self.tick.match(getattr(ReportUI, 'sealed_' + target.domain)):
            r.sealed.add(target.domain)
            r.advance(now(self.tick))
            return
        if target.domain and r.selected_domain != target.domain:
            # 当前 marks the avatar's actual region, not the selected report tab.
            if r.current_domain == target.domain:
                r.selected_domain = target.domain
            elif self.report_area(('domain', target.domain), DOMAINS[target.domain], 3):
                r.selected_domain = target.domain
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
        if self.hit('检测在战斗场景') or self.tick.match(locator('准备', '准备')) or self.tick.match(locator('准备', '准备一')):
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
            r.withdrawal = withdraw(self.tick, r.withdrawal, r.gate)
            if r.withdrawal is Withdrawal.RESULT:
                r.withdrawing = False
                r.exit_at = now(self.tick)
            return
        if r.exit_at is not None:
            if now(self.tick) - r.exit_at > 60000:
                r.advance(now(self.tick))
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
            self.press('战报红叉图色')
        elif self.map():
            self.press('返回庭院图色')
        return False
