"""六道之门「更替」浮层上的副本图标。"""
from maa.pipeline import JTemplateMatch
from maaplus import UI

SCREEN_ID = 'six_paths_picker'
SCREEN_NAME = '六道之门更替副本'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ('tests/fixtures/live/six_paths/expected.json',)


class SixPathsPickerUI(UI):
    更替标题 = JTemplateMatch(template=['live/six_paths_picker_title.png'], roi=(563, 248, 126, 203), threshold=[0.83])
    月之海图标 = JTemplateMatch(template=['live/six_paths_moon_icon.png'], roi=(580, 129, 99, 100), threshold=[0.87])
    孔雀国图标 = JTemplateMatch(template=['live/six_paths_peacock_icon.png'], roi=(412, 224, 104, 102), threshold=[0.87])


LOCATORS = SixPathsPickerUI.locators()
LEGACY = CLICK_AREAS = METADATA = SETTLEMENTS = DATA = {}
