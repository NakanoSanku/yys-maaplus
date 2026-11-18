"""副本共用：组队战斗生命周期、挑战准备、秘闻与英杰处理器。"""

from dataclasses import dataclass
from enum import auto, Enum
from maaplus import CONTINUE
from ..navigation import Scene
from ..routes import secret_story
from ..steps import (
    apply,
    auto_battle_step,
    lock_team_step,
    Marking,
    now,
    Outcome,
    prepare_step,
    region_box,
    share,
    stable,
    StableButton,
    step,
    switch_buffs,
)
from ..ui import any_hit, click, click_any, GROUPS, locator
from .common import CountedHandler, HandlerRun, navigate, Status


# ── 组队战斗生命周期 ────────────────────────────────────────────
# One battle, shared settlement de-duplication and bounded missed-start retries.

class Phase(Enum):
    START = auto()
    BATTLE = auto()
    RESULT = auto()


class Hook(Enum):
    NONE = auto()
    HANDLED = auto()
    STOP = auto()


@dataclass
class BattleResult:
    outcome: Outcome = Outcome.NONE
    reason: str = ''
    attempts: int = 0
    entered: bool = False


def fight(s, settings, *, page, start, success, max_misses=6,
          hook=None, intermediate=('胜利结算',), member=False):
    phase = Phase.START
    result = BattleResult()
    started = now(s.tick)
    last_click = None
    prepare = StableButton()
    automatic = StableButton()
    victory_seen = False
    while True:
        s.tick.state['battle_phase'] = phase.name
        limit = settings.wait_timeout_ms if phase is Phase.RESULT else settings.battle_timeout_ms
        if now(s.tick) - started > limit:
            raise TimeoutError(f'Battle {phase.name} timed out')
        # Settlement is phase-local: no extra world recognition on idle ticks.
        outcome = step(s.tick, success=success, intermediate=intermediate)
        if outcome is Outcome.INTERMEDIATE and phase is not Phase.RESULT:
            victory_seen = True
        if outcome is not Outcome.NONE:
            if outcome in (Outcome.SUCCESS, Outcome.FAILURE) and phase is not Phase.RESULT:
                result.entered = True
                result.outcome = outcome
                phase = Phase.RESULT
                s.tick.state['battle_phase'] = phase.name
                started = now(s.tick)
            yield CONTINUE
            continue
        if hook and result.outcome is not Outcome.FAILURE:
            action = yield from hook(s, phase)
            if action is Hook.HANDLED:
                continue
            if action is Hook.STOP:
                result.reason = 'gameplay stop condition'
                return result
        on_page = page(s.tick)
        if phase is Phase.RESULT:
            if on_page:
                return result
            yield CONTINUE
            continue
        if prepare_step(s.tick, prepare, settings.prepare_stable_ms):
            result.entered = True
            phase = Phase.BATTLE
            yield CONTINUE
            continue
        if auto_battle_step(s.tick, automatic):
            result.entered = True
            phase = Phase.BATTLE
            yield CONTINUE
            continue
        if not on_page:
            if any_hit(s.tick, 'battle', ('准备_检测在战斗场景',)) or any_hit(s.tick, 'battle', ('副本组队_检测在战斗场景',)):
                result.entered = True
                phase = Phase.BATTLE
            yield CONTINUE
            continue
        if member:
            yield CONTINUE
            continue
        if phase is Phase.BATTLE:
            if victory_seen:
                # Live 2026-11-13 秘闻 first clear: 胜利 screen, then straight back to the
                # challenge page with no 竞速结算/达摩奖励. The win was observed, so count it.
                result.entered = True
                result.outcome = Outcome.SUCCESS
                return result
            raise RuntimeError('Battle returned without a recognized settlement')
        if last_click is not None and now(s.tick) - last_click < 3000:
            yield CONTINUE
            continue
        if result.attempts >= max_misses:
            result.reason = 'challenge unchanged after bounded retries'
            return result
        if (yield from start(s)):
            result.attempts += 1
            last_click = now(s.tick)
        yield CONTINUE


# ── 挑战准备 ────────────────────────────────────────────────────

def lock(s, group, unlocked, locked, timeout, *, allow_missing=False):
    started = now(s.tick)
    while True:
        if allow_missing and not any_hit(s.tick, group, unlocked + locked):
            return
        if not lock_team_step(s.tick, group, unlocked, locked):
            return
        if now(s.tick) - started > timeout:
            raise TimeoutError(f'{group}: could not confirm locked formation')
        yield CONTINUE


def challenge(s, group, keys):
    key = next((key for key in keys if s.tick.match(locator(group, key))), None)
    if key is None:
        return False
    target = yield from stable(s, locator(group, key), 3000)
    if target:
        return click_any(s.tick, group, keys)
    return False


# ── 秘闻/英杰专用钩子 ──────────────────────────────────────────
# Phase-specific dialogs; global interruptions remain in guards.py.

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


# ── 秘闻与英杰 ─────────────────────────────────────────────────

@dataclass
class DungeonRun(HandlerRun):
    completed: int = 0
    attacks: int = 0
    clicks: int = 0
    reason: str = ''
    failed: bool = False


class DungeonHandler(CountedHandler):
    run_type = DungeonRun

    def __init__(self, settings, navigator, spec):
        super().__init__(settings, navigator)
        self.spec = spec

    def start(self, s, run):
        spec = self.spec
        config = self.settings
        if config.preset_enabled:
            yield from apply(s, config.preset)
        yield from lock(s, spec.group, spec.unlocked, spec.locked, config.wait_timeout_ms,
                        allow_missing=spec.key == 'secret')
        yield from switch_buffs(s, config.buffs, True, config.wait_timeout_ms)
        return self.battle

    def battle(self, s, run):
        spec, config = self.spec, self.settings
        if run.completed >= config.times:
            return self.cleanup
        s.tick.state['battle_attacks'] = run.attacks
        marking = Marking(config.mark, config.mark_position)
        hook = SecretHook(marking) if spec.key == 'secret' else HeroHook(spec.key, config)
        result = yield from fight(
            s, config, page=lambda tick: any_hit(tick, spec.group, spec.challenges + spec.locked),
            start=lambda session: challenge(session, spec.group, spec.challenges),
            success=spec.success, hook=hook.run,
            max_misses=4 if spec.key == 'hero_skill' else 6)
        run.attacks += int(result.entered)
        run.clicks += result.attempts
        if result.outcome is not Outcome.SUCCESS:
            run.failed = result.outcome is Outcome.FAILURE or not hook.stop_reason
            run.reason = hook.stop_reason or result.reason or 'battle failed'
            return self.cleanup
        run.completed += 1
        yield from s.sleep(800)
        return self.battle

    def cleanup(self, s, run):
        spec, config = self.spec, self.settings
        yield from switch_buffs(s, config.buffs, False, config.wait_timeout_ms)
        if spec.key == 'secret' and config.share_reward and run.completed and not run.failed:
            yield from share(s, spec.group, '分享', config.wait_timeout_ms)
        yield from navigate(s, self.navigator, Scene.EXPLORE, config.wait_timeout_ms)
        return self.finish(Status.FAILED if run.failed else Status.COMPLETED, run.reason,
                           completed=run.completed, attacks=run.attacks, challenge_clicks=run.clicks,
                           target=config.times)
