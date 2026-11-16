"""剧情跳过确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'story_skip_dialog'
SCREEN_NAME = '剧情跳过确认弹窗'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ()


class StorySkipDialogUI(UI):
    确认跳过 = JTemplateMatch(template=['活动/活动二/确认跳过.png'], roi=(644, 406, 248, 102), threshold=[0.8])

LOCATORS = StorySkipDialogUI.locators()

LEGACY = {('活动二', '确认跳过'): '确认跳过'}

CLICK_AREAS = {}

METADATA = {'确认跳过': {'region': [644, 406, 892, 508], 'template': './img/活动/活动二/确认跳过.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
