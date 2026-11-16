"""副本选择是有限流程，和重复战斗状态机分开。"""
from maaplus import script
from ..ui import GROUPS, click, locator


def click_config(session, group, key, timeout):
    yield from session.wait(locator(group, key), timeout=timeout)
    click(session.tick, group, key)
    yield


def make_setup(kind, settings):
    @script(default_timeout=settings.wait_timeout_ms)
    def setup(session):
        if kind == 'sougenbi':
            yield from click_config(session, '业原火', '选择' + settings.formation, settings.wait_timeout_ms)
            yield from session.wait(locator('sougenbi_challenge', '业原火式神录'))
        elif kind == 'spirit':
            level = ('一', '二', '三')[settings.difficulty - 1]
            # Source clicked twice without validating. Require its existing selected-color evidence.
            for _ in range(2):
                yield from click_config(session, '御灵', '选择御灵' + level + '层', settings.wait_timeout_ms)
            yield from session.wait(locator('御灵', '御灵' + level + '层_已选择'))
        elif kind == 'awakening':
            data = GROUPS['觉醒副本'].DATA
            top = settings.difficulty <= 6
            swipe = data['层数列表下拉' if top else '层数列表上拉']
            for _ in range(2):
                yield from session.wait(locator('awakening_challenge', '觉醒挑战界面'))
                if not session.tick.swipe([tuple(swipe[:2]), tuple(swipe[2:4])], duration=swipe[4]):
                    raise RuntimeError('觉醒层数列表滑动失败')
                yield
                yield from session.sleep(1000)
            x, y, right, bottom = data['层数顶部点击区域' if top else '层数底部点击区域'][str(settings.difficulty)]
            if not session.tick.click_area((x, y, right-x, bottom-y)):
                raise RuntimeError('觉醒层数点击失败')
            yield
            yield from session.wait(locator('awakening_challenge', '觉醒挑战界面'))
            # Legacy has no selected-level locator. This confirmation verifies page only.
    return setup
