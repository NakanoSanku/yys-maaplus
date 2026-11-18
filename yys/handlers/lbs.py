"""LBS 现世的房间、次数和战斗标记。"""
from ..steps import region_box
from .activities import ManualHandler, Screens, Spec


ROOM_ACTIONS = ('确定', '现世组队', '创建', '策划鼠')


class LBSScreens(Screens):
    def overlays(self):
        if self.hit('无次数'):
            self.stop('no attempts')
            return True
        return False

    def lobby(self):
        if not any(self.hit(key) for key in ROOM_ACTIONS) or self.r.active or not self.label():
            return False
        for key in ROOM_ACTIONS:
            if self.hit(key):
                if not self.settings.create_room:
                    self.stop('room creation disabled; start in an existing room')
                else:
                    self.press(key, limit=6)
                return True
        return False

    def mark_target(self):
        if self.r.gate.click(self.tick, 'battle', '准备_检测在战斗场景',
                             area=region_box(self.settings.mark_region)):
            self.r.marked = True


class LBSHandler(ManualHandler):
    policy = Spec('LBS现世', ('点击挑战',), ('加成结算_图色', '通用达摩奖励'), attempts=6, label='现世')
    screens_type = LBSScreens
