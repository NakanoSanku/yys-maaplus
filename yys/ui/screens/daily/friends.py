"""好友页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'friends'
SCREEN_NAME = '好友页'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()

class FriendsUI(UI):
    吉闻图色 = JCustomRecognition(roi=(1, 18, 114, 97), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ca8436', 'points': [[36, 11, '#ad823f'], [31, 7, '#977034'], [5, 21, '#c38b3f'], [14, 21, '#f2bb5f'], [21, 11, '#ebb95f'], [36, 17, '#b28445'], [9, 8, '#59391a'], [16, 21, '#f2bb5f'], [30, 4, '#d7a551']], 'tolerance': 15})

LOCATORS = FriendsUI.locators()

LEGACY = {('一键每日', '吉闻图色'): '吉闻图色'}
