"""Battle preparation/withdrawal, separate from target selection and navigation."""
from enum import Enum, auto
from ..ui import click, click_any, locator
from .common import prepare_step, auto_battle_step

RETURNS = ('默认返回', '含青主题', '寒雪主题', '花踪主题', '金秋主题', '藏金主题',
           '幽芳主题', '之邦主题', '之境主题', '圣域主题', '蝶舞主题', '登云主题', '招财主题', '茨球返回')


class Withdrawal(Enum):
    RETURN = auto()
    CONFIRM = auto()
    RESULT = auto()


def withdraw(tick, state):
    if state is Withdrawal.RETURN:
        ready = tick.match(locator('battle_prepare', '个人突破_配置队伍')) or tick.match(locator('battle', '准备_检测在战斗场景'))
        if ready and click_any(tick, '返回', RETURNS):
            return Withdrawal.CONFIRM
    elif state is Withdrawal.CONFIRM and click(tick, 'battle_exit_dialog', '退出确认'):
        return Withdrawal.RESULT
    return state


def fight(tick, run, stable_ms, marking=None):
    if prepare_step(tick, run.prepare, stable_ms):
        return
    if auto_battle_step(tick, run.auto):
        return
    if marking and marking.enabled and tick.match(locator('battle', '准备_检测在战斗场景')):
        marking.step(tick)
