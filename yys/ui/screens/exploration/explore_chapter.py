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
