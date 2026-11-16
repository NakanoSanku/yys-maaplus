"""吉闻祝福输入弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'blessing_dialog'
SCREEN_NAME = '吉闻祝福输入弹窗'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()


class BlessingDialogUI(UI):
    祝福按钮 = JCustomRecognition(roi=(516, 405, 269, 115), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#402b22', 'points': [[3, 0, '#422c23'], [95, 16, '#87673d'], [98, 13, '#9f7844'], [69, 0, '#f3b25e'], [11, 24, '#d9bc95'], [85, 23, '#f3b25e'], [95, 0, '#f3b25e'], [5, 2, '#452d24'], [5, 22, '#796649']], 'tolerance': 15})

LOCATORS = BlessingDialogUI.locators()

LEGACY = {('一键每日', '祝福按钮'): '祝福按钮'}

CLICK_AREAS = {}

METADATA = {'祝福按钮': {'colorS': [[3, 0, '#422c23'],
                     [95, 16, '#87673d'],
                     [98, 13, '#9f7844'],
                     [69, 0, '#f3b25e'],
                     [11, 24, '#d9bc95'],
                     [85, 23, '#f3b25e'],
                     [95, 0, '#f3b25e'],
                     [5, 2, '#452d24'],
                     [5, 22, '#796649']],
          'firstColor': '#402b22',
          'region': [516, 405, 785, 520],
          'template': '祝福按钮',
          'threshold': 15}}

SETTLEMENTS = {}

DATA = {('一键每日', '吉闻祝福编辑保存区域'): [772, 443, 853, 507], ('一键每日', '吉闻祝福输入框区域'): [444, 316, 835, 405]}

# BEGIN SCREEN CUSTOMIZATIONS
