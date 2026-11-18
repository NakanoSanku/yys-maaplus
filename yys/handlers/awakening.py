"""觉醒副本层数选择。"""
from ..steps import wait_for
from ..ui import GROUPS
from ..ui.screens.awakening.awakening_challenge import AwakeningChallengeUI
from .battle import BattleHandler


FLOORS = tuple(f'{number}层' for number in '壹贰叁肆伍陆柒捌玖拾')


def floor_box(tick, label):
    hit = tick.match(AwakeningChallengeUI.层数列表)
    rows = list(zip(hit.texts, hit.boxes))
    if not rows and hit.text and hit.box:
        rows = [(hit.text, hit.box)]
    candidates = [box for text, box in rows if text == label]
    return candidates[0] if len(candidates) == 1 else None


def selected_floor(tick, label):
    row = floor_box(tick, label)
    band = tick.match(AwakeningChallengeUI.选中层数色带).box
    return bool(row and band and abs(row[1] + row[3] / 2 - band[1] - band[3] / 2) <= 18)


class AwakeningHandler(BattleHandler):
    def configure_challenge(self, session):
        settings = self.settings
        label = FLOORS[settings.difficulty - 1]
        page = AwakeningChallengeUI.觉醒挑战界面
        yield from session.wait(page)
        if selected_floor(session.tick, label):
            return
        data = GROUPS['觉醒副本'].DATA
        swipe = data['层数列表下拉' if settings.difficulty <= 6 else '层数列表上拉']
        for _ in range(2):
            if floor_box(session.tick, label):
                break
            if not session.tick.swipe([tuple(swipe[:2]), tuple(swipe[2:4])], duration=swipe[4]):
                raise RuntimeError('觉醒层数列表滑动失败')
            yield
            yield from session.sleep(1000)
            yield from session.wait(page)
        for _ in range(2):
            row = floor_box(session.tick, label)
            if row is None:
                raise RuntimeError(f'觉醒列表未识别到「{label}」')
            if selected_floor(session.tick, label):
                return
            if not session.tick.click_area(row):
                raise RuntimeError(f'觉醒「{label}」点击失败')
            yield
            if (yield from wait_for(session, lambda tick: selected_floor(tick, label), 2500)):
                return
        raise TimeoutError(f'觉醒「{label}」未出现选中标记')
