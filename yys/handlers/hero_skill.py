"""英杰技能本的升级、重置和无票退出。"""
from maaplus import CONTINUE

from ..logic import explain
from ..steps import HERO_SKILL_PRESET_ENTRY, region_box, wait_for
from ..ui import any_hit, click, click_any, GROUPS, locator
from ..ui.screens.hero.hero_skill_upgrade import HeroSkillUpgradeUI
from .dungeon import DungeonHandler, HeroHook, Hook, Phase


REWARD_CONFIRM = ('技能确定', '梦墟确定')


def confirm_visible_reward(s, group, area, selected):
    if not selected:
        for _ in range(3):
            if not s.tick.match(HeroSkillUpgradeUI.首张奖励未选) or not any_hit(s.tick, group, REWARD_CONFIRM):
                return
            s.tick.click_area(area)
            yield CONTINUE
            if (yield from wait_for(s, lambda tick: tick.match(HeroSkillUpgradeUI.首张奖励已选)
                                    and any_hit(tick, group, REWARD_CONFIRM), 800)):
                break
        else:
            raise TimeoutError('未确认英杰技能奖励已选中')
    click_any(s.tick, group, REWARD_CONFIRM)
    yield CONTINUE
    # The outgoing dialog can remain visible while the game accepts the reward.
    yield from wait_for(s, lambda tick: not any_hit(tick, group, REWARD_CONFIRM), 1800)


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
        if any_hit(s.tick, group, ('确认重置', *REWARD_CONFIRM)):
            if not self.settings.upgrade_skill:
                raise RuntimeError('Skill upgrade/reset disabled; dialog left for review')
            if click(s.tick, group, '确认重置'):
                yield CONTINUE
                return Hook.HANDLED
            area = region_box(GROUPS[group].DATA['技能选择区域'])
            selected = bool(s.tick.match(HeroSkillUpgradeUI.首张奖励已选))
            if selected or s.tick.match(HeroSkillUpgradeUI.首张奖励未选):
                yield from confirm_visible_reward(s, group, area, selected)
                return Hook.HANDLED
            yield from s.sleep(1000)
            if not any_hit(s.tick, group, REWARD_CONFIRM):
                return Hook.HANDLED
            s.tick.click_area(area)
            yield from s.sleep(800)
            click_any(s.tick, group, REWARD_CONFIRM)
            yield CONTINUE
            return Hook.HANDLED
        return Hook.NONE


class HeroSkillHandler(DungeonHandler):
    max_misses = 4
    preset_entry = HERO_SKILL_PRESET_ENTRY

    def make_hook(self):
        return SkillHook(self.spec.group, self.settings)
