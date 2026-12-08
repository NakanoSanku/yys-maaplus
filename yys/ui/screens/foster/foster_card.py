"""好友结界卡详情。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'foster_card'
SCREEN_NAME = '好友结界卡详情'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()

class FosterCardUI(UI):
    斗鱼 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼类型.png'], roi=(763, 261, 240, 181), threshold=[0.8])
    金币 = JTemplateMatch(template=['阴阳寮/寄养/金币.png'], roi=(452, 1, 126, 64), threshold=[0.8])
    未配置 = JTemplateMatch(template=['阴阳寮/寄养/未配置.png'], roi=(800, 336, 174, 60), threshold=[0.8])
    斗鱼67 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼67.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    斗鱼84 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼84.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    斗鱼92 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼92.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    斗鱼101 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼101.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    斗鱼118 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼118.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    斗鱼126 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼126.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    斗鱼134 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼134.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    斗鱼143 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼143.png'], roi=(812, 413, 153, 48), threshold=[0.9])
    斗鱼151 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼151.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    斗鱼109 = JTemplateMatch(template=['阴阳寮/寄养/斗鱼109.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    太鼓42 = JTemplateMatch(template=['阴阳寮/寄养/太鼓42.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    太鼓50 = JTemplateMatch(template=['阴阳寮/寄养/太鼓50.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    太鼓59 = JTemplateMatch(template=['阴阳寮/寄养/太鼓59.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    太鼓67 = JTemplateMatch(template=['阴阳寮/寄养/太鼓67.png'], roi=(812, 413, 153, 48), threshold=[0.95])
    太鼓76 = JTemplateMatch(template=['阴阳寮/寄养/太鼓76.png'], roi=(812, 413, 153, 48), threshold=[0.95])

LOCATORS = FosterCardUI.locators()

LEGACY = {('寄养', '太鼓42'): '太鼓42',
 ('寄养', '太鼓50'): '太鼓50',
 ('寄养', '太鼓59'): '太鼓59',
 ('寄养', '太鼓67'): '太鼓67',
 ('寄养', '太鼓76'): '太鼓76',
 ('寄养', '斗鱼'): '斗鱼',
 ('寄养', '斗鱼101'): '斗鱼101',
 ('寄养', '斗鱼109'): '斗鱼109',
 ('寄养', '斗鱼118'): '斗鱼118',
 ('寄养', '斗鱼126'): '斗鱼126',
 ('寄养', '斗鱼134'): '斗鱼134',
 ('寄养', '斗鱼143'): '斗鱼143',
 ('寄养', '斗鱼151'): '斗鱼151',
 ('寄养', '斗鱼67'): '斗鱼67',
 ('寄养', '斗鱼84'): '斗鱼84',
 ('寄养', '斗鱼92'): '斗鱼92',
 ('寄养', '未配置'): '未配置',
 ('寄养', '金币'): '金币'}

CLICK_AREAS = {'金币': (551, 606, 50, 59)}

# BEGIN SCREEN CUSTOMIZATIONS

class FosterCardTypeUI(UI):
    太鼓 = JTemplateMatch(template=['live/foster_card_taiko_type.png'], roi=(839, 349, 89, 42), threshold=[0.92])
    伞室内 = JTemplateMatch(template=['live/foster_card_umbrella_type.png'], roi=(825, 348, 112, 47), threshold=[0.94])
    斗鱼67现版 = JTemplateMatch(template=['live/foster_douyu_67_reward.png'], roi=FosterCardUI.斗鱼67.roi, threshold=[0.95])

LOCATORS.update(FosterCardTypeUI.locators())
