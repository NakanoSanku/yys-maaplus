"""探索章节入口页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'explore_chapter'
SCREEN_NAME = '探索章节入口页'
SCENARIO = 'exploration'
SCENARIO_NAME = '探索'
FIXTURES = ('tests/fixtures/live/chapter_entry/expected.json',)


class ExploreChapterUI(UI):
    探索章节展开 = JTemplateMatch(template=['探索/探索章节展开.png'], roi=(1206, 98, 69, 61), threshold=[0.85])
    探索按钮 = JTemplateMatch(template=['探索/探索按钮.png'], roi=(819, 397, 441, 318), threshold=[0.8])

LOCATORS = ExploreChapterUI.locators()

LEGACY = {('探索', '探索按钮'): '探索按钮', ('探索', '探索章节展开'): '探索章节展开'}

CLICK_AREAS = {}

METADATA = {'探索按钮': {'region': [819, 397, 1260, 715], 'template': './img/探索/探索按钮.bmp', 'threshold': 0.8},
 '探索章节展开': {'disableGesture': True,
            'region': [1206, 98, 1275, 159],
            'template': './img/探索/探索章节展开.bmp',
            'threshold': 0.85}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

from ....dungeon_choices import CHAPTER_TITLE_PATTERN


def selected_difficulty_tab(y):
    # Both rows use the same red brush stroke. Sample around the characters.
    return JCustomRecognition(roi=(21, y - 3, 125, 10), custom_recognition='LegacyMultiColor',
                              custom_recognition_param={
                                  'first': '#A14020',
                                  'points': [(6, 0, '#9F4020'), (44, 0, '#9A351D'), (115, 0, '#832617')],
                                  'tolerance': 12,
                              })


class ExploreChapterUI(ExploreChapterUI):
    章节标题 = JOCR(roi=(150, 10, 173, 43), threshold=0.5, only_rec=True, expected=[CHAPTER_TITLE_PATTERN])
    普通页签 = JOCR(roi=(70, 226, 63, 36), threshold=0.4, only_rec=True, expected=['^普通$'])
    困难页签 = JOCR(roi=(70, 314, 63, 36), threshold=0.4, only_rec=True, expected=['^困难$'])
    普通已选中 = selected_difficulty_tab(239)
    困难已选中 = selected_difficulty_tab(327)


LOCATORS = ExploreChapterUI.locators()
