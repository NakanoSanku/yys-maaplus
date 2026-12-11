"""阴阳寮信息页。"""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'guild_info'
SCREEN_NAME = '阴阳寮信息页'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ('tests/fixtures/live/guild_member_page/expected.json',)

class GuildInfoUI(UI):
    神社 = JTemplateMatch(template=['一键每日/每周商店/神社.png'], roi=(1132, 336, 131, 143), threshold=[0.8])
    成员列标题 = JTemplateMatch(template=['live/wave5_guild_member_headers.png'],
                          roi=(507, 87, 535, 49), threshold=[.92])
    成员昵称 = JOCR(roi=(586, 145, 222, 450), threshold=.78)
    成员职位 = JOCR(roi=(586, 146, 96, 449),
                expected=['^(?:会长|副会长|成员|精英)$'], threshold=.76)
    本周寮勋 = JOCR(roi=(936, 145, 97, 450), expected=[r'^\d{1,8}$'], threshold=.75)
    成员在线状态 = JOCR(roi=(1041, 145, 114, 450),
                  expected=[r'^(?:在线|\d{1,4}(?:分钟|小时|天|周)前)$'], threshold=.72)

LOCATORS = GuildInfoUI.locators()

LEGACY = {('每周商店', '神社'): '神社'}
