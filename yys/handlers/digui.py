from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from maaplus import CONTINUE
from ..decisions import choose_digui, daily_target
from ..navigation import Scene
from ..steps import DIGUI_PRESET_ENTRY, apply, boxes, now, Outcome, panel, share, stable, wait_for
from ..ui import any_hit, click, locator
from ..ui.digui import CARDS, marker
from .common import CountedHandler, HandlerRun, navigate, Status
from .dungeon import challenge, fight, lock


# ── 地鬼选择 ────────────────────────────────────────────────────

def daily_slots(tick):
    if not tick.match(locator('digui_filter', '今日挑战栏已展开')):
        return None
    remaining = len(boxes(tick.match(locator('digui_filter', '未选择'))))
    locked = bool(tick.match(locator('digui_filter', '第三位需一万声望')))
    return min(3, remaining), locked


def available(s, navigator, timeout):
    next_click = 0

    def read_slots(tick):
        nonlocal next_click
        slots = daily_slots(tick)
        if slots is not None:
            return slots
        if now(tick) >= next_click:
            if click(tick, 'digui_filter', '今日挑战'):
                next_click = now(tick) + 2500
            elif outside_digui(tick):
                navigator.ensure(Scene.DIGUI, tick)

    found = yield from wait_for_selection(s, read_slots, timeout)
    if found is None:
        raise TimeoutError('未确认地域鬼王今日挑战栏已展开，剩余挑战位未知')
    return found


def outside_digui(tick):
    return (tick.match(locator('加成管理', '探索主界面加成'))
            or tick.match(locator('庭院灯笼', '加成')))


def wait_for_selection(s, observe, timeout):
    started = now(s.tick)
    while True:
        current = now(s.tick)
        paused_at = s.tick.state.pop('network_resumed_from', None)
        if paused_at is not None:
            started += max(0, current - max(started, paused_at))
        if s.tick.state.pop('recovered_to_home', False):
            started = current
        if current - started > timeout:
            return None
        result = observe(s.tick)
        if result:
            return result
        yield CONTINUE


def hot_list(s, navigator, timeout):
    next_click = 0

    def open_list(tick):
        nonlocal next_click
        if tick.match(locator('digui_filter', '热门')):
            return True
        if now(tick) >= next_click:
            if click(tick, 'digui_filter', '热门一') or click(tick, 'digui_filter', '筛选'):
                next_click = now(tick) + 1500
            elif outside_digui(tick):
                navigator.ensure(Scene.DIGUI, tick)
        return False

    if not (yield from wait_for_selection(s, open_list, timeout)):
        raise TimeoutError('等待地域鬼王热门列表超时')


def page_marker(page):
    return locator('digui_hot_list', ('热门列表上半', '热门列表下半')[page])


def show_page(s, page):
    hot = locator('digui_filter', '热门')
    rank = page_marker(page)
    if not s.tick.match(hot):
        return False
    if s.tick.match(rank):
        return True
    points = [(1000, 648), (1000, 211)]
    s.tick.swipe(points if page else points[::-1], duration=600)
    yield CONTINUE
    confirmed = yield from stable(s, rank, 1000)
    return confirmed is not None and bool(s.tick.match(hot))


