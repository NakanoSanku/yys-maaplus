"""阴阳寮首领退治、宴会、祈愿与捐献。"""
import re
from dataclasses import replace
from functools import lru_cache

from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

from ..common.courtyard_return import corner_exit

SCREEN_ID = 'guild_activities'
SCREEN_NAME = '阴阳寮活动'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = (
    'tests/fixtures/live/guild_activities/expected.json',
    'tests/fixtures/live/guild_slacking/expected.json',
    'tests/fixtures/live/shrine/expected.json',
)

LIST_STATUS = (
    r'^(?:祈愿|选择|发起祈愿|选择式神|好友|全寮|赠予|赠送|捐献|已祈愿|今日已祈愿|今日已赠予|'
    r'今日已捐献|已达上限|暂无祈愿|暂无可赠送碎片|捐献次数已用完|觉醒材料|勋章|勾玉|魂玉|金币)$'
)
RARITY = r'^(?:UR|SP|SSR|SR|R|N)(?:[（(]已选[）)])?$'
WISH_SCOPE = r'^(?:当前[：:]\s*)?(?:好友|全寮)(?:祈愿中|[（(]已选[）)])?$'
SHOP_AMOUNT = r'^(?:持有|拥有|库存|数量|消耗|赠予|捐献)[：:×x\s]*[0-9]{1,9}$'
CONFIRM_AMOUNT = r'^(?:数量|消耗|赠予|捐献)[：:×x\s]*[0-9０-９]{1,9}$'
WISH_RECIPIENT = r'^(?:祈愿者|受赠人)[：:]\s*[^：:\r\n]{1,36}$'
CONFIRM_ACTION = r'^(?:确认祈愿|确认赠予|确认赠送|确认捐献|减少|[-－])$'
CURRENCY_MENTION = r'觉\s*醒\s*材\s*料|勋\s*章|勾\s*玉|魂\s*玉|金\s*币'


class GuildActivitiesUI(UI):
    队伍预设 = JOCR(roi=(30, 260, 1170, 408), expected=['^(?:阵容预设|队伍预设)$'], threshold=.85)
    首领入口 = JOCR(roi=(140, 105, 1090, 580), expected=['^首领退治$'], threshold=.84)
    宴会入口 = JOCR(roi=(35, 100, 1200, 585), expected=['^(?:阴阳寮宴会|宴会厅|寮宴会)$'], threshold=.84)
    祈愿入口 = JTemplateMatch(template=['live/wave4_guild_wish.png'], roi=(950, 654, 98, 63), threshold=[.89])
    神社入口 = JTemplateMatch(template=['live/wave4_guild_shrine.png'], roi=(850, 653, 102, 65), threshold=[.89])
    结界入口 = JTemplateMatch(template=['live/wave4_guild_barrier.png'], roi=(1051, 654, 104, 64), threshold=[.89])
    狩猎战入口 = JTemplateMatch(template=['live/wave4_guild_hunt.png'], roi=(18, 151, 143, 53), threshold=[.89])
    捐献入口 = JOCR(roi=(30, 100, 1220, 590), expected=['^(?:寮捐献|阴阳寮捐献|捐献)$'], threshold=.85)
    首领标题 = JOCR(roi=(30, 0, 1200, 110), expected=['^首领退治$'], threshold=.85)
    宴会标题 = JOCR(roi=(30, 0, 1200, 125), expected=['^(?:阴阳寮宴会|宴会厅|寮宴会)$'], threshold=.85)
    祈愿标题 = JOCR(roi=(30, 0, 1200, 120), expected=['^(?:碎片祈愿|祈愿)$'], threshold=.85)
    祈愿选择标题 = JOCR(roi=(320, 40, 640, 115), threshold=.83,
                     expected=['^(?:发布心愿|选择心愿式神|选择式神)$'])
    祈愿搜索 = JOCR(roi=(154, 85, 162, 45), expected=['^按(?:昵称|式神)搜索$'], threshold=.84)
    发布心愿 = JTemplateMatch(template=['live/wave4_guild_publish_wish.png'], roi=(915, 576, 107, 101), threshold=[.89])
    祈愿页签已选 = JTemplateMatch(template=['live/wave4_guild_wish_tab.png'], roi=(1170, 234, 69, 108), threshold=[.91])
    捐献标题 = JOCR(roi=(30, 0, 1200, 120), expected=['^(?:寮捐献|阴阳寮捐献|捐献)$'], threshold=.85)
    清单 = JOCR(roi=(70, 104, 1040, 510), expected=[LIST_STATUS, RARITY, WISH_SCOPE, SHOP_AMOUNT, WISH_RECIPIENT],
               threshold=.81)
    首领名称 = JOCR(roi=(35, 15, 1195, 235), expected=['^(?:铁鼠|年兽)$'], threshold=.85)
    战斗首领 = JOCR(roi=(130, 96, 1050, 275), expected=['^(?:铁鼠|年兽)$'], threshold=.83)
    挑战 = JOCR(roi=(680, 398, 572, 288), expected=['^(?:挑战|开始挑战)$'], threshold=.85)
    退治奖励 = JOCR(roi=(585, 395, 665, 295), expected=['^(?:领取退治奖励|领取奖励)$'], threshold=.87)
    退治已领 = JOCR(roi=(430, 320, 805, 360), expected=['^(?:退治奖励已领取|奖励已领取|已领取)$'], threshold=.86)
    宴会结束 = JOCR(roi=(100, 100, 1080, 493), expected=['^(?:宴会已结束|宴会尚未开启|宴会未开启)$'], threshold=.85)
    享用回执 = JOCR(roi=(95, 90, 1100, 508), expected=['^(?:享用成功|已享用|食用成功)$'], threshold=.86)
    返回 = corner_exit()
    确认详情 = JOCR(roi=(240, 110, 800, 486), threshold=.83,
                   expected=[CONFIRM_ACTION, RARITY, CONFIRM_AMOUNT, WISH_RECIPIENT, CURRENCY_MENTION])
    回执 = JOCR(roi=(100, 50, 1080, 510), expected=['^(?:祈愿成功|今日已祈愿|赠予成功|赠送成功|捐献成功)$'], threshold=.87)


LOCATORS = GuildActivitiesUI.locators()
LEGACY = {}


def wish_tabs_visible(tick):
    ui = GuildActivitiesUI
    return bool(tick.match(ui.祈愿页签已选) and tick.match(ui.发布心愿))


def guild_wish_visible(tick):
    ui = GuildActivitiesUI
    return bool((wish_tabs_visible(tick) or tick.match(ui.祈愿标题)) and tick.match(ui.返回))


@lru_cache(maxsize=64)
def requested_labels(field, labels):
    return replace(getattr(GuildActivitiesUI, field), expected=[f'^{re.escape(name)}$' for name in labels])
