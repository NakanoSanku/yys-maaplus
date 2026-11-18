"""斗技名仕、晋升和胜负计数。"""
from .activities import ManualHandler, Screens, Spec


class DuelScreens(Screens):
    continue_on_failure = True

    def overlays(self):
        if (any(self.hit(k) for k in ('名仕五角星', '斗技练习', '恭喜晋升'))
                and self.label()):
            if self.hit('名仕五角星') or self.hit('斗技练习'):
                self.stop('名仕 reached / duel closed')
                return True
            if self.hit('恭喜晋升'):
                self.press('红叉')
                return True
        return False

    def count_result(self):
        return self.r.result_seen or self.r.victory_seen


class DuelHandler(ManualHandler):
    policy = Spec('斗技', ('斗技挑战', '斗技挑战一'), ('斗技专用结算',), attempts=4, label='斗技',
                  failure=(), deploy_key='斗技自动上阵', force_auto=True)
    screens_type = DuelScreens