class Selection:
    def __init__(self, extreme):
        self.bounty_checked = not extreme
        self.selected = set()
        self.rejected = set()
        self.bounties = set()

    def visible(self, tick, page, bounty_only):
        indices = [card['index'] for card in CARDS[page]]
        if bounty_only:
            # Remember every visible bounty even when the first one is selected.
            indices = [index for index in indices if tick.match(marker('bounty', page, index))]
            self.bounties.update(indices)
        cards = ((index, bool(tick.match(marker('challenge', page, index))), bounty_only)
                 for index in indices)
        return choose_digui(cards, self.selected, self.rejected, self.bounties, bounty_only=bounty_only)

    def find(self, s):
        if not (yield from show_page(s, 0)):
            return None
        if not self.bounty_checked:
            for page in (0, 1):
                if page and not (yield from show_page(s, page)):
                    return None
                index = self.visible(s.tick, page, True)
                if index is not None:
                    return page, index
            if not (yield from show_page(s, 0)):
                return None
            self.bounty_checked = True
        index = self.visible(s.tick, 0, False)
        if index is not None:
            return 0, index
        pending = {0, 1, 2} - self.selected - self.rejected - self.bounties
        if pending:
            # The list is already at the top. Leave time for unavailable card buttons to load.
            yield from s.sleep(1000)
            return None
        if not (yield from show_page(s, 1)):
            return None
        index = self.visible(s.tick, 1, False)
        return (1, index) if index is not None else None


