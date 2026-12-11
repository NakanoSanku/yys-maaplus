"""六道、秘闻、地鬼、英杰、契灵和组队的场景与连线。"""

from .navigation import Scene

# Resolve shared route callbacks when registering so the original yys.routes hooks remain valid.


def register_dungeon_scenes(nav):
    from . import routes

    nav.scene(Scene.SIX_PATHS, routes.six_paths_hub,
              anchors=(routes.locator('six_paths_selection', '六道标题'), routes.SixPathsPickerUI.更替标题))
    for scene, marker in routes.SIX_PATHS_LOBBIES.items():
        nav.scene(scene, lambda tick, marker=marker: routes.six_paths_lobby(tick, marker), anchors=(marker,))
    nav.scene(Scene.CONTRACT_SEARCH_SETTINGS, routes.search_settings_open,
              anchors=(routes.QilingSearchSettingsUI.搜索设置标题,))
    nav.scene(Scene.CONTRACT_MAP_OVERLAY, routes.map_overlay_open, anchors=(routes.QilingMapUI.qiling_title,))
    nav.scene(Scene.TEAM_EXIT, lambda tick: bool(
        tick.match(routes.locator('副本组队', '确认退出')) and not (
            tick.match(routes.locator('explore_exit_dialog', '探索退出战斗'))
            and tick.match(routes.locator('explore_exit_dialog', '探索_退出确认'))
        )), anchors=routes.screen_markers('副本组队', '确认退出'))
    # The permission artwork can match the exploration map while a dungeon is opening.
    nav.scene(Scene.TEAM_CREATE, lambda tick: routes.any_hit(tick, 'team_create_dialog', ('权限未勾选', '权限已勾选'))
              and bool(tick.match(routes.TeamCreateLiveUI.建房标题)), anchors=(routes.TeamCreateLiveUI.建房标题,))
    nav.any_scene(Scene.CONTRACT_SUMMON, '契灵', ('全部召唤', '鸣契召唤'))
    nav.scene(Scene.CONTRACT_TEAM, routes.qiling_team_room, anchors=routes.screen_markers('副本组队', '组队界面'))
    nav.scene(Scene.YOKAI_SEAL, routes.yokai_lobby_open, anchors=(routes.YokaiSealUI.妖气探索标题,))
    definitions = (
        (Scene.CONTRACT, '契灵', ('契灵上锁', '契灵解锁', '求援')),
        (Scene.DIGUI_CHALLENGE, '地域鬼王', ('地鬼上锁', '地鬼解锁', '地鬼挑战按钮')),
        (Scene.DIGUI, '地域鬼王', ('筛选',)),
        (Scene.SECRET_STORY, '秘闻副本', ('秘闻剧情界面',)),
        (Scene.SECRET_SELECT, '秘闻副本', ('进入秘闻',)),
        (Scene.TEAM_ROOM, '副本组队', ('组队界面', '组队上锁', '组队解锁')),
        (Scene.TEAM_SELECT, '副本组队', ('组队选择界面',)),
    )
    for scene, group, keys in definitions:
        nav.any_scene(scene, group, keys)
    # The legacy 契灵/契灵之境 template is only the glyph 境: it matched 兵藏秘境 live and no
    # longer matches the current title bar, so it is not a scene marker.
    nav.scene(Scene.CONTRACT_SELECT, routes.QilingMapUI.qiling_title)
    nav.scene(Scene.CONTRACT_REGIONS, routes.QilingMapUI.地域页标题)
    nav.scene(Scene.HERO_EXPERIENCE_COST, routes.HeroExperienceCostUI.消耗五勾玉)
    nav.scene(Scene.HERO_EXPERIENCE, lambda tick: (
        bool(tick.match(routes.HeroExperienceChallengeUI.hero_experience_label))
        and routes.any_hit(tick, 'hero_experience_challenge', ('经验本已上锁', '经验本未上锁'))
    ), anchors=(routes.HeroExperienceChallengeUI.hero_experience_label,))
    nav.scene(Scene.HERO_SKILL, lambda tick: bool(tick.match(routes.HeroSkillChallengeUI.hero_skill_label))
              and routes.any_hit(tick, 'hero_skill_challenge', ('秘境上锁', '秘境解锁', '梦墟上锁', '梦墟解锁')),
              anchors=(routes.HeroSkillChallengeUI.hero_skill_label,))
    nav.scene(Scene.HERO_PICKER, routes.HeroSelectionUI.选择英杰标题)
    trial_markers = ('英杰试炼标题', '英杰经验本_鬼兵演武副本', '英杰技能本_传承试炼副本')
    nav.scene(Scene.HERO_TRIAL, lambda tick: routes.any_hit(tick, 'hero_selection', trial_markers),
              anchors=routes.screen_markers('hero_selection', '英杰试炼标题', '鬼兵演武招牌', '兵藏秘境招牌'))


