"""好友吉闻页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jiwen'
SCREEN_NAME = '好友吉闻页'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()

class JiwenUI(UI):
    一键祝福 = JCustomRecognition(roi=(1047, 450, 232, 158), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ffce7d', 'points': [[41, 13, '#ad8d54'], [2, 6, '#edbf72'], [24, 20, '#887042'], [38, 29, '#ffcc7c'], [48, 33, '#f1ad5f'], [8, 25, '#ffcc7c'], [46, 3, '#fecd7d'], [21, 27, '#ffce7c'], [1, 10, '#ffce7b']], 'tolerance': 15})
    吉闻界面 = JCustomRecognition(roi=(352, 32, 634, 141), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#6a4327', 'points': [[95, 0, '#412a21'], [159, 24, '#d9c5aa'], [135, 5, '#503732'], [70, 5, '#664220'], [227, 7, '#593716'], [33, 7, '#603c20'], [31, 2, '#5f3b20'], [201, 4, '#d09a41'], [96, 18, '#6a4823']], 'tolerance': 15})
    吉闻图色_关闭 = JCustomRecognition(roi=(1, 18, 114, 97), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ca8436', 'points': [[36, 11, '#ad823f'], [31, 7, '#977034'], [5, 21, '#c38b3f'], [14, 21, '#f2bb5f'], [21, 11, '#ebb95f'], [36, 17, '#b28445'], [9, 8, '#59391a'], [16, 21, '#f2bb5f'], [30, 4, '#d7a551']], 'tolerance': 15})

LOCATORS = JiwenUI.locators()

LEGACY = {('一键每日', '一键祝福'): '一键祝福', ('一键每日', '吉闻图色_关闭'): '吉闻图色_关闭', ('一键每日', '吉闻界面'): '吉闻界面'}

CLICK_AREAS = {'吉闻图色_关闭': (1159, 97, 41, 37), '吉闻界面': (1060, 126, 37, 39)}

# BEGIN SCREEN CUSTOMIZATIONS

from dataclasses import replace

class JiwenUI(JiwenUI):
    吉闻标题常用位置 = replace(JiwenUI.吉闻界面, roi=(509, 86, 28, 24))
    吉闻标题 = JTemplateMatch(template=['live/jiwen_page_title.png'], roi=(556, 39, 221, 93), threshold=[.86])
    当前屏祝福按钮 = JOCR(roi=(888, 136, 147, 519), expected=[r'^祝福$'], threshold=.88)

LOCATORS = JiwenUI.locators()

def jiwen_page(tick):
    return bool(tick.match(JiwenUI.吉闻标题) or tick.match(JiwenUI.吉闻标题常用位置)
                or tick.match(JiwenUI.吉闻界面))
