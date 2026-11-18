"""功勋商店商品列表。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'merit_shop'
SCREEN_NAME = '功勋商店商品列表'
SCENARIO = 'shop'
SCENARIO_NAME = '商店'
FIXTURES = ()


class MeritShopUI(UI):
    功勋_功勋礼包 = JCustomRecognition(roi=(276, 124, 652, 494), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/功勋_功勋礼包.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.4})
    功勋_奉为达摩 = JCustomRecognition(roi=(276, 124, 652, 494), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/功勋_奉为达摩.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.4})
    功勋_经验手札 = JCustomRecognition(roi=(276, 124, 652, 494), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/功勋_经验手札.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.4})
    功勋_神秘的符咒 = JCustomRecognition(roi=(282, 159, 642, 452), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/功勋_神秘的符咒.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.4})
    功勋_随机六星 = JCustomRecognition(roi=(276, 124, 652, 494), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/功勋_随机六星.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.4})
    功勋_碎片礼包 = JCustomRecognition(roi=(276, 124, 652, 494), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/功勋_碎片礼包.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.4})
    功勋_皮肤券 = JCustomRecognition(roi=(276, 124, 652, 494), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['一键每日/每周商店/功勋_皮肤券.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.4})
    功勋商店退出 = JTemplateMatch(template=['一键每日/每周商店/功勋商店退出.png'], roi=(997, 100, 109, 99), threshold=[0.8])

LOCATORS = MeritShopUI.locators()

LEGACY = {('每周商店', '功勋_功勋礼包'): '功勋_功勋礼包',
 ('每周商店', '功勋_奉为达摩'): '功勋_奉为达摩',
 ('每周商店', '功勋_皮肤券'): '功勋_皮肤券',
 ('每周商店', '功勋_碎片礼包'): '功勋_碎片礼包',
 ('每周商店', '功勋_神秘的符咒'): '功勋_神秘的符咒',
 ('每周商店', '功勋_经验手札'): '功勋_经验手札',
 ('每周商店', '功勋_随机六星'): '功勋_随机六星',
 ('每周商店', '功勋商店退出'): '功勋商店退出'}

CLICK_AREAS = {}

METADATA = {'功勋_功勋礼包': {'colorMatchRatio': 0.4,
             'colorSampleCount': 9,
             'colorThreshold': 20,
             'disableGesture': True,
             'isColor': True,
             'region': [276, 124, 928, 618],
             'template': './img/一键每日/每周商店/功勋_功勋礼包.bmp',
             'threshold': 0.8},
 '功勋_奉为达摩': {'colorMatchRatio': 0.4,
             'colorSampleCount': 9,
             'colorThreshold': 20,
             'disableGesture': True,
             'isColor': True,
             'region': [276, 124, 928, 618],
             'template': './img/一键每日/每周商店/功勋_奉为达摩.bmp',
             'threshold': 0.8},
 '功勋_皮肤券': {'colorMatchRatio': 0.4,
            'colorSampleCount': 9,
            'colorThreshold': 20,
            'disableGesture': True,
            'isColor': True,
            'region': [276, 124, 928, 618],
            'template': './img/一键每日/每周商店/功勋_皮肤券.bmp',
            'threshold': 0.8},
 '功勋_碎片礼包': {'colorMatchRatio': 0.4,
             'colorSampleCount': 9,
             'colorThreshold': 20,
             'disableGesture': True,
             'isColor': True,
             'region': [276, 124, 928, 618],
             'template': './img/一键每日/每周商店/功勋_碎片礼包.bmp',
             'threshold': 0.8},
 '功勋_神秘的符咒': {'colorMatchRatio': 0.4,
              'colorSampleCount': 9,
              'colorThreshold': 20,
              'disableGesture': True,
              'isColor': True,
              'region': [282, 159, 924, 611],
              'template': './img/一键每日/每周商店/功勋_神秘的符咒.bmp',
              'threshold': 0.8},
 '功勋_经验手札': {'colorMatchRatio': 0.4,
             'colorSampleCount': 9,
             'colorThreshold': 20,
             'disableGesture': True,
             'isColor': True,
             'region': [276, 124, 928, 618],
             'template': './img/一键每日/每周商店/功勋_经验手札.bmp',
             'threshold': 0.8},
 '功勋_随机六星': {'colorMatchRatio': 0.4,
             'colorSampleCount': 9,
             'colorThreshold': 20,
             'disableGesture': True,
             'isColor': True,
             'region': [276, 124, 928, 618],
             'template': './img/一键每日/每周商店/功勋_随机六星.bmp',
             'threshold': 0.8},
 '功勋商店退出': {'region': [997, 100, 1106, 199], 'template': './img/一键每日/每周商店/功勋商店退出.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('每周商店', '功勋商店滑动区域'): [277, 150, 924, 388]}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/merit_shop/expected.json',)


def shelf_title(template):
    return JCustomRecognition(
        roi=(490, 43, 250, 45), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['一键每日/每周商店/' + template], 'thresholds': [0.94],
                                  'samples': 32, 'tolerance': 10, 'ratio': 0.9},
    )


class MeritShelfUI(UI):
    货架标题 = shelf_title('功勋货架标题.png')
    弹窗后货架标题 = shelf_title('功勋浮层背景标题.png')
    购买标题 = JOCR(roi=(485, 112, 310, 73), expected=['.+'])
    商品名称 = JOCR(roi=(277, 132, 651, 482), expected=['.+'])
    余额 = JOCR(roi=(941, 5, 116, 45), expected=[r'^[0-9]+$'])
    付款总价 = JOCR(roi=(642, 498, 74, 106), expected=[r'^[0-9]+$'])


LOCATORS.update(MeritShelfUI.locators())
