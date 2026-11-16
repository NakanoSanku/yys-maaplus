"""Round 4 graph. Every new marker/region is UNVERIFIED on live screenshots."""
from yys.ui.screens.hero.hero_experience_challenge import HeroExperienceChallengeUI
from yys.ui.screens.hero.hero_skill_challenge import HeroSkillChallengeUI
from yys.ui.screens.qiling.qiling_map import QilingMapUI
from ..navigation import Scene
from ..ui import any_hit, click, click_any, locator
from ..steps.common import now
from ..steps.observed import boxes, region_box
from ..exploration.search import steady_box
from ..decisions.dungeons import qiling_map

# Observations older than this belong to an earlier visit. It must exceed the slowest
# expected tick: live 2026-11-13 ticks took ~12 s with every debug image saved, and a
# 2.5 s window discarded every observation, so the entry was never clicked.
STALE_OBSERVATION_MS = 15000
RECLICK_DELAY_MS = 4000


class StableLink:
    def __init__(self, group, keys):
        self.group = group
        self.keys = keys

    def __call__(self, tick):
        state = tick.state.setdefault(('route', self.group, self.keys), {})
        if now(tick) - state.get('last', now(tick)) > STALE_OBSERVATION_MS:
            state.clear()
        state['last'] = now(tick)
        if now(tick) < state.get('next', 0):
            return
        key = next((key for key in self.keys if tick.match(locator(self.group, key))), None)
        current = boxes(tick.match(locator(self.group, key))) if key else ()
        target = steady_box(state.get('boxes', ()), current)
        state['boxes'] = current
        if target:
            if state.get('attempts', 0) >= 6:
                raise RuntimeError(f'Navigation unchanged: {self.group}/{key}')
            click(tick, self.group, key)
            state['attempts'] = state.get('attempts', 0) + 1
            # Live 2026-11-13: 1.2 s after the 契灵之境 click the explore page was still shown,
            # and a second click landed on the loaded page and opened 术印联结. Wait longer and
            # require two fresh observations before clicking again.
            state['next'] = now(tick) + RECLICK_DELAY_MS
            state['boxes'] = ()


def register_scenes(nav):
    definitions = (
        (Scene.TEAM_EXIT, '副本组队', ('确认退出',)),
        (Scene.TEAM_CREATE, '副本组队', ('权限未勾选', '权限已勾选')),
        (Scene.CONTRACT_SUMMON, '契灵', ('全部召唤', '鸣契召唤')),
        (Scene.CONTRACT_TEAM, '契灵', ('组队挑战', '点击加号')),
        (Scene.CONTRACT, '契灵', ('契灵上锁', '契灵解锁', '求援')),
        (Scene.DIGUI_CHALLENGE, '地域鬼王', ('地鬼上锁', '地鬼解锁', '地鬼挑战按钮')),
        (Scene.DIGUI, '地域鬼王', ('筛选',)),
        (Scene.SECRET_STORY, '秘闻副本', ('秘闻剧情界面',)),
        (Scene.SECRET_SELECT, '秘闻副本', ('进入秘闻',)),
        (Scene.TEAM_ROOM, '副本组队', ('组队界面', '组队上锁', '组队解锁')),
        (Scene.TEAM_SELECT, '副本组队', ('组队选择界面',)),
        (Scene.PRESET, '预设阵容', ('预设滑块',)),
    )
    for scene, group, keys in definitions:
        nav.scene(scene, lambda tick, group=group, keys=keys: any_hit(tick, group, keys))
    # The legacy 契灵/契灵之境 template is only the glyph 境: it matched 兵藏秘境 live and no
    # longer matches the current title bar, so it is not a scene marker.
    nav.scene(Scene.CONTRACT_SELECT, lambda tick: bool(tick.match(QilingMapUI.qiling_title)))
    nav.scene(Scene.HERO_EXPERIENCE, lambda tick: bool(tick.match(HeroExperienceChallengeUI.hero_experience_label))
              and any_hit(tick, 'hero_experience_challenge', ('经验本已上锁', '经验本未上锁')))
    nav.scene(Scene.HERO_SKILL, lambda tick: bool(tick.match(HeroSkillChallengeUI.hero_skill_label))
              and any_hit(tick, 'hero_skill_challenge', ('秘境上锁', '秘境解锁', '梦墟上锁', '梦墟解锁')))
    nav.scene(Scene.HERO_TRIAL, lambda tick: any_hit(tick, 'hero_selection', ('英杰经验本_鬼兵演武副本', '英杰经验本_传承试炼副本'))
              or any_hit(tick, 'hero_selection', ('英杰技能本_鬼兵演武副本', '英杰技能本_传承试炼副本')))


