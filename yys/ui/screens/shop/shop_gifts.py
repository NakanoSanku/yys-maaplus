"""商店日常礼包页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'shop_gifts'
SCREEN_NAME = '商店日常礼包页'
SCENARIO = 'shop'
SCENARIO_NAME = '商店'
FIXTURES = ()


class ShopGiftsUI(UI):
    礼包屋 = JCustomRecognition(roi=(1098, 624, 139, 92), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#822020', 'points': [[11, 3, '#8f2c19'], [36, 26, '#7a2b27'], [13, 12, '#6d1314'], [24, 4, '#f4a955'], [14, 9, '#84221f'], [7, 17, '#751010'], [41, 9, '#cf3a3a'], [8, 8, '#661112'], [25, 9, '#ce3635']], 'tolerance': 15})
    商店日常 = JTemplateMatch(template=['一键每日/商店/日常.png'], roi=(1119, 68, 146, 559), threshold=[0.85])
    免费礼包 = JTemplateMatch(template=['一键每日/商店/登录礼包.png'], roi=(146, 113, 207, 247), threshold=[0.85])
    每日礼包 = JTemplateMatch(template=['一键每日/商店/每日礼包.png'], roi=(265, 119, 122, 62), threshold=[0.8])
    返回 = JCustomRecognition(roi=(1, 2, 91, 92), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#b38960', 'points': [[30, 24, '#b47c47'], [11, 32, '#a5774c'], [3, 25, '#a4784d'], [5, 19, '#ba8149'], [18, 9, '#f2de9e'], [16, 10, '#f3e09f'], [12, 24, '#be8445'], [26, 7, '#ce9458'], [31, 10, '#b07a48']], 'tolerance': 15})

LOCATORS = ShopGiftsUI.locators()

LEGACY = {('商店购买', '免费礼包'): '免费礼包',
 ('商店购买', '商店日常'): '商店日常',
 ('商店购买', '每日礼包'): '每日礼包',
 ('商店购买', '礼包屋'): '礼包屋',
 ('商店购买', '返回'): '返回'}

CLICK_AREAS = {'每日礼包': (1131, 445, 121, 152)}

METADATA = {'免费礼包': {'disableGesture': True,
          'region': [146, 113, 353, 360],
          'template': './img/一键每日/商店/登录礼包.bmp',
          'threshold': 0.85},
 '商店日常': {'disableGesture': True,
          'region': [1119, 68, 1265, 627],
          'template': './img/一键每日/商店/日常.bmp',
          'threshold': 0.85},
 '每日礼包': {'clickRegion': [1131, 445, 1252, 597],
          'region': [265, 119, 387, 181],
          'template': './img/一键每日/商店/每日礼包.bmp',
          'threshold': 0.8},
 '礼包屋': {'colorS': [[11, 3, '#8f2c19'],
                    [36, 26, '#7a2b27'],
                    [13, 12, '#6d1314'],
                    [24, 4, '#f4a955'],
                    [14, 9, '#84221f'],
                    [7, 17, '#751010'],
                    [41, 9, '#cf3a3a'],
                    [8, 8, '#661112'],
                    [25, 9, '#ce3635']],
         'firstColor': '#822020',
         'region': [1098, 624, 1237, 716],
         'template': '礼包屋',
         'threshold': 15},
 '返回': {'colorS': [[30, 24, '#b47c47'],
                   [11, 32, '#a5774c'],
                   [3, 25, '#a4784d'],
                   [5, 19, '#ba8149'],
                   [18, 9, '#f2de9e'],
                   [16, 10, '#f3e09f'],
                   [12, 24, '#be8445'],
                   [26, 7, '#ce9458'],
                   [31, 10, '#b07a48']],
        'firstColor': '#b38960',
        'region': [1, 2, 92, 94],
        'template': '返回',
        'threshold': 15}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/shop_gift/expected.json',)


class GiftShelfUI(UI):
    首格每日礼包 = JTemplateMatch(
        template=['一键每日/商店/日常首格礼包标题.png', 'live/shop_free_gift_title.png'],
        roi=(160, 126, 172, 56), threshold=[0.93, 0.93],
    )
    首格免费领取 = JTemplateMatch(template=['一键每日/商店/登录礼包.png'],
                             roi=(164, 290, 160, 47), threshold=[0.85])
    首格魂玉标价 = JTemplateMatch(template=['一键每日/商店/魂玉标价.png'],
                             roi=(164, 293, 160, 42), threshold=[0.94])
    每日礼包弹窗边框 = JCustomRecognition(
        roi=(221, 166, 2, 2), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#cd8457', 'tolerance': 16,
            'points': [[834, 0, '#cd8355'], [4, 12, '#e2ad76'], [834, 12, '#dda26e']],
        },
    )
    免费一列已领取 = JTemplateMatch(template=['live/shop_free_gift_claimed_stamp.png'],
                                roi=(261, 309, 160, 106), threshold=[0.90])


LOCATORS.update(GiftShelfUI.locators())
