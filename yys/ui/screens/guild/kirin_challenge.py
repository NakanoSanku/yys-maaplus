"""阴阳寮狩猎战的麒麟地图与挑战页。"""
from maa.pipeline import JOCR
from maaplus import UI
from ..common.courtyard_return import corner_exit

SCREEN_ID = 'kirin_challenge'
SCREEN_NAME = '鬼王麒麟狩猎战'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ('tests/fixtures/live/kirin_challenge/expected.json',)

class KirinUI(UI):
    鬼王专属题头 = JOCR(roi=(35, 7, 1175, 250), expected=['^(?:鬼王麒麟|鬼王[·・]?[火风水雷]麒麟|阴阳寮狩猎战|麒麟狩猎战)$'], threshold=.87)
    狩猎战标题 = JOCR(roi=(85, 0, 1000, 125), expected=['^(?:狩猎战|狩猎战地图)$'], threshold=0.83)
    狩猎血条 = JOCR(roi=(529, 32, 290, 39), expected=[r'^剩余生命值\s*[:：]\s*[\d,.万亿%]+$'],
                  threshold=.76, only_rec=True)
    麒麟入口 = JOCR(roi=(145, 150, 1110, 535), expected=['^(?:鬼王麒麟|[火风水雷]麒麟)$'], threshold=0.83)
    首领标题 = JOCR(roi=(50, 30, 1170, 242), expected=['^(?:鬼王[·・]?)?[火风水雷]麒麟$'], threshold=0.84)
    首领竖牌 = JOCR(roi=(343, 198, 53, 122), expected=['^[火风水雷]麒麟$'], threshold=.76)
    挑战 = JOCR(roi=(724, 425, 540, 262), expected=['^(?:挑战|发起挑战|狩猎)$'], threshold=0.85)
    阵容预设 = JOCR(roi=(48, 257, 1160, 420), expected=['^(?:阵容预设|队伍预设)$'], threshold=0.84)
    狩猎队伍预设 = JOCR(roi=(910, 676, 120, 43), expected=['^(?:阵容预设|队伍预设)$'], threshold=.80)
    返回 = corner_exit()
    友方 = JOCR(roi=(55, 414, 1150, 187), threshold=0.81)
    敌方 = JOCR(roi=(130, 96, 1050, 275), expected=['^(?:小麒麟|[火风水雷]麒麟|土蜘蛛|胧车|荒骷髅|地震鲶|蜃气楼|鬼灵歌伎)$'], threshold=0.81)

LOCATORS = KirinUI.locators()
LEGACY = {}


def challenge_open(tick):
    return bool(
        (tick.match(KirinUI.狩猎血条) and tick.match(KirinUI.狩猎战标题) and tick.match(KirinUI.首领竖牌))
        or (tick.match(KirinUI.鬼王专属题头) and tick.match(KirinUI.首领标题) and tick.match(KirinUI.挑战))
    )
