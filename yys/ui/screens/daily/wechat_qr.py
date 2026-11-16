"""微信分享二维码页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'wechat_qr'
SCREEN_NAME = '微信分享二维码页'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()


class WechatQrUI(UI):
    分享蓝票_微信关闭 = JCustomRecognition(roi=(470, 145, 335, 305), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#3e2215', 'points': [[303, 0, '#3f2316'], [48, 69, '#ffffff'], [52, 273, '#ffffff'], [294, 237, '#cdc5bb']], 'tolerance': 15})
    地域鬼王_分享微信页 = JTemplateMatch(template=['副本/地域鬼王/分享微信.png'], roi=(751, 626, 103, 88), threshold=[0.8])
    地域鬼王_分享二维码 = JTemplateMatch(template=['副本/地域鬼王/分享二维码.png'], roi=(521, 206, 252, 245), threshold=[0.8])
    秘闻副本_分享微信页 = JTemplateMatch(template=['副本/秘闻副本/分享微信.png'], roi=(685, 607, 102, 79), threshold=[0.8])
    秘闻副本_分享二维码 = JTemplateMatch(template=['副本/秘闻副本/分享二维码.png'], roi=(512, 367, 117, 84), threshold=[0.8])

LOCATORS = WechatQrUI.locators()

LEGACY = {('一键每日', '分享蓝票_微信关闭'): '分享蓝票_微信关闭',
 ('地域鬼王', '分享二维码'): '地域鬼王_分享二维码',
 ('地域鬼王', '分享微信页'): '地域鬼王_分享微信页',
 ('秘闻副本', '分享二维码'): '秘闻副本_分享二维码',
 ('秘闻副本', '分享微信页'): '秘闻副本_分享微信页'}

CLICK_AREAS = {'分享蓝票_微信关闭': (1088, 291, 104, 107),
 '地域鬼王_分享二维码': (902, 240, 288, 225),
 '地域鬼王_分享微信页': (32, 36, 45, 44),
 '秘闻副本_分享二维码': (1090, 327, 93, 188),
 '秘闻副本_分享微信页': (1090, 327, 93, 188)}

METADATA = {'分享蓝票_微信关闭': {'clickRegion': [1088, 291, 1192, 398],
               'colorS': [[303, 0, '#3f2316'],
                          [48, 69, '#ffffff'],
                          [52, 273, '#ffffff'],
                          [294, 237, '#cdc5bb']],
               'firstColor': '#3e2215',
               'region': [470, 145, 805, 450],
               'template': '分享蓝票_微信关闭',
               'threshold': 15},
 '地域鬼王_分享二维码': {'clickRegion': [902, 240, 1190, 465],
                'disableGesture': True,
                'region': [521, 206, 773, 451],
                'silent': True,
                'template': './img/副本/地域鬼王/分享二维码.bmp',
                'threshold': 0.8},
 '地域鬼王_分享微信页': {'clickRegion': [32, 36, 77, 80],
                'disableGesture': True,
                'region': [751, 626, 854, 714],
                'silent': True,
                'template': './img/副本/地域鬼王/分享微信.bmp',
                'threshold': 0.8},
 '秘闻副本_分享二维码': {'clickRegion': [1090, 327, 1183, 515],
                'disableGesture': True,
                'region': [512, 367, 629, 451],
                'silent': True,
                'template': './img/副本/秘闻副本/分享二维码.bmp',
                'threshold': 0.8},
 '秘闻副本_分享微信页': {'clickRegion': [1090, 327, 1183, 515],
                'disableGesture': True,
                'region': [685, 607, 787, 686],
                'silent': True,
                'template': './img/副本/秘闻副本/分享微信.bmp',
                'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
