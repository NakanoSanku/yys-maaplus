"""契灵之境地图。"""
from maa.pipeline import JOCR, JCustomRecognition, JTemplateMatch
from maaplus import UI

from ....decisions import parse_qiling_count
from ..common.reward_dialog import RewardDialogUI

SCREEN_ID = 'qiling_map'
SCREEN_NAME = '契灵之境地图'
SCENARIO = 'qiling'
SCENARIO_NAME = '契灵'
FIXTURES = ('tests/fixtures/live/qiling/expected.json',)
COUNT_PATTERN = r'^[×xX]\s*[0-9]{1,2}$'

class QilingMapUI(UI):
    契灵之境 = JTemplateMatch(template=['副本/契灵/契灵之境.png'], roi=(94, 18, 158, 48), threshold=[0.8])
    逢魔之原 = JCustomRecognition(roi=(1125, 280, 136, 136), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/契灵/逢魔之原.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    平安京 = JCustomRecognition(roi=(29, 267, 122, 132), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['副本/契灵/平安京.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    契灵_契灵返回 = JTemplateMatch(template=['副本/契灵/契灵返回.png'], roi=(5, 4, 161, 90), threshold=[0.8])
    探查按钮 = JTemplateMatch(template=['副本/契灵/探查.png'], roi=(1071, 526, 209, 194), threshold=[0.8])
    探查解锁 = JTemplateMatch(template=['副本/契灵/探查解锁.png'], roi=(772, 623, 111, 83), threshold=[0.8])
    探查上锁 = JTemplateMatch(template=['副本/契灵/探查上锁.png'], roi=(772, 623, 111, 83), threshold=[0.8])
    探查_契灵返回 = 契灵_契灵返回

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

# BEGIN SCREEN CUSTOMIZATIONS

def _empty_slot(roi):
    return JTemplateMatch(template=['live/qiling_count_empty.png'], roi=roi, threshold=[0.88])

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class QilingMapUI(QilingMapUI):
    地域入口 = JOCR(roi=(25, 642, 112, 65), expected=['^地域$'], threshold=0.72)
    地域列表 = JOCR(roi=(20, 128, 1238, 480), expected=['^平安京$', '^逢魔之原$'], threshold=0.78)
    当前地域 = JOCR(roi=(25, 18, 670, 122), expected=['^(?:当前地域[：:]?)?(?:平安京|逢魔之原)$'], threshold=.83)
    qiling_title = JTemplateMatch(
        template=['live/qiling_title.png'], roi=(130, 10, 190, 60), threshold=[0.85]
    )
    地域页标题 = JTemplateMatch(template=['副本/契灵/地域页标题.png'], roi=(128, 15, 95, 58), threshold=[0.91])
    qiling_search = JTemplateMatch(
        template=['live/qiling_search.png'], roi=(1120, 570, 140, 90), threshold=[0.85]
    )
    qiling_count_0 = JOCR(roi=(192, 520, 100, 49), expected=[COUNT_PATTERN], threshold=.45)
    # 火灵的数量显示在水柱下方，比另外三个计数低一行。
    qiling_count_1 = JOCR(roi=(405, 520, 94, 82), expected=[COUNT_PATTERN], threshold=.45)
    qiling_count_2 = JOCR(roi=(652, 520, 100, 49), expected=[COUNT_PATTERN], threshold=.45)
    qiling_count_3 = JOCR(roi=(902, 516, 100, 46), expected=[COUNT_PATTERN], threshold=.45)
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
    自动探查 = JTemplateMatch(template=['live/wave5_qiling_auto_control.png'],
                          roi=(949, 637, 60, 51), threshold=[.9])
    顶栏鸣契石图标 = JTemplateMatch(template=['live/wave5_qiling_map_wallet_pact_stone.png'],
                            roi=(595, 10, 64, 61), threshold=[.9])
    顶栏探查券图标 = JTemplateMatch(template=['live/wave5_qiling_map_wallet_investigation_ticket.png'],
                            roi=(794, 14, 57, 50), threshold=[.9])
    顶栏体力图标 = JTemplateMatch(template=['live/wave5_qiling_map_wallet_stamina.png'],
                           roi=(987, 12, 62, 57), threshold=[.9])
    顶栏鸣契石数值 = JOCR(roi=(658, 21, 90, 36), expected=[r'^\d+\s*[/／]\s*200$'], threshold=.75, only_rec=True)
    顶栏探查券数值 = JOCR(roi=(871, 21, 76, 36), expected=[r'^\d+\s*[/／]\s*30$'], threshold=.75, only_rec=True)
    顶栏体力数值 = JOCR(roi=(1054, 21, 96, 36), expected=[r'^\d+(?:\.\d+)?(?:[万亿]|[/／]\s*\d+)?$'],
                      threshold=.75, only_rec=True)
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


def observed_map_region(tick):
    from ....steps import ocr_rows

    names = {text.strip().removeprefix('当前地域').lstrip('：:')
             for text, _ in ocr_rows(tick.match(QilingMapUI.当前地域))}
    if len(names) == 1 and names <= {'平安京', '逢魔之原'}:
        return names.pop()
    if not names and tick.match(QilingMapUI.qiling_title):
        # These two map arrows name the destination of the switch.
        left = bool(tick.match(QilingMapUI.平安京))
        right = bool(tick.match(QilingMapUI.逢魔之原))
        if left != right:
            return '逢魔之原' if left else '平安京'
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
