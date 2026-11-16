"""Legacy daily/foster routes; live confidence is documented separately."""
from yys.ui.screens.daily.gallery import GalleryUI
from ..navigation import Scene
from ..steps.common import now
from ..ui import GROUPS, any_hit, click, click_any, locator
from yys.flows.shop import PRODUCTS

MERIT_PRODUCTS = PRODUCTS['功勋商店']


def area(tick, group, key):
    left, top, right, bottom = GROUPS[group].DATA[key]
    return tick.click_area((left, top, right - left, bottom - top))


def register_scenes(nav):
    definitions = (
        (Scene.FOSTER_TIME, '寄养', ('剩余时间',)),
        (Scene.FOSTER_LIST, '寄养', ('进入结界2',)),
        # After a successful placement the slot shows the placed card and 结界好友位 misses
        # (live 2026-11-14); 寄养成功_友 marks the same page.
        (Scene.FOSTER_FRIEND, '寄养', ('结界好友位', '寄养成功_友')),
        (Scene.FOSTER, '寄养', ('寄养界面',)),
        (Scene.BARRIER, '寄养', ('结界换肤',)),
        (Scene.MAIL, '领取邮箱', ('一键领取', '一键已读', '删除已读', '无邮件')),
        (Scene.COURTYARD_AGENCY, '庭院事务', ('日常未点击', '日常已点击', '领取成功界面')),
        (Scene.BOUNTY_LOCATION, '悬赏封印', ('发现地点',)),
        (Scene.BOUNTY_FRAGMENT, '悬赏封印', ('式神碎片挑战',)),
        # Auto.js 秘闻副本.js:46-48 accepts the formation lock icon (locked or unlocked) or the
        # challenge button; live 2026-11-13 the button template missed while 秘闻解锁 hit.
        (Scene.SECRET, '秘闻副本', ('秘闻上锁', '秘闻解锁', '秘闻挑战')),
        (Scene.BOUNTY, '悬赏封印', ('悬赏封印界面',)),
        (Scene.SHRINE, '每周商店', ('功勋商店',)),
        (Scene.GUILD_INFO, '每周商店', ('神社',)),
        (Scene.GUILD, '寄养', ('进入结界',)),
        (Scene.WEEKLY_SHOP, '每周商店', ('特殊', '勋章', '友情页')),
        (Scene.SHOP_GIFT, '商店购买', ('商店日常', '免费礼包')),
        (Scene.SHOP, '商店购买', ('礼包屋',)),
        (Scene.JIWEN, '一键每日', ('吉闻界面',)),
        (Scene.FRIENDS, '一键每日', ('吉闻图色',)),
        (Scene.SHARE, '一键每日', ('分享蓝票_微信',)),
        (Scene.PAINTING, '一键每日', ('分享蓝票_绘卷分享',)),
        (Scene.FLOWER, '一键每日', ('花合战问号',)),
    )
    for scene, group, keys in definitions:
        nav.scene(scene, lambda tick, group=group, keys=keys: any_hit(tick, group, keys))
    # 功勋商店退出 alone is a generic pink close X: live 2026-11-13 it matched the 奇惠购物节
    # popup in 礼包屋 and the navigator "exited" it. Require a 功勋 product as well.
    nav.scene(Scene.MERIT_SHOP, lambda tick: bool(tick.match(locator('merit_shop', '功勋商店退出')))
              and any_hit(tick, '每周商店', MERIT_PRODUCTS))
    # Live 2026-11-14: after cancelling a foster the game shows the friend's barrier main
    # page; nothing recognised it, so the flow could not return. Title + house icon.
    nav.scene(Scene.FRIEND_BARRIER, lambda tick: bool(tick.match(locator('foster_friends', '好友寄养界面')))
              and bool(tick.match(locator('explore', '寄养_返回庭院'))))
    nav.scene(Scene.GALLERY, lambda tick: bool(tick.match(GalleryUI.gallery_boss_label))
              or any_hit(tick, 'gallery', ('分享蓝票_式神绘卷', '分享蓝票_图鉴首领')))
    nav.scene(Scene.SHOP_DIALOG, lambda tick: bool(
        tick.match(locator('shop_purchase_dialog', '全买'))
        and any_hit(tick, 'shop_purchase_dialog', ('金币购买', '勋章购买', '友情点购买', '功勋购买'))
    ))



def gallery_boss(tick):
    """图鉴 hall -> 首领: legacy markers first, else the icon just above the live 首领 label."""
    if click_any(tick, 'gallery', ('分享蓝票_式神绘卷', '分享蓝票_图鉴首领')):
        return True
    label = tick.match(GalleryUI.gallery_boss_label)
    if not label:
        return False
    x, y, width, height = label.box
    return bool(tick.click_area((x, y - 45, width, 40)))



