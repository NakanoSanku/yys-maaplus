"""月之海·试炼开启确认。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'liudao_start_confirm'
SCREEN_NAME = '月之海·试炼开启确认'
SCENARIO = 'liudao'
SCENARIO_NAME = '六道之门·月之海'
FIXTURES = ()


class LiudaoStartConfirmUI(UI):
    椒图确定一 = JTemplateMatch(template=['六道椒图/椒图确定一.png'], roi=(1085, 544, 189, 171), threshold=[0.8])

LOCATORS = LiudaoStartConfirmUI.locators()

LEGACY = {('六道椒图', '椒图确定一'): '椒图确定一'}

CLICK_AREAS = {}

METADATA = {'椒图确定一': {'region': [1085, 544, 1274, 715], 'template': './img/六道椒图/椒图确定一.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
