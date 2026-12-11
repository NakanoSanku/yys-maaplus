"""探索章节地图。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ...shared_locators import (
    EXPLORATION_CHAPTER_MARKER,
    EXPLORATION_MAP_CHEST,
)

SCREEN_ID = 'explore_map'
SCREEN_NAME = '探索章节地图'
SCENARIO = 'exploration'
SCENARIO_NAME = '探索'
FIXTURES = ('tests/fixtures/live/exploration_map/expected.json',)

class ExploreMapUI(UI):
    局内宝箱 = EXPLORATION_MAP_CHEST
    式神录 = JTemplateMatch(template=['公用/式神录.png'], roi=(744, 600, 136, 112), threshold=[0.8])
    小怪 = JTemplateMatch(template=['探索/小怪.png'], roi=(1, 188, 1270, 438), threshold=[0.8])
    大怪 = JTemplateMatch(template=['探索/大怪.png'], roi=(1, 188, 1270, 438), threshold=[0.8])
    阵容未上锁 = JTemplateMatch(template=['探索/阵容未上锁.png'], roi=(869, 630, 78, 69), threshold=[0.8])
    探索阵容上锁 = JTemplateMatch(template=['探索/探索阵容上锁.png'], roi=(869, 630, 78, 69), threshold=[0.8])
    探索界面 = EXPLORATION_CHAPTER_MARKER

LOCATORS = ExploreMapUI.locators()

LEGACY = {('探索', '大怪'): '大怪',
 ('探索', '小怪'): '小怪',
 ('探索', '局内宝箱'): '局内宝箱',
 ('探索', '式神录'): '式神录',
 ('探索', '探索界面'): '探索界面',
 ('探索', '探索阵容上锁'): '探索阵容上锁',
 ('探索', '阵容未上锁'): '阵容未上锁'}

# BEGIN SCREEN CUSTOMIZATIONS

class ExploreMapUI(ExploreMapUI):
    悬赏目标 = JOCR(roi=(0, 165, 1280, 449), expected=['^(?:悬赏目标|悬赏妖怪)$'], threshold=0.8)
    经验UP = JTemplateMatch(template=['live/exploration_exp_up.png'], roi=(0, 245, 1280, 380), threshold=[0.86])
    掉落UP = JTemplateMatch(template=['live/exploration_drop_up.png'], roi=(0, 245, 1280, 380), threshold=[0.86])
    # The coin rim, centre hole and yellow UP lettering must travel together on the chapter map.
    # Reference: https://github.com/nearaura/OnmyojiAutoScript/blob/dev/tasks/Exploration/highlight/highlight_up_coin.png
    金币UP = JCustomRecognition(roi=(0, 245, 1280, 380), custom_recognition='ScaledMultiColor',
        custom_recognition_param={
            'reference_width': 74, 'widths': [32, 36, 40, 44, 48, 54, 60, 66, 74], 'anchor': [15, 29],
            'first': '#deca71', 'tolerance': 26,
            'points': [[30, 8, '#6c441a'], [20, 8, '#bcb476'], [-2, 19, '#a16f34'],
                       [6, -17, '#e1de88'], [45, 1, '#e6e4a0'], [32, 35, '#fbda2c'],
                       [44, 32, '#f8e122'], [50, 23, '#f2a11d'], [39, 23, '#b08619'],
                       [10, 33, '#885c35']],
        })
    队伍预设 = JTemplateMatch(
        template=['阵容预设/个突寮突预设.png'], roi=(690, 625, 78, 71), threshold=[0.90]
    )

LOCATORS = ExploreMapUI.locators()
