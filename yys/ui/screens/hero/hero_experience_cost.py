"""英杰经验五倍确认框。"""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'hero_experience_cost'
SCREEN_NAME = '英杰五倍勾玉确认'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ()


class HeroExperienceCostUI(UI):
    消耗五勾玉 = JTemplateMatch(template=['live/hero_exp_fivefold_cost.png'],
                                roi=(524, 282, 324, 67), threshold=[0.9])
    五勾玉文字 = JOCR(roi=(450, 293, 413, 61), expected=[r'^勾选后.*每次挑战将消耗\s*5\s*勾玉$'],
                      threshold=0.5, only_rec=True)
    确定 = JOCR(roi=(713, 414, 87, 54), expected=['^确定$'], threshold=0.5, only_rec=True)
    取消 = JOCR(roi=(487, 414, 85, 54), expected=['^取消$'], threshold=0.5, only_rec=True)


LOCATORS = HeroExperienceCostUI.locators()
LEGACY = {}
CLICK_AREAS = {}
METADATA = {}
SETTLEMENTS = {}
DATA = {}
