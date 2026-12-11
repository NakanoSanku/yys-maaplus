"""Collect completed delegations and dispatch verified teams in configured priority order."""
import re
from dataclasses import dataclass, field
from time import time

from maaplus import CONTINUE

from ..navigation import Scene
from ..persistence import Journal
from ..steps import InputGate, boxes, ocr_rows, stable_reading, wait_for
from ..ui import locator
from ..ui.screens.exploration.delegation import (CANDIDATE, MISSION_NAME, NAME, TAG, delegation_page,
                                               delegation_return, number_after_icon)
from ..ui.screens.exploration.delegation import DelegationUI as UI
from .barrier_card import parse_card_countdown
from .common import Handler, HandlerRun, Status, center, navigate


REWARD = locator('reward_dialog', '一键每日_获得奖励')


def rows(tick, marker):
    return [(text.strip(), tuple(box)) for text, box in ocr_rows(tick.match(marker))]


def same_row(left, right):
    return abs(center(left)[1] - center(right)[1]) <= min(34, max(19, left[3], right[3]))


@dataclass(frozen=True)
class Mission:
    name: str
    reward: str
    state: str
    button: tuple
    cost: int | None = None
    slots: int | None = None


def anchored_number(tick, box, value_width, maximum, minimum=0):
    if box is None:
        return None
    hit = tick.match(number_after_icon(tuple(box), value_width))
    text = hit.text or ''
    if re.fullmatch(r'[0-9]{1,3}', text) and minimum <= (number := int(text)) <= maximum:
        return number


def live_missions(tick, corners):
    names = [(name, box) for name, box in rows(tick, UI.任务名称) if re.fullmatch(MISSION_NAME, name)]
    states = rows(tick, UI.任务状态)
    stamina = boxes(tick.match(UI.任务体力图标))
    people = boxes(tick.match(UI.任务人数图标))
    rewards = [(name.removesuffix('奖励'), box) for name, box in rows(tick, UI.奖励类型)]
    rewards.extend((reward, box) for reward, marker in (('达摩', UI.奖励达摩), ('碎片', UI.奖励碎片))
                   for box in boxes(tick.match(marker)))
    missions = []
    # The repeated lower-right corner moves with the card during list scrolling.
    for bottom in sorted({corner[1] for corner in corners}):
        if bottom - 105 < UI.任务卡.roi[1]:
            continue
        name_rows = [(name, box) for name, box in names if bottom - 93 <= center(box)[1] <= bottom - 53]
        if len(name_rows) != 1:
            return None
        name, _ = name_rows[0]
        name_box = (1120, bottom - 93, 116, 35)
        statuses = [(state, box) for state, box in states if bottom - 97 <= center(box)[1] <= bottom + 13]
        visible = {state for state, _ in statuses}
        claim = [box for state, box in statuses if state in ('领取', '领取奖励')]
        reward = {label for label, box in rewards if bottom - 67 <= center(box)[1] <= bottom + 8}
        reward_name = next(iter(reward)) if len(reward) == 1 else ''
        if len(claim) == 1 and visible & {'已完成', '委派完成'}:
            missions.append(Mission(name, reward_name, 'claim', claim[0]))
        elif visible & {'进行中', '委派中'}:
            missions.append(Mission(name, reward_name, 'active', name_box))
        elif not visible - {'可委派', '前往委派'}:
            costs = [box for box in stamina if bottom - 24 <= center(box)[1] <= bottom + 3]
            counts = [box for box in people if bottom - 57 <= center(box)[1] <= bottom - 26]
            if (len(costs) == len(counts) == 1
                    and (cost := anchored_number(tick, costs[0], 38, 999)) is not None
                    and (slots := anchored_number(tick, counts[0], 30, 6, 1))):
                missions.append(Mission(name, reward_name, 'open', name_box, cost, slots))
    if missions and len({mission.name for mission in missions}) == len(missions):
        return tuple(missions)


