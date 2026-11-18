"""分享方式选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'share'
SCREEN_NAME = '分享方式选择页'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()


class ShareUI(UI):
    截图分享 = JTemplateMatch(template=['一键每日/截图分享.png'], roi=(1130, 593, 135, 114), threshold=[0.8])
    返回 = JCustomRecognition(roi=(1, 2, 91, 92), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#b38960', 'points': [[30, 24, '#b47c47'], [11, 32, '#a5774c'], [3, 25, '#a4784d'], [5, 19, '#ba8149'], [18, 9, '#f2de9e'], [16, 10, '#f3e09f'], [12, 24, '#be8445'], [26, 7, '#ce9458'], [31, 10, '#b07a48']], 'tolerance': 15})
    分享蓝票_微信 = JCustomRecognition(roi=(380, 615, 70, 50), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#2c693b', 'points': [[15, 2, '#ffffff'], [44, -7, '#2e693c'], [37, 15, '#ffffff'], [17, 21, '#30683c']], 'tolerance': 15})
    分享蓝票_分享返回 = JCustomRecognition(roi=(15, 20, 60, 55), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#1f0e42', 'points': [[36, 18, '#2f3581'], [27, 0, '#f3f9fb'], [10, 18, '#f0f5fb'], [29, 29, '#deeaf8']], 'tolerance': 15})
    分享战绩 = JTemplateMatch(template=['副本/地域鬼王/分享战绩.png'], roi=(1146, 250, 119, 97), threshold=[0.8])
    地域鬼王_分享微信 = JTemplateMatch(template=['副本/地域鬼王/分享微信.png'], roi=(751, 626, 103, 88), threshold=[0.8])
    地域鬼王_分享首次 = JTemplateMatch(template=['副本/地域鬼王/分享首次.png'], roi=(878, 532, 150, 82), threshold=[0.8])
    分享 = JTemplateMatch(template=['副本/秘闻副本/分享.png'], roi=(872, 540, 117, 108), threshold=[0.8])
    秘闻副本_分享微信 = JTemplateMatch(template=['副本/秘闻副本/分享微信.png'], roi=(685, 607, 102, 79), threshold=[0.8])
    秘闻副本_分享首次 = JTemplateMatch(template=['副本/秘闻副本/分享首次.png'], roi=(877, 520, 374, 172), threshold=[0.8])
    imageTemplates_分享界面 = JTemplateMatch(template=['六道觉/分享界面.png'], roi=(0, 0, 1280, 720), threshold=[0.9])
    分享一 = JTemplateMatch(template=['一键每日/领取邮箱/分享一.png'], roi=(1106, 567, 112, 120), threshold=[0.8])
    分享二 = JTemplateMatch(template=['一键每日/领取邮箱/分享二.png'], roi=(974, 500, 278, 191), threshold=[0.8])

LOCATORS = ShareUI.locators()

LEGACY = {('一键每日', '分享蓝票_分享返回'): '分享蓝票_分享返回',
 ('一键每日', '分享蓝票_微信'): '分享蓝票_微信',
 ('一键每日', '截图分享'): '截图分享',
 ('一键每日', '返回'): '返回',
 ('地域鬼王', '分享微信'): '地域鬼王_分享微信',
 ('地域鬼王', '分享战绩'): '分享战绩',
 ('地域鬼王', '分享首次'): '地域鬼王_分享首次',
 ('秘闻副本', '分享'): '分享',
 ('秘闻副本', '分享微信'): '秘闻副本_分享微信',
 ('秘闻副本', '分享首次'): '秘闻副本_分享首次',
 ('结算', 'imageTemplates/分享界面'): 'imageTemplates_分享界面',
 ('领取邮箱', '分享一'): '分享一',
 ('领取邮箱', '分享二'): '分享二'}

CLICK_AREAS = {'分享一': (1204, 37, 34, 35),
 '分享二': (1148, 76, 40, 38),
 '分享蓝票_分享返回': (28, 30, 39, 35),
 '分享蓝票_微信': (395, 621, 44, 40),
 '截图分享': (1087, 194, 123, 297)}

METADATA = {'imageTemplates_分享界面': {'template': './img/六道觉/分享界面.bmp'},
 '分享': {'disableGesture': True,
        'region': [872, 540, 989, 648],
        'template': './img/副本/秘闻副本/分享.bmp',
        'threshold': 0.8},
 '分享一': {'clickRegion': [1204, 37, 1238, 72],
         'region': [1106, 567, 1218, 687],
         'template': './img/一键每日/领取邮箱/分享一.bmp',
         'threshold': 0.8},
 '分享二': {'clickRegion': [1148, 76, 1188, 114],
         'region': [974, 500, 1252, 691],
         'template': './img/一键每日/领取邮箱/分享二.bmp',
         'threshold': 0.8},
 '分享战绩': {'disableGesture': True,
          'region': [1146, 250, 1265, 347],
          'template': './img/副本/地域鬼王/分享战绩.bmp',
          'threshold': 0.8},
 '分享蓝票_分享返回': {'clickRegion': [28, 30, 67, 65],
               'colorS': [[36, 18, '#2f3581'], [27, 0, '#f3f9fb'], [10, 18, '#f0f5fb'], [29, 29, '#deeaf8']],
               'firstColor': '#1f0e42',
               'region': [15, 20, 75, 75],
               'template': '分享蓝票_分享返回',
               'threshold': 15},
 '分享蓝票_微信': {'clickRegion': [395, 621, 439, 661],
             'colorS': [[15, 2, '#ffffff'], [44, -7, '#2e693c'], [37, 15, '#ffffff'], [17, 21, '#30683c']],
             'firstColor': '#2c693b',
             'region': [380, 615, 450, 665],
             'template': '分享蓝票_微信',
             'threshold': 15},
 '地域鬼王_分享微信': {'disableGesture': True,
               'region': [751, 626, 854, 714],
               'template': './img/副本/地域鬼王/分享微信.bmp',
               'threshold': 0.8},
 '地域鬼王_分享首次': {'region': [878, 532, 1028, 614],
               'silent': True,
               'template': './img/副本/地域鬼王/分享首次.bmp',
               'threshold': 0.8},
 '截图分享': {'clickRegion': [1087, 194, 1210, 491],
          'region': [1130, 593, 1265, 707],
          'template': './img/一键每日/截图分享.bmp',
          'threshold': 0.8},
 '秘闻副本_分享微信': {'disableGesture': True,
               'region': [685, 607, 787, 686],
               'template': './img/副本/秘闻副本/分享微信.bmp',
               'threshold': 0.8},
 '秘闻副本_分享首次': {'region': [877, 520, 1251, 692],
               'silent': True,
               'template': './img/副本/秘闻副本/分享首次.bmp',
               'threshold': 0.8},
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
FIXTURES = ('tests/fixtures/live/boss_scroll_share/expected.json',)


class ObservedShareUI(ShareUI):
    绘卷微信按钮 = JTemplateMatch(template=['live/boss_scroll_wechat.png'], roi=(373, 591, 193, 103), threshold=[0.91])
    分享客户端未安装 = JTemplateMatch(template=['live/boss_scroll_share_app_missing.png'],
                                  roi=(523, 209, 232, 58), threshold=[0.88])


LOCATORS = ObservedShareUI.locators()