def difficulty(s, extreme):
    group = 'digui_challenge'
    # The displayed switch names the other mode.
    selected, switch = ('普', '极') if extreme else ('极', '普')
    mode = locator(group, selected)
    if not s.tick.match(mode) and click(s.tick, group, switch):
        yield CONTINUE
        if (yield from stable(s, mode, 3000)) is None:
            raise TimeoutError(f'地域鬼王难度切换到「{switch}」后未确认生效')
    if extreme:
        return
    level_one = locator(group, '一级')
    for _ in range(8):
        if s.tick.match(level_one):
            return
        hit = s.tick.match(locator('digui_challenge', '滑块'))
        if not hit:
            return  # source also tolerates a missing slider
        box = yield from stable(s, locator('digui_challenge', '滑块'))
        if box is None:
            return
        s.tick.swipe([(box[0] + box[2] // 2, box[1] + box[3] // 2), (83, 289)], duration=300)
        swiped_at = now(s.tick)
        yield CONTINUE
        left_to_settle = 800 - (now(s.tick) - swiped_at)
        if left_to_settle > 0 and (yield from stable(s, level_one, left_to_settle)) is not None:
            return


# ── 任务处理器 ─────────────────────────────────────────────────

def challenge_hour():
    return datetime.now(timezone(timedelta(hours=8))).hour >= 6


def preset_challenge_page(tick):
    return (not panel(tick) and tick.match(locator(*DIGUI_PRESET_ENTRY))
            and tick.match(locator('digui_challenge', '地鬼挑战按钮')))


@dataclass
class DiguiRun(HandlerRun):
    remaining: int = 0
    progress_target: int | None = None
    selection: Selection | None = None
    card_index: int | None = None
    completed: int = 0
    attacks: int = 0
    retries: int = 0
    preset_done: bool = False
    shared: bool = False
    failure: str = ''
    limit_reason: str = ''


class DiguiHandler(CountedHandler):
    run_type = DiguiRun

    def start(self, s, run):
        if not challenge_hour():
            return self.finish(Status.SKIPPED, '地域鬼王 06:00–24:00 only', completed=0)
        config = self.settings
        run.remaining, locked = yield from available(s, self.navigator, config.wait_timeout_ms)
        run.progress_target = daily_target(config.times, run.remaining)
        if run.progress_target < config.times:
            run.limit_reason = (f'今日剩余 {run.remaining} 个可挑战位' if run.remaining else '今日可用挑战位已用完')
            if locked:
                run.limit_reason += '，第三个挑战位需 10000 声望'
        run.selection = Selection(config.extreme)
        return self.prepare_challenge

    def prepare_challenge(self, s, run):
        if run.completed >= run.progress_target or run.remaining <= 0:
            return self.cleanup
        config = self.settings
        chosen = yield from self.select(s, run.selection)
        if chosen is None:
            run.failure = 'No challenge card after five selection passes'
            return self.cleanup
        _, run.card_index = chosen
        yield from difficulty(s, config.extreme)
        if config.preset_enabled and not run.preset_done:
            if not (yield from wait_for(s, preset_challenge_page, config.wait_timeout_ms)):
                raise TimeoutError('未确认地域鬼王挑战页和队伍预设入口')
            yield from apply(s, config.preset, entry=DIGUI_PRESET_ENTRY)
            if not (yield from wait_for(s, preset_challenge_page, config.wait_timeout_ms)):
                raise TimeoutError('预设出战后未确认返回地域鬼王挑战页')
            run.preset_done = True
        yield from lock(s, '地域鬼王', ('地鬼解锁',), ('地鬼上锁',), config.wait_timeout_ms)
        run.retries = 0
        return self.battle

    def battle(self, s, run):
        config = self.settings
        s.tick.state['battle_attacks'] = run.attacks
        result = yield from fight(s, config,
            page=lambda tick: any_hit(tick, 'digui_challenge', ('地鬼挑战按钮', '地鬼上锁')),
            start=lambda session: challenge(session, '地域鬼王', ('地鬼挑战按钮',)),
            success=('通用达摩奖励',), max_misses=3)
        run.attacks += int(result.entered)
        if result.outcome is Outcome.SUCCESS:
            run.completed += 1
            if config.share_reward and not run.shared:
                run.shared = yield from share(s, '地域鬼王', '分享战绩', config.wait_timeout_ms)
        elif result.outcome is Outcome.FAILURE and run.retries < config.failure_retries:
            run.retries += 1
            return self.battle
        else:
            run.failure = result.reason or 'failure retry limit reached'
        return self.refresh_cards

    def refresh_cards(self, s, run):
        yield from navigate(s, self.navigator, Scene.DIGUI, self.settings.wait_timeout_ms)
        if run.failure:
            return self.cleanup
        if run.completed >= run.progress_target:
            run.remaining = max(0, run.remaining - 1)
            return self.cleanup
        old_remaining = run.remaining
        run.remaining, _ = yield from available(s, self.navigator, self.settings.wait_timeout_ms)
        if run.remaining >= old_remaining:
            run.selection.rejected.add(run.card_index)
        return self.prepare_challenge

    def cleanup(self, s, run):
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        status = Status.FAILED if run.failure else Status.COMPLETED
        if run.progress_target == 0:
            status = Status.SKIPPED
        return self.finish(status, run.failure or run.limit_reason,
                           completed=run.completed, attacks=run.attacks,
                           remaining=run.remaining, target=run.progress_target)

    def select(self, s, selection):
        for _ in range(5):
            yield from hot_list(s, self.navigator, self.settings.wait_timeout_ms)
            chosen = yield from selection.find(s)
            if chosen is None:
                continue
            page, index = chosen
            target = marker('challenge', page, index)
            for _ in range(3):
                box = yield from stable(s, target, 3000)
                if box is None:
                    continue
                if not (s.tick.match(locator('digui_filter', '热门')) and s.tick.match(page_marker(page))):
                    break
                s.tick.state['digui_target'] = target
                self.navigator.ensure(Scene.DIGUI_CHALLENGE, s.tick)
                clicked_at = now(s.tick)
                yield CONTINUE

                def response(tick):
                    if tick.match(locator('digui_challenge', '地鬼挑战按钮')):
                        return 'opened'
                    hot = tick.match(locator('digui_filter', '热门'))
                    if outside_digui(tick) or (not hot and tick.match(locator('digui_filter', '筛选'))
                                               and tick.match(locator('digui_filter', '今日挑战'))):
                        return 'outside'
                    if now(tick) - clicked_at >= 3000 and hot and tick.match(target):
                        return 'unchanged'

                outcome = yield from wait_for_selection(s, response, self.settings.wait_timeout_ms)
                if outcome == 'opened':
                    selection.selected.add(index)
                    if index in selection.bounties:
                        selection.bounty_checked = True
                    return chosen
                if outcome == 'outside':
                    break
                if outcome is None:
                    raise TimeoutError('选中地域鬼王后未确认挑战页或返回热门列表')
            else:
                selection.rejected.add(index)
        return None
