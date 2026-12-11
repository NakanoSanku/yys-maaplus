"""百鬼夜行投豆画面。"""
from dataclasses import replace
from functools import lru_cache

from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hyakki_throw'
SCREEN_NAME = '百鬼夜行投豆画面'
SCENARIO = 'hyakki'
SCENARIO_NAME = '百鬼夜行'
FIXTURES = ()

class HyakkiThrowUI(UI):
    百鬼无豆 = JTemplateMatch(template=['公用/百鬼无豆.png'], roi=(44, 607, 160, 94), threshold=[0.95])

LOCATORS = HyakkiThrowUI.locators()

LEGACY = {('准备', '百鬼无豆'): '百鬼无豆'}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/hyakki/expected.json',)

class HyakkiHUDUI(UI):
    飞行加成 = JOCR(roi=(80, 78, 1130, 212), expected=['冻结', '冰冻', '好友概率', '概率(?:提升|UP)', '豆子获取'], threshold=0.75)
    概率加成中 = JOCR(roi=(10, 0, 490, 107), expected=['^(?:概率(?:提升|UP)|概率加成中)$'], threshold=0.8)
    高价值目标 = JOCR(roi=(100, 250, 1120, 315), expected=['^(?:押中|鬼王|SP|SSR)$'], threshold=0.82)
    百鬼豆袋 = JTemplateMatch(template=['live/hyakki_bean_icon.png'], roi=(58, 630, 70, 61), threshold=[0.9])
    百鬼豆数 = JOCR(roi=(117, 642, 54, 34), expected=[r'^[0-9]{1,3}$'], threshold=0.85, only_rec=True)
    百鬼倒计时 = JOCR(roi=(603, 5, 80, 57), expected=[r'^[0-9]{1,2}$'], threshold=0.7, only_rec=True)
    投豆滑块 = JTemplateMatch(template=['live/hyakki_throw_slider_top.png'], roi=(202, 631, 435, 21), threshold=[0.89])
    投豆数量 = JOCR(roi=(212, 642, 380, 31), expected=[r'^(?:[1-9]|10)$'], threshold=0.72, only_rec=True)

LOCATORS.update(HyakkiHUDUI.locators())

# The knob follows the drag continuously. Interior targets sit inside each numbered interval.
BEAN_SLIDER_TARGETS = (0, 228, 280, 315, 350, 385, 420, 455, 490, 525, 576)

@lru_cache(maxsize=48)
def bean_count_marker(point):
    x, y = point
    return replace(HyakkiHUDUI.投豆数量, roi=(x - 16, y - 15, 32, 31))

def bean_slider(tick):
    knob = tick.match(HyakkiHUDUI.投豆滑块)
    if not knob or not knob.box:
        return None
    x, y, width, _ = knob.box
    point = (x + width // 2, y + 22)
    if not 226 <= point[0] <= 578:
        return None
    reading = tick.match(bean_count_marker(point))
    if reading and reading.text:
        return int(reading.text), point
    return None
