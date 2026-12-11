"""功勋商店商品列表。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'merit_shop'
SCREEN_NAME = '功勋商店商品列表'
SCENARIO = 'shop'
SCENARIO_NAME = '商店'
FIXTURES = ()

class MeritShopUI(UI):
    顶栏功勋图标 = JTemplateMatch(template=['live/wallet_merit_shop_merit.png'], roi=(894, 12, 36, 34), threshold=[0.87])
    顶栏功勋数值 = JOCR(roi=(946, 8, 98, 40), only_rec=True, expected=[r'[0-9]'], threshold=0.72)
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
