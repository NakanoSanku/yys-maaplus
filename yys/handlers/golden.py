"""黄金之河的关卡和跳过剧情。"""
from .activities import EventScreens, ManualHandler, Spec


SKIP_ACTIONS = ('跳过', '跳过剧情', '跳过获得式神', '确认跳过')


class GoldenScreens(EventScreens):
    def lobby(self):
        if not any(self.hit(key) for key in SKIP_ACTIONS) or not self.label():
            return False
        for key in SKIP_ACTIONS:
            if self.hit(key):
                self.press(key)
                return True
        return False


class GoldenHandler(ManualHandler):
    policy = Spec('活动二', ('挑战OR开启', '遭遇战', '支线', '主线'),
                  ('活动结算', '活动获得奖励', '活动结算蛇皮'), label='黄金之河')
    screens_type = GoldenScreens
