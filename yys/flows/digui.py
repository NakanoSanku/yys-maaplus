from datetime import datetime, timedelta, timezone
from maaplus import CONTINUE, NavigationState
from ..decisions import choose_digui, daily_target
from ..navigation import Scene
from ..steps import apply, boxes, Outcome, share, stable, wait_for
from ..ui import any_hit, click, locator
from ..ui.digui import CARDS, marker
from .common import Flow, navigate, Status
from .dungeon import challenge, fight, lock


# ── 地鬼选择 ────────────────────────────────────────────────────

def available(s):
    for _ in range(3):
        click(s.tick, 'digui_filter', '今日挑战')
        yield from s.sleep(800)
        count = min(3, len(boxes(s.tick.match(locator('digui_filter', '未选择')))))
        if count:
            return count
        yield from s.sleep(600)
    return 0


def hot_list(s):
    for _ in range(5):
        if any_hit(s.tick, 'digui_filter', ('热门',)):
            return
        if not click(s.tick, 'digui_filter', '热门一'):
            click(s.tick, 'digui_filter', '筛选')
        yield from s.sleep(800)
    raise TimeoutError('Digui hot list not visible')


def scroll(s, lower):
    points = [(1000, 648), (1000, 211)]
    s.tick.swipe(points if lower else points[::-1], duration=600)
    yield from s.sleep(1000)


class Selection:
    def __init__(self, extreme):
        self.extreme = extreme
        self.bounty_checked = not extreme
        self.selected = set()
        self.rejected = set()
        self.bounties = set()
        self.lower = False

    def visible(self, tick, page, bounty_only):
        cards = []
        for card in CARDS[page]:
            index = card['index']
            bounty = bool(tick.match(marker('bounty', page, index)))
            challenge = bool(tick.match(marker('challenge', page, index)))
            if bounty_only and bounty:
                self.bounties.add(index)
            cards.append((index, challenge, bounty))
        return choose_digui(cards, self.selected, self.rejected, self.bounties, bounty_only=bounty_only)

    def find(self, s):
        yield from hot_list(s)
        if self.lower:
            yield from scroll(s, False)
            self.lower = False
        if not self.bounty_checked:
            for page in (0, 1):
                if page:
                    yield from scroll(s, True)
                    self.lower = True
                index = self.visible(s.tick, page, True)
                if index is not None:
                    return page, index
            yield from scroll(s, False)
            self.lower = False
            self.bounty_checked = True
        index = self.visible(s.tick, 0, False)
        if index is not None:
            return 0, index
        pending = {0, 1, 2} - self.selected - self.rejected - self.bounties
        if pending:
            yield from scroll(s, False)
            return None
        yield from scroll(s, True)
        self.lower = True
        index = self.visible(s.tick, 1, False)
        return (1, index) if index is not None else None


def difficulty(s, extreme):
    if extreme:
        if not any_hit(s.tick, 'digui_challenge', ('普',)):
            click(s.tick, 'digui_challenge', '极')
            yield from s.sleep(800)
        return
    if not any_hit(s.tick, 'digui_challenge', ('极',)) and click(s.tick, 'digui_challenge', '普'):
        yield from s.sleep(800)
    for _ in range(8):
        if any_hit(s.tick, 'digui_challenge', ('一级',)):
            return
        hit = s.tick.match(locator('digui_challenge', '滑块'))
        if not hit:
            return  # source also tolerates a missing slider
        box = yield from stable(s, locator('digui_challenge', '滑块'))
        if box is None:
            return
        s.tick.swipe([(box[0] + box[2] // 2, box[1] + box[3] // 2), (83, 289)], duration=300)
        yield from s.sleep(800)


# ── 任务脚本 ────────────────────────────────────────────────────

def challenge_hour():
    return datetime.now(timezone(timedelta(hours=8))).hour >= 6


class DiguiFlow(Flow):
    @property
    def completed(self):
        return self.result.details.get('completed', 0) if self.result else 0

    def run(self, s):
        self.result = None
        if not challenge_hour():
            return self.finish(Status.SKIPPED, '地域鬼王 06:00–24:00 only', completed=0)
        config = self.settings
        remaining = yield from available(s)
        target = daily_target(config.times, remaining)
        selection = Selection(config.extreme)
        count = 0
        attacks = 0
        preset_done = not config.preset_enabled
        shared = False
        reason = ''
        failed = False
        while count < target and remaining > 0:
            chosen = yield from self.select(s, selection)
            if chosen is None:
                reason = 'No challenge card after five selection passes'
                failed = True
                break
            page, index = chosen
            yield from difficulty(s, config.extreme)
            if not preset_done:
                yield from apply(s, config.preset)
                preset_done = True
            yield from lock(s, '地域鬼王', ('地鬼解锁',), ('地鬼上锁',), config.wait_timeout_ms)
            for retry in range(config.failure_retries + 1):
                s.tick.state['battle_attacks'] = attacks
                result = yield from fight(s, config,
                    page=lambda tick: any_hit(tick, 'digui_challenge', ('地鬼挑战按钮', '地鬼上锁')),
                    start=lambda session: challenge(session, '地域鬼王', ('地鬼挑战按钮',)),
                    success=('通用达摩奖励',), max_misses=3)
                attacks += int(result.entered)
                if result.outcome is Outcome.SUCCESS:
                    count += 1
                    if config.share_reward and not shared:
                        shared = yield from share(s, '地域鬼王', '分享战绩', config.wait_timeout_ms)
                    break
                if result.outcome is not Outcome.FAILURE or retry == config.failure_retries:
                    reason = result.reason or 'failure retry limit reached'
                    failed = True
                    break
            yield from navigate(s, self.navigator, Scene.DIGUI, config.wait_timeout_ms)
            if failed or count >= target:
                break
            old_remaining = remaining
            remaining = yield from available(s)
            if remaining >= old_remaining:
                selection.rejected.add(index)
        yield from navigate(s, self.navigator, Scene.COURTYARD, config.wait_timeout_ms)
        return self.finish(Status.FAILED if failed else Status.COMPLETED, reason,
                           completed=count, attacks=attacks, remaining=remaining, target=target)

    def select(self, s, selection):
        for _ in range(5):
            chosen = yield from selection.find(s)
            if chosen is None:
                continue
            page, index = chosen
            target = marker('challenge', page, index)
            for _ in range(3):
                box = yield from stable(s, target, 3000)
                if box is None:
                    continue
                s.tick.state['digui_target'] = target
                self.navigator.ensure(Scene.DIGUI_CHALLENGE, s.tick)
                yield CONTINUE
                if (yield from wait_for(s, lambda tick: any_hit(tick, 'digui_challenge',
                        ('地鬼挑战按钮', '地鬼上锁', '地鬼解锁')), 3000)):
                    selection.selected.add(index)
                    if index in selection.bounties:
                        selection.bounty_checked = True
                    return chosen
            selection.rejected.add(index)
        return None
