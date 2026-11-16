"""孔雀国·技能奖励选择。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'jue_reward'
SCREEN_NAME = '孔雀国·技能奖励选择'
SCENARIO = 'liudao_jue'
SCENARIO_NAME = '六道之门·孔雀国'
FIXTURES = ()


class JueRewardUI(UI):
    舞技强化 = JTemplateMatch(template=['六道觉/舞技强化.png'], roi=(981, 243, 207, 114), threshold=[0.8])
    魅力强化 = JTemplateMatch(template=['六道觉/魅力强化.png'], roi=(753, 304, 153, 82), threshold=[0.8])
    力量强化 = JTemplateMatch(template=['六道觉/力量强化.png'], roi=(205, 308, 162, 76), threshold=[0.8])
    选择技能按钮 = JTemplateMatch(template=['六道觉/选择.png'], roi=(188, 461, 926, 130), threshold=[0.8])
    怪力技能 = JTemplateMatch(template=['六道觉/怪力技能.png'], roi=(874, 264, 143, 67), threshold=[0.8])
    六道轰雷一 = JTemplateMatch(template=['六道觉/六道轰雷.png'], roi=(148, 273, 130, 48), threshold=[0.8])
    六道轰雷二 = JTemplateMatch(template=['六道觉/六道轰雷.png'], roi=(416, 273, 140, 51), threshold=[0.8])
    六道轰雷三 = JTemplateMatch(template=['六道觉/六道轰雷.png'], roi=(697, 273, 129, 49), threshold=[0.8])

LOCATORS = JueRewardUI.locators()

LEGACY = {('六道觉', '六道轰雷一'): '六道轰雷一',
 ('六道觉', '六道轰雷三'): '六道轰雷三',
 ('六道觉', '六道轰雷二'): '六道轰雷二',
 ('六道觉', '力量强化'): '力量强化',
 ('六道觉', '怪力技能'): '怪力技能',
 ('六道觉', '舞技强化'): '舞技强化',
 ('六道觉', '选择技能按钮'): '选择技能按钮',
 ('六道觉', '魅力强化'): '魅力强化'}

CLICK_AREAS = {'六道轰雷一': (163, 554, 112, 39),
 '六道轰雷三': (712, 553, 110, 40),
 '六道轰雷二': (441, 554, 105, 39),
 '力量强化': (242, 502, 97, 32),
 '怪力技能': (270, 555, 109, 34),
 '舞技强化': (1032, 552, 117, 40),
 '魅力强化': (777, 501, 95, 35)}

METADATA = {'六道轰雷一': {'clickRegion': [163, 554, 275, 593],
           'region': [148, 273, 278, 321],
           'template': './img/六道觉/六道轰雷.bmp',
           'threshold': 0.8},
 '六道轰雷三': {'clickRegion': [712, 553, 822, 593],
           'region': [697, 273, 826, 322],
           'template': './img/六道觉/六道轰雷.bmp',
           'threshold': 0.8},
 '六道轰雷二': {'clickRegion': [441, 554, 546, 593],
           'region': [416, 273, 556, 324],
           'template': './img/六道觉/六道轰雷.bmp',
           'threshold': 0.8},
 '力量强化': {'clickRegion': [242, 502, 339, 534],
          'region': [205, 308, 367, 384],
          'template': './img/六道觉/力量强化.bmp',
          'threshold': 0.8},
 '怪力技能': {'clickRegion': [270, 555, 379, 589],
          'region': [874, 264, 1017, 331],
          'template': './img/六道觉/怪力技能.bmp',
          'threshold': 0.8},
 '舞技强化': {'clickRegion': [1032, 552, 1149, 592],
          'region': [981, 243, 1188, 357],
          'template': './img/六道觉/舞技强化.bmp',
          'threshold': 0.8},
 '选择技能按钮': {'region': [188, 461, 1114, 591], 'template': './img/六道觉/选择.bmp', 'threshold': 0.8},
 '魅力强化': {'clickRegion': [777, 501, 872, 536],
          'region': [753, 304, 906, 386],
          'template': './img/六道觉/魅力强化.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
