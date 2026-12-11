"""庭院、町中、商店和阴阳寮菜单的场景与连线。"""

from .navigation import Scene

# Resolve shared route callbacks when registering so the original yys.routes hooks remain valid.


def shop_gift_entry(tick):
    """商店 -> 礼包屋 -> 日常 tab.

    Live 2026-11-13 (奇惠购物节): extra event tabs pushed 日常 below the visible tab list,
    and re-clicking 礼包屋 forever never revealed it (Auto.js 商店购买.js:107-123 only clicks
    礼包屋 three times). Click 礼包屋 once, then scroll only the right-hand tab list.
    """
    from . import routes

    state = tick.state.setdefault('shop_gift_entry', {'opened': False, 'next': 0, 'scrolls': 0})
    current = routes.now(tick)
    if current - state.get('last', current) > routes.STALE_OBSERVATION_MS:
        state.clear()
        state.update(opened=False, next=0, scrolls=0)
    state['last'] = current
    action = state.get('action')
    if action == 'daily' and current < state['next']:
        return False
    previous = state.get('daily_box')
    daily = tick.match(routes.locator('shop_gifts', '商店日常'))
    state['daily_box'] = visible = daily.box if daily else None
    if visible is not None:
        if action in ('open', 'scroll'):
            if previous is None or not routes.steady_box((previous,), (visible,)):
                return False
        elif current < state['next']:
            return False
        if routes.click(tick, 'shop_gifts', '商店日常'):
            state.update(action='daily', next=current + 1500, daily_box=None, scrolls=0)
            return True
        return False
    if current < state['next']:
        return False
    state['next'] = current + 1500
    if not state['opened'] or state.get('scrolls', 0) >= 6:
        if routes.click(tick, 'shop_gifts', '礼包屋'):
            state.update(action='open', opened=True, scrolls=0)
            return True
        return False
    scrolls = state.get('scrolls', 0)
    state['action'] = 'scroll'
    state['scrolls'] = scrolls + 1
    points = [(1210, 520), (1210, 220)] if scrolls < 3 else [(1210, 220), (1210, 520)]
    return bool(tick.swipe(points, duration=700))


def shop_return_home(tick):
    from . import routes

    return routes.click_any(tick, '商店购买', ('返回庭院', '返回'))


