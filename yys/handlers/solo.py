"""从当前挑战页开始单人副本。"""
from .battle import BattleFailed, BattleHandler


class SoloHandler(BattleHandler):
    def _configure(self, tick, run):
        if not self.spec.on_page(tick):
            raise BattleFailed('单人副本需要先停在支持的挑战页；不自动导航或恢复入口')
        return super()._configure(tick, run)
