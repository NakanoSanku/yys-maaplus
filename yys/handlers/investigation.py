"""探查入口、提醒确认与返回探索。"""
from ..ui.screens.qiling.qiling_map import QilingMapUI
from .activities import ManualHandler, Screens, Spec


class InvestigationScreens(Screens):
    def label(self):
        return self.tick.match(QilingMapUI.qiling_title)

    def overlays(self):
        r = self.r
        if r.active:
            confirm = next((k for k in ('确定', '继续挑战') if self.hit(k)), None)
            if confirm and (self.hit('不再提醒1') or self.hit('不再提醒2') or r.reminder_ticked):
                if not r.reminder_ticked and self.hit('不再提醒1'):
                    if self.press('不再提醒1'):
                        r.reminder_ticked = True
                elif self.press(confirm):
                    r.reminder_ticked = False
                return True
        return False

    def entry(self):
        if self.r.active or self.page():
            return False
        if self.hit('契灵之境入口') and self.hit('探索主界面加成'):
            self.press('契灵之境入口')
            return True
        return False

    def leave(self):
        if self.hit('探索主界面加成') and self.hit('契灵之境入口'):
            return True
        if self.label():
            self.press('契灵返回')
        return False


class InvestigationHandler(ManualHandler):
    policy = Spec('探查', ('探查按钮',), ('探查结算',), ('探查上锁',), ('探查解锁',), 4, '契灵之境')
    screens_type = InvestigationScreens
