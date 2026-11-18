"""Task-local policies, state and execution for bounty."""
from dataclasses import dataclass, field
from yys.ui import GROUPS, locator
from maaplus import CONTINUE
from yys.decisions import steady_box
from yys.handlers.common import center, press, Handler, HandlerRun, Status, navigate
from yys.navigation import Scene
from yys.steps import StableButton, auto_battle_step, now, prepare_step
from yys.steps import Outcome, step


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
    rewards = boxes(tick, '勾协图色')
    if not rewards:
        return []
    config = GROUPS['悬赏封印'].DATA
    return discover(rewards, boxes(tick, '悬赏_自己进度已满'),
                    offset=config['勾协图色']['cardOffset'], x_range=config['勾玉奖励完整卡片X范围'])


def wait_for_claim(s):
    """Use the opening frames for visible buttons and the settled frame for late ones."""
    claim = locator('bounty_list', '悬赏领取')
    panel = locator('bounty_list', '悬赏封印界面')
    receipt = locator('reward_dialog', '悬赏封印_获得奖励')
    deadline = now(s.tick) + 1500
    previous = ()
    while now(s.tick) < deadline:
        hit = s.tick.match(claim)
        if not (hit and hit.box and s.tick.match(panel)) or s.tick.match(receipt):
            break
        current = (hit.box,)
        if steady_box(previous, current) is not None:
            return True
        previous = current
        yield CONTINUE
    # Keep the settled-page check for buttons that appear at the end of the animation.
    while now(s.tick) < deadline:
        yield CONTINUE
    return bool(s.tick.match(claim))


def destination(tick):
    return location(boxes(tick, '前往'), boxes(tick, '式神碎片'), boxes(tick, '秘闻挑战地点'))


def visible_destination(tick):
    if tick.match(locator('bounty_locations', '现世')) or tick.match(locator('bounty_list', '线索')):
        raise RuntimeError('Present-world/locked-clue bounty: no verified exit; stopped')
    return destination(tick) if tick.match(locator('bounty_locations', '发现地点')) else None


def wait_for_scrolled_destination(s):
    deadline = now(s.tick) + 1000
    previous = None
    while True:
        selected = visible_destination(s.tick)
        if now(s.tick) >= deadline:
            return selected
        if selected and previous and selected[0] == previous[0]:
            if steady_box((previous[1],), (selected[1],)) is not None:
                return selected
        previous = selected
        yield CONTINUE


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
        waiting_for_return = outcome is not Outcome.NONE
        if waiting_for_return or now(s.tick) - started > settings.wait_timeout_ms:
            scene = navigator.detect(s.tick)
            if scene in (Scene.BOUNTY_FRAGMENT, Scene.SECRET, Scene.EXPLORE, Scene.COURTYARD):
                if waiting_for_return:
                    return outcome
                raise RuntimeError('Bounty returned without settlement; attack already recorded')
        if prepare_step(s.tick, prepare, settings.prepare_stable_ms):
            yield CONTINUE
            continue
        auto_battle_step(s.tick, automatic)
        yield CONTINUE
    raise TimeoutError('Bounty battle timed out')


@dataclass
class BountyRun(HandlerRun):
    attacks: int = 0
    completed: int = 0
    claimed: int = 0
    progress_target = None  # settings.times limits attempts, not confirmed wins.
    viewport: int = 0
    skipped: set[tuple[int, int]] = field(default_factory=set)
    panel_reopened: bool = False
    card: BountyCard | None = None
    kind: str = ''
    outcome: Outcome = Outcome.NONE


class BountyHandler(Handler):
    run_type = BountyRun

    def start(self, s, run):
        self.last_run = run
        if run.attacks >= self.settings.times:
            return self.cleanup
        s.state['battle_phase'] = 'DISCOVER'
        yield from navigate(s, self.navigator, Scene.BOUNTY)
        if run.viewport == 1 and run.panel_reopened:
            s.tick.swipe([(980, 280), (260, 280)], duration=900)
            yield CONTINUE
        run.panel_reopened = False
        if (yield from wait_for_claim(s)):
            yield from press(s, 'bounty_list', '悬赏领取')
            yield from press(s, 'reward_dialog', '悬赏封印_获得奖励')
            run.claimed += 1
            return self.start
        run.card = next((card for card in cards(s.tick) if (run.viewport, card.identity) not in run.skipped), None)
        if run.card is not None:
            s.tick.click_area(run.card.area)
            yield CONTINUE
            return self.select_location
        if run.viewport == 1:
            return self.cleanup
        yield from navigate(s, self.navigator, Scene.BOUNTY)
        s.tick.swipe([(980, 280), (260, 280)], duration=900)
        yield CONTINUE
        # The next pass already waits for the claim panel to settle.
        run.viewport = 1
        return self.start

    def select_location(self, s, run):
        s.state['battle_phase'] = 'LOCATION'
        yield from s.wait_any(locator('bounty_locations', '发现地点'),
                              locator('bounty_locations', '现世'), locator('bounty_list', '线索'))
        selected = visible_destination(s.tick)
        for _ in range(self.settings.max_scrolls):
            if selected:
                break
            s.tick.swipe([(730, 505), (730, 250)], duration=1200)
            yield CONTINUE
            selected = yield from wait_for_scrolled_destination(s)
        if selected is None:
            run.skipped.add((run.viewport, run.card.identity))
            yield from navigate(s, self.navigator, Scene.BOUNTY)
            return self.start
        run.kind, box = selected
        s.state['bounty_forward'] = box
        target = Scene.BOUNTY_FRAGMENT if run.kind == 'fragment' else Scene.SECRET
        yield from navigate(s, self.navigator, target)
        return self.battle

    def battle(self, s, run):
        s.state['battle_phase'] = 'BATTLE'
        run.attacks += 1
        s.state['battle_attacks'] = run.attacks
        run.outcome = yield from fight(s, run.kind, self.settings, self.navigator)
        return self.return_from_battle

    def return_from_battle(self, s, run):
        s.state['battle_phase'] = 'RETURN'
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        run.panel_reopened = True
        if run.outcome is Outcome.FAILURE:
            return self.finish(Status.FAILED, 'bounty battle lost', attacks=run.attacks, victories=run.completed)
        run.completed += 1
        return self.start

    def cleanup(self, s, run):
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        status = Status.COMPLETED if run.attacks or run.claimed else Status.SKIPPED
        reason = ('已完成设定的悬赏进攻次数' if run.attacks >= self.settings.times
                  else '没有剩余可执行的勾玉悬赏')
        return self.finish(status, reason, attacks=run.attacks, victories=run.completed, claimed=run.claimed)
