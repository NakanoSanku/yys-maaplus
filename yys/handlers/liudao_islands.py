"""Handlers for Moon trial island selection and encounters."""

from ..logic import explain
from ..steps import now
from ..ui import any_hit
from .liudao_inputs import GROUP, LEVEL_KEYS, TRANSITION_CLICK_POST_MS, area, hit, press
from .liudao_state import SHOP_PRICE, Mystic, ShopPurchase, confirm_reward_pick, island_priority


GIVE_UP_CANCEL = (1091, 294, 1233, 434)        # 放弃试炼 confirm on the island map: cancel
SHOP_OFFSET = (-51, -35, -54, 59)              # 商店柔风 hit -> its buy button
ISLAND_RECLICK_MS = 1200
SHOP_DIALOG_MS = 3500
SHOP_RESULT_MS = 8000
SMALL_BATTLE_RECLICK_MS = 1000


def island_selection(tick):
    return any_hit(tick, GROUP, ('唤息', '唤息一'))


def leave_island(tick, r, button):
    if not press(tick, button, post_delay=TRANSITION_CLICK_POST_MS):
        return False
    r.island_exit_pending = button
    r.exit_retry_at = now(tick) + 2000
    r.exit_deadline = now(tick) + 10_000
    return True


def island_hit(tick, name):
    return (hit(tick, f'{name}_图色') if name != '混沌' else None) or hit(tick, name)


def select_island(tick, run):
    """Auto.js 岛屿选择 with the level-dependent priority."""
    r = run.round
    if not (r.opened or r.skill_checked) or r.resumed or not island_selection(tick):
        return False
    if hit(tick, '首领界面') or any_hit(tick, GROUP, ('确定', '召唤', '是否购买')):
        return False
    if hit(tick, '放弃试炼'):
        return area(tick, GIVE_UP_CANCEL)
    confirm_reward_pick(r)
    if now(tick) < r.island_next:
        return False
    for selected in island_priority(r.level):
        target = island_hit(tick, selected)
        if target:
            break
    else:
        return False
    if not target.click(pre_delay=0, post_delay=TRANSITION_CLICK_POST_MS):
        return False
    island = selected if selected == '星之屿' else f'{selected}之屿'
    explain(tick, f'选择{island}（柔风抱暖 {r.level} 级）', island=selected, skill_level=r.level)
    r.island_next = now(tick) + ISLAND_RECLICK_MS
    r.shop_purchase = ShopPurchase.AVAILABLE
    r.elite = False
    r.normal_chosen = False
    r.small_battle_reclick_at = 0
    r.mystic = Mystic.START
    return True


def lock(tick, run, kind, unlocked, locked):
    if run.locks[kind]:
        return False
    if hit(tick, locked):
        run.locks[kind] = True
        return False
    if hit(tick, unlocked):
        run.gate.click(tick, GROUP, unlocked)
        return True
    return False


def challenge_small(tick, run, kind):
    if lock(tick, run, kind, '阵容解锁', '阵容上锁'):
        return True
    if not run.locks[kind] or not press(tick, '挑战小怪', post_delay=TRANSITION_CLICK_POST_MS):
        return False
    run.round.small_battle_reclick_at = now(tick) + SMALL_BATTLE_RECLICK_MS
    run.round.elite = kind == 'elite'
    return True


def battle_island(tick, run):
    """Auto.js 战斗函数: 鏖战之屿 / 星之屿, normal monster."""
    r = run.round
    if now(tick) < r.small_battle_reclick_at or not any_hit(tick, GROUP, ('鏖战之屿', '星之屿一')):
        return False
    if (hit(tick, '星之屿一') and not r.normal_chosen
            and press(tick, '普通一', post_delay=TRANSITION_CLICK_POST_MS)):
        r.normal_chosen = True
        r.star_visits += 1
        return True
    if not hit(tick, '挑战小怪') and press(tick, '普通', post_delay=TRANSITION_CLICK_POST_MS):
        r.normal_chosen = True
        return True
    return challenge_small(tick, run, 'small')


