"""From the guild's Yin Realm entry to a single challenge submission."""
from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import YINJIE_PRESET_ENTRY, YINJIE_PRESET_PANEL, apply, wait_for
from ..ui import click, locator
from ..ui.screens.guild.yinjie_challenge import YinjieChallengeUI, challenge_open
from .common import Handler, Status, navigate


class YinjieHandler(Handler):
    def start(self, s, run):
        if not self.settings.preset_enabled:
            return self.finish(Status.SKIPPED, '请先为阴界之门选择队伍预设')

        self.explain(s, '从阴阳寮进入阴界之门')
        try:
            yield from navigate(s, self.navigator, Scene.YINJIE_CHALLENGE, self.settings.wait_timeout_ms)
        except TimeoutError as exc:
            if self.navigator.detect(s.tick) is Scene.GUILD:
                return self.finish(Status.SKIPPED, '阴阳寮左上未找到可进入的阴界之门')
            raise TimeoutError('未能打开阴界之门挑战窗口') from exc

        preset = self.settings.preset
        self.explain(s, f'核对阴界之门队伍预设 · {preset}')
        yield from apply(s, preset, entry=YINJIE_PRESET_ENTRY)

        panel = locator('preset', YINJIE_PRESET_PANEL)

        def ready(tick):
            return (challenge_open(tick) and not tick.match(panel)
                    and tick.match(YinjieChallengeUI.挑战))

        if not (yield from wait_for(s, ready, self.settings.wait_timeout_ms)):
            raise TimeoutError('队伍已出战，未识别到可点击的阴界之门挑战按钮')

        self.explain(s, '队伍已出战，点击阴界之门挑战')
        click(s.tick, 'yinjie_challenge', '挑战')
        yield CONTINUE
        return self.finish(reason='已点击阴界之门挑战', preset=preset, challenge_clicked=True)
