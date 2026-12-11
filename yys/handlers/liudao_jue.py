"""六道之门·孔雀国（六道觉）：判断规则、运行状态、各画面处理和主循环。"""

import re
from dataclasses import dataclass, field
from maaplus import CONTINUE, DONE
from ..logic import explain
from ..navigation import Scene, navigate_six_paths, other_six_paths_lobby
from ..steps import now, withdraw_stable, Withdrawal
from ..ui import locator
from ..ui.screens.liudao_jue.jue_entry import ObservedJueEntryUI
from ..ui.screens.liudao_jue.jue_shop import JueShopUI
from .liudao import between_rounds, BossAction, chest, finish_rating, in_battle, record_low, Round, Run
from .six_paths_souls import equip_six_paths_souls


# ── 判断规则 ────────────────────────────────────────────────────
# 六道觉.js:371-505, 580-871, 1221-1288, 1377-1408. No device state.

def parse_coins(text):
    """Labelled balance only: reject prices, arbitrary digits and oversized OCR garbage."""
    match = re.search(r'(?:当前金币|金币)\s*[:：]\s*([0-9]{1,6})(?![0-9.万亿])', text)
    return int(match.group(1)) if match else None


def island_priority(power, thunder):
    if power <= 4:
        return ('神秘', '鏖战', '绽放', '宁息', '混沌')
    if not thunder:
        return ('宁息', '神秘', '绽放', '鏖战', '混沌')
    return ('神秘', '宁息', '绽放', '鏖战', '混沌')


def summon_shop(power, thunder, coins):
    return power > 4 and coins >= (400 if thunder else 800)


def shop_action(thunder, offered, coins, refreshes):
    if thunder:
        return 'leave'
    if offered:
        return 'buy' if coins >= 200 else 'leave'
    return 'refresh' if coins >= 300 and refreshes < 3 else 'leave'


def reward_key(thunder, visible):
    if not thunder:
        for key in ('六道轰雷一', '六道轰雷二', '六道轰雷三'):
            if key in visible:
                return key
    for key in ('力量强化', '魅力强化', '舞技强化'):
        if key in visible:
            return key
    return None


def boss_action(thunder, retries):
    # Source <=2: first attempt plus TWO retries, unlike 椒图's <2 condition.
    return BossAction.CHALLENGE if thunder and retries <= 2 else BossAction.GIVE_UP


# ── 运行状态 ────────────────────────────────────────────────────
# 孔雀国 has distinct round skills; run statistics/locks are shared with 月之海.

@dataclass
class JueRound(Round):
    level: int = 0  # 力量强化, not 柔风
    thunder: bool = False
    prep_detail: bool = False
    prep_reads: int = 0
    prep_value: tuple | None = None
    pending: tuple | None = None  # key, effect, timestamp; commit only on observed transition
    pending_observations: int = 0
    summon_pending: bool = False
    summon_confirmed: bool = False
    summon_since: float = 0
    reward_checked: bool = False
    boss_confirmed: bool = False
    blessing_ticked: bool = False
    shop_verified: bool = False
    coin_read: int | None = None
    coin_reads: int = 0
    shop_action_pending: str = ''
    skill_check_for: str = ''
    boss_verified: bool = False


@dataclass
class JueRun(Run):
    round: JueRound = field(default_factory=JueRound)
    phase: str = ''

    def reset_round(self):
        self.round = JueRound()
        self.gate.reset()


# ── 各画面处理 ──────────────────────────────────────────────────
# 六道觉: one observation/one action, in the source main-loop order.
#
# Generated art has no live positives for 孔雀国. These are task-scoped screens,
# not global scenes classified by a shared challenge/lock/close button.

GROUP = '六道觉'
REWARDS = ('六道轰雷一', '六道轰雷二', '六道轰雷三', '力量强化', '魅力强化', '舞技强化')
POWER = tuple(f'力量强化{level}' for level in range(6))


CoinUI = JueShopUI  # Backward-compatible fixture import.