def chaos_island(tick, run):
    """Auto.js 混沌函数: leave a conversion event, or fight the elite."""
    r = run.round
    if now(tick) < r.small_battle_reclick_at or not hit(tick, '混沌之屿'):
        return False
    if press(tick, '确定'):
        return True
    if leave_island(tick, r, '混沌离开'):
        return True
    if not hit(tick, '挑战小怪') and press(tick, '精英', post_delay=TRANSITION_CLICK_POST_MS):
        return True
    return challenge_small(tick, run, 'elite')


def rest_island(tick, run):
    """Auto.js 宁息之屿函数: buy 柔风抱暖 for 300 coins when affordable, then leave."""
    r = run.round
    shop = hit(tick, '宁息之屿')
    dialog = hit(tick, '是否购买')
    if not shop and not (dialog and r.shop_purchase in (ShopPurchase.WAIT_DIALOG, ShopPurchase.WAIT_RESULT)):
        return False
    if r.shop_purchase is ShopPurchase.WAIT_RESULT:
        if dialog or hit(tick, '确定') or not hit(tick, '离开'):
            if now(tick) >= r.shop_deadline:
                raise TimeoutError('六道椒图：宁息之屿的购买确认页未完成，停止等待')
            return False
        r.coins -= SHOP_PRICE
        r.level = min(len(LEVEL_KEYS), r.level + 1)
        r.shop_purchase = ShopPurchase.FINISHED
        explain(tick, f'已购买柔风抱暖，升至 {r.level} 级', skill_level=r.level, coins=r.coins)
        return leave_island(tick, r, '离开')
    if r.shop_purchase is ShopPurchase.FINISHED:
        return leave_island(tick, r, '离开') if not dialog else False
    can_buy = r.coins >= SHOP_PRICE and r.level < len(LEVEL_KEYS)
    if dialog:
        if not can_buy:
            if not press(tick, '取消', post_delay=TRANSITION_CLICK_POST_MS):
                return False
            r.shop_purchase = ShopPurchase.FINISHED
            return True
        if not press(tick, '确定', post_delay=TRANSITION_CLICK_POST_MS):
            return False
        r.shop_purchase = ShopPurchase.WAIT_RESULT
        r.shop_deadline = now(tick) + SHOP_RESULT_MS
        return True
    if r.shop_purchase is ShopPurchase.WAIT_DIALOG:
        if now(tick) < r.shop_deadline:
            return False
        r.shop_purchase = ShopPurchase.FINISHED
        explain(tick, '宁息之屿未出现购买确认，离开商店', level='WARNING')
        return leave_island(tick, r, '离开')
    item = hit(tick, '商店柔风') if can_buy else None
    if item and item.box:
        x, y, width, height = item.box
        left, top, right, bottom = SHOP_OFFSET
        if tick.click_area((x + left, y + top, width + right - left, height + bottom - top),
                           post_delay=TRANSITION_CLICK_POST_MS):
            r.shop_purchase = ShopPurchase.WAIT_DIALOG
            r.shop_deadline = now(tick) + SHOP_DIALOG_MS
            explain(tick, f'宁息之屿购买柔风抱暖，等待确认（{SHOP_PRICE} 金币）')
            return True
        return False
    return press(tick, '取消') or leave_island(tick, r, '离开')


def mystic_island(tick, run):
    """Auto.js 神秘之屿: copy 柔风抱暖 (仿造) until level 5; leave conversions."""
    r = run.round
    if not hit(tick, '神秘一'):
        return False
    if r.level > 4 or hit(tick, '五级柔风'):
        return leave_island(tick, r, '退出')
    if hit(tick, '转换') and not hit(tick, '确定'):
        return leave_island(tick, r, '退出')
    if press(tick, '确定', post_delay=TRANSITION_CLICK_POST_MS):
        r.mystic = Mystic.CLOSE
        r.exit_retry_at = now(tick) + 2000
        r.exit_deadline = now(tick) + 10_000
        return True
    if r.mystic is Mystic.COPY and press(tick, '仿造一', post_delay=TRANSITION_CLICK_POST_MS):
        r.mystic = Mystic.CONFIRM
        return True
    if hit(tick, '仿造') and press(tick, '仿造柔风', post_delay=TRANSITION_CLICK_POST_MS):
        r.mystic = Mystic.COPY
        return True
    return False
