"""每月活动的起始页识别和挑战规则。"""
from .activities import EventScreens, ManualHandler, Spec


class MonthlyHandler(ManualHandler):
    policy = Spec('活动', ('活动挑战一', '活动挑战二', '活动挑战三'),
                  ('活动结算', '活动获得奖励', '获得奖励通用图色', '活动结算蛇皮'),
                  ('阵容上锁', '阵容上锁一', '阵容上锁二'), ('阵容解锁', '阵容解锁一', '阵容解锁二'))
    screens_type = EventScreens
    require_title = True