class Screens:
    def __init__(self, tick, run, settings):
        self.tick, self.run, self.settings = tick, run, settings
        self.r = run.round

    def hit(self, key):
        return self.tick.match(locator(GROUP, key))

    def press(self, key, **kwargs):
        return self.run.gate.click(self.tick, GROUP, key, **kwargs)

    def owned(self, phase):
        if self.run.phase != phase:
            self.run.phase = phase
            self.run.since = now(self.tick)
        return True

    def map(self):
        # 唤息 is shared artwork: require the island-map label as well.
        return self.hit('岛屿选择界面') and not self.hit('攻略')

    def actual_coins(self):
        hit = self.tick.match(JueShopUI.balance)
        value = parse_coins(' '.join(hit.texts or [hit.text or ''])) if hit else None
        if value is None:
            raise RuntimeError('六道觉：无法读取带标签的实际金币；不凭事件计数购买/刷新/召唤，需离线核对货币ROI')
        r = self.r
        r.coin_reads = r.coin_reads + 1 if r.coin_read == value else 1
        r.coin_read = value
        if r.coin_reads < 2:
            return False
        r.coins = value
        return True

    def pending(self):
        r = self.r
        if not r.pending:
            return False
        key, effect, at = r.pending
        if self.hit(key):
            r.pending_observations = 0
            if now(self.tick) - at >= 3000:
                r.pending = None  # InputGate retains the bounded retry count.
            return True
        # A missing button alone could be an animation. Require a known destination twice.
        destination = (self.map() or self.hit('首领挑战') or self.hit('攻略') or
                       self.hit('获得奖励') or self.hit('舞技强化') or self.hit('魅力强化') or
                       self.hit('商店离开'))
        r.pending_observations = r.pending_observations + 1 if destination else 0
        if r.pending_observations < 2:
            return True
        r.pending = None
        r.pending_observations = 0
        if effect == 'power':
            r.level += 1
        elif effect == 'thunder':
            r.thunder = True
        elif effect == 'buy':
            r.thunder = True
            r.coins -= 200
            r.shop_action_pending = ''
        elif effect.startswith('coins:'):
            r.coins += int(effect.split(':')[1])
        elif effect == 'rating':
            finish_rating(self.run, r.rating_ji and not r.abandoned, self.tick)
        if effect != 'rating':
            r.level_verified = r.boss_verified = r.shop_verified = False
        self.run.gate.reset()
        return True

    def transact(self, key, effect, *, observe=None, **kwargs):
        if self.press(key, **kwargs):
            self.r.pending = (observe or key, effect, now(self.tick))
            self.r.pending_observations = 0
        return True

    def abandoned(self):
        r = self.r
        if self.hit('放弃弹窗'):
            if self.press('放弃前行确认') and not r.abandoned:
                r.abandoned = True
                r.boss_started = None
                record_low(self.run)
                self.run.give_ups += 1
            return self.owned('abandon')
        if self.hit('放弃前行'):
            self.press('放弃前行')
            return self.owned('abandon')
        return False

    def overlays(self):
        r = self.r
        if (self.hit('确定按钮') and self.tick.match(ObservedJueEntryUI.上阵提示)
                and self.tick.match(ObservedJueEntryUI.御魂不全提示)):
            raise RuntimeError('孔雀国队伍御魂装配不全，请确认御魂后再启动试炼')
        # This prompt precedes every generic confirmation, even a pending checkbox.
        if self.hit('购买万相赐福'):
            r.reminder_pending = False
            if not r.blessing_ticked and self.hit('不再提醒'):
                if self.press('不再提醒'):
                    r.blessing_ticked = True
            else:
                # Source refers to nonexistent config.取消; 取消按钮 is the actual resource.
                self.press('取消按钮')
            return self.owned('blessing')
        r.blessing_ticked = False
        if self.hit('是否召唤商店'):
            if r.summon_pending and self.settings.summon_shop:
                if self.run.gate.attempts.get((GROUP, '确认按钮'), 0) >= 3:
                    if self.press('取消按钮'):
                        r.summon_pending = r.summon_confirmed = False
                elif self.press('确认按钮', limit=3):
                    r.summon_confirmed = True
                    r.summon_since = now(self.tick)
            else:
                self.press('取消按钮')
            return self.owned('summon')
        if chest(self.tick, self.run, self.settings,
                 lambda t, k: self.hit(k), lambda t, k: self.press(k),
                 eligible=r.boss_confirmed or r.boss_entering):
            return self.owned('chest')
        # Generic checkbox needs a real confirmation dialog, not a lone ! icon.
        if (self.hit('确定按钮') and not self.hit('宁息之屿') and self.run.phase != 'give_up'
                and (r.reminder_pending or self.hit('不再提醒'))):
            if not r.reminder_pending and self.hit('不再提醒'):
                if self.press('不再提醒'):
                    r.reminder_pending = True
            else:
                if self.press('确定按钮'):
                    r.reminder_pending = False
            return self.owned('confirm')
        return False

    def settlement(self):
        r = self.r
        if self.hit('结算获得奖励'):
            if self.press('结算获得奖励'):
                r.settled = True
                r.boss_started = None
            return self.owned('settlement')
        if r.settled or r.abandoned:
            if self.hit('御神升级'):
                self.press('御神升级')
                return self.owned('settlement')
            if self.hit('分享界面'):
                r.rating_ji |= bool(self.hit('六道评分极'))
                return self.transact('分享界面', 'rating')
            if r.abandoned and self.hit('攻略'):
                finish_rating(self.run, False, self.tick)
                return True
        return False

    def skills(self):
        r = self.r
        if r.skill_checked and not r.resumed:
            return False
        if self.hit('备战界面'):
            if not r.prep_detail:
                r.thunder = bool(self.hit('备战_六道轰雷'))
                if self.press('备战界面'):
                    r.prep_detail = True
                    r.prep_reads = 0
                    r.prep_value = None
                return self.owned('skills')
            level = next((i for i, key in enumerate(POWER) if self.hit(key)), None)
            # Do not turn a failed recognition into Lv.0 (or Lv.6) before giving up/buying.
            if level is None:
                return self.owned('skills')
            value = (r.thunder, level)
            r.prep_reads = r.prep_reads + 1 if r.prep_value == value else 1
            r.prep_value = value
            if r.prep_reads >= 2 and self.press('左上角返回'):
                r.level, r.skill_checked, r.resumed = level, True, False
                r.level_verified = True
                r.shop_verified = True
                r.boss_verified = r.skill_check_for == 'boss'
                r.prep_detail = False
            return self.owned('skills')
        if self.hit('备战按钮') and (self.map() or self.hit('首领挑战')):
            self.press('备战按钮')
            return self.owned('skills')
        return False

    def entry(self, legacy_navigation=True):
        if legacy_navigation and self.hit('六道之门入口'):
            self.press('六道之门入口')
            return self.owned('entry')
        if self.hit('二次开启') and self.tick.match(ObservedJueEntryUI.上阵提示):
            if self.tick.match(ObservedJueEntryUI.开启灰色):
                self.owned('formation_blocked')
                if now(self.tick) - self.run.since >= 800:
                    raise RuntimeError('孔雀国「开启」处于禁用状态，请检查阵容和体力')
                return True
            if self.press('二次开启'):
                self.r.opened, self.r.skill_checked = True, True
            return self.owned('formation')
        if self.hit('攻略'):
            keys = ('继续', '开启', '二次开启', '确定')
            for key in (*keys, '孔雀国') if legacy_navigation else keys:
                if self.hit(key):
                    if self.press(key):
                        if key == '继续':
                            self.r.resumed, self.r.skill_checked = True, False
                        elif key in ('开启', '二次开启', '确定'):
                            self.r.opened, self.r.skill_checked = True, True
                    return self.owned('opening')
        for key in ('进入按钮', '驱散', '祈愿之舞', '怪力技能'):
            if self.hit(key):
                self.press(key)
                return self.owned('opening')
        return False

    def islands(self):
        r = self.r
        if not self.map() or self.hit('首领挑战') or not r.skill_checked:
            return False
        if self.hit('选择技能按钮'):
            raise RuntimeError('六道觉：旧版重启条件（技能按钮卡住）；保留现场，禁止自动重启')
        if r.summon_confirmed:
            priority = ('宁息',)
            if now(self.tick) - r.summon_since > 10000:
                r.coins -= 300
                r.summon_confirmed = r.summon_pending = False
                priority = island_priority(r.level, r.thunder)
        else:
            priority = island_priority(r.level, r.thunder)
            if summon_shop(r.level, r.thunder, r.coins):
                shops = tuple(n for n in priority if n in ('神秘', '宁息', '绽放'))
                present = tuple(n for n in shops if self.hit(n + '岛屿_图片'))
                if present:
                    priority = present
                elif self.settings.summon_shop:
                    if not r.level_verified:
                        r.skill_checked, r.resumed = False, True
                        r.skill_check_for = 'summon'
                        return True
                    if not self.actual_coins():
                        return True
                    if not summon_shop(r.level, r.thunder, r.coins):
                        return True
                    if self.press('唤息_图色'):
                        r.summon_pending = True
                    return self.owned('islands')
        for name in priority:
            keys = [name + '岛屿_图色']
            if name in ('神秘', '宁息', '绽放'):
                keys.append(name + '岛屿_图片')
            for key in keys:
                hit = self.hit(key)
                if hit and hit.box:
                    if name == '宁息' and not r.thunder and self.settings.shop_buy and not r.shop_verified:
                        r.skill_checked, r.resumed = False, True
                        r.skill_check_for = 'shop'
                        return True
                    # The camera moves the labels. Confirm their identity and size on two frames,
                    # then use the position from the newest frame for the tap.
                    if self.run.gate.target(self.tick, (GROUP, key), hit.box[2:], hit.box):
                        r.normal_chosen = False
                        r.refreshes = 0
                    return self.owned('islands')
        return self.owned('islands')

    def rewards(self):
        reward_page = (self.hit('舞技强化') or self.hit('魅力强化') or
                       (self.run.phase == 'rewards' and self.hit('力量强化')))
        if reward_page:
            # Only reward screens need the three thunder slots / nested power-menu scan.
            visible = {key for key in REWARDS if self.hit(key)}
            key = reward_key(self.r.thunder, visible)
            if key:
                self.owned('rewards')
                if key == '舞技强化':
                    self.press(key)
                    return True
                effect = 'thunder' if key.startswith('六道轰雷') else 'power' if key == '力量强化' else 'none'
                return self.transact(key, effect)
        for key, coins in (('一百奖励', 150), ('一百五奖励', 200)):
            if self.hit(key):
                self.owned('coins')
                return self.transact(key, f'coins:{coins}')
        return False

    def lock(self, kind, unlocked, locked):
        if self.hit(locked):
            self.run.locks[kind] = True
            return False
        if self.hit(unlocked):
            self.press(unlocked)
            return True
        return not self.run.locks[kind]

    def battle_island(self):
        r = self.r
        elite = bool(self.hit('混沌之屿'))
        if not elite and not self.hit('鏖战之屿'):
            return False
        self.owned('island_battle')
        if elite and self.hit('离开') and not self.hit('挑战'):
            return self.transact('离开', 'coins:50', observe='混沌之屿')
        if not self.hit('挑战'):
            self.press('精英怪' if elite else '鏖战之屿')
            return True
        if not self.lock('elite' if elite else 'small', '阵容解锁', '阵容上锁'):
            self.press('挑战')
        return True

    def shops(self):
        r = self.r
        for title, leave in (('神秘之屿', '左上角返回'), ('绽放之屿', '离开')):
            if self.hit(title) and not self.map():
                self.owned(title)
                return self.transact(leave, 'coins:50', observe=title)
        if not self.hit('宁息之屿'):
            return False
        self.owned('shop')
        if r.summon_confirmed:
            r.coins -= 300
            r.summon_confirmed = r.summon_pending = False
        if self.settings.shop_buy and not r.thunder and not r.level_verified:
            raise RuntimeError('六道觉：购买前需先在备战确认实际技能；请回到岛屿地图续跑')
        if self.hit('确定按钮'):
            if not self.settings.shop_buy or not r.shop_action_pending:
                self.press('取消按钮')
                return True
            if r.shop_action_pending == 'refresh':
                if not r.reminder_pending and self.hit('不再提醒'):
                    if self.press('不再提醒'):
                        r.reminder_pending = True
                    return True
                if self.press('确定按钮'):
                    r.shop_action_pending = ''
                    r.reminder_pending = False
                return True
            if not self.actual_coins():
                return True
            if r.coins < 200:
                self.press('取消按钮')
                return True
            return self.transact('确定按钮', 'buy')
        if self.settings.shop_buy and not r.thunder and not self.actual_coins():
            return True
        action = shop_action(r.thunder, bool(self.hit('购买六道轰雷')), r.coins, r.refreshes)
        if not self.settings.shop_buy:
            action = 'leave'
        if action == 'buy':
            item = self.hit('购买六道轰雷')
            x, y, w, h = item.box
            if w <= 37 or h <= 2:
                raise RuntimeError('六道觉：商店识别框不足以推导旧购买区域')
            if self.press('购买六道轰雷', area=(x - 34, y + 2, w - 37, h - 2)):
                r.shop_action_pending = 'buy'
                r.coin_reads = 0
        elif action == 'refresh':
            if self.press('商店刷新', limit=3):
                r.coins -= 100
                r.refreshes += 1
                r.shop_action_pending = 'refresh'
                r.coin_reads = 0
        else:
            return self.transact('商店离开', 'coins:50', observe='宁息之屿')
        return True

    def boss(self):
        r = self.r
        if self.run.phase == 'give_up':
            if self.hit('确定按钮'):
                if self.press('确定按钮') and not r.abandoned:
                    r.abandoned = True
                    record_low(self.run)
                    self.run.give_ups += 1
                return True
            if self.hit('放弃试炼'):
                self.press('放弃试炼')
                return True
        if not self.hit('首领挑战') or not r.skill_checked:
            return False
        if boss_action(r.thunder, r.boss_attempts) is BossAction.GIVE_UP:
            if not r.thunder and not r.boss_verified:
                r.skill_checked, r.resumed = False, True
                r.skill_check_for = 'boss'
                return True  # skills() must actually complete; no stale-count fallback.
            self.owned('give_up')
            self.press('左上角返回')
            return True
        self.owned('boss')
        if not self.lock('boss', '首领解锁', '首领上锁'):
            if self.press('首领挑战'):
                r.boss_entering = True
        return True

    def battle_timeout(self):
        r = self.r
        if not r.boss_entering and r.boss_started is None and r.withdrawal is Withdrawal.RETURN:
            return False
        active_battle = in_battle(self.tick)
        if r.boss_entering and active_battle:
            r.boss_started = now(self.tick)
            r.boss_confirmed = True
            r.boss_entering = False
        if not (self.settings.boss_timeout and r.boss_started is not None):
            return False
        if now(self.tick) - r.boss_started < self.settings.boss_timeout_ms:
            return False
        if not active_battle and r.withdrawal is Withdrawal.RETURN:
            return False
        r.withdrawal = withdraw_stable(self.tick, r.withdrawal, self.run.gate)
        if r.withdrawal is Withdrawal.RESULT:
            r.boss_attempts += 1
            r.boss_started = None
            r.boss_confirmed = False
            r.withdrawal = Withdrawal.RETURN
            explain(self.tick, f'第 {self.run.settlements + 1} 轮首领战第 {r.boss_attempts} 次超时，已点击退出确认',
                    level='WARNING', attempts=r.boss_attempts)
        return self.owned('withdraw')

    def leave(self):
        if self.hit('探索主界面加成') and self.hit('六道之门入口'):
            return None
        if self.hit('攻略'):
            self.press('左上角返回')
        return False


