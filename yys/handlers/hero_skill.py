"""英杰技能本的升级、重置和无票退出。"""
from dataclasses import replace
from functools import lru_cache
from maaplus import CONTINUE

from ..logic import explain
from ..steps import boxes, now, region_box, wait_for
from ..presets import HERO_SKILL_PRESET_ENTRY
from ..ui import any_hit, click, click_any, GROUPS, locator
from ..ui.screens.hero.hero_skill_challenge import HeroSkillChallengeUI
from ..ui.screens.hero.hero_skill_upgrade import HeroSkillUpgradeUI
from .dungeon import DungeonHandler, HeroHook, Hook, Phase


REWARD_CONFIRM = ('技能确定', '梦墟确定')


@lru_cache(maxsize=16)
def stage_number_at(y):
    return replace(HeroSkillChallengeUI.关卡序号, roi=(1165, y + 13, 38, 39))


def current_stage(tick):
    if tick.match(HeroSkillChallengeUI.敌方阵容预览):
        return None
    rings = boxes(tick.match(HeroSkillChallengeUI.当前关卡边框))
    if len(rings) != 1:
        return None
    value = tick.match(stage_number_at(rings[0][1])).text
    if value and value.isascii() and value.isdigit() and 1 <= int(value) <= 99:
        return int(value)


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


def selected_reward(tick):
    if tick.match(HeroSkillUpgradeUI.首张奖励已选):
        return True
    if tick.match(HeroSkillUpgradeUI.首张奖励未选):
        return False
    return None


def select_reward(s, group, area, timeout):
    started = now(s.tick)
    submitting = False
    while any_hit(s.tick, group, REWARD_CONFIRM):
        if not submitting:
            selected = selected_reward(s.tick)
            if selected is not None:
                yield from confirm_visible_reward(s, group, area, selected)
                return
            submitting = bool(s.tick.match(HeroSkillUpgradeUI.首张奖励提交中))
        elapsed = now(s.tick) - started
        if submitting and elapsed >= timeout:
            raise TimeoutError('英杰技能奖励提交后未确认结果')
        if not submitting and elapsed >= 1000:
            # Older reward layouts use the original first-card target.
            s.tick.click_area(area)
            settle_until = now(s.tick) + 800
            yield CONTINUE
            while now(s.tick) < settle_until:
                if s.tick.match(HeroSkillUpgradeUI.首张奖励提交中):
                    break
                if s.tick.match(HeroSkillUpgradeUI.首张奖励已选) and any_hit(s.tick, group, REWARD_CONFIRM):
                    break
                yield CONTINUE
            if s.tick.match(HeroSkillUpgradeUI.首张奖励提交中):
                submitting = True
                continue
            selected = selected_reward(s.tick)
            if selected is not None:
                yield from confirm_visible_reward(s, group, area, selected)
            else:
                click_any(s.tick, group, REWARD_CONFIRM)
                yield CONTINUE
            return
        yield CONTINUE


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
            yield from wait_for(s, lambda tick: not any_hit(tick, group, ('判断无门票', '技能满级')), 1800)
            return Hook.STOP
        if any_hit(s.tick, group, ('确认重置', *REWARD_CONFIRM)):
            if not self.settings.upgrade_skill:
                raise RuntimeError('Skill upgrade/reset disabled; dialog left for review')
            if click(s.tick, group, '确认重置'):
                yield CONTINUE
                return Hook.HANDLED
            area = region_box(GROUPS[group].DATA['技能选择区域'])
            yield from select_reward(s, group, area, self.settings.wait_timeout_ms)
            return Hook.HANDLED
        return Hook.NONE


class HeroSkillHandler(DungeonHandler):
    max_misses = 4
    preset_entry = HERO_SKILL_PRESET_ENTRY

    def stage_within_limit(self, s, run):
        limit = self.settings.stage_limit
        if not limit:
            return True
        if not (yield from wait_for(s, current_stage, self.settings.wait_timeout_ms)):
            raise TimeoutError('未确认英杰技能本当前挑战关卡，请检查是否停在关卡预览')
        stage = current_stage(s.tick)
        if stage != s.state.get('hero_skill_stage'):
            s.state['hero_skill_stage'] = stage
            explain(s.tick, f'已确认英杰技能本第 {stage} 关，最高第 {limit} 关', stage=stage, stage_limit=limit)
        if stage > limit:
            run.reason = f'当前第 {stage} 关，已超过设定的最高第 {limit} 关'
            return False
        return True

    def start(self, s, run):
        if not (yield from self.stage_within_limit(s, run)):
            return self.cleanup
        return (yield from super().start(s, run))

    def battle(self, s, run):
        if run.completed < self.settings.times and not (yield from self.stage_within_limit(s, run)):
            return self.cleanup
        return (yield from super().battle(s, run))

    def observe_challenge(self, tick):
        limit = self.settings.stage_limit
        stage = current_stage(tick)
        if limit and (stage is None or stage > limit):
            raise RuntimeError('英杰技能本开打前未确认关卡在设定范围内')
        selection = super().observe_challenge(tick)
        if stage is not None:
            selection['stage'] = stage
        return selection

    def make_hook(self):
        return SkillHook(self.spec.group, self.settings)
