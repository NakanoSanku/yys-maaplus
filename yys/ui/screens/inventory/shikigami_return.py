"""The shikigami return panel and its eligibility indicators."""

from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI
from .soul_inventory import live_template

SCREEN_ID = 'shikigami_return'
SCREEN_NAME = '神龛返魂'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ('tests/fixtures/live/shikigami_return/expected.json',)


class ShrineReturnUI(UI):
    神龛标题 = JTemplateMatch(template=['live/shikigami_return_title.png'], roi=(157, 18, 98, 53), threshold=[.90])
    返魂已选 = JTemplateMatch(template=['live/shikigami_return_tab.png'], roi=(1148, 365, 112, 116), threshold=[.89])
    R筛选已选 = JTemplateMatch(template=['live/shikigami_return_filter_r.png'], roi=(40, 621, 58, 66), threshold=[.89])
    已选张数 = JOCR(roi=(1032, 110, 103, 34), expected=[r'^已选[0-9]{1,3}张$'], threshold=.72, only_rec=True)
    锁定图标 = JTemplateMatch(template=['live/shikigami_return_locked.png'], roi=(151, 482, 1071, 33),
                             threshold=[.80], order_by='Horizontal')
    一级标识 = JTemplateMatch(template=['live/shikigami_return_level_one.png'], roi=(114, 483, 1117, 39),
                             threshold=[.90], order_by='Horizontal')
    式神录UR = live_template('roster_ur', (95, 125, 56, 48))
    式神录SP = live_template('roster_sp', (148, 125, 63, 48))
    式神录SSR = live_template('roster_ssr', (203, 125, 68, 48))
    庭院召唤灯笼 = live_template('enter_summon', (1025, 156, 102, 113))
    召唤标题 = live_template('summon_title', (148, 3, 105, 57))
    召唤页神龛 = live_template('enter_shrine', (1219, 233, 58, 92))
    召唤页返回 = live_template('summon_back', (12, 0, 80, 69))
    神龛返回 = live_template('shrine_back', (12, 4, 82, 76))
    神龛返魂标签 = live_template('return_side_tab', (1170, 371, 75, 101))
    全部筛选 = live_template('shrine_all', (18, 612, 99, 86))
    当前稀有度 = JOCR(roi=(20, 612, 91, 86), threshold=.78,
                   expected=['^(?:全部|N|R|SR|SSR|SP|UR)$'])
    稀有度R选项 = live_template('shrine_filter_r', (14, 378, 101, 100))
    稀有度UR选项 = live_template('shrine_filter_ur', (232, 599, 113, 102))
    展开 = live_template('shrine_expand', (14, 532, 82, 82))
    展开已选 = live_template('shrine_expanded', (14, 532, 82, 82))
    预览一级 = live_template('shrine_preview_level', (570, 153, 55, 50))
    取消预览 = live_template('shrine_cancel', (402, 404, 150, 79))


LOCATORS = ShrineReturnUI.locators()
LEGACY = {}
