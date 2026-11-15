"""One step per 月之海 screen. Each returns True when it handled this tick (at most one input).

Ported from Auto.js 六道椒图.js; the legacy function each step mirrors is named in its
docstring. Legacy blocking waits become per-tick checks against the round state.
"""
import random
from ..decisions.liudao import (BOSS_LEVEL, REFRESH_COST, SHOP_PRICE, BossAction, RewardAction,
                                RewardView, boss_action, island_priority, reward_action)
from ..steps.common import now
from ..steps.observed import region_box
from ..steps.raid_battle import Withdrawal, withdraw
from ..ui import any_hit, click, locator
from .state import Mystic

GROUP = '六道椒图'
SKIP_ANIMATION = (686, 398, 797, 440)
REWARD_SLOTS = {1: (163, 578, 274, 613), 2: (436, 576, 546, 615), 3: (709, 577, 825, 617)}
REWARD_FALLBACK = (1032, 583, 1144, 620)       # 万相之赐
GIVE_UP_CANCEL = (1091, 294, 1233, 434)        # 放弃试炼 confirm on the island map: cancel
MYSTIC_CLOSE = (1024, 450, 1185, 588)
SHOP_OFFSET = (-51, -35, -54, 59)              # 商店柔风 hit -> its buy button
LEVEL_KEYS = ('一级柔风', '二级柔风', '三级柔风', '四级柔风', '伍级柔风')
PICK_CONFIRM_MS = 2500
ISLAND_RECLICK_MS = 2000


def hit(tick, key):
    return tick.match(locator(GROUP, key))


def press(tick, key):
    return click(tick, GROUP, key)


def area(tick, region):
    return bool(tick.click_area(region_box(region)))


def island_selection(tick):
    return any_hit(tick, GROUP, ('唤息', '唤息一'))


def overlays(tick, run, settings):
    """Popups the legacy main loop checks every pass, independent of the current island."""
    r = run.round
    if any_hit(tick, GROUP, ('御魂满', '御魂不全')):
        raise RuntimeError('六道椒图：御魂满或御魂不全，停止')
    if r.reminder_pending and press(tick, '确定'):
        r.reminder_pending = False
        return True
    if hit(tick, '购买万相赐福'):
        # 购买万相赐福 prompt: tick 不再提醒, then 取消 (never buy).
        return press(tick, '不再提醒') or press(tick, '取消')
    if press(tick, '不再提醒'):
        r.reminder_pending = True
        return True
    if abandon_battle(tick, run):
        return True
    if press(tick, '跳过动画'):
        return True
    if hit(tick, '双倍宝箱使用'):
        from .shared import chest
        return chest(tick, run, settings, hit, press)
    for key, coins in (('一百奖励', 100), ('一百五奖励', 150)):
        if press(tick, key):
            r.coins += coins
            r.boss_started = None
            r.boss_attempts = 0
            return True
    if hit(tick, '召唤'):
        return press(tick, '取消')
    return False


def abandon_battle(tick, run):
    """Auto.js 处理战斗失败放弃前行."""
    r = run.round
    if press(tick, '放弃前行'):
        r.abandoned = True
        r.boss_started = None
        return True
    if hit(tick, '放弃弹窗') and press(tick, '放弃前行确认'):
        r.abandoned = True
        r.boss_started = None
        r.boss_attempts = 0
        record_low(run)
        run.give_ups += 1
        return True
    return False


def record_low(run):
    from ..decisions.liudao import record_low as next_streak
    if run.round.low_recorded:
        return
    run.round.low_recorded = True
    run.low_streak, stop = next_streak(run.low_streak)
    run.stop_pending = run.stop_pending or stop


def settlement(tick, run):
    """Auto.js 结算获得奖励 -> 御神升级 -> 六道通关结算 (rating 极 decides the count)."""
    from .shared import finish_rating
    from ..steps.settlement import Outcome, step
    r = run.round
    if press(tick, '结算获得奖励'):
        r.settled = True
        r.boss_started = None
        return True
    if not r.settled:
        return False
    if press(tick, '御神升级'):
        return True
    r.rating_ji = r.rating_ji or bool(hit(tick, '六道评分极'))
    if step(tick, success=('六道通关结算',), failure=(), intermediate=()) is not Outcome.SUCCESS:
        return False
    finish_rating(run, r.rating_ji)
    return True


