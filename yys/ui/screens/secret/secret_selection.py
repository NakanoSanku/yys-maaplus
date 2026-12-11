"""秘闻副本选择页。"""
from dataclasses import asdict

from maa.pipeline import JOCR, JAnd, JCustomRecognition, JTemplateMatch
from maaplus import UI

from ....dungeon_choices import SECRET_DUNGEONS

SCREEN_ID = 'secret_selection'
SCREEN_NAME = '秘闻副本选择页'
SCENARIO = 'secret'
SCENARIO_NAME = '秘闻副本'
FIXTURES = ('tests/fixtures/live/secret_selection/expected.json',)

class SecretSelectionUI(UI):
    每周挑战开启 = JTemplateMatch(template=['live/wave5_secret_weekly_opening_title.png'],
                           roi=(299, 75, 684, 148), threshold=[.86])
    返回 = JTemplateMatch(template=['live/wave5_secret_select_back.png'],
                        roi=(10, 9, 82, 76), threshold=[.9])
    # Normalized template scores remain high when the weekly banner dims the
    # list. The active button also has to match the original colors.
    选择秘闻 = JCustomRecognition(
        roi=(1101, 570, 165, 139), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['副本/秘闻副本/进入秘闻.png'],
                                  'thresholds': [.8], 'tolerance': 38, 'samples': 25, 'ratio': .55},
    )
    进入秘闻 = 选择秘闻

LOCATORS = SecretSelectionUI.locators()

LEGACY = {('秘闻副本', '进入秘闻'): '进入秘闻', ('秘闻副本', '选择秘闻'): '选择秘闻'}

CLICK_AREAS = {'选择秘闻': (176, 166, 260, 71)}

# BEGIN SCREEN CUSTOMIZATIONS

class SecretSelectionUI(SecretSelectionUI):
    百战卡片 = JOCR(roi=(850, 97, 356, 188), expected=['^(?:本期|秘闻)?百战(?:挑战)?$'], threshold=0.77)
    副本名称 = JAnd(all_of=[
        {'recognition': {'type': 'Custom', 'param': asdict(SecretSelectionUI.进入秘闻)}},
        {'recognition': {'type': 'OCR', 'param': asdict(JOCR(
            roi=(283, 139, 524, 485), expected=[f'^(?:{"|".join(SECRET_DUNGEONS)}|溯间鲤踪)$'],
            threshold=.65))}},
    ], box_index=1)
    选中副本右上角 = JTemplateMatch(template=['副本/秘闻副本/选中副本右上角.png'],
                             roi=(426, 133, 397, 491), threshold=[0.90])
    竞速卡片 = JTemplateMatch(template=['副本/秘闻副本/竞速目录标记.png'], roi=(1070, 121, 116, 106), threshold=[0.86])

LOCATORS.update(SecretSelectionUI.locators())
