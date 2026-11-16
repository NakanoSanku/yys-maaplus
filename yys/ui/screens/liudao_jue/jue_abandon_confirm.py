"""孔雀国·放弃试炼确认弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_abandon_confirm'
SCREEN_NAME = '孔雀国·放弃试炼确认弹窗'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueAbandonConfirmUI(UI):
    放弃弹窗 = JTemplateMatch(template=['六道椒图/放弃弹窗.png'], roi=(430, 223, 415, 166), threshold=[0.8])
    放弃前行确认 = JTemplateMatch(template=['六道椒图/放弃前行确认.png'], roi=(405, 299, 486, 231), threshold=[0.8])

LOCATORS = JueAbandonConfirmUI.locators()

LEGACY = {('六道觉', '放弃前行确认'): '放弃前行确认', ('六道觉', '放弃弹窗'): '放弃弹窗'}

CLICK_AREAS = {}

METADATA = {'放弃前行确认': {'region': [405, 299, 891, 530], 'template': './img/六道椒图/放弃前行确认.bmp', 'threshold': 0.8},
 '放弃弹窗': {'region': [430, 223, 845, 389], 'template': './img/六道椒图/放弃弹窗.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
