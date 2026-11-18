"""图鉴大厅。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'gallery'
SCREEN_NAME = '图鉴大厅'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()


class GalleryUI(UI):
    图鉴_引导 = JCustomRecognition(roi=(675, 679, 105, 40), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#ffec9d', 'points': [[9, 10, '#495596'], [6, 16, '#485392'], [4, 16, '#485495'], [8, 5, '#d7c379'], [2, 0, '#6f76a1'], [1, 11, '#515d9c'], [9, 9, '#495596'], [5, 11, '#4c5797'], [0, 1, '#ffeb9c']], 'tolerance': 15})
    分享蓝票_图鉴首领 = JCustomRecognition(roi=(760, 650, 60, 55), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#d34048', 'points': [[10, 5, '#d63c4a'], [-20, 27, '#c6515a'], [-27, 33, '#cea488']], 'tolerance': 15})
    分享蓝票_式神绘卷 = JCustomRecognition(roi=(1130, 610, 75, 75), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#d6cab8', 'points': [[9, -10, '#c6925d'], [28, -25, '#bf544f'], [23, 18, '#e2ddc9']], 'tolerance': 15})
    分享蓝票_图鉴返回 = JCustomRecognition(roi=(18, 18, 52, 44), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#efd390', 'points': [[-12, 10, '#f7e9ac'], [0, 22, '#efd28c'], [10, 10, '#ac713c'], [-21, -2, '#ab6f3d']], 'tolerance': 15})

LOCATORS = GalleryUI.locators()

LEGACY = {('一键每日', '分享蓝票_图鉴返回'): '分享蓝票_图鉴返回',
 ('一键每日', '分享蓝票_图鉴首领'): '分享蓝票_图鉴首领',
 ('一键每日', '分享蓝票_式神绘卷'): '分享蓝票_式神绘卷',
 ('一键每日', '图鉴_引导'): '图鉴_引导'}

CLICK_AREAS = {'分享蓝票_图鉴返回': (24, 22, 40, 37), '图鉴_引导': (377, 43, 145, 73)}

METADATA = {'分享蓝票_图鉴返回': {'clickRegion': [24, 22, 64, 59],
               'colorS': [[-12, 10, '#f7e9ac'],
                          [0, 22, '#efd28c'],
                          [10, 10, '#ac713c'],
                          [-21, -2, '#ab6f3d']],
               'firstColor': '#efd390',
               'region': [18, 18, 70, 62],
               'template': '分享蓝票_图鉴返回',
               'threshold': 15},
 '分享蓝票_图鉴首领': {'colorS': [[10, 5, '#d63c4a'], [-20, 27, '#c6515a'], [-27, 33, '#cea488']],
               'firstColor': '#d34048',
               'region': [760, 650, 820, 705],
               'template': '分享蓝票_图鉴首领',
               'threshold': 15},
 '分享蓝票_式神绘卷': {'colorS': [[9, -10, '#c6925d'], [28, -25, '#bf544f'], [23, 18, '#e2ddc9']],
               'firstColor': '#d6cab8',
               'region': [1130, 610, 1205, 685],
               'template': '分享蓝票_式神绘卷',
               'threshold': 15},
 '图鉴_引导': {'clickRegion': [377, 43, 522, 116],
           'colorS': [[9, 10, '#495596'],
                      [6, 16, '#485392'],
                      [4, 16, '#485495'],
                      [8, 5, '#d7c379'],
                      [2, 0, '#6f76a1'],
                      [1, 11, '#515d9c'],
                      [9, 9, '#495596'],
                      [5, 11, '#4c5797'],
                      [0, 1, '#ffeb9c']],
           'firstColor': '#ffec9d',
           'region': [675, 679, 780, 719],
           'template': '图鉴_引导',
           'threshold': 15}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES = ('tests/fixtures/live/boss_scroll_share/expected.json',)


# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class GalleryUI(GalleryUI):
    gallery_boss_label = JTemplateMatch(
        template=['live/gallery_boss_label.png'], roi=(380, 680, 860, 40), threshold=[0.85]
    )
    gallery_back = JTemplateMatch(
        template=['live/gallery_back.png'], roi=(0, 0, 90, 85), threshold=[0.9]
    )
    首领详情关闭 = JTemplateMatch(
        template=['live/gallery_boss_detail_close.png'], roi=(1104, 76, 86, 82), threshold=[0.90]
    )

LOCATORS = GalleryUI.locators()
