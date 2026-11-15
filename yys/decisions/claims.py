"""Only individually named free daily rows may be selected; never bulk complete."""
from .bounty import center


FREE_ROWS = {
    'signin': ('每日一签', '每日签到'),
    'courtyard_bonus': ('周末加成补给', '永久勾玉卡'),
}


def claim_row(labels, buttons, allowed):
    """OCR observations are (text, xywh); require an exact whitelisted row label."""
    for text, box in labels:
        if text.replace(' ', '') not in allowed:
            continue
        y = center(box)[1]
        aligned = [button for label, button in buttons if label in ('完成', '领取')
                   and 970 <= button[0] <= 1130 and abs(center(button)[1] - y) <= 40]
        if len(aligned) == 1:
            return aligned[0]
    return None
