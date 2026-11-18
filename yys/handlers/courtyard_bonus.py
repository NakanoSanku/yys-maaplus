"""领取庭院事务中的免费加成。"""
from .claims import FreeRowHandler


class CourtyardBonusHandler(FreeRowHandler):
    key = 'courtyard_bonus'
    allowed_rows = ('周末加成补给', '永久勾玉卡')