def mission_list(tick):
    if not delegation_page(tick):
        return None
    if tick.match(UI.空列表):
        return ()
    if corners := boxes(tick.match(UI.任务卡)):
        return live_missions(tick, corners)
    names = rows(tick, UI.任务名称)
    rewards = rows(tick, UI.奖励类型)
    states = rows(tick, UI.任务状态)
    missions = []
    for name, name_box in names:
        aligned = [(state, box) for state, box in states if same_row(name_box, box)]
        claim = [box for state, box in aligned if state in ('领取', '领取奖励')]
        dispatch = [box for state, box in aligned if state in ('可委派', '前往委派')]
        if len(claim) == 1 and any(state in ('已完成', '委派完成') for state, _ in aligned):
            state, box = 'claim', claim[0]
        elif len(dispatch) == 1 and len(aligned) == 1:
            state, box = 'open', dispatch[0]
        elif len(aligned) == 1 and aligned[0][0] in ('进行中', '委派中'):
            state, box = 'active', aligned[0][1]
        else:
            continue
        reward = [text.removesuffix('奖励') for text, bounds in rewards if same_row(name_box, bounds)]
        missions.append(Mission(name, reward[0] if len(reward) == 1 else '', state, box))
    if not missions or len({m.name for m in missions}) != len(missions) or len({m.button for m in missions}) != len(missions):
        return None
    return tuple(missions)


def mission_detail(tick, name):
    return bool(re.fullmatch(MISSION_NAME, name)
                and sum(label == name for label, _ in rows(tick, UI.详情任务名)) == 1)


def detail_open(tick):
    return bool(tick.match(UI.折叠列表) and tick.match(UI.详情取消) and tick.match(UI.委派式神))


def detail_resources(tick):
    if detail_open(tick):
        cost = anchored_number(tick, tick.match(UI.详情体力图标).box, 53, 999)
        slots = anchored_number(tick, tick.match(UI.详情人数图标).box, 30, 6, 1)
        if cost is not None and slots:
            return cost, slots


def mission_rank(mission, priorities, budget):
    if mission.state == 'open' and (mission.cost is None or mission.cost <= budget):
        return min((priorities.index(value) for value in (mission.name, mission.reward) if value in priorities),
                   default=None)


def active_countdowns(tick, page):
    timers = rows(tick, UI.剩余时间)
    result = {}
    for mission in page:
        if mission.state != 'active':
            continue
        aligned = [text for text, box in timers if same_row(mission.button, box)]
        if len(aligned) != 1:
            continue
        text = aligned[0]
        only_hours = re.fullmatch(r'(?:剩余(?:时间)?[:：]?)?([1-9]|1[0-2])小时', text)
        seconds = int(only_hours[1]) * 3600 if only_hours else parse_card_countdown(text)
        if seconds and 0 < seconds <= 12 * 3600 + 60:
            result[mission.name] = seconds, text
    return result


def capacity(tick):
    match = re.search(r'(\d+)\s*[/／]\s*(\d+)', tick.match(UI.队伍进度).text or '')
    if match:
        count, total = map(int, match.groups())
        if 0 <= count <= total <= 6 and total > 0:
            return count, total


def candidates(tick, policy, selected):
    entries = [(label, box) for label, box in rows(tick, UI.候选式神) if re.fullmatch(CANDIDATE, label)]
    marked = []
    for label, box in entries:
        combined = re.fullmatch(rf'({NAME})[ ·|/（(【\[]+({TAG})[）)】\]]*', label)
        if combined:
            name, tag = combined.groups()
        elif re.fullmatch(TAG, label):
            x, y = center(box)
            neighbors = [(text, bounds) for text, bounds in entries if re.fullmatch(NAME, text)
                         and not re.fullmatch(TAG, text) and abs(center(bounds)[0] - x) <= 62
                         and abs(center(bounds)[1] - y) <= 76]
            if len(neighbors) != 1:
                continue
            (name, box), tag = neighbors[0], label
        else:
            continue
        is_recommended = tag.startswith('推荐')
        if name in selected or (policy == 'recommended' and not is_recommended) or (policy == 'max_star' and is_recommended):
            continue
        marked.append((0 if is_recommended else 1, name, box))
    for _, name, box in sorted(marked):
        if len({item[2] for item in marked if item[1] == name}) == 1:
            return name, box