def register_scenes(nav, settings):
    from . import routes
    from .ui.screens.courtyard import pet_backyard, pet_house

    nav.scene(Scene.SECRET_WEEKLY_OPENING, routes.SecretSelectionUI.每周挑战开启)
    nav.scene(Scene.PET_HOUSE, pet_house.visible, anchors=(pet_house.PetHouseUI.标题,))
    nav.scene(Scene.PET_BACKYARD, pet_backyard.visible, anchors=(pet_backyard.PetBackyardUI.标题,))
    nav.scene(Scene.MOYU_PANEL, lambda tick: bool(
        tick.match(routes.locator('slacking', '活动标题')) and tick.match(routes.locator('slacking', '福运御守图标'))
        and not tick.match(routes.locator('slacking', '规则说明'))),
        anchors=routes.screen_markers('slacking', '活动标题'))
    nav.scene(Scene.SUMMON_ROOM, lambda tick: all(tick.match(marker) for marker in
        routes.screen_markers('shikigami_return', '召唤标题', '召唤页神龛')),
        anchors=routes.screen_markers('shikigami_return', '召唤标题'))
    nav.scene(Scene.SHIKIGAMI_RETURN, lambda tick: bool(
        tick.match(routes.locator('shikigami_return', '神龛标题'))
        and tick.match(routes.locator('shikigami_return', '返魂已选'))
    ), anchors=routes.screen_markers('shikigami_return', '神龛标题'))
    nav.scene(Scene.SHIKIGAMI_SHRINE, lambda tick: all(tick.match(marker) for marker in
        routes.screen_markers('shikigami_return', '神龛标题', '神龛返魂标签')),
        anchors=routes.screen_markers('shikigami_return', '神龛标题'))
    # The 吉闻 title is still visible behind the greeting dialog.
    nav.scene(Scene.JIWEN_BLESSING_DIALOG, routes.blessing_dialog_visible,
              anchors=routes.screen_markers('blessing_dialog', '标题', '上移标题'))
    nav.scene(Scene.JIWEN, routes.jiwen_page,
              anchors=routes.screen_markers('jiwen', '吉闻标题', '吉闻标题常用位置', '吉闻界面'))
    nav.scene(Scene.ROSTER_PRESETS, lambda tick: bool(
        tick.match(routes.RosterPresetUI.式神录标题) and tick.match(routes.RosterPresetUI.式神录队伍预设)),
              anchors=(routes.RosterPresetUI.式神录标题,))
    nav.scene(Scene.ROSTER, routes.RosterPresetUI.式神录标题)
    nav.scene(Scene.DELEGATION, routes.delegation_scene,
              anchors=routes.screen_markers('delegation', '标题', '折叠列表'))
    nav.scene(Scene.SOUL_INVENTORY, lambda tick: all(tick.match(marker) for marker in
        routes.screen_markers('soul_inventory', '御魂标题', '装配已选')),
        anchors=routes.screen_markers('soul_inventory', '装配已选'))
    nav.scene(Scene.SOUL_OFFER, lambda tick: bool(
        tick.match(routes.locator('soul_inventory', '御魂标题'))
        and tick.match(routes.locator('soul_inventory', '奉纳已选'))
        and not tick.match(routes.locator('soul_inventory', '贪吃鬼小屋'))),
        anchors=routes.screen_markers('soul_inventory', '奉纳已选'))
    nav.scene(Scene.SOUL_CLEANUP, routes.soul_cleanup_scene,
        anchors=routes.screen_markers('soul_inventory', '整理已选', '进入奉纳', '已弃置界面', '奉纳神赐'))
    nav.scene(Scene.PRESET, routes.battle_preset_open,
              anchors=routes.screen_markers('preset', '阴界预设边框', '预设滑块'))
    nav.scene(Scene.ACTIVITY_OVERVIEW, routes.ActivityOverviewUI.标题)
    nav.scene(Scene.ULTRA_CAMPAIGN, routes.UltraCampaignUI.标题)
    nav.scene(Scene.MONTHLY_GENJI, routes.MonthlyGenjiUI.标题)
    nav.scene(Scene.YINJIE_CHALLENGE, routes.yinjie_challenge_open,
              anchors=routes.screen_markers('yinjie_challenge', '标题'))
    from .ui.screens.guild.kirin_challenge import challenge_open as kirin_challenge_open
    nav.scene(Scene.KIRIN, kirin_challenge_open,
              anchors=routes.screen_markers('kirin_challenge', '鬼王专属题头', '狩猎血条'))
    nav.scene(Scene.YINJIE_MAP, lambda tick: bool(tick.match(routes.YinjieMapUI.标题)
                                                   or tick.match(routes.locator('kirin_challenge', '狩猎战标题')))
              and not kirin_challenge_open(tick),
              anchors=(routes.YinjieMapUI.标题, routes.locator('kirin_challenge', '狩猎战标题')))
    from .ui.screens.shop.specialty_shop import page_open as specialty_open
    for shop in (Scene.HONOR_SHOP, Scene.CHARM_SHOP, Scene.SOUL_SHOP, Scene.MYSTERY_SHOP):
        anchors = routes.screen_markers('specialty_shop', '货架标题')
        if shop in (Scene.HONOR_SHOP, Scene.CHARM_SHOP):
            anchors += routes.screen_markers('weekly_shop', '已选分类')
        if shop is Scene.HONOR_SHOP:
            anchors += routes.screen_markers('specialty_shop', '斗技页签已选')
        if shop is Scene.CHARM_SHOP:
            anchors += routes.screen_markers('specialty_shop', '魅力页签已选')
        if shop is Scene.SOUL_SHOP:
            anchors += routes.screen_markers('specialty_shop', '秘魂屋已选')
        nav.scene(shop, lambda tick, name=shop.value: specialty_open(tick, name), anchors=anchors)
    nav.scene(Scene.GUILD_WISH, routes.guild_wish_visible,
              anchors=routes.screen_markers('guild_activities', '祈愿页签已选', '祈愿标题'))
    for scene, marker in ((Scene.GUILD_BOSS, '首领标题'), (Scene.GUILD_FEAST, '宴会标题'),
                          (Scene.GUILD_DONATION, '捐献标题')):
        nav.scene(scene, lambda tick, key=marker: bool(tick.match(routes.locator('guild_activities', key))
                                                       and tick.match(routes.locator('guild_activities', '返回'))),
                  anchors=routes.screen_markers('guild_activities', marker))
    from .demon_routing import register_demon_scenes
    register_demon_scenes(nav)
    bet_title = routes.hyakki_title(settings.hyakki.page_title or '百鬼夜行', task_key='hyakki')
    nav.scene(Scene.HYAKKI, lambda tick: routes.hyakki_entry(tick) or (
        tick.context.task_name == '百鬼夜行' and (
            routes.hyakki_exit_prompt(tick)
            or bool(tick.match(routes.HyakkiBetUI.百鬼开始) and tick.match(bet_title)))),
        anchors=(routes.locator('hyakki_entry', '百鬼入口关闭'),
                 routes.locator('hyakki_bet', '退出提示'), routes.HyakkiBetUI.百鬼开始))
    nav.scene(Scene.TOWN_MODE, routes.TownModeUI.町中模式标题)
    nav.scene(Scene.TOWN_GUIDE, lambda tick: bool(
        tick.match(routes.TownGuideUI.町中设置路径) and tick.match(routes.TownGuideUI.町中提示继续)),
              anchors=(routes.TownGuideUI.町中设置路径,))
    nav.scene(Scene.MARTIAL_HALL, lambda tick: bool(
        tick.match(routes.MartialHallUI.武馆返回) and tick.match(routes.MartialHallUI.斗技招牌)),
              anchors=(routes.MartialHallUI.武馆返回,))
    nav.scene(Scene.DUEL, routes.duel_lobby,
              anchors=routes.screen_markers('duel_match', '斗技标题'))
    nav.scene(Scene.TOWN, routes.town_home, anchors=(
        routes.TownUI.町中返回, routes.TownUI.庭院路标, routes.TownUI.庭院路标文字, routes.TownUI.秘卷书童,
        routes.TownUI.达摩武场, routes.TownUI.百鬼夜行招牌, routes.TownUI.活动灯笼,
    ))
    # The shrine control stays visible behind both the shelf and the product dialog.
    nav.scene(Scene.MERIT_SHOP_DIALOG, lambda tick: bool(tick.match(routes.locator('merit_shop', '弹窗后货架标题')))
              and bool(tick.match(routes.locator('shop_purchase_dialog', '功勋购买'))),
              anchors=routes.screen_markers('merit_shop', '弹窗后货架标题'))
    nav.scene(Scene.SHOP_DIALOG, lambda tick: bool(
        routes.any_hit(tick, 'shop_purchase_dialog', ('金币购买', '勋章购买', '友情点购买', '功勋购买'))
        and routes.any_hit(tick, 'shop_purchase_dialog', ('全买', '限购弹窗分隔纹'))
    ),
              anchors=routes.screen_markers('shop_purchase_dialog', '金币购买', '勋章购买', '友情点购买', '功勋购买'))
    nav.scene(Scene.MERIT_SHOP, routes.locator('merit_shop', '货架标题'))
    nav.scene(Scene.BARRIER_INVITES, lambda tick: bool(
        tick.match(routes.locator('barrier_invites', '标题'))
        and tick.match(routes.locator('barrier_invites', '关闭'))),
              anchors=routes.screen_markers('barrier_invites', '标题'))
    nav.scene(Scene.BARRIER_CARDS, lambda tick: bool(
        tick.match(routes.locator('barrier_cards', '标题'))
        and tick.match(routes.locator('barrier_cards', '关闭'))
        and not tick.match(routes.locator('barrier_invites', '标题'))
        and not tick.match(routes.locator('barrier_invite_edit', '人数标题'))),
              anchors=routes.screen_markers('barrier_cards', '标题'))
    nav.scene(Scene.FOSTER_LIST, lambda tick: bool(
        tick.match(routes.locator('foster_friends', '列表标题')) or tick.match(routes.locator('guild', '进入结界2'))),
              anchors=(routes.locator('foster_friends', '列表标题'), routes.locator('guild', '进入结界2')))
    nav.scene(Scene.BOUNTY_LOCATION, routes.bounty_location,
              anchors=routes.screen_markers('bounty_locations', '悬赏目标', '发现地点'))
    definitions = (
        (Scene.FOSTER_TIME, '寄养', ('剩余时间',)),
        # The own panel's record sign identifies the page even when the friend's
        # occupied slot also matches the placement success badge.
        (Scene.FOSTER, '寄养', ('寄养界面',)),
        # After a successful placement the slot shows the placed card and 结界好友位 misses
        # (live 2026-11-14); 寄养成功_友 marks the same page.
        (Scene.FOSTER_FRIEND, '寄养', ('结界好友位', '寄养成功_友')),
        (Scene.BARRIER, '寄养', ('结界换肤',)),
        (Scene.MAIL, '领取邮箱', ('一键领取', '一键已读', '删除已读', '无邮件')),
        (Scene.COURTYARD_AGENCY, None, routes.agency_scene),
        (Scene.BOUNTY_FRAGMENT, '悬赏封印', ('式神碎片挑战',)),
        # Auto.js 秘闻副本.js:46-48 accepts the formation lock icon (locked or unlocked) or the
        # challenge button; live 2026-11-13 the button template missed while 秘闻解锁 hit.
        (Scene.SECRET, '秘闻副本', ('秘闻上锁', '秘闻解锁', '秘闻挑战')),
        (Scene.BOUNTY, '悬赏封印', ('悬赏封印界面',)),
        (Scene.SHRINE, None, routes.shrine_entrance),
        (Scene.GUILD_INFO, None, routes.guild_info),
        (Scene.GUILD, '寄养', ('进入结界',)),
        (Scene.WEEKLY_SHOP, '每周商店', ('特殊', '勋章', '友情页')),
        (Scene.FRIENDS, '一键每日', ('吉闻图色',)),
        (Scene.SHARE, 'share', ('绘卷微信按钮',)),
        (Scene.PAINTING, '一键每日', ('分享蓝票_绘卷分享',)),
        (Scene.FLOWER, 'flower', ('标题', '花合战问号')),
    )
    for scene, group, keys in definitions:
        if scene is Scene.GUILD_INFO:
            nav.scene(scene, keys, anchors=routes.screen_markers('每周商店', '神社'))
        elif group is None:
            anchors = (routes.screen_markers('庭院事务', '日常未点击', '日常已点击', '领取成功界面')
                       + routes.screen_markers('agency', '事务清单标题', '领取清单标题')
                       if scene is Scene.COURTYARD_AGENCY
                       else routes.screen_markers('shrine', '功勋商店牌题', '功勋商店卡片', '功勋商店标题'))
            nav.scene(scene, keys, anchors=anchors)
        else:
            nav.any_scene(scene, group, keys)
    # Dismissing the reward can leave the offer dialog over the daily shelf.
    nav.scene(Scene.SHOP_GIFT_DIALOG, routes.gift_offer,
              anchors=routes.screen_markers('shop_gifts', '每日礼包弹窗边框'))
    nav.scene(Scene.SHOP_GIFT, routes.gift_shelf,
              anchors=routes.screen_markers('shop_gifts', '首格每日礼包'))
    nav.scene(Scene.SHOP, lambda tick: bool(tick.match(routes.locator('shop_gifts', '礼包屋'))),
              anchors=routes.screen_markers('shop_gifts', '礼包屋'))
    # Live 2026-11-14: after cancelling a foster the game shows the friend's barrier main
    # page; nothing recognised it, so the flow could not return. Title + house icon.
    nav.scene(Scene.FRIEND_BARRIER, lambda tick: bool(tick.match(routes.locator('foster_friends', '好友寄养界面')))
              and bool(tick.match(routes.locator('explore', '寄养_返回庭院'))),
              anchors=routes.screen_markers('foster_friends', '好友寄养界面'))
    nav.scene(Scene.GALLERY_DETAIL, lambda tick: bool(tick.match(routes.GalleryUI.首领详情关闭))
              and bool(tick.match(routes.locator('gallery', '分享蓝票_式神绘卷'))),
              anchors=(routes.GalleryUI.首领详情关闭,))
    nav.scene(Scene.GALLERY, lambda tick: bool(tick.match(routes.GalleryUI.gallery_boss_label))
              or bool(tick.match(routes.locator('gallery', '分享蓝票_图鉴首领'))),
              anchors=(routes.GalleryUI.gallery_boss_label, routes.locator('gallery', '分享蓝票_图鉴首领')))