def register_dungeon_links(nav, settings):
    from . import routes

    def link(source, target, group, *keys):
        nav.link(source, target, routes.StableLink(group, keys, scope=source))

    nav.link(Scene.PRESET, Scene.COURTYARD, routes.close_battle_preset)
    link(Scene.EXPLORE, Scene.YOKAI_SEAL, 'explore', '妖气探索入口', '妖气探索入口文字')
    link(Scene.YOKAI_SEAL, Scene.EXPLORE, 'yokai_seal', '返回')
    link(Scene.EXPLORE, Scene.DIGUI, '地域鬼王', '地鬼入口')
    link(Scene.EXPLORE, Scene.DELEGATION, 'delegation', '探索入口', '探索入口文字')
    link(Scene.DELEGATION, Scene.EXPLORE, 'delegation', '详情取消', '剧情跳过', '返回')
    nav.link(Scene.EXPLORE, Scene.SIX_PATHS, routes.StableLink(
        'explore', ('六道之门入口', '六道之门入口文字', '六道快捷入口'), scope=Scene.EXPLORE))
    nav.link(Scene.SIX_PATHS, Scene.EXPLORE, routes.six_paths_back_link(Scene.SIX_PATHS))
    for scene, banner in ((Scene.LIUDAO, '月之海'), (Scene.LIUDAO_JUE, '孔雀国')):
        nav.link(Scene.SIX_PATHS, scene, routes.six_paths_lobby_link(banner))
        nav.link(scene, Scene.SIX_PATHS, routes.six_paths_back_link(scene))
    link(Scene.DIGUI_CHALLENGE, Scene.DIGUI, '地域鬼王', '地鬼红叉')
    nav.link(Scene.DIGUI, Scene.EXPLORE, routes.digui_map_exit())
    nav.link(Scene.DIGUI, Scene.DIGUI_CHALLENGE, routes.digui_target)
    link(Scene.EXPLORE, Scene.SECRET_SELECT, '秘闻副本', '秘闻副本入口')
    nav.link(Scene.SECRET_WEEKLY_OPENING, Scene.SECRET_SELECT, routes.dismiss_secret_opening)
    nav.link(Scene.SECRET_SELECT, Scene.SECRET, routes.secret_entry)
    nav.link(Scene.SECRET_STORY, Scene.SECRET, routes.secret_story)
    link(Scene.SECRET, Scene.SECRET_SELECT, '秘闻副本', '秘闻界面关闭', '返回一')
    nav.link(Scene.SECRET_SELECT, Scene.EXPLORE, routes.close_secret_selection)
    link(Scene.EXPLORE, Scene.HERO_TRIAL, 'explore', '英杰技能本_英杰试炼入口', '英杰试炼入口文字')
    for scene, group, entrance in ((Scene.HERO_EXPERIENCE, '英杰经验本', '鬼兵演武副本'),
                                   (Scene.HERO_SKILL, '英杰技能本', '传承试炼副本')):
        nav.link(Scene.HERO_TRIAL, scene, routes.hero_trial_entry(group, entrance))
        nav.link(Scene.HERO_PICKER, scene, routes.pick_hero)
        link(scene, Scene.HERO_TRIAL, group, '退出')
    link(Scene.HERO_PICKER, Scene.HERO_TRIAL, 'hero_selection', '英杰技能本_退出')
    link(Scene.HERO_EXPERIENCE_COST, Scene.HERO_EXPERIENCE, 'hero_experience_cost', '取消')
    nav.link(Scene.HERO_TRIAL, Scene.EXPLORE, lambda tick: routes.StableLink(
        '英杰技能本' if tick.context.task_name == '英杰技能本' else '英杰经验本', ('退出',),
        scope=Scene.HERO_TRIAL)(tick))
    link(Scene.EXPLORE, Scene.CONTRACT_SELECT, 'explore', '契灵_契灵之境入口', '契灵之境入口文字')
    nav.link(Scene.CONTRACT_REGIONS, Scene.CONTRACT_SELECT,
             routes.LeaveContractRegions('契灵', ('契灵返回',), scope=Scene.CONTRACT_REGIONS))
    link(Scene.CONTRACT_SELECT, Scene.CONTRACT_REGIONS, 'qiling_map', '地域入口')
    nav.link(Scene.CONTRACT_SEARCH_SETTINGS, Scene.CONTRACT_SELECT, routes.close_qiling_search_settings)
    nav.link(Scene.CONTRACT_MAP_OVERLAY, Scene.CONTRACT_SELECT, routes.close_qiling_map_overlay)
    nav.link(Scene.CONTRACT_SELECT, Scene.CONTRACT,
             lambda tick: routes.contract_entry(tick, (settings.qiling.targets or (settings.qiling.target,))[0]))
    link(Scene.CONTRACT, Scene.CONTRACT_SELECT, '契灵', '契灵返回')
    link(Scene.CONTRACT_SUMMON, Scene.CONTRACT_SELECT, '契灵', '契灵红叉')
    link(Scene.CONTRACT_SELECT, Scene.EXPLORE, '契灵', '契灵返回')
    link(Scene.CONTRACT_TEAM, Scene.TEAM_EXIT, '副本组队', '取消组队', '返回')
    link(Scene.TEAM_ROOM, Scene.TEAM_EXIT, '副本组队', '取消组队', '返回')
    link(Scene.TEAM_EXIT, Scene.EXPLORE, '副本组队', '退出组队确定')
    link(Scene.TEAM_SELECT, Scene.COURTYARD, '副本组队', '返回')
    nav.link(Scene.COURTYARD, Scene.TEAM_SELECT, lambda tick: routes.team_entry(tick, settings.team))
    nav.link(Scene.TEAM_SELECT, Scene.TEAM_CREATE, lambda tick: routes.select_dungeon(tick, settings.team))
    link(Scene.TEAM_CREATE, Scene.TEAM_SELECT, 'team_create_dialog', '取消建房')
    nav.link(Scene.TEAM_CREATE, Scene.TEAM_ROOM, lambda tick: routes.create_room(tick, settings.team))
