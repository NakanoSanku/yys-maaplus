"""Bounded team-room creation, all markers UNVERIFIED live."""
from ..ui import any_hit, click, locator
from ..steps.common import now
from ..steps.observed import boxes
from ..exploration.search import steady_box

TARGETS = {'魂十': ('魂十', '魂十层'), '魂土': ('魂土', '魂土一'),
           '魂王': ('魂王', '魂王一'), '虚无': ('御魂虚无', '御魂虚无1')}


def authorized(config):
    if config.role != 'leader' or not config.create_room:
        raise RuntimeError('Room creation disabled; start in an existing team room')


def team_entry(tick, config):
    if not config.create_room:
        return  # members wait for invitations; leaders require an existing room
    authorized(config)
    if not tick.match(locator('team_room', '体力')) and click(tick, 'courtyard', '副本组队_庭院加成'):
        return
    click(tick, 'team_selection', '组队入口')


def select_dungeon(tick, config):
    authorized(config)
    state = tick.state.setdefault('team_selection', {'swipes': 0})
    if now(tick) < state.get('next', 0):
        return
    normal, selected = TARGETS[config.dungeon]
    ready = any_hit(tick, 'team_selection', ('层',)) and any_hit(tick, 'team_selection', ('御魂',))
    key = selected if ready else '御魂选择'
    if ready and not tick.match(locator('副本组队', selected)):
        key = normal
    hit = tick.match(locator('副本组队', key))
    current = boxes(hit)
    target = steady_box(state.get('boxes', ()), current)
    state['boxes'] = current
    if hit and target is None:
        return
    if ready and target and key == selected:
        click(tick, 'team_create_dialog', '创建队伍')
    elif ready and target and click(tick, '副本组队', normal):
        pass
    elif not ready and (click(tick, 'team_selection', '御魂选择') or click(tick, 'team_selection', '御魂选择一')):
        pass
    else:
        limit = 10 if ready else 6
        if state['swipes'] >= limit:
            raise RuntimeError('Team dungeon not found after bounded scrolling')
        count = state['swipes']
        x, first, second = (500, 555, 190) if ready else (170, 302, 551)
        if count >= limit // 2:
            first, second = second, first
        tick.swipe([(x, first), (x, second)], duration=650)
        state['swipes'] += 1
    state['next'] = now(tick) + 1200


def create_room(tick, config):
    authorized(config)
    if click(tick, 'team_create_dialog', '权限未勾选'):
        return
    # Source clickRegion on the checked permission marker is the Create button.
    click(tick, 'team_create_dialog', '权限已勾选')
