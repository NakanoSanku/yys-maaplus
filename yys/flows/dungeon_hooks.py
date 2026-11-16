"""Phase-specific dialogs; global interruptions remain in guards.py."""
from maaplus import CONTINUE
from ..ui import any_hit, click, click_any, GROUPS
from ..steps.dungeon_battle import Hook, Phase
from ..steps.observed import region_box
from ..steps.settlement import Outcome, step
from ..routes.dungeons import secret_story


class SecretHook:
    def __init__(self, marking):
        self.marking = marking
        self.stop_reason = ''

    def run(self, s, phase):
        if step(s.tick, success=(), failure=(), intermediate=('秘闻对话',)) is not Outcome.NONE:
            yield CONTINUE
            return Hook.HANDLED
        if secret_story(s.tick):
            yield from s.sleep(2000)
            return Hook.HANDLED
        if phase is Phase.BATTLE and self.marking.step(s.tick):
            yield CONTINUE
            return Hook.HANDLED
        return Hook.NONE


class HeroHook:
    def __init__(self, key, settings):
        self.skill = key == 'hero_skill'
        self.settings = settings
        self.group = '英杰技能本' if self.skill else '英杰经验本'
        self.stop_reason = ''

    def run(self, s, phase):
        group = self.group
        if phase is Phase.BATTLE and (any_hit(s.tick, 'battle', ('准备_检测在战斗场景',))
                or any_hit(s.tick, 'battle', ('副本组队_检测在战斗场景',))):
            # Upgrade/ticket dialogs occur outside the running battle. Resume
            # dialog checks when the battle marker disappears, even if a reward
            # has not yet been observed.
            return Hook.NONE
        if self.skill:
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
        elif phase is Phase.START and self.settings.stop_at_max_level and any_hit(s.tick, group, ('御灵等级满',)):
            self.stop_reason = '御灵等级满'
            return Hook.STOP
        if phase is Phase.START and any_hit(s.tick, group, ('开始挑战',)):
            if not self.skill and self.settings.suppress_boost_reminder and click(s.tick, group, '未勾选'):
                yield CONTINUE
                return Hook.HANDLED
            click(s.tick, group, '开始挑战')
            yield CONTINUE
            return Hook.HANDLED
        return Hook.NONE
