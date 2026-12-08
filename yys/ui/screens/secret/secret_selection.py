"""秘闻副本选择页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'secret_selection'
SCREEN_NAME = '秘闻副本选择页'
SCENARIO = 'secret'
SCENARIO_NAME = '秘闻副本'
FIXTURES = ()

class SecretSelectionUI(UI):
    选择秘闻 = JTemplateMatch(template=['副本/秘闻副本/进入秘闻.png'], roi=(1101, 570, 165, 139), threshold=[0.8])
    进入秘闻 = JTemplateMatch(template=['副本/秘闻副本/进入秘闻.png'], roi=(1101, 570, 165, 139), threshold=[0.8])

LOCATORS = SecretSelectionUI.locators()

LEGACY = {('秘闻副本', '进入秘闻'): '进入秘闻', ('秘闻副本', '选择秘闻'): '选择秘闻'}

CLICK_AREAS = {'选择秘闻': (176, 166, 260, 71)}

# BEGIN SCREEN CUSTOMIZATIONS

class SecretSelectionUI(SecretSelectionUI):
    副本名称 = JOCR(roi=(283, 139, 524, 485), expected=[r'^[一-龥]{3,8}$'], threshold=0.32)
    选中副本右上角 = JTemplateMatch(template=['副本/秘闻副本/选中副本右上角.png'],
                             roi=(426, 133, 397, 491), threshold=[0.90])
    竞速卡片 = JTemplateMatch(template=['副本/秘闻副本/竞速目录标记.png'], roi=(1070, 121, 116, 106), threshold=[0.86])

LOCATORS.update(SecretSelectionUI.locators())
