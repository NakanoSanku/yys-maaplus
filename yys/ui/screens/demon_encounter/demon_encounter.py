"""逢魔现世、密信与集结页面。"""
from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI
from ..common.courtyard_return import corner_exit

SCREEN_ID = 'demon_encounter'
SCREEN_NAME = '逢魔之时'
SCENARIO = 'demon_encounter'
SCENARIO_NAME = '逢魔之时'
FIXTURES = ('tests/fixtures/live/demon_encounter/expected.json',)
PAID_PRICE = (r'[0-9０-９]+\s*(?:勾\s*玉|魂\s*玉)|'
              r'(?:勾\s*玉|魂\s*玉)\s*[×xX:：]?\s*[0-9０-９]+')

class EncounterUI(UI):
    町中入口 = JTemplateMatch(template=['live/demon_town_lantern.png'], roi=(578, 120, 166, 127), threshold=[.84])
    旧版町中入口 = JOCR(roi=(28, 94, 1206, 246), expected=['^逢魔之时$'], threshold=.82)
    大厅标题 = JTemplateMatch(template=['live/demon_hub_title.png'], roi=(144, 11, 147, 55), threshold=[.87])
    彼世入口 = JTemplateMatch(template=['live/demon_otherworld_label.png'], roi=(420, 214, 172, 64), threshold=[.86])
    现世入口 = JTemplateMatch(template=['live/demon_present_label.png'], roi=(954, 469, 185, 62), threshold=[.86])
    过场月相 = JTemplateMatch(template=['live/demon_intro_moon.png'], roi=(815, 84, 199, 135), threshold=[.87])
    过场跳过 = JTemplateMatch(template=['live/demon_intro_skip.png'], roi=(1127, 17, 124, 71), threshold=[.91])
    彼世引导继续 = JTemplateMatch(template=['live/demon_himiko_unlock.png'], roi=(755, 417, 287, 69), threshold=[.89])
    极挑战开启横幅 = JTemplateMatch(template=['live/demon_unlocked_banner.png'], roi=(470, 384, 373, 139), threshold=[.88])
    标题 = JTemplateMatch(template=['live/demon_map_title.png'], roi=(514, 0, 232, 75), threshold=[.82])
    挑战次数 = JOCR(roi=(534, 65, 225, 38), expected=[r'^今日挑战次数[:：]?\s*[0-2]\s*[/／]\s*2$'], threshold=.66)
    现世进度 = JOCR(roi=(1107, 683, 158, 37), expected=[r'^现世逢魔[:：\s]*[0-4]\s*[/／]\s*4$'], threshold=.56)
    探索 = JTemplateMatch(template=['live/demon_map_torii.png'], roi=(1088, 558, 157, 85), threshold=[.85])
    密信 = JOCR(roi=(290, 42, 700, 175), expected=['^逢魔密信$'], threshold=.85)
    题干 = JOCR(roi=(288, 143, 702, 154), expected=[r'^[\u4e00-\u9fff0-9《》「」，、·？?：:]{7,76}$'], threshold=.82)
    答案 = JOCR(roi=(282, 278, 704, 290), expected=[r'^[\u4e00-\u9fff0-9·、]{2,24}$'], threshold=.83)
    免费宝箱 = JOCR(roi=(285, 235, 720, 370), expected=['^(?:免费开启|开启免费宝箱)$'], threshold=.85)
    付费宝箱 = JOCR(roi=(285, 220, 720, 385), expected=[PAID_PRICE], threshold=.80)
    付费宝箱勾玉 = JTemplateMatch(template=['live/wallet_courtyard_jade.png'],
                                roi=(285, 220, 720, 385), threshold=[.90])
    取消事件 = JOCR(roi=(140, 350, 590, 325), expected=['^(?:取消|忽略|放弃|跳过|暂不回答|放弃答题|离开)$'], threshold=.85)
    遇怪 = JOCR(roi=(270, 67, 745, 206), expected=['^(?:遭遇妖怪|发现妖怪|遭遇战|妖怪出现)$'], threshold=.85)
    集结读秒 = JOCR(roi=(280, 24, 755, 250), expected=[r'(?:集结中|集结倒计时|自动开战|开战倒计时)'], threshold=.84)
    集结已满 = JOCR(roi=(282, 125, 716, 380), expected=[r'^(?:集结(?:人数|队伍)?已满|队伍人数已满|该集结已满)$'], threshold=.85)
    发现鬼王 = JOCR(roi=(295, 75, 685, 255), expected=['^(?:发现鬼王|发现首领)$'], threshold=.84)
    忽略 = JOCR(roi=(120, 350, 515, 295), expected=['^(?:忽略|放弃挑战)$'], threshold=.85)
    挑战 = JOCR(roi=(660, 345, 580, 330), expected=['^(?:挑战|参战|进入战斗)$'], threshold=.85)
    达摩奖励 = JOCR(roi=(62, 315, 1160, 365), expected=['^(?:领取达摩奖励|领取探索奖励)$'], threshold=.83)
    已领取 = JTemplateMatch(template=['live/demon_map_claimed.png'], roi=(1181, 197, 95, 71), threshold=[.86])
    普通 = JTemplateMatch(template=['live/demon_mode_boss.png'], roi=(982, 683, 89, 37), threshold=[.9])
    极 = JTemplateMatch(template=['live/demon_mode_extreme.png'], roi=(870, 680, 123, 40), threshold=[.9])
    模式标题 = JOCR(roi=(65, 4, 1130, 140), expected=['^(?:普通逢魔|极[·・]?逢魔|极[·・]?逢魔之时)$'], threshold=.84)
    集结列表 = JOCR(roi=(162, 152, 964, 422), expected=[
        r'^(?:(?:极[·・]?)?(?:土蜘蛛|胧车|荒骷髅|地震鲶|蜃气楼|鬼灵歌伎)|加入|集结|(?:集结人数[:：]?)?\s*\d{1,3}\s*[/／]\s*\d{1,3})$'], threshold=.84)
    集结 = JOCR(roi=(465, 299, 790, 379), expected=['^(?:首领集结|逢魔集结)$'], threshold=.84)
    队伍预设 = JOCR(roi=(25, 220, 1185, 458), expected=['^(?:阵容预设|队伍预设)$'], threshold=.84)
    首领 = JOCR(roi=(80, 4, 1100, 148), expected=['^(?:极[·・]?)?(?:土蜘蛛|胧车|荒骷髅|地震鲶|蜃气楼|鬼灵歌伎)$'], threshold=.84)
    返回 = corner_exit()

LOCATORS = EncounterUI.locators()
LEGACY = {}


def demon_hub_visible(tick):
    return bool(tick.match(EncounterUI.大厅标题) and tick.match(EncounterUI.彼世入口) and tick.match(EncounterUI.现世入口))


def demon_map_visible(tick):
    return bool(tick.match(EncounterUI.标题) and tick.match(EncounterUI.探索) and not tick.match(EncounterUI.极挑战开启横幅))


def paid_chest_visible(tick):
    ui = EncounterUI
    return bool(tick.match(ui.付费宝箱) or tick.match(ui.付费宝箱勾玉)
                and (tick.match(ui.免费宝箱) or tick.match(ui.取消事件)))


def boss_room_visible(tick):
    ui = EncounterUI
    return bool(tick.match(ui.首领) and not tick.match(ui.模式标题) and not tick.match(ui.集结列表)
                and (tick.match(ui.挑战) or tick.match(ui.集结读秒) or tick.match(ui.队伍预设)))


def gathering_list_visible(tick):
    ui = EncounterUI
    return bool(tick.match(ui.模式标题) and tick.match(ui.返回) and tick.match(ui.集结列表))
