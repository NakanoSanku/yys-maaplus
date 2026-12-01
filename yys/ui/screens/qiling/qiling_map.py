"""契灵之境地图。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

from ....decisions import parse_qiling_count
from ..common.reward_dialog import RewardDialogUI

SCREEN_ID = 'qiling_map'
SCREEN_NAME = '契灵之境地图'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ('tests/fixtures/live/qiling/expected.json',)


class QilingMapUI(UI):
    契灵之境 = JTemplateMatch(template=['副本/契灵/契灵之境.png'], roi=(94, 18, 158, 48), threshold=[0.8])
    逢魔之原 = JCustomRecognition(roi=(1125, 280, 136, 136), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/契灵/逢魔之原.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    平安京 = JCustomRecognition(roi=(29, 267, 122, 132), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/契灵/平安京.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    契灵_契灵返回 = JTemplateMatch(template=['副本/契灵/契灵返回.png'], roi=(5, 4, 161, 90), threshold=[0.8])
    探查按钮 = JTemplateMatch(template=['副本/契灵/探查.png'], roi=(1071, 526, 209, 194), threshold=[0.8])
    探查解锁 = JTemplateMatch(template=['副本/契灵/探查解锁.png'], roi=(772, 623, 111, 83), threshold=[0.8])
    探查上锁 = JTemplateMatch(template=['副本/契灵/探查上锁.png'], roi=(772, 623, 111, 83), threshold=[0.8])
    探查_契灵返回 = JTemplateMatch(template=['副本/契灵/契灵返回.png'], roi=(5, 4, 161, 90), threshold=[0.8])

LOCATORS = QilingMapUI.locators()

LEGACY = {('契灵', '契灵之境'): '契灵之境',
 ('契灵', '契灵返回'): '契灵_契灵返回',
 ('契灵', '平安京'): '平安京',
 ('契灵', '逢魔之原'): '逢魔之原',
 ('探查', '契灵返回'): '探查_契灵返回',
 ('探查', '探查上锁'): '探查上锁',
 ('探查', '探查按钮'): '探查按钮',
 ('探查', '探查解锁'): '探查解锁'}

CLICK_AREAS = {'平安京': (47, 292, 80, 84), '逢魔之原': (1156, 312, 70, 83)}

METADATA = {'契灵_契灵返回': {'region': [5, 4, 166, 94], 'template': './img/副本/契灵/契灵返回.bmp', 'threshold': 0.8},
 '契灵之境': {'region': [94, 18, 252, 66], 'template': './img/副本/契灵/契灵之境.bmp', 'threshold': 0.8},
 '平安京': {'clickRegion': [47, 292, 127, 376],
         'colorMatchRatio': 0.5,
         'colorSampleCount': 9,
         'colorThreshold': 20,
         'disableGesture': True,
         'isColor': True,
         'region': [29, 267, 151, 399],
         'template': './img/副本/契灵/平安京.bmp',
         'threshold': 0.8},
 '探查_契灵返回': {'region': [5, 4, 166, 94], 'template': './img/副本/契灵/契灵返回.bmp', 'threshold': 0.8},
 '探查上锁': {'region': [772, 623, 883, 706], 'template': './img/副本/契灵/探查上锁.bmp', 'threshold': 0.8},
 '探查按钮': {'region': [1071, 526, 1280, 720], 'template': './img/副本/契灵/探查.bmp', 'threshold': 0.8},
 '探查解锁': {'region': [772, 623, 883, 706], 'template': './img/副本/契灵/探查解锁.bmp', 'threshold': 0.8},
 '逢魔之原': {'clickRegion': [1156, 312, 1226, 395],
          'colorMatchRatio': 0.5,
          'colorSampleCount': 9,
          'colorThreshold': 20,
          'disableGesture': True,
          'isColor': True,
          'region': [1125, 280, 1261, 416],
          'template': './img/副本/契灵/逢魔之原.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

def _empty_slot(roi):
    return JTemplateMatch(template=['live/qiling_count_empty.png'], roi=roi, threshold=[0.88])


# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class QilingMapUI(QilingMapUI):
    qiling_title = JTemplateMatch(
        template=['live/qiling_title.png'], roi=(130, 10, 190, 60), threshold=[0.85]
    )
    地域页标题 = JTemplateMatch(template=['副本/契灵/地域页标题.png'], roi=(128, 15, 95, 58), threshold=[0.91])
    qiling_search = JTemplateMatch(
        template=['live/qiling_search.png'], roi=(1120, 570, 140, 90), threshold=[0.85]
    )
    qiling_count_0 = JOCR(roi=(192, 520, 100, 40), expected=['.*'], threshold=0.3)
    # 火灵的数量显示在水柱下方，比另外三个计数低一行。
    qiling_count_1 = JOCR(roi=(405, 520, 94, 82), expected=[r'^[×xX]\s*\d+$'], threshold=0.3)
    qiling_count_2 = JOCR(roi=(652, 520, 100, 40), expected=['.*'], threshold=0.3)
    qiling_count_3 = JOCR(roi=(902, 520, 100, 40), expected=['.*'], threshold=0.3)
    qiling_empty_0 = _empty_slot((222, 530, 46, 34))
    qiling_empty_1 = _empty_slot((421, 530, 66, 72))
    qiling_empty_2 = _empty_slot((677, 530, 46, 34))
    qiling_empty_3 = _empty_slot((929, 518, 54, 44))
    说明关闭 = JTemplateMatch(template=['live/qiling_rules_close.png'], roi=(1158, 46, 62, 59), threshold=[0.84])
    强力探查符标题 = JTemplateMatch(template=['live/qiling_search_card_title.png'],
                              roi=(545, 124, 190, 64), threshold=[0.9])
    五倍已选 = JTemplateMatch(template=['live/qiling_fivefold_checked.png'],
                         roi=(883, 637, 50, 43), threshold=[0.9])
    五倍未选 = JTemplateMatch(template=['live/qiling_fivefold_unchecked.png'],
                         roi=(883, 637, 50, 43), threshold=[0.94])
    强力探查符为零 = JOCR(roi=(650, 19, 99, 38), expected=[r'^0\s*/\s*200$'], threshold=0.75)

LOCATORS = QilingMapUI.locators()


def target_count(tick, index):
    hit = tick.match(getattr(QilingMapUI, f'qiling_count_{index}'))
    return parse_qiling_count(hit.text if hit else '')


def confirmed_target_count(tick, index):
    count = target_count(tick, index)
    if count or tick.match(getattr(QilingMapUI, f'qiling_empty_{index}')):
        return count
    return None


def dismiss_search_card_prompt(tick):
    return bool(tick.match(QilingMapUI.强力探查符标题) and tick.click_area((940, 345, 80, 80)))


def map_overlay_open(tick):
    return bool(tick.match(QilingMapUI.qiling_title) and (
        tick.match(QilingMapUI.说明关闭) or tick.match(QilingMapUI.强力探查符标题)
        or tick.match(RewardDialogUI.每周商店_获得奖励)))


def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title