def shop_gift_entry(tick):
    """商店 -> 礼包屋 -> 日常 tab.

    Live 2026-11-13 (奇惠购物节): extra event tabs pushed 日常 below the visible tab list,
    and re-clicking 礼包屋 forever never revealed it (Auto.js 商店购买.js:107-123 only clicks
    礼包屋 three times). Click 礼包屋 once, then scroll only the right-hand tab list.
    """
    state = tick.state.setdefault('shop_gift_entry', {'clicked': False, 'next': 0})
    if now(tick) < state['next']:
        return False
    state['next'] = now(tick) + 1500
    if not state['clicked']:
        state['clicked'] = click(tick, 'shop_gifts', '礼包屋')
        return state['clicked']
    return bool(tick.swipe([(1210, 520), (1210, 220)], duration=700))



FOSTER_LIST_RECLICK_MS = 3000


def foster_list_entry(tick):
    """式神育成 + -> friend list. Live 2026-11-14: the list animates in; re-tapping + before
    进入结界2 showed closed it again (14 taps in a loop). Wait between taps."""
    state = tick.state.setdefault('foster_list_entry', {'next': 0})
    if now(tick) < state['next']:
        return False
    state['next'] = now(tick) + FOSTER_LIST_RECLICK_MS
    return bool(tick.click_area((1151, 58, 64, 57)))


FRIEND_ENTER_RECLICK_MS = 3000


def friend_barrier_entry(tick):
    """Friend list -> friend's foster panel. Live 2026-11-16: the navigator tapped 进入结界2
    again while the barrier was loading; the extra tap landed outside the panel that had just
    opened and closed it. Wait between taps, like foster_list_entry."""
    state = tick.state.setdefault('friend_barrier_entry', {'next': 0})
    if now(tick) < state['next']:
        return False
    clicked = click(tick, 'guild', '进入结界2')
    if clicked:
        state['next'] = now(tick) + FRIEND_ENTER_RECLICK_MS
    return clicked


def friend_foster_panel(tick):
    """Friend's barrier main page -> its foster panel: the 式神育成 board, at the same place as
    in one's own barrier (BARRIER -> FOSTER)."""
    state = tick.state.setdefault('friend_foster_panel', {'next': 0})
    if now(tick) < state['next']:
        return False
    state['next'] = now(tick) + FRIEND_ENTER_RECLICK_MS
    return bool(tick.click_area((599, 296, 31, 91)))


def scroll_entry(tick, group, key):
    if group == '寄养' and click(tick, group, key):
        return True
    if tick.match(locator('courtyard', '一键每日_加号按钮')):
        return click(tick, group, key)
    return area(tick, '一键每日', '打开卷轴区域')


