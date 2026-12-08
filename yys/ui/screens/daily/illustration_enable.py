"""插画启用确认弹窗。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'illustration_enable'
SCREEN_NAME = '插画启用确认弹窗'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()

class IllustrationEnableUI(UI):
    确定启用 = JTemplateMatch(template=['公用/通用确定按钮.png'], roi=(632, 110, 255, 574), threshold=[0.8])

LOCATORS = IllustrationEnableUI.locators()

LEGACY = {('领取邮箱', '确定启用'): '确定启用'}

# BEGIN SCREEN CUSTOMIZATIONS

# The legacy confirm template is shared with other game dialogs.
class IllustrationEnableUI(IllustrationEnableUI):
    启用插画提示 = JOCR(roi=(328, 152, 624, 267),
                   expected=[r'^(?:(?:是否|确认|确定)\s*)?启用\s*(?:新\s*)?插画[？?]?$'])

LOCATORS = IllustrationEnableUI.locators()
