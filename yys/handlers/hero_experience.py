"""英杰经验本的满级和加成提醒处理。"""
from maaplus import CONTINUE

from ..dungeon_choices import HERO_EXPERIENCE_MODES
from ..logic import explain
from ..steps import wait_for
from ..presets import HERO_EXPERIENCE_PRESET_ENTRY
from ..ui import any_hit, click, locator
from .dungeon import DungeonHandler, HeroHook, Hook, PRE_BATTLE


CHALLENGE = 'hero_experience_challenge'
COST = 'hero_experience_cost'
MODE_TOGGLES = {'normal': '五倍未选', 'fivefold': '五倍已选'}


def observed_experience_mode(tick):
    if tick.match(locator(COST, '消耗五勾玉')):
        return None
    modes = [mode for mode, key in MODE_TOGGLES.items() if tick.match(locator(CHALLENGE, key))]
    return modes[0] if len(modes) == 1 else None


def select_experience_mode(s, wanted, timeout):
    observed = observed_experience_mode(s.tick)
    if wanted == 'current' or observed == wanted:
        return observed
    if observed is None:
        if not (yield from wait_for(s, observed_experience_mode, timeout)):
            raise TimeoutError('未确认英杰经验倍率开关')
        observed = observed_experience_mode(s.tick)
        if observed == wanted:
            return observed
    if not click(s.tick, CHALLENGE, MODE_TOGGLES[observed]):
        raise RuntimeError('英杰经验倍率开关已消失')
    yield CONTINUE
    if wanted == 'fivefold':
        confirm = locator(COST, '消耗五勾玉')
        if not (yield from wait_for(s, lambda tick: observed_experience_mode(tick) == wanted
                                    or tick.match(confirm), timeout)):
            raise TimeoutError('未确认五倍倍率或每场 5 勾玉提示')
        if s.tick.match(confirm):
            if not (yield from wait_for(s, lambda tick: tick.match(confirm)
                                        and tick.match(locator(COST, '五勾玉文字'))
                                        and tick.match(locator(COST, '确定')), timeout)):
                raise TimeoutError('未确认英杰五倍每场 5 勾玉及确定按钮')
            click(s.tick, COST, '确定')
            yield CONTINUE
    if not (yield from wait_for(s, lambda tick: observed_experience_mode(tick) == wanted, timeout)):
        raise TimeoutError('点击后未确认英杰经验倍率已切换')
    return wanted


class ExperienceHook(HeroHook):
    def dialog(self, s, phase):
        if phase in PRE_BATTLE:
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

    def battle(self, s, run):
        config = self.settings
        if run.completed < config.times:
            observed = yield from select_experience_mode(s, config.experience_mode, config.wait_timeout_ms)
            if observed and observed != s.state.get('hero_experience_mode'):
                s.state['hero_experience_mode'] = observed
                explain(s.tick, f'已确认英杰经验倍率 · {HERO_EXPERIENCE_MODES[observed]}', experience_mode=observed)
        return (yield from super().battle(s, run))

    def observe_challenge(self, tick):
        expected = self.settings.experience_mode
        observed = observed_experience_mode(tick)
        if expected != 'current' and observed != expected:
            raise RuntimeError('英杰经验本开打前未确认指定倍率')
        selection = super().observe_challenge(tick)
        if observed:
            selection['experience_mode'] = observed
        return selection

    def make_hook(self):
        return ExperienceHook(self.spec.group, self.settings)
