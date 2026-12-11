"""自己的结界页。"""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'barrier'
SCREEN_NAME = '自己的结界页'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ('tests/fixtures/live/barrier/expected.json',)

class BarrierUI(UI):
    寄养奖励 = JTemplateMatch(template=['阴阳寮/寄养/寄养奖励.png'], roi=(252, 31, 745, 536), threshold=[0.8])
    体力盒 = JTemplateMatch(template=['阴阳寮/寄养/食盒.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    妖 = JTemplateMatch(template=['公用/妖.png'], roi=(1127, 98, 71, 64), threshold=[0.8])
    式神育成返回 = JTemplateMatch(template=['阴阳寮/寄养/退出2.png'], roi=(1, 1, 264, 105), threshold=[0.8])
    式神育成标题 = JTemplateMatch(template=['阴阳寮/寄养/式神育成.png'], roi=(28, 17, 252, 64), threshold=[0.8])
    结界换肤 = JTemplateMatch(template=['阴阳寮/寄养/结界换肤.png'], roi=(0, 0, 1280, 720), threshold=[0.6])

LOCATORS = BarrierUI.locators()

LEGACY = {('寄养', '体力盒'): '体力盒',
 ('寄养', '妖'): '妖',
 ('寄养', '寄养奖励'): '寄养奖励',
 ('寄养', '式神育成界面'): '式神育成标题',
 ('寄养', '式神育成返回'): '式神育成返回',
 ('寄养', '结界换肤'): '结界换肤'}

# BEGIN SCREEN CUSTOMIZATIONS

class BarrierUI(BarrierUI):
    经验酒壶 = JTemplateMatch(template=['live/calibrated/barrier/08bb5997b668d88417c3.png'], roi=(878, 417, 75, 85), threshold=[0.90])
    # The lower-left skin control shifts with the barrier view. Keep both observed positions in range.
    结界换肤 = JTemplateMatch(template=['阴阳寮/寄养/结界换肤.png'], roi=(82, 407, 215, 180), threshold=[0.6])
    结界卡入口 = JTemplateMatch(template=['live/own_barrier_cards_entry.png', 'live/wave4_barrier_cards.png'],
                            roi=(838, 280, 126, 126), threshold=[.9, .88])
    结界卡文字 = JOCR(roi=(880, 293, 50, 103), expected=['^[结結]界卡$'], threshold=.76)
    式神育成界面 = JTemplateMatch(template=['live/wave4_barrier_foster.png'], roi=(563, 275, 108, 131), threshold=[.88])
    式神育成文字 = JOCR(roi=(594, 294, 38, 103), expected=['^式神育成$'], threshold=.76)
    结界返回 = JTemplateMatch(template=['live/wave4_tour_barrier_back.png'], roi=(14, 9, 74, 62), threshold=[.88])
    # The gold highlight cycles. Both templates mask the card type in the centre.
    结界卡奖励 = JTemplateMatch(
        template=['live/own_barrier_card_reward_ring.png', 'live/own_barrier_card_reward_ring_alternate.png'],
        roi=(846, 107, 148, 147), threshold=[0.87, 0.83], green_mask=True,
    )

LOCATORS = BarrierUI.locators()
