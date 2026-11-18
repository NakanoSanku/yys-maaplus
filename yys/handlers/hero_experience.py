"""英杰经验本的满级和加成提醒处理。"""
from maaplus import CONTINUE

from ..steps import HERO_EXPERIENCE_PRESET_ENTRY
from ..ui import any_hit, click
from .dungeon import DungeonHandler, HeroHook, Hook, Phase


class ExperienceHook(HeroHook):
    def dialog(self, s, phase):
        if phase is Phase.START:
            if self.settings.stop_at_max_level and any_hit(s.tick, self.group, ('御灵等级满',)):
                self.stop_reason = '御灵等级满'
                return Hook.STOP
            if (self.settings.suppress_boost_reminder and any_hit(s.tick, self.group, ('开始挑战',))
                    and click(s.tick, self.group, '未勾选')):
                yield CONTINUE
                return Hook.HANDLED
        return Hook.NONE


class HeroExperienceHandler(DungeonHandler):
    preset_entry = HERO_EXPERIENCE_PRESET_ENTRY

    def make_hook(self):
        return ExperienceHook(self.spec.group, self.settings)
