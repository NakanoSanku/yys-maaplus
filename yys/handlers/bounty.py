"""Task-local policies, state and execution for bounty."""
from dataclasses import dataclass, field
import re
import numpy as np
from yys.ui import GROUPS, click, locator
from maaplus import CONTINUE, point
from yys.decisions import steady_box
from yys.dungeon_choices import BOUNTY_ROUTES
from yys.handlers.common import center, settle, Handler, HandlerRun, ScrollProgress, Status, navigate
from yys.navigation import Scene, detect_scene_among
from yys.steps import StableButton, auto_battle_step, now, ocr_rows, prepare_step
from yys.steps import Outcome, step, wait_for
from yys.steps import boxes as match_boxes
from yys.ui.screens.bounty.bounty_locations import BountyTargetUI, LOCATION_ROW_LABELS, is_location


CARD_COLUMNS = (244, 512, 780, 1048)
LOCATION_SWIPE = ((730, 505), (730, 250))
LOCATION_SWIPE_RETRY = ((880, 513), (880, 270))
RETURN_SCENES = (Scene.BOUNTY_FRAGMENT, Scene.SECRET, Scene.EXPLORE, Scene.COURTYARD)
BOUNTY_PANEL = locator('bounty_list', '悬赏封印界面')
CLAIM_BUTTON = locator('bounty_list', '悬赏领取')
RECEIPT = ('reward_dialog', '悬赏封印_获得奖励')


def location(forwards, fragments, secrets):
    for kind, markers in (('fragment', fragments), ('secret', secrets)):
        matched = []
        for marker in markers:
            row = center(marker)[1]
            nearby = [box for box in forwards if abs(center(box)[1] - row) <= 28]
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
    return match_boxes(tick.match(locator('悬赏封印', key)))


def cards(tick):
    rewards = boxes(tick, '勾协图色')
    if not rewards:
        return []
    config = GROUPS['悬赏封印'].DATA
    return discover(rewards, boxes(tick, '悬赏_自己进度已满'),
                    offset=config['勾协图色']['cardOffset'], x_range=config['勾玉奖励完整卡片X范围'])


def unfinished_progress(tick):
    progress = {}
    for text, box in ocr_rows(tick.match(locator('bounty_list', '委托进度'))):
        ratio = re.fullmatch(r'([0-9]+)\s*/\s*([0-9]+)', text)
        if ratio is None or int(ratio[1]) >= int(ratio[2]):
            continue
        x, _ = center(box)
        column = next((column for column in CARD_COLUMNS if abs(x - column) <= 24), None)
        if column is not None:
            progress.setdefault(column, []).append((int(ratio[1]), int(ratio[2])))
    return progress


def unfinished_viewport(tick):
    progress = unfinished_progress(tick)
    if len(progress) == len(CARD_COLUMNS):
        return tuple(tuple(sorted(progress[column])) for column in CARD_COLUMNS)


def owned_cards(tick):
    progress = unfinished_progress(tick)
    full = boxes(tick, '悬赏_自己进度已满') if progress else ()
    return [BountyCard(column, (column - 25, 235, 50, 60)) for column in CARD_COLUMNS
            if len(progress.get(column, ())) == 1 and all(abs(center(box)[0] - column) > 120 for box in full)]


def wait_for_claim(s):
    """Confirm a button or a rendered viewport, with a fallback for late controls."""
    receipt = locator(*RECEIPT)
    deadline = now(s.tick) + 1500
    previous = ()
    previous_progress = None
    while True:
        hit = s.tick.match(CLAIM_BUTTON)
        ready = s.tick.match(BOUNTY_PANEL) and not s.tick.match(receipt)
        expired = now(s.tick) >= deadline
        if ready and hit and hit.box:
            current = (hit.box,)
            if expired or steady_box(previous, current) is not None:
                return hit
            previous = current
        else:
            previous = ()
        if expired:
            return None
        progress = unfinished_viewport(s.tick) if ready and not hit else None
        if progress is not None and progress == previous_progress:
            return None
        previous_progress = progress
        yield CONTINUE


