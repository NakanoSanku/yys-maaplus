"""Explicit per-task differences; only genuinely identical battle phases are shared."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Spec:
    group: str
    challenge: tuple
    success: tuple
    locked: tuple = ()
    unlocked: tuple = ()
    attempts: int = 5
    label: str = ''
    failure: tuple = ('失败结算通用',)


SPECS = {
    'investigation': Spec('探查', ('探查按钮',), ('探查结算',), ('探查上锁',), ('探查解锁',), 4, '契灵之境'),
    'duel': Spec('斗技', ('斗技挑战', '斗技挑战一'), ('斗技专用结算',), attempts=4, label='斗技', failure=()),
    'hyakki': Spec('准备', ('百鬼进入',), (), attempts=6, label='百鬼夜行'),
    'ultra': Spec('超鬼王', ('挑战',), (), attempts=6, label='超鬼王'),
    'dojo': Spec('寮突', ('道馆挑战',), ('reward',), attempts=6, label='道馆', failure=('fail', '藏金台阁失败')),
    'lbs': Spec('LBS现世', ('点击挑战',), ('加成结算_图色', '通用达摩奖励'), attempts=6, label='现世'),
    'monthly': Spec('活动', ('活动挑战一', '活动挑战二', '活动挑战三'),
                    ('活动结算', '活动获得奖励', '获得奖励通用图色', '活动结算蛇皮'),
                    ('阵容上锁', '阵容上锁一', '阵容上锁二'), ('阵容解锁', '阵容解锁一', '阵容解锁二')),
    'golden': Spec('活动二', ('挑战OR开启', '遭遇战', '支线', '主线'),
                   ('活动结算', '活动获得奖励', '活动结算蛇皮'), label='黄金之河'),
    # Legacy 活动二阶段 refers to a missing 首领挑战 key. Use the available challenge variants
    # only under the configured event title; document this compatibility deviation.
    'event_phase2': Spec('活动', ('活动挑战一', '活动挑战二', '活动挑战三'),
                         ('活动结算', '活动获得奖励', '活动结算蛇皮'),
                         ('阵容上锁', '阵容上锁一', '阵容上锁二'), ('阵容解锁', '阵容解锁一', '阵容解锁二')),
}