def register_links(nav):
    def link(source, target, group, key):
        nav.link(source, target, lambda tick: click(tick, group, key))

    link(Scene.COURTYARD, Scene.MAIL, '领取邮箱', '邮箱入口图片')
    link(Scene.MAIL, Scene.COURTYARD, '领取邮箱', '红叉')
    link(Scene.COURTYARD, Scene.COURTYARD_AGENCY, '庭院事务', '庭院事务')
    link(Scene.COURTYARD_AGENCY, Scene.COURTYARD, '庭院事务', '返回')
    nav.link(Scene.COURTYARD, Scene.SHOP, lambda tick: scroll_entry(tick, '每周商店', '加号按钮_商店'))
    nav.link(Scene.SHOP, Scene.SHOP_GIFT, shop_gift_entry)
    link(Scene.SHOP_GIFT, Scene.SHOP, '商店购买', '返回')
    # Live 2026-11-13: 礼包屋's back arrow misses 商店购买/返回; its house icon (返回庭院) hits.
    link(Scene.SHOP_GIFT, Scene.COURTYARD, '商店购买', '返回庭院')
    link(Scene.SHOP, Scene.WEEKLY_SHOP, '每周商店', '杂货铺')
    link(Scene.WEEKLY_SHOP, Scene.SHOP, '每周商店', '一键返回')
    link(Scene.SHOP, Scene.COURTYARD, '商店购买', '返回')
    nav.link(Scene.SHOP_DIALOG, Scene.WEEKLY_SHOP,
             lambda tick: area(tick, '每周商店', '购买弹窗关闭区域'))
    nav.link(Scene.COURTYARD, Scene.GUILD, lambda tick: scroll_entry(tick, '寄养', '阴阳寮'))
    link(Scene.GUILD, Scene.COURTYARD, '庭院事务', '阴阳寮返回')
    link(Scene.GUILD, Scene.BARRIER, '寄养', '进入结界')
    link(Scene.BARRIER, Scene.GUILD, '寄养', '一键返回')
    link(Scene.FRIEND_BARRIER, Scene.COURTYARD, '寄养', '返回庭院')
    nav.link(Scene.BARRIER, Scene.FOSTER, lambda tick: tick.click_area((599, 296, 31, 91)))
    link(Scene.FOSTER, Scene.BARRIER, '寄养', '寄养界面')
    nav.link(Scene.FOSTER, Scene.FOSTER_LIST, foster_list_entry)
    link(Scene.FOSTER_TIME, Scene.FOSTER, '寄养', '剩余时间')
    link(Scene.FOSTER_LIST, Scene.FOSTER, '寄养', '寄养返回')
    nav.link(Scene.FOSTER_LIST, Scene.FOSTER_FRIEND, friend_barrier_entry)
    nav.link(Scene.FRIEND_BARRIER, Scene.FOSTER_FRIEND, friend_foster_panel)
    # Live 2026-11-14: 寄养返回 here leads to the friend's barrier main page, not the list.
    link(Scene.FOSTER_FRIEND, Scene.FRIEND_BARRIER, '寄养', '寄养返回')
    link(Scene.GUILD, Scene.GUILD_INFO, '每周商店', '寮信息')
    link(Scene.GUILD_INFO, Scene.SHRINE, '每周商店', '神社')
    link(Scene.SHRINE, Scene.MERIT_SHOP, '每周商店', '功勋商店')
    link(Scene.MERIT_SHOP, Scene.SHRINE, '每周商店', '功勋商店退出')
    link(Scene.SHRINE, Scene.GUILD, '每周商店', '一键返回')
    link(Scene.GUILD_INFO, Scene.GUILD, '每周商店', '一键返回')
    nav.link(Scene.COURTYARD, Scene.BOUNTY,
             lambda tick: click_any(tick, 'courtyard', ('悬赏对勾入口', '封')))
    link(Scene.BOUNTY, Scene.COURTYARD, '悬赏封印', '悬赏封印界面')
    link(Scene.BOUNTY_LOCATION, Scene.BOUNTY, '悬赏封印', '发现地点')
    link(Scene.BOUNTY_FRAGMENT, Scene.EXPLORE, '悬赏封印', '发现地点关闭')
    nav.link(Scene.BOUNTY_LOCATION, Scene.BOUNTY_FRAGMENT, bounty_forward)
    nav.link(Scene.BOUNTY_LOCATION, Scene.SECRET, bounty_forward)
    # Round 4 supplies the secret challenge -> selection -> Explore route.
    nav.link(Scene.COURTYARD, Scene.FRIENDS, lambda tick: scroll_entry(tick, '一键每日', '加号按钮_好友'))
    link(Scene.FRIENDS, Scene.JIWEN, '一键每日', '吉闻图色')
    link(Scene.JIWEN, Scene.FRIENDS, '一键每日', '吉闻界面')
    link(Scene.FRIENDS, Scene.COURTYARD, '一键每日', '吉闻图色_关闭')
    nav.link(Scene.COURTYARD, Scene.FLOWER, lambda tick: scroll_entry(tick, '一键每日', '加号按钮_花合战'))
    nav.link(Scene.FLOWER, Scene.COURTYARD, lambda tick: area(tick, '一键每日', '花合战返回区域'))
    # The source locates 图鉴 from the opened scroll at this named click region.
    nav.link(Scene.COURTYARD, Scene.GALLERY, gallery_entry)
    nav.link(Scene.GALLERY, Scene.PAINTING, gallery_boss)
    link(Scene.PAINTING, Scene.SHARE, '一键每日', '分享蓝票_绘卷分享')
    link(Scene.SHARE, Scene.PAINTING, '一键每日', '分享蓝票_分享返回')
    # Legacy 分享蓝票_绘卷返回 reuses the 式神绘卷 colour data; live 2026-11-13 the painting
    # page's back is the top-left button matched by 分享蓝票_分享返回.
    link(Scene.PAINTING, Scene.GALLERY, '一键每日', '分享蓝票_分享返回')
    nav.link(Scene.GALLERY, Scene.COURTYARD, lambda tick: click(tick, 'gallery', '分享蓝票_图鉴返回')
             or bool((hit := tick.match(GalleryUI.gallery_back)) and hit.click()))


def gallery_entry(tick):
    if tick.match(locator('courtyard', '一键每日_加号按钮')):
        return tick.click_area((74, 608, 75, 81))
    return area(tick, '一键每日', '打开卷轴区域')


def bounty_forward(tick):
    selected = tick.state.get('bounty_forward')
    if selected is None:
        raise RuntimeError('No bounty location selected by gameplay')
    # Re-recognize before navigating; never reuse an unverified stale click box.
    result = tick.match(locator('bounty_locations', '前往'))
    boxes = result.boxes or ((result.box,) if result.box else ())
    if selected not in boxes:
        raise RuntimeError('Selected bounty location disappeared')
    return tick.click_area(selected)