def destination(tick, route='auto'):
    forwards = boxes(tick, '前往')
    if not forwards:
        return None
    if route != 'secret':
        fragments = match_boxes(tick.match(BountyTargetUI.式神碎片地点))
        if selected := location(forwards, fragments, ()):
            return selected
    if route != 'fragment':
        return location(forwards, (), match_boxes(tick.match(BountyTargetUI.秘闻地点)))
    return None


def location_is_open(tick):
    if tick.match(locator('bounty_locations', '现世')) or tick.match(locator('bounty_list', '线索')):
        raise RuntimeError('Present-world/locked-clue bounty: no verified exit; stopped')
    return is_location(tick)


def location_rows(tick):
    image = tick.image
    if not isinstance(image, np.ndarray) or image.shape != (720, 1280, 3) or not boxes(tick, '前往'):
        return None
    # Sample the route labels and names between the animated portrait and buttons.
    left, top, right, bottom = LOCATION_ROW_LABELS
    return image[top:bottom:2, left:right:2, 1].astype(np.int16)


def location_scroll_progress(before, previous, current):
    if before is None or previous is None or current is None or np.abs(previous - current).mean() > 1:
        return ScrollProgress.UNCONFIRMED
    difference = np.abs(before - current).mean()
    if difference >= 8:
        return ScrollProgress.MOVED
    if difference <= 1 and np.abs(before - previous).mean() <= 1:
        return ScrollProgress.UNCHANGED
    return ScrollProgress.UNCONFIRMED


def wait_for_scrolled_destination(s, route, before, timeout):
    return_deadline = now(s.tick) + max(timeout, 1000)
    settle_deadline = None
    previous = None
    previous_rows = None
    while True:
        tick = s.tick
        visible = location_is_open(tick)
        if not visible or tick.state.pop('network_resumed_from', None) is not None:
            before = previous = previous_rows = settle_deadline = None
        moment = now(tick)
        if not visible:
            if moment >= return_deadline:
                raise TimeoutError('滑动后未重新确认悬赏地点列表')
            yield CONTINUE
            continue
        if settle_deadline is None:
            settle_deadline = moment + 1000
        selected = destination(tick, route)
        if selected and previous and selected[0] == previous[0]:
            if steady_box((previous[1],), (selected[1],)) is not None:
                return selected, ScrollProgress.UNCONFIRMED
        current_rows = location_rows(tick) if before is not None and selected is None else None
        if moment >= settle_deadline:
            return None, location_scroll_progress(before, previous_rows, current_rows)
        previous, previous_rows = selected, current_rows
        yield CONTINUE


def open_destination(s, navigator, selected, timeout):
    kind, box = selected
    target = Scene.BOUNTY_FRAGMENT if kind == 'fragment' else Scene.SECRET
    if not s.tick.click_area(box):
        raise RuntimeError('悬赏地点「前往」点击失败')
    yield CONTINUE
    # The jump can briefly display the exploration map before the intended stage opens.
    if not (yield from wait_for(s, lambda tick: detect_scene_among(navigator, tick, (target,)), timeout)):
        raise TimeoutError(f'悬赏跳转后未确认「{target.value}」')