def stamina_cost(tick):
    label = (tick.match(UI.体力消耗).text or '').strip()
    if label == '免费委派':
        return 0
    match = re.fullmatch(r'(?:消耗体力|体力消耗)[:：\s]*(\d+)', label)
    return int(match[1]) if match else None


def departure_cost(tick):
    if (tick.match(UI.标题) and tick.match(UI.开始)) or tick.match(UI.最终确认):
        return anchored_number(tick, tick.match(UI.出发体力图标).box, 60, 999)


def current_capacity(tick, total):
    if total is None or not (tick.match(UI.标题) and tick.match(UI.出发体力图标)):
        return None
    if value := capacity(tick):
        return value if value[1] == total else None
    boxes_by_x = sorted(box[0] for box in boxes(tick.match(UI.空上阵位)))
    empty = sum(index == 0 or x - boxes_by_x[index - 1] > 25 for index, x in enumerate(boxes_by_x))
    taken = {name for name, _ in rows(tick, UI.已选式神) if re.fullmatch(NAME, name)}
    if empty + len(taken) == total:
        return len(taken), total


@dataclass
class DelegationRun(HandlerRun):
    claimed: list = field(default_factory=list)
    dispatched: list = field(default_factory=list)
    skipped: list = field(default_factory=list)
    cost: int = 0
    unconfirmed_cost: int = 0


