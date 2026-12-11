"""好友页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import JIWEN_CORNER_CONTROL

SCREEN_ID = 'friends'
SCREEN_NAME = '好友页'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()

class FriendsUI(UI):
    吉闻图色 = JIWEN_CORNER_CONTROL

LOCATORS = FriendsUI.locators()

LEGACY = {('一键每日', '吉闻图色'): '吉闻图色'}