# ── 主循环 ──────────────────────────────────────────────────────

class JueHandler:
    def __init__(self, spec, settings, navigator=None):
        self.spec, self.settings, self.last_run = spec, settings, None
        self.navigator = navigator

    @property
    def completed(self):
        return self.last_run.completed if self.last_run else 0

    def __call__(self, tick):
        if 'liudao_jue' not in tick.state:
            tick.state['liudao_jue'] = JueRun(low_rating_limit=self.settings.low_rating_limit, since=now(tick))
        run = tick.state['liudao_jue']
        self.last_run = run
        run.resume(tick)
        if now(tick) - run.since > self.settings.stuck_timeout_ms:
            raise TimeoutError(f'六道觉: {run.phase} did not advance')
        handoff = between_rounds(tick, run, self.spec, self.navigator, continue_key='继续')
        if handoff is not None:
            return handoff
        screen = Screens(tick, run, self.settings)
        if run.finishing:
            if navigate_six_paths(tick, self.navigator, Scene.EXPLORE):
                return CONTINUE
            return DONE if screen.leave() is None else CONTINUE
        if run.completed >= self.settings.times or (run.stop_pending and not run.round.abandoned):
            run.finishing = True
            run.finish_reason = ('requested 极 clears reached' if run.completed >= self.settings.times
                                 else run.low_rating_reason)
            run.since = now(tick)
            return CONTINUE
        if not run.stop_pending and equip_six_paths_souls(tick, run, self.settings, self.navigator, GROUP):
            run.phase = 'preset_souls'
            run.since = now(tick)
            return CONTINUE
        if self.navigator and other_six_paths_lobby(tick, Scene.LIUDAO_JUE):
            navigate_six_paths(tick, self.navigator, Scene.LIUDAO_JUE)
            screen.owned('entry')
            return CONTINUE
        # Failure settlement, resume skills, entry, islands, rewards, boss: source priority.
        for step in (screen.abandoned, screen.overlays, screen.pending, screen.settlement,
                     screen.skills, lambda: screen.entry(self.navigator is None), screen.islands, screen.shops,
                     screen.battle_island, screen.rewards, screen.boss, screen.battle_timeout):
            if step():
                return CONTINUE
        if in_battle(tick):
            screen.owned('BOSS_BATTLE' if run.round.boss_started is not None else 'BATTLE')
        elif navigate_six_paths(tick, self.navigator, Scene.LIUDAO_JUE):
            screen.owned('entry')
        return CONTINUE
