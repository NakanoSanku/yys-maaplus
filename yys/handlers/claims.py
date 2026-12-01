"""庭院事务日常页免费行的匹配。"""
from ..ui.screens.daily.agency import AgencyUI
from .common import center


def claim_row(labels, buttons, allowed):
    """OCR observations are (text, xywh); require an exact whitelisted row label."""
    for text, box in labels:
        label = text.replace(' ', '')
        if label not in allowed:
            continue
        y = center(box)[1]
        aligned = [button for label, button in buttons if label in ('完成', '领取')
                   and 970 <= button[0] <= 1130 and abs(center(button)[1] - y) <= 40]
        if len(aligned) == 1:
            return label, aligned[0]
    return None


def daily_rows(tick):
    result = tick.match(AgencyUI.agency_rows)
    return list(zip(result.texts, result.boxes))


def empty_daily_list(rows):
    labels = set()
    for text, box in rows:
        label = ''.join(text.split()).rstrip('，,。')
        if 970 <= box[0] <= 1130 and label in ('完成', '领取'):
            return False
        x, y = center(box)
        if 540 <= x <= 760 and 205 <= y <= 305:
            labels.add(label)
    return {'暂无可代办任务', '可在设置中开启'} <= labels
