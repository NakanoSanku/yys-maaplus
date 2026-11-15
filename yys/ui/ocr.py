"""Native OCR, never a parallel recognition backend."""
from maa.pipeline import JOCR
from maaplus import UI


class OCR(UI):
    foster_time = JOCR(roi=(450, 380, 370, 85), expected=['.*'], threshold=0.85)
    signin = JOCR(roi=(0, 0, 1280, 720), expected=['每日一签|签到'], threshold=0.9)
    cancel = JOCR(roi=(300, 300, 650, 350), expected=['^取消$'], threshold=0.9)
    agency_rows = JOCR(roi=(380, 110, 730, 555), expected=['.*'], threshold=0.9)
    # 契灵之境 平安京 map: found-count text under each portrait (镇墓兽, 火灵, 茨球, 小黑).
    # Low threshold on purpose: the text is parsed strictly by decisions.parse_qiling_count.
    qiling_count_0 = JOCR(roi=(192, 520, 100, 40), expected=['.*'], threshold=0.3)
    qiling_count_1 = JOCR(roi=(402, 520, 100, 40), expected=['.*'], threshold=0.3)
    qiling_count_2 = JOCR(roi=(652, 520, 100, 40), expected=['.*'], threshold=0.3)
    qiling_count_3 = JOCR(roi=(902, 520, 100, 40), expected=['.*'], threshold=0.3)


def remaining_text(tick):
    hit = tick.match(OCR.foster_time)
    if not hit:
        raise ValueError('Foster countdown OCR did not recognize text')
    return ''.join(hit.texts) if hit.texts else hit.text or ''
