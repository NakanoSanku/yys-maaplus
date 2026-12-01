"""百鬼夜行押鬼王页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hyakki_bet'
SCREEN_NAME = '百鬼夜行押鬼王页'
SCENARIO = 'hyakki'
SCENARIO_NAME = '百鬼夜行'
FIXTURES = ()


class HyakkiBetUI(UI):
    百鬼押中 = JTemplateMatch(template=['公用/百鬼押中.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    百鬼开始 = JTemplateMatch(template=['公用/百鬼开始.png'], roi=(1062, 515, 209, 196), threshold=[0.8])

LOCATORS = HyakkiBetUI.locators()

LEGACY = {('准备', '百鬼开始'): '百鬼开始', ('准备', '百鬼押中'): '百鬼押中'}

CLICK_AREAS = {}

METADATA = {'百鬼开始': {'region': [1062, 515, 1271, 711], 'template': './img/公用/百鬼开始.bmp', 'threshold': 0.8},
 '百鬼押中': {'template': './img/公用/百鬼押中.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/hyakki/expected.json',)

_DEFAULT_BET = JTemplateMatch(template=['公用/百鬼押中.png'], roi=(0, 0, 1280, 720), threshold=[0.8])


class HyakkiBetProbeUI(UI):
    鬼王区域押中 = JTemplateMatch(template=_DEFAULT_BET.template, roi=(174, 198, 980, 224), threshold=[0.84])
    取消退出 = JOCR(roi=(419, 377, 169, 55), expected=['^取消$'], threshold=0.7)
    退出提示 = JOCR(roi=(351, 291, 569, 64), expected=[r'中途退出.*百鬼夜行门票'], threshold=0.8)


LOCATORS.update(HyakkiBetProbeUI.locators())


def exit_prompt(tick):
    return bool(tick.match(HyakkiBetProbeUI.退出提示))


def bet_match(tick):
    marker = LOCATORS['百鬼押中']
    # Keep the full search for weak, relocated or customized markers.
    if marker == _DEFAULT_BET and (local := tick.match(HyakkiBetProbeUI.鬼王区域押中)):
        return local
    return tick.match(marker)


def is_bet_selected(tick):
    return bool(bet_match(tick))