def reward(tick, run):
    """Auto.js 选择技能: refresh for 柔风抱暖, pick it, or take 万相之赐."""
    r = run.round
    if not hit(tick, '万相之赐'):
        return False
    if r.pick_pending:
        slot, clicked_at = r.pick_pending
        if not hit(tick, f'柔风{"一二三"[slot - 1]}') or not hit(tick, '刷新'):
            r.level += 1
            r.refreshes = 0
            r.pick_pending = None
        elif now(tick) - clicked_at > PICK_CONFIRM_MS:
            r.pick_pending = None     # legacy: the page did not change, level unchanged
        return True
    slot = next((index for index in (1, 2, 3) if hit(tick, f'柔风{"一二三"[index - 1]}')), None)
    view = RewardView(rufeng_slot=slot, rufeng_any=bool(hit(tick, '柔风四')),
                      refresh=bool(hit(tick, '刷新')), reminder=bool(hit(tick, '不再提醒')))
    action = reward_action(view, r.route())
    if action is RewardAction.REFRESH and press(tick, '刷新'):
        r.refreshes += 1
        r.coins -= REFRESH_COST
    elif action is RewardAction.PICK:
        area(tick, REWARD_SLOTS[slot])
        r.pick_pending = (slot, now(tick))
    elif action is RewardAction.FALLBACK:
        area(tick, REWARD_FALLBACK)
        r.refreshes = 0   # an elite clear can offer a second, independent reward page
    return True


def boss_timeout(tick, run, settings):
    """Auto.js: a boss battle running past the timeout is withdrawn and retried (max 2)."""
    r = run.round
    if not (settings.boss_timeout and r.boss_started is not None):
        return False
    if now(tick) - r.boss_started < settings.boss_timeout_ms:
        return False
    before = r.withdrawal
    r.withdrawal = withdraw(tick, r.withdrawal)
    if r.withdrawal is Withdrawal.RESULT:
        r.boss_attempts += 1
        r.boss_started = None
        r.withdrawal = Withdrawal.RETURN
    return r.withdrawal is not before


def entry(tick):
    """From the explore bar: 六道之门 -> 月之海 (Auto.js main loop, first two checks)."""
    return press(tick, '六道椒图入口') or press(tick, '六道副本进入')


def opening(tick, run):
    """Auto.js 开局函数: 开启/确定/继续, skip the intro, take the opening 柔风抱暖."""
    r = run.round
    if r.skip_pending:
        r.skip_pending = False
        return area(tick, SKIP_ANIMATION)
    if not hit(tick, '确定'):
        for key in ('椒图开启', '椒图确定一', '椒图开启一'):
            if press(tick, key):
                r.opened = True
                r.resumed = False
                r.skill_checked = False
                r.midway_refresh = False
                return True
        if now(tick) >= r.resume_next and press(tick, '椒图继续'):
            r.resumed = True
            r.resume_next = now(tick) + random.randint(3000, 5000)
            return True
    if press(tick, '开局跳过'):
        r.skip_pending = True
        return True
    return press(tick, '开局柔风')


def midway(tick, run):
    """Auto.js 处理中途进入逻辑: read the 柔风 level from 备战 after resuming a round."""
    r = run.round
    if r.skill_checked or (r.opened and not r.resumed):
        return False
    for level, key in enumerate(LEVEL_KEYS, 1):
        if hit(tick, key):
            r.level = level
            r.skill_checked = True
            r.resumed = False
            r.midway_refresh = True
            return press(tick, '退出')
    if hit(tick, '备战界面'):
        # Auto.js clicks 备战界面 (its click area is the first skill icon) to open the skill
        # detail, where the 柔风 level badge is read.
        if now(tick) >= r.prep_next:
            r.prep_next = now(tick) + 1500
            return press(tick, '备战界面')
        return True
    if any_hit(tick, GROUP, ('召唤', '是否购买', '确定')):
        return False
    if hit(tick, '备战按钮'):
        return press(tick, '备战按钮')
    return False


def select_island(tick, run):
    """Auto.js 岛屿选择 with the level-dependent priority."""
    r = run.round
    if not (r.opened or r.skill_checked) or r.resumed or not island_selection(tick):
        return False
    if hit(tick, '首领界面') or any_hit(tick, GROUP, ('确定', '召唤', '是否购买')):
        return False
    if hit(tick, '放弃试炼'):
        return area(tick, GIVE_UP_CANCEL)
    if now(tick) < r.island_next:
        return True
    for name in island_priority(r.level):
        target = (hit(tick, f'{name}_图色') if name != '混沌' else None) or hit(tick, name)
        if target:
            target.click()
            r.island_next = now(tick) + ISLAND_RECLICK_MS
            r.elite = False
            r.normal_chosen = False
            r.mystic = Mystic.START
            return True
    return False


def lock(tick, run, kind, unlocked, locked):
    if run.locks[kind]:
        return False
    if hit(tick, locked):
        run.locks[kind] = True
        return False
    if press(tick, unlocked):
        run.locks[kind] = True
        return True
    return False