class DelegationHandler(Handler):
    run_type = DelegationRun
    budget_stamina_limit = None

    def __init__(self, settings, navigator):
        super().__init__(settings, navigator)
        self.intents = Journal('delegation')

    def start(self, s, run):
        if self.settings.dispatch_missions and self.intents.read().get('pending'):
            return self.finish(Status.FAILED, '上次式神委派仍待核对，已保留派遣记录')
        yield from navigate(s, self.navigator, Scene.DELEGATION, self.settings.wait_timeout_ms)
        gate = InputGate()

        def return_to_list(tick):
            if delegation_page(tick):
                return True
            if key := delegation_return(tick):
                gate.click(tick, 'delegation', key)
            return False

        if not (yield from wait_for(s, return_to_list, self.settings.wait_timeout_ms)):
            raise RuntimeError('未能回到式神委派任务列表')
        yield from self.rewind(s)
        return self.scan

    def page(self, s):
        result = yield from stable_reading(s, mission_list, self.settings.wait_timeout_ms)
        if result is None:
            raise RuntimeError('未能核对委派名称与同一行的状态')
        return result

    def scroll_page(self, s, down):
        path = [(1110, 518), (1110, 232)]
        if not s.tick.swipe(path if down else path[::-1], duration=460):
            raise RuntimeError('委派列表滚动未受理')
        yield CONTINUE
        return (yield from self.page(s))

    def scan(self, s, run):
        page = yield from self.page(s)
        best = None
        earliest = None
        priorities = self.settings.priorities
        dispatch = self.settings.dispatch_missions and len(run.dispatched) < self.settings.max_missions
        budget = self.settings.max_stamina_per_mission
        if self.budget_stamina_limit is not None:
            budget = min(budget, self.budget_stamina_limit - run.cost)
        for depth in range(12):
            if any(m.state == 'active' for m in page):
                first = active_countdowns(s.tick, page)
                yield CONTINUE
                fresh = mission_list(s.tick)
                if fresh is None or self.signature(fresh) != self.signature(page):
                    return self.scan
                second = active_countdowns(s.tick, fresh)
                observed_at = time()
                for name in first.keys() & second.keys():
                    if 0 <= first[name][0] - second[name][0] <= 3:
                        candidate = (observed_at + second[name][0], name, [first[name][1], second[name][1]])
                        if earliest is None or candidate[0] < earliest[0]:
                            earliest = candidate
            for mission in page:
                if mission.state == 'claim':
                    if mission.name in run.claimed:
                        raise RuntimeError('已领取任务仍显示可领取，停止重复领取')
                    yield from self.claim(s, run, mission)
                    yield from self.rewind(s)
                    return self.scan
                if dispatch and mission.name not in (*run.skipped, *run.dispatched):
                    rank = mission_rank(mission, priorities, budget)
                    if rank is not None and (best is None or rank < best[0]):
                        best = rank, mission.name
            if not page or s.tick.match(UI.末页):
                break
            next_page = yield from self.scroll_page(s, True)
            if self.signature(page) == self.signature(next_page):
                break
            page = next_page
        else:
            raise RuntimeError('委派列表超过可验证的滚动范围')
        if best is None:
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
            status = Status.COMPLETED if run.claimed or run.dispatched else Status.SKIPPED
            renewal = {'next_due': earliest[0], 'mission': earliest[1], 'readings': earliest[2]} if earliest else {}
            return self.finish(status, '已检查委派任务', claimed=run.claimed, dispatched=run.dispatched,
                               skipped=run.skipped, stamina_spent=run.cost, **renewal)
        for _ in range(depth + 1):
            mission = next((row for row in page if row.name == best[1] and row.state == 'open'), None)
            if mission:
                yield from self.dispatch(s, run, mission)
                yield from self.rewind(s)
                return self.scan
            page = yield from self.scroll_page(s, False)
        raise RuntimeError('委派列表已变化，未找到原任务')

    @staticmethod
    def signature(page):
        return tuple((item.name, item.state) for item in page)

    def rewind(self, s):
        page = yield from self.page(s)
        for _ in range(12):
            if not page:
                return
            earlier = yield from self.scroll_page(s, False)
            if self.signature(page) == self.signature(earlier):
                return
            page = earlier
        raise RuntimeError('无法确认委派列表顶部')

    def claim(self, s, run, mission):
        s.tick.click_area(mission.button)
        yield CONTINUE
        yield from s.wait(REWARD, timeout=self.settings.wait_timeout_ms)
        s.tick.match(REWARD).click()
        yield CONTINUE
        if not (yield from wait_for(s, lambda tick: mission_list(tick) is not None, self.settings.wait_timeout_ms)):
            raise RuntimeError('委派奖励未返回列表')
        run.claimed.append(mission.name)

    def dispatch(self, s, run, mission):
        timeout = self.settings.wait_timeout_ms
        name = mission.name
        if not s.tick.click_area(mission.button):
            raise RuntimeError(f'未能打开「{name}」')
        yield CONTINUE
        modern = mission.cost is not None
        if modern:
            observed = yield from self.prepare_current_dispatch(s, run, mission)
        else:
            def details(tick):
                if mission_detail(tick, name) and (slots := capacity(tick)):
                    cost = stamina_cost(tick)
                    return (slots, cost) if cost is not None else None
            observed = yield from stable_reading(s, details, timeout)
        if modern and observed is None:
            return
        if not observed:
            raise RuntimeError(f'未确认「{name}」的队伍容量与体力消耗')
        (count, total), cost = observed
        if (count or cost > self.settings.max_stamina_per_mission
                or self.budget_stamina_limit is not None and run.cost + cost > self.budget_stamina_limit):
            return (yield from self.skip(s, run, mission))
        selected = []
        def team_matches(tick):
            names = [label for label, _ in rows(tick, UI.已选式神) if re.fullmatch(NAME, label)]
            if modern:
                confirmed = departure_cost(tick) == cost and current_capacity(tick, total) == (len(selected), total)
            else:
                confirmed = mission_detail(tick, name) and capacity(tick) == (len(selected), total)
            return confirmed and all(names.count(used) == 1 for used in selected)
        for _ in range(total):
            candidate = yield from stable_reading(s, lambda tick: candidates(tick, self.settings.shikigami, selected), timeout)
            if not candidate:
                return (yield from self.skip(s, run, mission))
            chosen, box = candidate
            if not s.tick.click_area(box):
                raise RuntimeError(f'未能选取「{chosen}」')
            yield CONTINUE
            selected.append(chosen)
            if not (yield from stable_reading(s, lambda tick: True if team_matches(tick) else None, timeout)):
                raise RuntimeError(f'委派队伍未能核对已选的「{chosen}」')
        read_cost = departure_cost if modern else stamina_cost
        if not (team_matches(s.tick) and read_cost(s.tick) == cost and s.tick.match(UI.开始)):
            raise RuntimeError('委派提交前队伍、消耗或任务发生变化')
        ledger = self.intents.read()
        if ledger.get('pending'):
            raise RuntimeError('上次式神委派结果仍待核对')
        intent = {'name': name, 'quantity': cost, 'shikigami': selected}
        self.intents.write({**ledger, 'pending': intent})
        run.unconfirmed_cost = cost
        if not s.tick.match(UI.开始).click():
            raise RuntimeError('委派提交结果待核对，已保留派遣记录')
        yield CONTINUE
        def response(tick):
            if tick.match(UI.派遣成功):
                return 'sent'
            if any(row.name == name and row.state == 'active' for row in mission_list(tick) or ()):
                return 'active'
            if tick.match(UI.最终确认) and mission_detail(tick, name) and read_cost(tick) == cost:
                return 'confirm'
        outcome = yield from stable_reading(s, response, timeout)
        if outcome == 'confirm':
            if not s.tick.match(UI.最终确认).click():
                raise RuntimeError('委派确认结果待核对，已保留派遣记录')
            yield CONTINUE
            def after_confirm(tick):
                value = response(tick)
                return value if value in ('sent', 'active') else None
            outcome = yield from stable_reading(s, after_confirm, timeout)
        if outcome not in ('sent', 'active'):
            raise RuntimeError('未见委派成功回执，已停止重复派发')
        self.intents.write({**ledger, 'last_completed': {**intent, 'receipt': outcome}})
        run.dispatched.append(name)
        run.cost += cost
        run.unconfirmed_cost = 0

    def prepare_current_dispatch(self, s, run, mission):
        timeout = self.settings.wait_timeout_ms
        if not (yield from wait_for(s, lambda tick: detail_open(tick) or (
                tick.match(UI.折叠列表) and tick.match(UI.剧情跳过)), timeout)):
            raise RuntimeError(f'未见「{mission.name}」的委派详情')
        if not detail_open(s.tick):
            if not s.tick.match(UI.剧情跳过).click():
                raise RuntimeError('未能跳过委派对话')
            yield CONTINUE
        observed = yield from stable_reading(s, detail_resources, timeout)
        if observed != (mission.cost, mission.slots):
            yield from self.skip(s, run, mission)
            return None
        if not s.tick.match(UI.委派式神).click():
            raise RuntimeError('未能打开委派式神选择页')
        yield CONTINUE
        def formation(tick):
            if departure_cost(tick) == mission.cost:
                return current_capacity(tick, mission.slots)
        slots = yield from stable_reading(s, formation, timeout)
        if slots is None:
            yield from self.skip(s, run, mission)
            return None
        return slots, mission.cost

    def skip(self, s, run, mission):
        tick = s.tick
        if mission.cost is None:
            action = tick.match(UI.返回) if mission_detail(tick, mission.name) else None
        elif detail_open(tick):
            action = tick.match(UI.详情取消)
        elif tick.match(UI.标题) and tick.match(UI.开始):
            action = tick.match(UI.返回)
        else:
            action = None
        if not action or not action.click():
            raise RuntimeError('未确认委派详情返回操作')
        yield CONTINUE
        yield from self.page(s)
        run.skipped.append(mission.name)
