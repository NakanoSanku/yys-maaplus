"""商店商品购买弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'shop_purchase_dialog'
SCREEN_NAME = '商店商品购买弹窗'
SCENARIO = 'shop'
SCENARIO_NAME = '商店'
FIXTURES = ()


class ShopPurchaseDialogUI(UI):
    商品标题 = JOCR(roi=(480, 150, 320, 85), expected=['.+'])
    购买数量 = JOCR(roi=(552, 380, 96, 160), expected=['^[1-9][0-9]*$'])
    全买 = JTemplateMatch(template=['一键每日/每周商店/全买.png'], roi=(137, 81, 876, 538), threshold=[0.8])
    金币购买 = JTemplateMatch(template=['一键每日/每周商店/金币购买.png'], roi=(434, 356, 439, 284), threshold=[0.8])
    功勋购买 = JTemplateMatch(template=['一键每日/每周商店/功勋购买.png'], roi=(466, 459, 341, 201), threshold=[0.8])
    勋章购买 = JTemplateMatch(template=['一键每日/每周商店/勋章购买.png'], roi=(434, 356, 439, 284), threshold=[0.8])
    友情点购买 = JTemplateMatch(template=['一键每日/每周商店/友情点购买.png'], roi=(434, 356, 439, 284), threshold=[0.8])

LOCATORS = ShopPurchaseDialogUI.locators()

LEGACY = {('每周商店', '全买'): '全买',
 ('每周商店', '功勋购买'): '功勋购买',
 ('每周商店', '勋章购买'): '勋章购买',
 ('每周商店', '友情点购买'): '友情点购买',
 ('每周商店', '金币购买'): '金币购买'}

CLICK_AREAS = {}

METADATA = {'全买': {'disableGesture': True,
        'region': [137, 81, 1013, 619],
        'template': './img/一键每日/每周商店/全买.bmp',
        'threshold': 0.8},
 '功勋购买': {'disableGesture': True,
          'region': [466, 459, 807, 660],
          'template': './img/一键每日/每周商店/功勋购买.bmp',
          'threshold': 0.8},
 '勋章购买': {'disableGesture': True,
          'region': [434, 356, 873, 640],
          'template': './img/一键每日/每周商店/勋章购买.bmp',
          'threshold': 0.8},
 '友情点购买': {'disableGesture': True,
           'region': [434, 356, 873, 640],
           'template': './img/一键每日/每周商店/友情点购买.bmp',
           'threshold': 0.8},
 '金币购买': {'disableGesture': True,
          'region': [434, 356, 873, 640],
          'template': './img/一键每日/每周商店/金币购买.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('每周商店', '购买弹窗关闭区域'): [1046, 126, 1149, 256]}

# BEGIN SCREEN CUSTOMIZATIONS

class ShopPurchaseDialogUI(ShopPurchaseDialogUI):
    # All currencies share the right-hand max-count button in the centered quantity row.
    全买 = JTemplateMatch(template=['一键每日/每周商店/全买.png'], roi=(700, 340, 190, 234), threshold=[0.8])


LOCATORS = ShopPurchaseDialogUI.locators()
