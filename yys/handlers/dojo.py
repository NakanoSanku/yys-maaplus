"""自动道馆的馆主停止条件和专用准备按钮。"""
from .activities import ManualHandler, Screens, Spec


class DojoScreens(Screens):
    continue_on_failure = True

    def overlays(self):
        if self.hit('馆主') and self.label():
            self.stop('馆主 reached')
            return True
        return False


class DojoHandler(ManualHandler):
    policy = Spec('寮突', ('道馆挑战',), ('reward',), attempts=6, label='道馆',
                  failure=('fail', '藏金台阁失败'), prepare_key='道馆准备')
    screens_type = DojoScreens
