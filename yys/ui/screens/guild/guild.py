"""阴阳寮主页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import MAP_RETURN_ARROW

SCREEN_ID = 'guild'
SCREEN_NAME = '阴阳寮主页'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ('tests/fixtures/live/guild_slacking/expected.json',)

class GuildUI(UI):
    进入结界 = JCustomRecognition(roi=(1020, 590, 137, 126), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['阴阳寮/寄养/结界.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    进入结界2 = JTemplateMatch(template=['阴阳寮/寄养/进入结界.png'], roi=(734, 490, 298, 147), threshold=[0.8])
    阴阳寮返回 = MAP_RETURN_ARROW
    寮信息 = JTemplateMatch(template=['一键每日/每周商店/寮信息.png'], roi=(1140, 598, 129, 110), threshold=[0.8])

LOCATORS = GuildUI.locators()

LEGACY = {('寄养', '进入结界'): '进入结界', ('寄养', '进入结界2'): '进入结界2', ('庭院事务', '阴阳寮返回'): '阴阳寮返回', ('每周商店', '寮信息'): '寮信息'}

# BEGIN SCREEN CUSTOMIZATIONS

class GuildTodoUI(UI):
    麒麟狩猎战 = JOCR(roi=(18, 145, 285, 406), expected=['^(?:狩猎战|鬼王麒麟)$'], threshold=.83)
    阴界之门入口 = JTemplateMatch(template=['live/yinjie_guild_entry.png'], roi=(18, 153, 150, 318), threshold=[0.92])
    # The activity list toggle is at the right edge of the expanded rows.
    活动列表已展开 = JTemplateMatch(template=['live/guild_activities_expanded.png'], roi=(247, 143, 50, 48),
                                 threshold=[0.88])
    摸鱼行动 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/guild_slacking.png'],
                            roi=(4, 153, 132, 303), threshold=[.91])
    摸鱼存储 = JOCR(roi=(24, 153, 178, 304), threshold=.82,
                  expected=[r'^本周已存储奖励[（(][0-8]\s*[/／]\s*8[）)]$'])
    摸鱼箭头 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/moyu_row_arrow.png'],
                            roi=(190, 175, 43, 288), threshold=[.89])
    寮庭院返回 = JTemplateMatch(template=['live/calibrated/courtyard_sweep/guild_back.png'],
                              roi=(11, 4, 77, 77), threshold=[.91])

LOCATORS.update(GuildTodoUI.locators())
