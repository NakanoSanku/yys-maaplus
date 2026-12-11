"""六道之门副本选择页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'six_paths_selection'
SCREEN_NAME = '六道之门副本选择页'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()

class SixPathsSelectionUI(UI):
    六道椒图入口 = JTemplateMatch(template=['六道椒图/六道椒图入口.png'], roi=(7, 606, 1229, 114), threshold=[0.8])
    六道副本进入 = JTemplateMatch(template=['六道椒图/六道副本进入.png'], roi=(330, 135, 202, 212), threshold=[0.8])
    孔雀国 = JTemplateMatch(template=['六道觉/孔雀国.png'], roi=(313, 140, 119, 174), threshold=[0.8])

LOCATORS = SixPathsSelectionUI.locators()

LEGACY = {('六道椒图', '六道副本进入'): '六道副本进入', ('六道椒图', '六道椒图入口'): '六道椒图入口', ('六道觉', '孔雀国'): '孔雀国'}

CLICK_AREAS = {'六道副本进入': (348, 166, 25, 111)}

# BEGIN SCREEN CUSTOMIZATIONS
FIXTURES = ('tests/fixtures/live/six_paths/expected.json',)

class ObservedSixPathsSelectionUI(SixPathsSelectionUI):
    六道标题 = JTemplateMatch(template=['live/six_paths_title.png'], roi=(86, 12, 154, 57), threshold=[0.88])
    月之海 = JTemplateMatch(template=['live/six_paths_moon_banner.png'], roi=(340, 117, 48, 178), threshold=[0.86])
    更替副本 = JTemplateMatch(template=['六道椒图/六道副本进入.png'], roi=(399, 210, 43, 85), threshold=[0.84])

LOCATORS = ObservedSixPathsSelectionUI.locators()
