"""Contract recognition, compass handling and the capture battle hook."""

from maaplus import CONTINUE, path

from ..logic import explain
from ..steps import Marking, now, ocr_rows, region_box, require_transition, stable, wait_for
from ..ui import GROUPS, any_hit, click, locator
from ..ui.screens.battle.battle_reminder_dialog import BattleReminderDialogUI, qiling_stock_warning
from ..ui.screens.qiling.qiling_challenge import QilingChallengeUI
from ..ui.screens.qiling.qiling_compass import QilingCompassUI
from ..ui.screens.qiling.qiling_compass_exchange import CLICK_AREAS as COMPASS_EXCHANGE_AREAS, QilingCompassExchangeUI
from .dungeon import BATTLE_MARKERS, Hook, Phase


def operation(tick):
    return any_hit(tick, '契灵', ('挑战', '契灵上锁', '契灵解锁', '求援', '组队挑战', '点击加号'))


def contract_target(tick):
    rows = ocr_rows(tick.match(QilingChallengeUI.契灵名称))
    return rows[0][0] if len(rows) == 1 else None


def verify_contract_target(tick, target):
    actual = contract_target(tick)
    if actual != target:
        raise RuntimeError(f'结契前未确认指定目标「{target}」，当前识别为「{actual or "未知"}」')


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
        self.marking = Marking(config.mark, config.mark_position)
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
        if (phase is Phase.BATTLE and self.marking.enabled and any_hit(s.tick, 'battle', BATTLE_MARKERS)
                and self.marking.step(s.tick)):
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
