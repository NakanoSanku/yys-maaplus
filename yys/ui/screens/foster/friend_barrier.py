"""好友结界页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'friend_barrier'
SCREEN_NAME = '好友结界页'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()

class FriendBarrierUI(UI):
    一键返回 = JTemplateMatch(template=['公用/返回庭院.png'], roi=(15, 3, 242, 90), threshold=[0.7])
    黄叉 = JTemplateMatch(template=['公用/黄叉.png'], roi=(405, 7, 850, 572), threshold=[0.8])
    红叉退出 = JTemplateMatch(template=['阴阳寮/寄养/红叉退出.png'], roi=(893, 109, 162, 137), threshold=[0.8])

LOCATORS = FriendBarrierUI.locators()

LEGACY = {('寄养', '一键返回'): '一键返回', ('寄养', '红叉退出'): '红叉退出', ('寄养', '黄叉'): '黄叉'}