def register_links(nav, settings):
    def link(source, target, group, *keys):
        nav.link(source, target, StableLink(group, keys))

    link(Scene.EXPLORE, Scene.DIGUI, '地域鬼王', '地鬼入口')
    link(Scene.DIGUI_CHALLENGE, Scene.DIGUI, '地域鬼王', '地鬼红叉')
    link(Scene.DIGUI, Scene.EXPLORE, '地域鬼王', '返回庭院')
    nav.link(Scene.DIGUI, Scene.DIGUI_CHALLENGE, digui_target)
    link(Scene.EXPLORE, Scene.SECRET_SELECT, '秘闻副本', '秘闻副本入口')
    nav.link(Scene.SECRET_SELECT, Scene.SECRET, secret_entry)
    nav.link(Scene.SECRET_STORY, Scene.SECRET, secret_story)
    link(Scene.SECRET, Scene.SECRET_SELECT, '秘闻副本', '秘闻界面关闭', '返回一')
    link(Scene.SECRET_SELECT, Scene.EXPLORE, '秘闻副本', '一键返回', '返回二')
    nav.link(Scene.EXPLORE, Scene.HERO_TRIAL, lambda tick: StableLink(
        '英杰技能本' if tick.context.task_name == '英杰技能本' else '英杰经验本', ('英杰试炼入口',))(tick))
    for scene, group in ((Scene.HERO_EXPERIENCE, '英杰经验本'), (Scene.HERO_SKILL, '英杰技能本')):
        link(Scene.HERO_TRIAL, scene, group, '鬼兵演武副本', '传承试炼副本')
        link(scene, Scene.HERO_TRIAL, group, '退出')
    nav.link(Scene.HERO_TRIAL, Scene.EXPLORE, lambda tick: StableLink(
        '英杰技能本' if tick.context.task_name == '英杰技能本' else '英杰经验本', ('退出',))(tick))
    link(Scene.EXPLORE, Scene.CONTRACT_SELECT, '契灵', '契灵之境入口')
    nav.link(Scene.CONTRACT_SELECT, Scene.CONTRACT, lambda tick: contract_entry(tick, settings.qiling.target))
    link(Scene.CONTRACT, Scene.CONTRACT_SELECT, '契灵', '契灵返回')
    link(Scene.CONTRACT_SUMMON, Scene.CONTRACT_SELECT, '契灵', '契灵红叉')
    link(Scene.CONTRACT_SELECT, Scene.EXPLORE, '契灵', '契灵返回')
    link(Scene.CONTRACT_TEAM, Scene.TEAM_EXIT, '副本组队', '取消组队', '返回')
    link(Scene.TEAM_ROOM, Scene.TEAM_EXIT, '副本组队', '取消组队', '返回')
    link(Scene.TEAM_EXIT, Scene.EXPLORE, '副本组队', '退出组队确定')
    link(Scene.TEAM_SELECT, Scene.COURTYARD, '副本组队', '返回')
    from .team import team_entry, select_dungeon, create_room
    nav.link(Scene.COURTYARD, Scene.TEAM_SELECT, lambda tick: team_entry(tick, settings.team))
    nav.link(Scene.TEAM_SELECT, Scene.TEAM_CREATE, lambda tick: select_dungeon(tick, settings.team))
    nav.link(Scene.TEAM_CREATE, Scene.TEAM_ROOM, lambda tick: create_room(tick, settings.team))


def secret_entry(tick):
    state = tick.state.setdefault('secret_entry', {'selected': False})
    if now(tick) < state.get('next', 0):
        return
    key = '进入秘闻' if state['selected'] else '选择秘闻'
    if click(tick, '秘闻副本', key):
        state['selected'] = not state['selected']
        state['next'] = now(tick) + 1500


def secret_story(tick):
    from ..ui import GROUPS
    if tick.match(locator('secret_story', '秘闻剧情界面')):
        return tick.click_area(region_box(GROUPS['秘闻副本'].DATA['秘闻剧情点击区域']))


def digui_target(tick):
    marker = tick.state.get('digui_target')
    if marker is None:
        raise RuntimeError('Digui target must be selected by gameplay')
    hit = tick.match(marker)
    if hit:
        return hit.click()


def contract_entry(tick, target):
    """New 契灵之境 map: open the target's 结契 page only when it has been found (×N).

    Searching (探查) spends 体力 and belongs to the qiling flow, never to navigation.
    """
    from ..flows.qiling import TARGET_REGIONS, target_count
    in_heian, index = qiling_map(target)
    state = tick.state.setdefault('contract_entry', {})
    if not in_heian or now(tick) < state.get('next', 0):
        return
    if target_count(tick, index) > 0:
        tick.click_area(region_box(TARGET_REGIONS[index]))
        state['next'] = now(tick) + RECLICK_DELAY_MS
