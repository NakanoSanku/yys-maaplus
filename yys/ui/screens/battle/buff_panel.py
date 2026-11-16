"""战斗加成面板。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'buff_panel'
SCREEN_NAME = '战斗加成面板'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class BuffPanelUI(UI):
    觉醒加成 = JTemplateMatch(template=['副本/加成管理/觉醒加成.png'], roi=(336, 102, 600, 451), threshold=[0.9])
    御魂加成 = JTemplateMatch(template=['副本/加成管理/御魂加成.png'], roi=(336, 102, 600, 451), threshold=[0.9])
    金币一百 = JTemplateMatch(template=['副本/加成管理/金币一百.png'], roi=(336, 102, 600, 451), threshold=[0.9])
    金币五十 = JTemplateMatch(template=['副本/加成管理/金币五十.png'], roi=(336, 102, 600, 451), threshold=[0.9])
    经验一百 = JTemplateMatch(template=['副本/加成管理/经验一百.png'], roi=(336, 102, 600, 451), threshold=[0.9])
    经验五十 = JTemplateMatch(template=['副本/加成管理/经验五十.png'], roi=(336, 102, 600, 451), threshold=[0.9])
    封魔加成 = JTemplateMatch(template=['副本/加成管理/封魔加成.png'], roi=(336, 102, 600, 451), threshold=[0.8])

LOCATORS = BuffPanelUI.locators()

LEGACY = {('加成管理', '封魔加成'): '封魔加成',
 ('加成管理', '御魂加成'): '御魂加成',
 ('加成管理', '经验一百'): '经验一百',
 ('加成管理', '经验五十'): '经验五十',
 ('加成管理', '觉醒加成'): '觉醒加成',
 ('加成管理', '金币一百'): '金币一百',
 ('加成管理', '金币五十'): '金币五十'}

CLICK_AREAS = {}

METADATA = {'封魔加成': {'disableGesture': True,
          'region': [336, 102, 936, 553],
          'silent': True,
          'template': './img/副本/加成管理/封魔加成.bmp',
          'threshold': 0.8},
 '御魂加成': {'region': [336, 102, 936, 553], 'template': './img/副本/加成管理/御魂加成.bmp', 'threshold': 0.9},
 '经验一百': {'region': [336, 102, 936, 553], 'template': './img/副本/加成管理/经验一百.bmp', 'threshold': 0.9},
 '经验五十': {'region': [336, 102, 936, 553], 'template': './img/副本/加成管理/经验五十.bmp', 'threshold': 0.9},
 '觉醒加成': {'region': [336, 102, 936, 553], 'template': './img/副本/加成管理/觉醒加成.bmp', 'threshold': 0.9},
 '金币一百': {'region': [336, 102, 936, 553], 'template': './img/副本/加成管理/金币一百.bmp', 'threshold': 0.9},
 '金币五十': {'region': [336, 102, 936, 553], 'template': './img/副本/加成管理/金币五十.bmp', 'threshold': 0.9}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# src/tasks/加成管理.js getEnhancementRows/isEnhancementActive/isEnhancementClosed
ROWS = ((118, 189, (768, 134, 123, 36)), (189, 259, (768, 202, 123, 31)),
        (259, 326, (768, 269, 123, 33)), (327, 394, (768, 337, 123, 30)),
        (395, 474, (768, 404, 123, 29)), (475, 523, (766, 471, 124, 24)))
ON = {'first': '#DE8600', 'points': [[3,0,'#E18800'],[8,1,'#E49100'],[11,-1,'#E49C00'],
      [3,0,'#E18800'],[12,1,'#E49900'],[1,0,'#E08700'],[0,1,'#DE8600'],[6,-1,'#E39200']], 'tolerance': 6}
OFF = {'first': '#AF0D28', 'points': [[1,4,'#AF0C2C'],[2,1,'#AF0D28'],[6,1,'#B20A2C'],
       [5,1,'#B20A2D'],[3,0,'#B10C29'],[0,3,'#AF0D28'],[76,2,'#D0220D'],[78,2,'#CF220D']], 'tolerance': 6}
BuffRowsUI = type('BuffRowsUI', (UI,), {
    f'{state}_{index}': JCustomRecognition(roi=area, custom_recognition='LegacyMultiColor', custom_recognition_param=params)
    for index, (_, _, area) in enumerate(ROWS) for state, params in (('ON', ON), ('OFF', OFF))})

CLOSE = (935, 260, 96, 228)
LOCATORS.update({f'row_{k}':v for k,v in BuffRowsUI.locators().items()})