def battle_island(tick, run):
    """Auto.js 战斗函数: 鏖战之屿 / 星之屿, normal monster."""
    r = run.round
    if not any_hit(tick, GROUP, ('鏖战之屿', '星之屿一')):
        return False
    if hit(tick, '星之屿一') and not r.normal_chosen and press(tick, '普通一'):
        r.normal_chosen = True
        r.star_visits += 1
        return True
    if not hit(tick, '挑战小怪') and press(tick, '普通'):
        r.normal_chosen = True
        return True
    if lock(tick, run, 'small', '阵容解锁', '阵容上锁'):
        return True
    return bool(run.locks['small'] and press(tick, '挑战小怪'))


def chaos_island(tick, run):
    """Auto.js 混沌函数: leave a conversion event, or fight the elite."""
    r = run.round
    if not hit(tick, '混沌之屿'):
        return False
    if not hit(tick, '确定') and press(tick, '混沌离开'):
        return True
    if press(tick, '确定'):
        return True
    if not hit(tick, '挑战小怪') and press(tick, '精英'):
        return True
    if lock(tick, run, 'elite', '阵容解锁', '阵容上锁'):
        return True
    if run.locks['elite'] and press(tick, '挑战小怪'):
        r.elite = True
        return True
    return False


def rest_island(tick, run):
    """Auto.js 宁息之屿函数: buy 柔风抱暖 for 300 coins when affordable, then leave."""
    r = run.round
    if not hit(tick, '宁息之屿'):
        return False
    if hit(tick, '是否购买'):
        if press(tick, '确定'):
            r.coins -= SHOP_PRICE
            r.level += 1
        return True
    item = hit(tick, '商店柔风') if r.coins >= SHOP_PRICE else None
    if item and item.box:
        x, y, width, height = item.box
        left, top, right, bottom = SHOP_OFFSET
        return bool(tick.click_area((x + left, y + top, width + right - left, height + bottom - top)))
    return press(tick, '取消') or press(tick, '离开')


def mystic_island(tick, run):
    """Auto.js 神秘之屿: copy 柔风抱暖 (仿造) until level 5; leave conversions."""
    r = run.round
    if not hit(tick, '神秘一'):
        return False
    if r.level > 4 or hit(tick, '五级柔风'):
        return press(tick, '退出')
    if hit(tick, '转换') and not hit(tick, '确定'):
        return press(tick, '退出')
    if r.mystic is Mystic.CLOSE:
        r.mystic = Mystic.START
        r.level += 1
        return area(tick, MYSTIC_CLOSE)
    if hit(tick, '确定'):
        r.mystic = Mystic.CLOSE
        return press(tick, '确定')
    if r.mystic is Mystic.COPY and press(tick, '仿造一'):
        r.mystic = Mystic.CONFIRM
        return True
    if hit(tick, '仿造') and press(tick, '仿造柔风'):
        r.mystic = Mystic.COPY
        return True
    return False


def boss(tick, run):
    """Auto.js 挑战首领 / 放弃试炼."""
    r = run.round
    if not (r.opened or r.skill_checked) or not hit(tick, '首领界面'):
        return False
    if boss_action(r.level, r.boss_attempts) is BossAction.CHALLENGE:
        if lock(tick, run, 'boss', '首领阵容解锁', '首领阵容上锁'):
            return True
        if (run.locks['boss'] or not hit(tick, '首领阵容解锁')) and press(tick, '首领挑战'):
            r.boss_started = now(tick)
            return True
        return False
    if r.level < BOSS_LEVEL and not r.level_verified:
        # Live 2026-11-14: the counted level said < 4 while the real 柔风 was Lv.5 (upgrades
        # also arrive through 万相之赐 and other events the legacy counter never saw).
        # Read the real level from 备战 before giving up; midway() does the reading.
        r.level_verified = True
        if hit(tick, '备战按钮'):
            r.skill_checked = False
            r.resumed = True
            return press(tick, '备战按钮')
    # Not strong enough (柔风 < 4) or the boss timed out twice: give up the trial.
    if hit(tick, '确定'):
        press(tick, '确定')
        r.abandoned = True
        r.boss_started = None
        run.give_ups += 1
        record_low(run)
        return True
    return press(tick, '放弃试炼') or press(tick, '退出')


def leave(tick):
    """Auto.js 退出六道椒图返回探索主界面: top-left back until the explore page shows."""
    if hit(tick, '探索主界面加成'):
        return None
    if hit(tick, '攻略'):
        return press(tick, '左上角返回')
    return False

