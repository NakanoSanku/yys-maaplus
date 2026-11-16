"""预设阵容.js: offset from slider, reset list, soul preset, team, deploy.

All markers/regions in this module are UNVERIFIED on live screenshots.
"""
from maaplus import CONTINUE, DONE, script
from ..ui import any_hit, click, click_any, locator
from .observed import stable, wait_for, region_box

ENTRIES = ('觉醒御魂预设', '个突寮突预设', '御灵预设', '地鬼预设', '探查契灵预设', '活动预设')
GROUP_REGIONS = ((417,167,515,206), (418,218,512,253), (417,267,512,308),
                 (416,318,510,355), (416,369,512,405), (417,420,510,457),
                 (417,469,514,507), (418,512,510,532))
TEAM_REGIONS = ((548,168,792,241), (554,263,793,339), (552,359,787,434), (548,454,778,478))
APPLY_REGIONS = ((880,176,893,187), (880,272,893,282), (880,368,894,379), (880,464,893,475))


def offset(region, anchor):
    x, y, width, height = region_box(region)
    return x + anchor[0] - 924, y + anchor[1] - 182, width, height


def panel(tick):
    return bool(tick.match(locator('preset', '预设滑块')))


def close(s):
    for _ in range(2):
        if not panel(s.tick):
            return
        click(s.tick, 'preset', '预设滑块')
        yield CONTINUE
        if (yield from wait_for(s, lambda tick: not panel(tick), 2500)):
            return
    raise RuntimeError('Preset panel did not close')


def confirmations(s, timeout=1600):
    for _ in range(10):
        visible = yield from wait_for(s, lambda tick: any_hit(tick, 'preset_confirm', ('更换确定',)), timeout)
        if not visible:
            return
        click(s.tick, 'preset_confirm', '更换确定')
        yield CONTINUE
        yield from wait_for(s, lambda tick: not any_hit(tick, 'preset_confirm', ('更换确定',)), 1500)
        timeout = 1200
    raise RuntimeError('Preset exceeded ten confirmation dialogs')


def apply(s, value):
    group, team = (int(part) - 1 for part in value.split('-'))
    for _ in range(2):
        if not panel(s.tick):
            click_any(s.tick, '预设阵容', ENTRIES)
            yield CONTINUE
            if not (yield from wait_for(s, panel)):
                continue
        anchor = yield from stable(s, locator('preset', '预设滑块'))
        if anchor is None:
            continue
        dx, dy = anchor[0] - 924, anchor[1] - 182
        s.tick.swipe([(466 + dx, 230 + dy), (466 + dx, min(710, 680 + dy))], duration=450)
        yield from s.sleep(1500)
        for region in (GROUP_REGIONS[group], APPLY_REGIONS[team], TEAM_REGIONS[team]):
            anchor = yield from stable(s, locator('preset', '预设滑块'))
            if anchor is None:
                raise RuntimeError('Preset anchor lost')
            s.tick.click_area(offset(region, anchor))
            yield from s.sleep(800)
            if region == APPLY_REGIONS[team]:
                yield from confirmations(s)
        if not click(s.tick, 'preset', '出战'):
            # Legacy insufficient formation: close and continue with existing team.
            yield from close(s)
            return False
        yield CONTINUE
        yield from confirmations(s)
        if (yield from wait_for(s, lambda tick: not any_hit(tick, '预设阵容', ('出战', '更换确定')), 6000)):
            yield from s.sleep(600)
            if not any_hit(s.tick, '预设阵容', ('出战', '更换确定')):
                yield from close(s)
                return True
    yield from close(s)
    return False


def optional_step(tick, config):
    if not config.preset_enabled:
        return True
    state = tick.state.setdefault('preset_application', {})
    if state.get('done'):
        return True
    if 'script' not in state:
        @script
        def run(s):
            yield from apply(s, config.preset)
            return DONE
        state['script'] = run
    if state['script'](tick) is DONE:
        state['done'] = True
    # Always relinquish the action tick before the caller scans the board.
    return False