def fight(s, kind, settings, navigator, run):
    run.set_phase(s, 'START')
    buttons = (('悬赏封印', '式神碎片挑战'),) if kind == 'fragment' else (
        ('secret_challenge', '体力挑战'), ('秘闻副本', '秘闻挑战'), ('秘闻副本', '挑战'))
    yield from s.wait_any(*(locator(group, key) for group, key in buttons), timeout=settings.wait_timeout_ms)
    if not any(click(s.tick, group, key) for group, key in buttons):
        raise RuntimeError('悬赏挑战按钮已消失')
    run.set_phase(s, 'STARTING')
    started = now(s.tick)
    entry_limit = settings.start_wait_seconds * 1000 or settings.wait_timeout_ms
    prepare = StableButton()
    automatic = StableButton()
    outcome = Outcome.NONE
    entered = False
    previous_return = None
    while True:
        yield CONTINUE
        tick = s.tick
        moment = now(tick)
        if (paused_at := tick.state.pop('network_resumed_from', None)) is not None:
            started += max(0, moment - max(started, paused_at))
            previous_return = None
            prepare.since = automatic.since = None
        if outcome is not Outcome.NONE and moment - started > settings.wait_timeout_ms:
            run.reason = '悬赏结算后未确认返回'
            return Outcome.NONE
        if entered and outcome is Outcome.NONE and moment - started > settings.battle_timeout_ms:
            run.reason = '悬赏入战后等候结算超时'
            return Outcome.NONE

        result = step(tick, success=('胜利结算', '通用达摩奖励'), failure=('失败结算通用',))
        can_battle = result is Outcome.NONE and outcome is Outcome.NONE
        preparing = can_battle and prepare_step(tick, prepare, settings.prepare_stable_ms)
        in_battle = can_battle and (preparing or tick.match(locator('准备', '检测在战斗场景'))
                                    or tick.match(locator('自动战斗', '战斗界面鬼火8')))
        if not entered and (in_battle or result in (Outcome.SUCCESS, Outcome.FAILURE, Outcome.INTERMEDIATE)):
            entered = True
            started = moment
            run.attacks += 1
            run.confirmed_challenge = {'route': kind}
            run.set_phase(s, 'BATTLE')
            s.state['battle_attacks'] = run.attacks

        if not entered and moment - started >= entry_limit:
            run.reason = f'点击悬赏挑战后 {entry_limit / 1000:g} 秒内未确认入战'
            return Outcome.NONE
        if result is not Outcome.NONE:
            previous_return = None
            if outcome is Outcome.NONE and result in (Outcome.SUCCESS, Outcome.FAILURE):
                outcome = result
                started = moment
                run.set_phase(s, 'SETTLEMENT' if outcome is Outcome.SUCCESS else 'FAILED_SETTLEMENT')
            elif outcome is Outcome.NONE and result is Outcome.INTERMEDIATE:
                run.set_phase(s, 'SETTLEMENT')
            continue
        if in_battle:
            previous_return = None
            run.set_phase(s, 'BATTLE')
            if not preparing:
                auto_battle_step(tick, automatic)
            continue

        if entered:
            scene = detect_scene_among(navigator, tick, RETURN_SCENES)
            if scene is not None and scene is previous_return:
                if outcome is Outcome.NONE:
                    run.reason = f'已确认悬赏入战，返回「{scene.value}」后未见结算'
                return outcome
            previous_return = scene


@dataclass
class BountyRun(HandlerRun):
    attacks: int = 0
    completed: int = 0
    claimed: int = 0
    progress_target = None  # settings.times limits attempts, not confirmed wins.
    viewport: int = 0
    skipped: set[tuple[int, int]] = field(default_factory=set)
    card: BountyCard | None = None
    kind: str = ''
    outcome: Outcome = Outcome.NONE
    battle_phase: str | None = None
    confirmed_challenge: dict[str, str] | None = None
    reason: str = ''

    def set_phase(self, s, phase):
        self.battle_phase = s.state['battle_phase'] = phase


