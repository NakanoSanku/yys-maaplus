"""业原火阵型设置。"""
from maaplus import CONTINUE
from ..steps import panel
from ..ui import locator
from .battle import BattleHandler, click_config


PRESET_ENTRY = ('solo_challenge', '觉醒御魂预设')


class SougenbiHandler(BattleHandler):
    def configure_challenge(self, session):
        settings = self.settings
        yield from click_config(session, '业原火', '选择' + settings.formation, settings.wait_timeout_ms)
        yield from session.wait(locator('sougenbi_challenge', '业原火式神录'))

    def _preset(self, tick, run):
        application = tick.state.get('preset_application')
        if not application or application.get('done'):
            # The same badge matches on spirit and awakening. A privilege
            # tooltip can also cover it on the actual Sougenbi challenge page.
            if panel(tick) or not self.spec.on_page(tick):
                return CONTINUE
            if not application and not tick.match(locator(*PRESET_ENTRY)):
                return CONTINUE
        return super()._preset(tick, run, entry=PRESET_ENTRY)
