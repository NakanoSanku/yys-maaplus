"""首领绘卷页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import GALLERY_SCROLL_HANDLE

SCREEN_ID = 'boss_scroll'
SCREEN_NAME = '首领绘卷页'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()

class BossScrollUI(UI):
    分享蓝票_绘卷分享 = JCustomRecognition(roi=(950, 610, 290, 70), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ebda94', 'points': [[22, 16, '#dfc97e'], [27, 51, '#ceae52'], [-242, 7, '#000000'], [-79, 41, '#000000'], [-61, 19, '#000000']], 'tolerance': 15})
    分享蓝票_绘卷返回 = GALLERY_SCROLL_HANDLE

LOCATORS = BossScrollUI.locators()

LEGACY = {('一键每日', '分享蓝票_绘卷分享'): '分享蓝票_绘卷分享', ('一键每日', '分享蓝票_绘卷返回'): '分享蓝票_绘卷返回'}

CLICK_AREAS = {'分享蓝票_绘卷返回': (1126, 100, 39, 35)}
