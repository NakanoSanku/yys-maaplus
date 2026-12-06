"""自己的结界页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'barrier'
SCREEN_NAME = '自己的结界页'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ()


class BarrierUI(UI):
    寄养奖励 = JTemplateMatch(template=['阴阳寮/寄养/寄养奖励.png'], roi=(252, 31, 745, 536), threshold=[0.8])
    体力盒 = JTemplateMatch(template=['阴阳寮/寄养/食盒.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    妖 = JTemplateMatch(template=['公用/妖.png'], roi=(1127, 98, 71, 64), threshold=[0.8])
    式神育成返回 = JTemplateMatch(template=['阴阳寮/寄养/退出2.png'], roi=(1, 1, 264, 105), threshold=[0.8])
    式神育成界面 = JTemplateMatch(template=['阴阳寮/寄养/式神育成.png'], roi=(28, 17, 252, 64), threshold=[0.8])
    结界换肤 = JTemplateMatch(template=['阴阳寮/寄养/结界换肤.png'], roi=(0, 0, 1280, 720), threshold=[0.6])

LOCATORS = BarrierUI.locators()

LEGACY = {('寄养', '体力盒'): '体力盒',
 ('寄养', '妖'): '妖',
 ('寄养', '寄养奖励'): '寄养奖励',
 ('寄养', '式神育成界面'): '式神育成界面',
 ('寄养', '式神育成返回'): '式神育成返回',
 ('寄养', '结界换肤'): '结界换肤'}

CLICK_AREAS = {}

METADATA = {'体力盒': {'template': './img/阴阳寮/寄养/食盒.bmp', 'threshold': 0.8},
 '妖': {'region': [1127, 98, 1198, 162], 'template': './img/公用/妖.bmp', 'threshold': 0.8},
 '寄养奖励': {'region': [252, 31, 997, 567], 'template': './img/阴阳寮/寄养/寄养奖励.bmp', 'threshold': 0.8},
 '式神育成界面': {'region': [28, 17, 280, 81], 'template': './img/阴阳寮/寄养/式神育成.bmp', 'threshold': 0.8},
 '式神育成返回': {'region': [1, 1, 265, 106], 'template': './img/阴阳寮/寄养/退出2.bmp', 'threshold': 0.8},
 '结界换肤': {'template': './img/阴阳寮/寄养/结界换肤.bmp', 'threshold': 0.6}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

class BarrierUI(BarrierUI):
    # The lower-left skin control shifts with the barrier view. Keep both observed positions in range.
    结界换肤 = JTemplateMatch(template=['阴阳寮/寄养/结界换肤.png'], roi=(82, 407, 215, 180), threshold=[0.6])
    结界卡入口 = JTemplateMatch(template=['live/own_barrier_cards_entry.png'], roi=(838, 280, 126, 126), threshold=[0.9])
    # The gold highlight cycles. Both templates mask the card type in the centre.
    结界卡奖励 = JTemplateMatch(
        template=['live/own_barrier_card_reward_ring.png', 'live/own_barrier_card_reward_ring_alternate.png'],
        roi=(846, 107, 148, 147), threshold=[0.87, 0.83], green_mask=True,
    )


LOCATORS = BarrierUI.locators()