class BountyHandler(Handler):
    run_type = BountyRun

    @property
    def current_phase(self):
        return self.last_run.battle_phase if self.last_run else None

    def start(self, s, run):
        mode = self.settings.mode
        attack_limit = run.attacks >= self.settings.times
        run.set_phase(s, 'BOUNTY_DISCOVER')
        yield from navigate(s, self.navigator, Scene.BOUNTY)
        if claim := (yield from wait_for_claim(s)):
            run.set_phase(s, 'BOUNTY_CLAIM')
            if not claim.click(resolver=point.center):
                raise RuntimeError('点击悬赏领取按钮失败')
            yield CONTINUE
            timeout = self.settings.wait_timeout_ms
            yield from s.wait(locator(*RECEIPT), timeout=timeout)

            def claimed_button_gone(tick):
                return (tick.match(BOUNTY_PANEL)
                        and steady_box((claim.box,), match_boxes(tick.match(CLAIM_BUTTON))) is None)

            yield from settle(s, RECEIPT[0], RECEIPT[1:], claimed_button_gone, timeout)
            run.claimed += 1
            self.explain(s, f'已领取第 {run.claimed} 项悬赏奖励', claimed=run.claimed)
            if mode == 'claim_only':
                run.completed = run.claimed
            return self.start
        if not attack_limit and mode != 'claim_only':
            candidates = owned_cards(s.tick) if mode == 'fight_owned' else cards(s.tick)
            run.card = next((card for card in candidates if (run.viewport, card.identity) not in run.skipped), None)
            if run.card is not None:
                if not s.tick.click_area(run.card.area):
                    raise RuntimeError('悬赏委托点击失败')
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
        run.set_phase(s, 'BOUNTY_LOCATION')
        timeout = self.settings.wait_timeout_ms
        if not (yield from wait_for(s, location_is_open, timeout)):
            raise TimeoutError('未确认悬赏地点列表')
        route = self.settings.route
        selected = destination(s.tick, route)
        has_moved = False
        unchanged = 0
        for attempt in range(self.settings.max_scrolls):
            if selected:
                break
            before = location_rows(s.tick)
            points = LOCATION_SWIPE_RETRY if unchanged % 2 else LOCATION_SWIPE
            accepted = s.tick.swipe(points, duration=1200)
            yield CONTINUE
            selected, progress = yield from wait_for_scrolled_destination(s, route, before if accepted else None, timeout)
            if progress is ScrollProgress.UNCHANGED:
                unchanged += 1
            else:
                has_moved = progress is ScrollProgress.MOVED
                unchanged = 0
            if has_moved and unchanged >= 2:
                self.explain(s, '悬赏地点列表连续两次滑动后位置未变', scrolls=attempt + 1)
                break
        if selected is None:
            run.skipped.add((run.viewport, run.card.identity))
            yield from navigate(s, self.navigator, Scene.BOUNTY)
            return self.start
        yield from open_destination(s, self.navigator, selected, timeout)
        run.kind = selected[0]
        category = '式神碎片' if run.kind == 'fragment' else '秘闻挑战'
        self.explain(s, f'已进入悬赏「{category}」地点')
        return self.battle

    def battle(self, s, run):
        run.outcome = yield from fight(s, run.kind, self.settings, self.navigator, run)
        if run.outcome is Outcome.NONE:
            return self.finish(Status.FAILED, run.reason, attacks=run.attacks, victories=run.completed,
                               claimed=run.claimed)
        return self.return_from_battle

    def return_from_battle(self, s, run):
        run.set_phase(s, 'BOUNTY_RETURN')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        if run.outcome is Outcome.FAILURE:
            return self.finish(Status.FAILED, '悬赏挑战战败', attacks=run.attacks, victories=run.completed,
                               claimed=run.claimed)
        run.completed += 1
        run.viewport = 0  # Reopening the list starts on its first cards.
        return self.start

    def cleanup(self, s, run):
        run.set_phase(s, 'BOUNTY_RETURN')
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        status = Status.COMPLETED if run.attacks or run.claimed else Status.SKIPPED
        if self.settings.mode == 'claim_only':
            reason = f'已领取 {run.claimed} 项悬赏奖励' if run.claimed else '没有可领取的悬赏奖励'
            victories = 0
        else:
            exhausted = ('没有剩余可执行的已接悬赏' if self.settings.mode == 'fight_owned'
                         else '没有剩余可执行的勾玉悬赏')
            if self.settings.route != 'auto':
                exhausted += f'（{BOUNTY_ROUTES[self.settings.route]}）'
            reason = ('已完成设定的悬赏进攻次数' if run.attacks >= self.settings.times
                      else exhausted)
            victories = run.completed
        return self.finish(status, reason, attacks=run.attacks, victories=victories, claimed=run.claimed)
