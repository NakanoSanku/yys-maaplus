"""寄养好友列表。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'foster_friends'
SCREEN_NAME = '寄养好友列表'
SCENARIO = 'foster'
SCENARIO_NAME = '结界寄养'
FIXTURES = ()

class FosterFriendsUI(UI):
    好友寄养界面 = JCustomRecognition(roi=(316, 3, 766, 147), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['阴阳寮/寄养/好友寄养界面.png'], 'thresholds': [0.8], 'tolerance': 30, 'samples': 1, 'ratio': 0.7})
    结界好友位 = JTemplateMatch(template=['阴阳寮/寄养/结界好友位.png'], roi=(953, 35, 285, 120), threshold=[0.8])
    结界卡好友界面 = JTemplateMatch(template=['阴阳寮/寄养/好友.png'], roi=(199, 71, 277, 116), threshold=[0.8])
    跨区好友界面 = JTemplateMatch(template=['阴阳寮/寄养/跨区一.png'], roi=(199, 71, 277, 116), threshold=[0.8])
    寄养返回 = JTemplateMatch(template=['公用/退出1.png'], roi=(3, 3, 166, 98), threshold=[0.8])

LOCATORS = FosterFriendsUI.locators()

LEGACY = {('寄养', '好友寄养界面'): '好友寄养界面',
 ('寄养', '寄养返回'): '寄养返回',
 ('寄养', '结界卡好友界面'): '结界卡好友界面',
 ('寄养', '结界好友位'): '结界好友位',
 ('寄养', '跨区好友界面'): '跨区好友界面'}

DATA = {('寄养', '结界卡点击矩形'): [[328, 179, 610, 260], [324, 284, 613, 370], [333, 392, 612, 475], [333, 500, 610, 584]]}

# BEGIN SCREEN CUSTOMIZATIONS

# The title stays over the friend's barrier placement panel.
FosterFriendsUI.好友寄养界面.roi = (665, 9, 238, 102)

ROW_AREAS = DATA[('寄养', '结界卡点击矩形')]
ROW_CENTERS = tuple((top + bottom) // 2 for _, top, _, bottom in ROW_AREAS)

def tab_highlight(x):
    return JCustomRecognition(roi=(x, 99, 20, 9), custom_recognition='LegacyMultiColor',
                              custom_recognition_param={'first': '#ebc89e', 'tolerance': 26,
                                                        'points': [[4, 0, '#ebc89e'], [8, 4, '#ebc89e']]})

def selected_border(center):
    return JCustomRecognition(roi=(608, center - 4, 17, 9), custom_recognition='LegacyMultiColor',
                              custom_recognition_param={'first': '#6129f5', 'tolerance': 26,
                                                        'points': [[2, 0, '#cbd2f8'], [0, -14, '#6129f5'],
                                                                   [0, 14, '#6129f5']]})

class FosterListUI(UI):
    好友昵称 = JOCR(roi=(332, 171, 207, 416), expected=[r'\S+'], threshold=0.80)
    列表卡星级 = JOCR(roi=(515, 171, 107, 416), expected=[r'^[一二三四五六1-6]星$'], threshold=0.88)
    列表标题 = JTemplateMatch(template=['live/foster_list_heading.png'], roi=(721, 102, 305, 44), threshold=[0.90])
    # The loading overlay dims the whole panel but its text and old card still match templates.
    列表已就绪 = JCustomRecognition(roi=(661, 114, 38, 15), custom_recognition='LegacyMultiColor',
                                 custom_recognition_param={'first': '#9e876d', 'tolerance': 22,
                                                           'points': [[12, 0, '#9e876d'], [9, 6, '#9e876d']]})
    列表顶部滑块 = JTemplateMatch(template=['live/foster_list_scroll_thumb.png'], roi=(167, 167, 46, 51), threshold=[0.9])
    好友选中 = tab_highlight(226)
    跨区选中 = tab_highlight(344)
    首行选中, 第二行选中, 第三行选中, 第四行选中 = tuple(selected_border(y) for y in ROW_CENTERS)
    好友行太鼓 = JTemplateMatch(template=['阴阳寮/寄养/好友行太鼓.png', '阴阳寮/寄养/好友行高星太鼓.png'],
                              roi=(538, 180, 77, 411), threshold=[0.92, 0.92])
    好友行斗鱼 = JTemplateMatch(template=['阴阳寮/寄养/好友行斗鱼.png'],
                              roi=(538, 180, 77, 411), threshold=[0.92])
    好友行伞室内 = JTemplateMatch(template=['live/foster_list_umbrella.png'],
                                roi=(538, 180, 77, 411), threshold=[0.94])

LOCATORS.update(FosterListUI.locators())
