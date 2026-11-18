"""超鬼王的召唤、疲劳上限和结算。"""
from .activities import ManualHandler, Screens, Spec


class UltraScreens(Screens):
    def overlays(self):
        if self.hit('疲劳满'):
            self.stop('fatigue full')
            return True
        return False

    def observe_settlement(self):
        r = self.r
        if self.hit('超鬼王结算'):
            if not r.entered:
                r.entered = True
                r.attacks += 1
            self.press('超鬼王结算')
            r.result_seen = True
            r.result_absent = 0
            self.phase('RESULT')
            return True
        if r.result_seen:
            r.result_absent += 1
            if r.result_absent < 2:
                return True
        return False

    def result_return(self):
        summon = bool(self.hit('召唤鬼王')) and self.label()
        return self.page() or summon, self.count_result(summon)

    def count_result(self, summon=False):
        return self.r.result_seen and bool(summon)

    def lobby(self):
        r = self.r
        if not self.hit('召唤鬼王') or r.active or not self.label():
            return False
        if not self.settings.auto_summon:
            self.stop('summoning disabled; select an existing boss manually')
        elif not r.summon_intent and self.press('召唤鬼王', limit=1):
            r.waiting_summon = r.summon_intent = True
            self.phase('SUMMON')
        return True


class UltraHandler(ManualHandler):
    policy = Spec('超鬼王', ('挑战',), (), attempts=6, label='超鬼王')
    screens_type = UltraScreens
