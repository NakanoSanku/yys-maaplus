"""活动二阶段的起始页识别和挑战规则。"""
from .activities import EventScreens, ManualHandler, Spec


class EventPhase2Handler(ManualHandler):
    # The legacy 首领挑战 marker is absent. Require the configured title and a known challenge variant.
    policy = Spec('活动', ('活动挑战一', '活动挑战二', '活动挑战三'),
                  ('活动结算', '活动获得奖励', '活动结算蛇皮'),
                  ('阵容上锁', '阵容上锁一', '阵容上锁二'), ('阵容解锁', '阵容解锁一', '阵容解锁二'))
    screens_type = EventScreens
    require_title = True