def register_links(nav):
    from . import routes
    from .routes import StableLink

    def link(source, target, group, key):
        nav.link(source, target, lambda tick: routes.click(tick, group, key))

    nav.link(Scene.COURTYARD, Scene.PET_HOUSE, StableLink('pet_house', ('庭院小屋',), scope=Scene.COURTYARD))
    nav.link(Scene.PET_HOUSE, Scene.PET_BACKYARD, StableLink('pet_house', ('前往后院',), scope=Scene.PET_HOUSE))
    nav.link(Scene.PET_HOUSE, Scene.COURTYARD, StableLink('pet_house', ('返回',), scope=Scene.PET_HOUSE))
    nav.link(Scene.PET_BACKYARD, Scene.PET_HOUSE, StableLink('pet_backyard', ('返回小屋',), scope=Scene.PET_BACKYARD))
    nav.link(Scene.PET_BACKYARD, Scene.COURTYARD, StableLink('pet_house', ('返回',), scope=Scene.PET_BACKYARD))
    nav.link(Scene.COURTYARD, Scene.SUMMON_ROOM,
             StableLink('shikigami_return', ('庭院召唤灯笼',), scope=Scene.COURTYARD))
    nav.link(Scene.SUMMON_ROOM, Scene.SHIKIGAMI_SHRINE,
             StableLink('shikigami_return', ('召唤页神龛',), scope=Scene.SUMMON_ROOM))
    nav.link(Scene.SHIKIGAMI_SHRINE, Scene.SHIKIGAMI_RETURN,
             StableLink('shikigami_return', ('神龛返魂标签',), scope=Scene.SHIKIGAMI_SHRINE))
    for source in (Scene.SHIKIGAMI_SHRINE, Scene.SHIKIGAMI_RETURN):
        nav.link(source, Scene.SUMMON_ROOM, StableLink('shikigami_return', ('神龛返回',), scope=source))
    nav.link(Scene.SUMMON_ROOM, Scene.COURTYARD,
             StableLink('shikigami_return', ('召唤页返回',), scope=Scene.SUMMON_ROOM))
    nav.link(Scene.COURTYARD, Scene.ROSTER,
             StableLink('courtyard', ('式神录入口', '式神录文字'), scope=Scene.COURTYARD))
    nav.link(Scene.TOWN, Scene.MOYU_PANEL, StableLink('slacking', ('町中摸鱼入口',), scope=Scene.TOWN))
    nav.link(Scene.MOYU_PANEL, Scene.TOWN, StableLink('slacking', ('返回',), scope=Scene.MOYU_PANEL))
    nav.link(Scene.MOYU_PANEL, Scene.GUILD, StableLink('slacking', ('返回',), scope=Scene.MOYU_PANEL))
    nav.link(Scene.ROSTER, Scene.ROSTER_PRESETS, StableLink('preset', ('式神录预设',), scope=Scene.ROSTER))
    nav.link(Scene.ROSTER, Scene.COURTYARD, StableLink('preset', ('式神录返回',), scope=Scene.ROSTER))
    nav.link(Scene.ROSTER, Scene.SOUL_INVENTORY,
             StableLink('soul_inventory', ('式神录御魂轮盘', '整理入口', '御魂清理入口'), scope=Scene.ROSTER))
    nav.link(Scene.SOUL_INVENTORY, Scene.SOUL_CLEANUP,
             StableLink('soul_inventory', ('整理灯笼',), scope=Scene.SOUL_INVENTORY))
    nav.link(Scene.SOUL_INVENTORY, Scene.SOUL_OFFER,
             StableLink('soul_inventory', ('奉纳灯笼',), scope=Scene.SOUL_INVENTORY))
    nav.link(Scene.SOUL_OFFER, Scene.SOUL_INVENTORY,
             StableLink('soul_inventory', ('装配灯笼',), scope=Scene.SOUL_OFFER))
    nav.link(Scene.SOUL_OFFER, Scene.SOUL_CLEANUP, StableLink('soul_inventory', ('整理灯笼',), scope=Scene.SOUL_OFFER))
    nav.link(Scene.SOUL_OFFER, Scene.ROSTER, StableLink('soul_inventory', ('主页返回',), scope=Scene.SOUL_OFFER))
    nav.link(Scene.SOUL_CLEANUP, Scene.SOUL_INVENTORY,
             StableLink('soul_inventory', ('装配灯笼',), scope=Scene.SOUL_CLEANUP))
    nav.link(Scene.SOUL_CLEANUP, Scene.ROSTER,
             StableLink('soul_inventory', ('主页返回', '红叉', '返回'), scope=Scene.SOUL_CLEANUP))
    nav.link(Scene.SOUL_INVENTORY, Scene.ROSTER,
             StableLink('soul_inventory', ('主页返回',), scope=Scene.SOUL_INVENTORY))
    nav.link(Scene.ROSTER_PRESETS, Scene.COURTYARD, StableLink('preset', ('式神录返回',), scope=Scene.ROSTER_PRESETS))
    open_ultra_activity = StableLink('activity_overview', ('前往活动',), scope=Scene.ULTRA_CAMPAIGN)
    open_genji_activity = StableLink('activity_overview', ('前往活动',), scope=Scene.MONTHLY_GENJI)
    choose_genji = StableLink('activity_overview', ('源氏秘造活动标签', '源氏秘造活动'), scope=Scene.MONTHLY_GENJI)

    def enter_ultra_campaign(tick):
        if tick.match(routes.ActivityOverviewUI.祸至无日横幅):
            return open_ultra_activity(tick)
        hit = tick.match(routes.ActivityOverviewUI.侧栏文字)
        rows = tuple(zip(hit.texts, hit.boxes, strict=False)) if hit else ()
        if not rows and hit and hit.text and hit.box:
            rows = ((hit.text, hit.box),)
        for text, box in rows:
            if '祸至无日' in text:
                return tick.click_area(box)
        return False

    nav.link(Scene.COURTYARD, Scene.ACTIVITY_OVERVIEW,
             StableLink('courtyard', ('版本活动入口',), scope=Scene.COURTYARD))
    nav.link(Scene.ACTIVITY_OVERVIEW, Scene.ULTRA_CAMPAIGN, enter_ultra_campaign)
    nav.link(Scene.ACTIVITY_OVERVIEW, Scene.MONTHLY_GENJI,
             lambda tick: open_genji_activity(tick) if tick.match(routes.ActivityOverviewUI.源氏秘造横幅)
             else choose_genji(tick))
    nav.link(Scene.ULTRA_CAMPAIGN, Scene.ACTIVITY_OVERVIEW,
             StableLink('ultra_campaign', ('返回',), scope=Scene.ULTRA_CAMPAIGN))
    nav.link(Scene.MONTHLY_GENJI, Scene.ACTIVITY_OVERVIEW,
             StableLink('monthly_genji', ('返回',), scope=Scene.MONTHLY_GENJI))
    nav.link(Scene.ACTIVITY_OVERVIEW, Scene.COURTYARD,
             StableLink('activity_overview', ('返回',), scope=Scene.ACTIVITY_OVERVIEW))
    town_banner = StableLink('courtyard', ('町中招牌',))
    nav.link(Scene.COURTYARD, Scene.TOWN, lambda tick: routes.click_courtyard_label(tick, '町中') or town_banner(tick))
    nav.link(Scene.TOWN_MODE, Scene.TOWN_GUIDE, StableLink('town_mode', ('町中模式关闭',)))
    nav.link(Scene.TOWN_GUIDE, Scene.TOWN, StableLink('town_guide', ('町中提示继续',)))
    nav.link(Scene.TOWN, Scene.COURTYARD,
             StableLink('town', ('庭院路标', '庭院路标文字', '町中返回'), scope=Scene.TOWN, skin_label='庭院'))
    town_martial = StableLink('town', ('町中武馆招牌',), scope=Scene.TOWN, skin_label='町中武馆')
    town_duel = StableLink('town', ('斗技灯笼',), scope=Scene.TOWN, skin_label='斗技')
    nav.link(Scene.TOWN, Scene.MARTIAL_HALL, town_martial)
    nav.link(Scene.TOWN, Scene.DUEL, lambda tick: town_duel(tick)
             if tick.match(routes.TownUI.庭院路标) or routes.calibrated_label_box(tick, '斗技') else town_martial(tick))
    nav.link(Scene.MARTIAL_HALL, Scene.TOWN, StableLink('martial_hall', ('武馆返回',)))
    nav.link(Scene.MARTIAL_HALL, Scene.DUEL, StableLink('martial_hall', ('斗技招牌',)))
    duel_return = StableLink('duel_match', ('斗技返回',))
    duel_dismiss = StableLink('duel_ranking_prompt', ('取消',))
    duel_reward = StableLink('duel_win_reward', ('点击屏幕继续',))

    def leave_duel(tick):
        if tick.match(routes.DuelRankingPromptUI.排名展示提示):
            return duel_dismiss(tick)
        if routes.duel_reward_open(tick):
            return duel_reward(tick)
        return duel_return(tick)

    nav.link(Scene.DUEL, Scene.MARTIAL_HALL, leave_duel)
    nav.link(Scene.TOWN, Scene.HYAKKI,
             StableLink('town', ('百鬼夜行招牌',), scope=Scene.TOWN, skin_label='百鬼夜行'))
    nav.link(Scene.HYAKKI, Scene.TOWN, StableLink('hyakki_entry', ('百鬼入口关闭',)))
    link(Scene.COURTYARD, Scene.MAIL, '领取邮箱', '邮箱入口图片')
    link(Scene.MAIL, Scene.COURTYARD, '领取邮箱', '红叉')
    nav.link(Scene.COURTYARD, Scene.COURTYARD_AGENCY, routes.enter_courtyard_agency)
    nav.link(Scene.COURTYARD_AGENCY, Scene.COURTYARD,
             lambda tick: routes.close_agency_reward(tick) or routes.click(tick, '庭院事务', '返回'))
    nav.link(Scene.COURTYARD, Scene.SHOP, lambda tick: routes.scroll_entry(tick, '每周商店', '加号按钮_商店'))
    nav.link(Scene.SHOP, Scene.SHOP_GIFT, routes.shop_gift_entry)
    link(Scene.SHOP_GIFT_DIALOG, Scene.SHOP, 'shop_gifts', '每日礼包')
    nav.link(Scene.SHOP_GIFT, Scene.COURTYARD, routes.shop_return_home)
    link(Scene.SHOP, Scene.WEEKLY_SHOP, '每周商店', '杂货铺')
    from .ui.screens.shop.specialty_shop import ALIASES as SHOP_ALIASES, SpecialtyShopUI, tab_box
    from .steps import InputGate, ocr_rows, unique_text_row
    def open_special_shop(tick, scene):
        gate = tick.state.setdefault(('specialty-shop', scene), InputGate())
        if scene in (Scene.HONOR_SHOP, Scene.CHARM_SHOP):
            box = tab_box(tick, SHOP_ALIASES[scene.value])
            if not box:
                # The right-hand category rail can place these entries below the fold.
                state = tick.state.setdefault(('specialty-shop-scroll', scene), {'at': None, 'tries': 0})
                at = routes.now(tick)
                if state['tries'] < 3 and (state['at'] is None or at - state['at'] >= 1400):
                    tick.swipe([(1205, 520), (1205, 160)], duration=550)
                    state.update(at=at, tries=state['tries'] + 1)
                return
        else:
            labels = ocr_rows(tick.match(SpecialtyShopUI.门店入口))
            box = next((b for name in SHOP_ALIASES[scene.value] if (b := unique_text_row(labels, name))), None)
        if box and gate.target(tick, scene, box):
            tick.state.pop(('specialty-shop-scroll', scene), None)
            tick.state.pop(('specialty-shop-exit', scene), None)
    def leave_special_tab(tick, scene):
        tab = tick.match(routes.locator('weekly_shop', '分类_特殊'))
        if tab and tab.box:
            gate = tick.state.setdefault(('specialty-shop-return', scene), InputGate())
            if gate.target(tick, scene, tab.box):
                tick.state.pop(('specialty-shop-scroll', scene), None)
                tick.state.pop(('specialty-shop-exit', scene), None)
            return
        at = routes.now(tick)
        state = tick.state.setdefault(('specialty-shop-exit', scene), {'tries': 0, 'next': at})
        if state['tries'] < 4 and at >= state['next']:
            tick.swipe([(1205, 160), (1205, 520)], duration=550)
            state.update(tries=state['tries'] + 1, next=at + 1400)
    for shop in (Scene.HONOR_SHOP, Scene.CHARM_SHOP, Scene.SOUL_SHOP, Scene.MYSTERY_SHOP):
        origin = Scene.WEEKLY_SHOP if shop in (Scene.HONOR_SHOP, Scene.CHARM_SHOP) else Scene.SHOP
        nav.link(origin, shop, lambda tick, target=shop: open_special_shop(tick, target))
        if origin is Scene.WEEKLY_SHOP:
            nav.link(shop, origin, lambda tick, target=shop: leave_special_tab(tick, target))
        else:
            nav.link(shop, origin, lambda tick: routes.click_any(tick, 'specialty_shop', ('返回',))
                     or routes.click_any(tick, '每周商店', ('一键返回',)))
    link(Scene.SHOP_GIFT, Scene.WEEKLY_SHOP, '每周商店', '杂货铺')
    link(Scene.WEEKLY_SHOP, Scene.SHOP, '每周商店', '一键返回')
    nav.link(Scene.SHOP, Scene.COURTYARD, routes.shop_return_home)
    nav.link(Scene.SHOP_DIALOG, Scene.WEEKLY_SHOP,
             lambda tick: routes.area(tick, '每周商店', '购买弹窗关闭区域'))
    nav.link(Scene.COURTYARD, Scene.GUILD, routes.enter_guild)
    nav.link(Scene.GUILD, Scene.COURTYARD, lambda tick: routes.click(tick, 'guild', '寮庭院返回')
             or routes.click(tick, '庭院事务', '阴阳寮返回'))
    guild_todo = StableLink('guild', ('阴界之门入口', '麒麟狩猎战'), scope=Scene.GUILD)
    guild_hunt = StableLink('guild_activities', ('狩猎战入口',), scope=Scene.GUILD)
    nav.link(Scene.GUILD, Scene.YINJIE_MAP, lambda tick: guild_hunt(tick)
             if tick.match(routes.locator('guild_activities', '狩猎战入口')) else guild_todo(tick))
    link(Scene.YINJIE_MAP, Scene.KIRIN, 'kirin_challenge', '麒麟入口')
    link(Scene.KIRIN, Scene.YINJIE_MAP, 'kirin_challenge', '返回')
    from .demon_routing import dismiss_unlock_banner, leave_otherworld
    nav.link(Scene.TOWN, Scene.DEMON_HUB,
             StableLink('demon_encounter', ('町中入口', '旧版町中入口'), scope=Scene.TOWN))
    nav.link(Scene.DEMON_PROLOGUE, Scene.DEMON_HUB,
             StableLink('demon_encounter', ('彼世引导继续', '过场跳过'), scope=Scene.DEMON_PROLOGUE))
    nav.link(Scene.DEMON_HUB, Scene.DEMON_ENCOUNTER,
             StableLink('demon_encounter', ('现世入口',), scope=Scene.DEMON_HUB))
    nav.link(Scene.DEMON_HUB, Scene.OTHERWORLD_DEMON,
             StableLink('demon_encounter', ('彼世入口',), scope=Scene.DEMON_HUB))
    nav.link(Scene.OTHERWORLD_DEMON, Scene.DEMON_HUB, leave_otherworld)
    nav.link(Scene.DEMON_UNLOCK_OVERLAY, Scene.DEMON_ENCOUNTER, dismiss_unlock_banner)
    nav.link(Scene.DEMON_BOSS_ROOM, Scene.DEMON_ENCOUNTER,
             StableLink('demon_encounter', ('返回',), scope=Scene.DEMON_BOSS_ROOM))
    link(Scene.DEMON_ENCOUNTER, Scene.DEMON_HUB, 'demon_encounter', '返回')
    link(Scene.DEMON_HUB, Scene.TOWN, 'demon_encounter', '返回')
    link(Scene.YINJIE_MAP, Scene.GUILD, 'yinjie_map', '返回')
    link(Scene.YINJIE_MAP, Scene.YINJIE_CHALLENGE, 'yinjie_map', '阴界之门入口')
    link(Scene.YINJIE_CHALLENGE, Scene.YINJIE_MAP, 'yinjie_challenge', '关闭')
    guild_barrier = StableLink('guild_activities', ('结界入口',), scope=Scene.GUILD)
    nav.link(Scene.GUILD, Scene.BARRIER, lambda tick: guild_barrier(tick)
             if tick.match(routes.locator('guild_activities', '结界入口')) else routes.click(tick, '寄养', '进入结界'))
    link(Scene.BARRIER, Scene.GUILD, '寄养', '一键返回')
    nav.link(Scene.BARRIER, Scene.BARRIER_CARDS,
             StableLink('barrier', ('结界卡入口', '结界卡文字'), scope=Scene.BARRIER, skin_label='结界卡'))
    nav.link(Scene.BARRIER_CARDS, Scene.BARRIER, StableLink('barrier_cards', ('关闭',)))
    nav.link(Scene.BARRIER_INVITES, Scene.BARRIER_CARDS, StableLink('barrier_invites', ('关闭',)))
    link(Scene.FRIEND_BARRIER, Scene.COURTYARD, '寄养', '返回庭院')
    nav.link(Scene.BARRIER, Scene.FOSTER,
             StableLink('barrier', ('式神育成界面', '式神育成文字'), scope=Scene.BARRIER, skin_label='式神育成'))
    link(Scene.FOSTER, Scene.BARRIER, '寄养', '寄养界面')
    nav.link(Scene.FOSTER, Scene.FOSTER_LIST, routes.foster_list_entry)
    link(Scene.FOSTER_TIME, Scene.FOSTER, '寄养', '剩余时间')
    link(Scene.FOSTER_LIST, Scene.FOSTER, '寄养', '寄养返回')
    nav.link(Scene.FOSTER_LIST, Scene.FOSTER_FRIEND, routes.friend_barrier_entry)
    nav.link(Scene.FRIEND_BARRIER, Scene.FOSTER_FRIEND, routes.friend_foster_panel)
    # Live 2026-11-14: 寄养返回 here leads to the friend's barrier main page, not the list.
    link(Scene.FOSTER_FRIEND, Scene.FRIEND_BARRIER, '寄养', '寄养返回')
    link(Scene.GUILD, Scene.GUILD_INFO, '每周商店', '寮信息')
    link(Scene.GUILD_INFO, Scene.SHRINE, '每周商店', '神社')
    guild_shrine = StableLink('guild_activities', ('神社入口',), scope=Scene.GUILD)
    guild_wish = StableLink('guild_activities', ('祈愿入口',), scope=Scene.GUILD)

    def enter_guild_shrine(tick):
        if tick.match(routes.locator('guild_activities', '神社入口')):
            return guild_shrine(tick)
        return routes.click(tick, '每周商店', '寮信息')

    nav.link(Scene.GUILD, Scene.SHRINE, enter_guild_shrine)
    nav.link(Scene.GUILD, Scene.GUILD_WISH, lambda tick: guild_wish(tick)
             if tick.match(routes.locator('guild_activities', '祈愿入口')) else enter_guild_shrine(tick))
    nav.link(Scene.GUILD_WISH, Scene.GUILD, StableLink('guild_activities', ('返回',), scope=Scene.GUILD_WISH))
    for scene, source, entry in ((Scene.GUILD_BOSS, Scene.SHRINE, '首领退治入口'),
                                 (Scene.GUILD_FEAST, Scene.SHRINE, '阴阳寮宴会入口'),
                                 (Scene.GUILD_WISH, Scene.SHRINE, '祈愿页签'),
                                 (Scene.GUILD_DONATION, Scene.GUILD_INFO, '捐献入口')):
        nav.link(source, scene,
                 StableLink('shrine' if source is Scene.SHRINE else 'guild_activities', (entry,), scope=source))
        nav.link(scene, source, StableLink('guild_activities', ('返回',), scope=scene))
    merit_title = StableLink('shrine', ('功勋商店牌题', '功勋商店标题'), scope=Scene.SHRINE)
    nav.link(Scene.SHRINE, Scene.MERIT_SHOP,
             lambda tick: routes.click(tick, 'shrine', '功勋商店卡片') or merit_title(tick))
    nav.link(Scene.SHRINE, Scene.DOJO_OVERVIEW, StableLink('shrine', ('道馆卡片',)))
    nav.link(Scene.DOJO_OVERVIEW, Scene.SHRINE, StableLink('dojo_overview', ('返回',)))
    nav.link(Scene.MERIT_SHOP_DIALOG, Scene.MERIT_SHOP, lambda tick: tick.click_area((237, 115, 20, 16)))
    link(Scene.MERIT_SHOP, Scene.SHRINE, '每周商店', '功勋商店退出')
    link(Scene.SHRINE, Scene.GUILD, '每周商店', '一键返回')
    link(Scene.GUILD_INFO, Scene.GUILD, '每周商店', '一键返回')
    nav.link(Scene.COURTYARD, Scene.BOUNTY, StableLink('courtyard', ('悬赏封印入口', '悬赏对勾入口', '封')))
    link(Scene.BOUNTY, Scene.COURTYARD, '悬赏封印', '悬赏封印界面')
    nav.link(Scene.BOUNTY_LOCATION, Scene.BOUNTY, lambda tick: (
        routes.click(tick, 'bounty_locations', '关闭目标') or routes.click(tick, '悬赏封印', '发现地点')))
    nav.link(Scene.BOUNTY_FRAGMENT, Scene.EXPLORE, lambda tick: (
        routes.click(tick, '进入突破界面', '返回庭院') or routes.click(tick, '悬赏封印', '发现地点关闭')))
    # Round 4 supplies the secret challenge -> selection -> Explore route.
    nav.link(Scene.COURTYARD, Scene.FRIENDS, lambda tick: routes.scroll_entry(tick, '一键每日', '加号按钮_好友'))
    link(Scene.FRIENDS, Scene.JIWEN, '一键每日', '吉闻图色')
    nav.link(Scene.JIWEN_BLESSING_DIALOG, Scene.JIWEN, routes.close_blessing_dialog)
    nav.link(Scene.JIWEN, Scene.FRIENDS, routes.close_jiwen)
    nav.link(Scene.FRIENDS, Scene.COURTYARD, routes.close_friends)
    nav.link(Scene.COURTYARD, Scene.FLOWER, lambda tick: routes.scroll_entry(tick, '一键每日', '加号按钮_花合战'))
    nav.link(Scene.FLOWER, Scene.COURTYARD, lambda tick: routes.area(tick, '一键每日', '花合战返回区域'))
    # The source locates 图鉴 from the opened scroll at this named click region.
    nav.link(Scene.COURTYARD, Scene.GALLERY, routes.gallery_entry)
    nav.link(Scene.GALLERY, Scene.GALLERY_DETAIL, routes.gallery_boss)
    nav.link(Scene.GALLERY_DETAIL, Scene.GALLERY, StableLink('gallery', ('首领详情关闭',)))
    link(Scene.GALLERY_DETAIL, Scene.PAINTING, 'gallery', '分享蓝票_式神绘卷')
    link(Scene.PAINTING, Scene.SHARE, '一键每日', '分享蓝票_绘卷分享')
    link(Scene.SHARE, Scene.PAINTING, '一键每日', '分享蓝票_分享返回')
    nav.link(Scene.PAINTING, Scene.GALLERY_DETAIL, StableLink('share', ('分享蓝票_分享返回',)))
    nav.link(Scene.GALLERY, Scene.COURTYARD, lambda tick: routes.click(tick, 'gallery', '分享蓝票_图鉴返回')
             or bool((hit := tick.match(routes.GalleryUI.gallery_back)) and hit.click()))
