"""英杰技能本的升级、重置和无票退出。"""
from maaplus import CONTINUE

from ..logic import explain
from ..steps import HERO_SKILL_PRESET_ENTRY, region_box
from ..ui import any_hit, click, click_any, GROUPS, locator
from .dungeon import DungeonHandler, HeroHook, Hook, Phase


class SkillHook(HeroHook):
    def dialog(self, s, phase):
        group = self.group
        if phase is Phase.RESULT:
            receipt = s.tick.match(locator('hero_skill_challenge', '升级成功'))
            if receipt and receipt.text != s.tick.state.get('hero_skill_last_upgrade'):
                s.tick.state['hero_skill_last_upgrade'] = receipt.text
                explain(s.tick, f'英杰技能升级 · {receipt.text}')
        if any_hit(s.tick, group, ('判断无门票', '技能满级')):
            self.stop_reason = 'no ticket or skill at maximum'
            click_any(s.tick, group, ('红叉', '取消'))
            yield CONTINUE
            return Hook.STOP
        if any_hit(s.tick, group, ('确认重置', '技能确定', '梦墟确定')):
            if not self.settings.upgrade_skill:
                raise RuntimeError('Skill upgrade/reset disabled; dialog left for review')
            if click(s.tick, group, '确认重置'):
                yield CONTINUE
                return Hook.HANDLED
            yield from s.sleep(1000)
            if not any_hit(s.tick, group, ('技能确定', '梦墟确定')):
                return Hook.HANDLED
            s.tick.click_area(region_box(GROUPS[group].DATA['技能选择区域']))
            yield from s.sleep(800)
            click_any(s.tick, group, ('技能确定', '梦墟确定'))
            yield CONTINUE
            return Hook.HANDLED
        return Hook.NONE


class HeroSkillHandler(DungeonHandler):
    max_misses = 4
    preset_entry = HERO_SKILL_PRESET_ENTRY

    def make_hook(self):
        return SkillHook(self.spec.group, self.settings)
