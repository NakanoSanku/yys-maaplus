"""Task-local policies, state and execution for bounty."""
from dataclasses import dataclass
from yys.ui import GROUPS, locator
from maaplus import CONTINUE
from yys.flows.common import center, press, Flow, Status, navigate
from yys.navigation import Scene
from yys.steps.common import StableButton, auto_battle_step, now, prepare_step
from yys.steps.settlement import Outcome, step
from enum import Enum, auto


def location(forwards, fragments, secrets):
    for kind, markers in (('fragment', fragments), ('secret', secrets)):
        matched = []
        for marker in markers:
            row = center(marker)[1]
            nearby = [box for box in forwards if abs(center(box)[1] - row) <= 55]
            if nearby:
                matched.append(min(nearby, key=lambda box: abs(center(box)[1] - row)))
        if matched:
            return kind, min(matched, key=lambda box: center(box)[1])
    # Unknown location fallback in Auto.js is intentionally excluded: no blind travel.
    return None


@dataclass(frozen=True)
class BountyCard:
    identity: int
    area: tuple


def discover(rewards, full_progress, *, offset=(-71.5, -384.5, 28.5, -232.5), x_range=(100, 1180)):
    result = []
    for reward in sorted(rewards, key=lambda box: center(box)[0]):
        x, y = center(reward)
        if not x_range[0] <= x <= x_range[1]:
            continue
        if any(abs(center(progress)[0] - x) <= 120 and progress[1] + progress[3] < y
               for progress in full_progress):
            continue
        if any(abs(card.identity - x) < 80 for card in result):
            continue
        left, top = max(0, int(x + offset[0])), max(0, int(y + offset[1]))
        right, bottom = min(1280, int(x + offset[2])), min(720, int(y + offset[3]))
        if right > left and bottom > top:
            result.append(BountyCard(round(x), (left, top, right - left, bottom - top)))
    return result


def may_accept(*, owned, currency, cost):
    # Discovering an owned bounty never means clicking a collaboration invitation.
    return not owned and currency == 'free' and type(cost) is int and cost == 0


def boxes(tick, key):
    hit = tick.match(locator('悬赏封印', key))
    return hit.boxes or ((hit.box,) if hit.box else ())


def cards(tick):
    config = GROUPS['悬赏封印'].DATA
    return discover(boxes(tick, '勾协图色'), boxes(tick, '悬赏_自己进度已满'),
                    offset=config['勾协图色']['cardOffset'], x_range=config['勾玉奖励完整卡片X范围'])


def destination(tick):
    return location(boxes(tick, '前往'), boxes(tick, '式神碎片'), boxes(tick, '秘闻挑战地点'))


def fight(s, kind, settings, navigator):
    group, key = ('悬赏封印', '式神碎片挑战') if kind == 'fragment' else ('秘闻副本', '挑战')
    yield from press(s, group, key)
    prepare = StableButton()
    automatic = StableButton()
    started = now(s.tick)
    outcome = Outcome.NONE
    while now(s.tick) - started <= settings.battle_timeout_ms:
        result = step(s.tick, success=('胜利结算', '通用达摩奖励'), failure=('失败结算通用',))
        if result is not Outcome.NONE:
            if result in (Outcome.SUCCESS, Outcome.FAILURE):
                outcome = result
            yield CONTINUE
            continue
        scene = navigator.detect(s.tick)
        if scene in (Scene.BOUNTY_FRAGMENT, Scene.SECRET, Scene.EXPLORE, Scene.COURTYARD):
            if outcome is not Outcome.NONE:
                return outcome
            if now(s.tick) - started > settings.wait_timeout_ms:
                raise RuntimeError('Bounty returned without settlement; attack already recorded')
        if prepare_step(s.tick, prepare, settings.prepare_stable_ms):
            yield CONTINUE
            continue
        auto_battle_step(s.tick, automatic)
        yield CONTINUE
    raise TimeoutError('Bounty battle timed out')


class Phase(Enum):
    DISCOVER = auto()
    LOCATION = auto()
    BATTLE = auto()
    RETURN = auto()


@dataclass
class BountyRun:
    phase: Phase = Phase.DISCOVER
    attacks: int = 0
    completed: int = 0


class BountyFlow(Flow):
    def run(self, s):
        run = BountyRun()
        self.last_run = run
        s.state['battle'] = run
        skipped = set()
        panel_reopened = False
        for viewport in range(2):
            while run.attacks < self.settings.times:
                run.phase = Phase.DISCOVER
                yield from navigate(s, self.navigator, Scene.BOUNTY)
                if viewport == 1 and panel_reopened:
                    s.tick.swipe([(980, 280), (260, 280)], duration=900)
                    yield CONTINUE
                panel_reopened = False
                yield from s.sleep(1500)
                if s.tick.match(locator('bounty_list', '悬赏领取')):
                    yield from press(s, 'bounty_list', '悬赏领取')
                    yield from press(s, 'reward_dialog', '悬赏封印_获得奖励')
                    continue
                owned = cards(s.tick)
                card = next((card for card in owned if (viewport, card.identity) not in skipped), None)
                if card is None:
                    break
                identity = (viewport, card.identity)
                s.tick.click_area(card.area)
                yield CONTINUE
                run.phase = Phase.LOCATION
                yield from s.wait_any(locator('bounty_locations', '发现地点'), locator('bounty_locations', '现世'), locator('bounty_list', '线索'))
                if s.tick.match(locator('bounty_locations', '现世')) or s.tick.match(locator('bounty_list', '线索')):
                    # Unsupported panels are not dismissed with a guessed cross.
                    raise RuntimeError('Present-world/locked-clue bounty: no verified exit; stopped')
                selected = destination(s.tick)
                for _ in range(self.settings.max_scrolls):
                    if selected:
                        break
                    s.tick.swipe([(730, 505), (730, 250)], duration=1200)
                    yield CONTINUE
                    yield from s.sleep(1000)
                    selected = destination(s.tick)
                if selected is None:
                    skipped.add(identity)
                    yield from navigate(s, self.navigator, Scene.BOUNTY)
                    continue
                kind, box = selected
                s.state['bounty_forward'] = box
                target = Scene.BOUNTY_FRAGMENT if kind == 'fragment' else Scene.SECRET
                yield from navigate(s, self.navigator, target)
                run.phase = Phase.BATTLE
                run.attacks += 1
                outcome = yield from fight(s, kind, self.settings, self.navigator)
                run.phase = Phase.RETURN
                yield from navigate(s, self.navigator, Scene.COURTYARD)
                panel_reopened = True
                if outcome is Outcome.FAILURE:
                    self.finish(Status.FAILED, 'bounty battle lost', attacks=run.attacks, victories=run.completed)
                    return
                run.completed += 1
            if run.attacks >= self.settings.times:
                break
            if viewport == 0:
                yield from navigate(s, self.navigator, Scene.BOUNTY)
                s.tick.swipe([(980, 280), (260, 280)], duration=900)
                yield CONTINUE
                yield from s.sleep(1000)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(reason='owned jade-reward bounties inspected', attacks=run.attacks, victories=run.completed)
