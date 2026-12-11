"""百鬼夜行的押注、投豆和结算。"""
from dataclasses import dataclass, field
import random

from maaplus import CONTINUE

from ..dungeon_choices import HYAKKI_GHOST_POSITIONS
from ..logic import countdown, explain
from ..steps import InputGate, now, ocr_rows, region_box, unique_text_row
from ..ui.screens.hyakki.hyakki_bet import HyakkiBetProbeUI, bet_match, exit_prompt
from ..ui.screens.hyakki.hyakki_entry import HyakkiAdmissionUI, companion_name, is_entry
from ..ui.screens.hyakki.hyakki_result import shard_count
from ..ui.screens.hyakki.hyakki_throw import BEAN_SLIDER_TARGETS, HyakkiHUDUI, bean_slider
from .activities import ManualHandler, Run, Screens, Spec
from .common import HandlerResult, Status


GHOSTS = {
    'left': (225, 397, 285, 539),
    'center': (595, 362, 690, 548),
    'right': (963, 363, 1060, 491),
}
THROW = (555, 274, 1239, 511)
TICKET_READ_TIMEOUT_MS = 4500


def bet_position(box):
    if not box:
        return None
    center = box[0] + box[2] / 2
    return next((slot for slot, (left, _, right, _) in GHOSTS.items() if left - 100 <= center <= right + 100), None)


def ticket_count(tick):
    match = tick.match(HyakkiAdmissionUI.百鬼门票)
    text = match.text if match else None
    return int(text) if text and len(text) <= 6 and text.isascii() and text.isdigit() else None


@dataclass
class TicketRead:
    previous: int | None = None

    def observe(self, tick):
        current = ticket_count(tick) if is_entry(tick) else None
        stable = current == self.previous
        self.previous = current
        return current if stable else None


@dataclass
class HyakkiRun(Run):
    ghost_slot: str | None = None
    selected_ghost: str | None = None
    confirmed_challenge: dict[str, str | int] | None = None
    bet_gate: InputGate = field(default_factory=InputGate)
    next_throw_at: float = 0
    timer_at_zero: bool = False
    beans_empty: bool = False
    previous_slider: tuple[int, tuple[int, int]] | None = None
    bean_count_confirmed: bool = False
    desired_beans: int = 0
    slider_since: float = 0
    last_bubble_at: float = -1000
    inviting: bool = False
    friend_picked: bool = False
    slider_attempts: int = 0
    slider_retry_at: float = 0
    tickets: TicketRead = field(default_factory=TicketRead)
    tickets_before: int | None = None
    tickets_remaining: int | None = None
    admission_tickets: int | None = None
    previous_shards: int | None = None
    round_shards: int | None = None
    shards_total: int = 0
    shard_read_games: int = 0

    def next_battle(self, now):
        super().next_battle(now)
        self.ghost_slot = self.selected_ghost = None
        self.bet_gate.reset()
        self.bet_gate.next_at = self.gate.next_at = self.next_throw_at = now
        self.timer_at_zero = self.beans_empty = False
        self.previous_slider = None
        self.bean_count_confirmed = False
        self.desired_beans = 0
        self.last_bubble_at = -1000
        self.inviting = self.friend_picked = False
        self.slider_attempts = 0
        self.slider_retry_at = 0
        self.tickets.previous = None
        self.admission_tickets = None
        self.previous_shards = self.round_shards = None


class HyakkiScreens(Screens):
    def page(self):
        return is_entry(self.tick)

    def overlays(self):
        r = self.r
        input_due = r.phase != 'THROW' or now(self.tick) >= r.next_throw_at
        if input_due and not (r.phase == 'PAGE' and self.page()) and exit_prompt(self.tick):
            r.bet_gate.previous = None
            r.previous_slider = None
            r.tickets.previous = None
            r.previous_shards = None
            cancel = self.tick.match(HyakkiBetProbeUI.取消退出)
            if cancel:
                r.gate.target(self.tick, '取消退出百鬼夜行', cancel.box, limit=2)
            else:
                r.gate.previous = None
            return True
        return False

    def advance(self):
        r = self.r
        if r.phase == 'GHOST_RETURN':
            self.returned()
        elif r.active and self.hit('百鬼结束'):
            self.confirm_start()
            self.phase('GHOST_RETURN')
            self.close_book()
        elif (r.active and self.settings.flying_buffs and not r.timer_at_zero
              and self.tick.match(HyakkiHUDUI.百鬼豆袋) and self.collect_buff()):
            self.confirm_start()
        elif r.phase == 'THROW' and now(self.tick) < r.next_throw_at:
            # The result can appear during a cooldown, but the HUD cannot trigger a throw yet.
            return CONTINUE
        elif r.active and self.tick.match(HyakkiHUDUI.百鬼豆袋):
            self.confirm_start()
            self.throw()
        elif r.phase == 'THROW':
            r.previous_slider = None
        elif r.phase in ('PAGE', 'ADMISSION', 'PICK', 'ENTER'):
            if r.inviting and self.tick.match(HyakkiAdmissionUI.最近好友):
                self.pick_friend()
            elif self.page():
                self.enter()
            else:
                r.tickets.previous = None
                start = self.hit('百鬼开始')
                if start and self.label():
                    self.pick(start.box)
                else:
                    r.gate.previous = r.bet_gate.previous = None
        return CONTINUE

    def enter(self):
        r = self.r
        if r.active:
            raise RuntimeError('已点击百鬼夜行开始，返回入口时未见投豆界面或结算')
        reserve = self.settings.ticket_reserve
        if r.phase == 'PICK':
            raise RuntimeError('已进入选鬼王页，未确认本局结算，已停止再次入场')
        if reserve or r.phase == 'ADMISSION':
            tickets = r.tickets.observe(self.tick)
            if tickets is None:
                r.gate.previous = None
                if r.phase == 'PAGE' and now(self.tick) - r.since >= min(TICKET_READ_TIMEOUT_MS, self.settings.wait_timeout_ms):
                    self.stop('未确认百鬼夜行门票，已结束本次任务')
                return
        else:
            tickets = ticket_count(self.tick)
        if reserve:
            if not r.completed and r.tickets_before is None:
                r.tickets_before = tickets
            r.tickets_remaining = tickets
        if r.phase == 'ADMISSION' and tickets != r.admission_tickets:
            # A changed balance may mean the first input already spent a ticket.
            if r.admission_tickets is not None:
                explain(self.tick, '门票数量已变化，等待选鬼王页', before=r.admission_tickets, remaining=tickets)
            r.admission_tickets = None
            r.gate.previous = None
            return
        if r.completed >= self.settings.times:
            self.stop('已完成目标局数')
            return
        if reserve and tickets <= reserve:
            self.stop(f'剩余 {tickets} 张门票，达到保留 {reserve} 张的停止条件')
            return
        if tickets == 0:
            self.stop('百鬼夜行门票已用完')
            return
        if self.settings.invite_friend and not self.friend_ready():
            return
        serial = r.gate.serial
        self.press('百鬼进入', limit=self.spec.attempts)
        if r.gate.serial != serial:
            r.admission_tickets = tickets
            r.tickets_remaining = r.tickets.previous = None
            self.phase('ADMISSION')

    def friend_ready(self):
        name = self.settings.invite_friend
        if self.tick.match(companion_name(name, selected=True)):
            return True
        if not self.r.friend_picked:
            invite = self.tick.match(HyakkiAdmissionUI.邀请同行)
            if invite and self.r.gate.target(self.tick, '邀请同行', invite.box, limit=2):
                self.r.inviting = True
        return False

    def pick_friend(self):
        name = self.settings.invite_friend
        if not self.r.friend_picked:
            friend = self.tick.match(companion_name(name, selected=False))
            box = unique_text_row(ocr_rows(friend), name)
            if box and self.r.gate.target(self.tick, ('邀请同行', name), box, limit=1):
                self.r.friend_picked = True

    def pick(self, start_box):
        r = self.r
        if r.phase in ('PAGE', 'ADMISSION'):
            self.phase('PICK')
            r.gate.next_at = now(self.tick)
        requested = self.settings.ghost_position
        selection = bet_match(self.tick)
        selected = bet_position(selection.box) if selection else None
        if selection and (requested == 'random' or selected == requested):
            r.bet_gate.previous = None
            serial = r.gate.serial
            self.press('百鬼开始', limit=self.spec.attempts)
            if r.gate.serial != serial:
                if not r.active and selected:
                    explain(self.tick, f'已确认{HYAKKI_GHOST_POSITIONS[selected]}押注', ghost_position=selected)
                r.active = True
                r.selected_ghost = selected
                self.phase('ENTER')
            return
        r.gate.previous = None
        if r.active or not start_box:
            return
        if r.ghost_slot is None:
            r.ghost_slot = random.choice(tuple(GHOSTS)) if requested == 'random' else requested
        r.bet_gate.target(self.tick, ('百鬼选鬼王', r.ghost_slot), start_box,
                          region_box(GHOSTS[r.ghost_slot]), limit=self.spec.attempts)

    def confirm_start(self):
        r = self.r
        if not r.entered:
            r.entered = True
            r.attacks += 1
            r.confirmed_challenge = {'ghost_position': r.selected_ghost} if r.selected_ghost else None
            r.gate.next_at = r.next_throw_at = now(self.tick)
            self.phase('THROW')

    def collect_buff(self):
        current = now(self.tick)
        if current < self.r.last_bubble_at + 350:
            return False
        buff = self.tick.match(HyakkiHUDUI.飞行加成)
        if buff and buff.box:
            self.tick.click_area(buff.box)
            self.r.last_bubble_at = current
            return True
        return False

    def throw(self):
        r = self.r
        current = now(self.tick)
        remaining = self.tick.match(HyakkiHUDUI.百鬼倒计时)
        if remaining and remaining.text:
            seconds = int(remaining.text)
            countdown(self.tick, seconds)
            r.timer_at_zero = seconds == 0
        aim = None
        requested = self.settings.beans_per_throw
        if self.settings.dynamic_beans:
            aim = self.tick.match(HyakkiHUDUI.高价值目标)
            requested = 10 if aim or self.tick.match(HyakkiHUDUI.概率加成中) else (requested or 1)
        if not r.timer_at_zero and not self.confirm_bean_count(current, requested):
            return
        r.next_throw_at = current + (self.settings.throw_interval_ms or random.randint(400, 3000))
        if r.timer_at_zero:
            return
        if self.hit('百鬼无豆'):
            r.beans_empty = True
            return
        beans = self.tick.match(HyakkiHUDUI.百鬼豆数)
        if beans and beans.text:
            r.beans_empty = int(beans.text) == 0
            if not r.beans_empty:
                self.tick.click_area(aim.box if aim and aim.box else region_box(THROW))

    def confirm_bean_count(self, current, requested):
        r = self.r
        if requested != r.desired_beans:
            r.desired_beans = requested
            r.slider_since = current
            r.previous_slider = None
            r.bean_count_confirmed = False
            r.slider_attempts = 0
            r.slider_retry_at = 0
        if not requested or r.bean_count_confirmed:
            return True
        if current - r.slider_since >= min(10000, self.settings.wait_timeout_ms):
            return False
        observed = bean_slider(self.tick)
        stable = observed is not None and observed == r.previous_slider
        r.previous_slider = observed
        if not stable:
            return False
        count, point = observed
        if count == requested:
            r.bean_count_confirmed = True
            r.confirmed_challenge = {**(r.confirmed_challenge or {}), 'beans_per_throw': count}
            explain(self.tick, f'已确认每次投 {requested} 颗豆', beans_per_throw=requested)
            return True
        if r.slider_attempts < 2 and current >= r.slider_retry_at:
            self.tick.swipe([point, (BEAN_SLIDER_TARGETS[requested], point[1])], duration=380)
            r.previous_slider = None
            r.slider_attempts += 1
            r.slider_retry_at = now(self.tick) + 1000
        return False

    def close_book(self):
        r = self.r
        if r.round_shards is None:
            current = shard_count(self.tick) if self.hit('百鬼结束') else None
            if current is not None and current == r.previous_shards:
                r.round_shards = current
            r.previous_shards = current
        self.press('百鬼结束')

    def returned(self):
        r = self.r
        if not self.page():
            self.close_book()
            return
        if (self.settings.beans_per_throw or self.settings.dynamic_beans) and not r.bean_count_confirmed:
            r.terminal_loss = True
            self.stop(f'未确认每次投豆数量为 {r.desired_beans or self.settings.beans_per_throw or 1} 颗')
            return
        r.completed += 1
        if r.round_shards is not None:
            r.shards_total += r.round_shards
            r.shard_read_games += 1
        r.next_battle(now(self.tick))
        if r.completed >= self.settings.times and not self.settings.ticket_reserve:
            self.stop('已完成目标局数')


class HyakkiHandler(ManualHandler):
    policy = Spec('准备', ('百鬼进入',), (), attempts=6, label='百鬼夜行')
    screens_type = HyakkiScreens
    run_type = HyakkiRun

    @property
    def current_phase(self):
        run = self.last_run
        if run is None or run.phase == 'LEAVE':
            return None
        if run.phase == 'THROW':
            if run.timer_at_zero or run.beans_empty:
                return 'HYAKKI_WAIT_SETTLEMENT'
            if (self.settings.beans_per_throw or self.settings.dynamic_beans) and not run.bean_count_confirmed:
                return 'HYAKKI_VERIFY_BEANS'
        return f'HYAKKI_{run.phase}'

    @property
    def result(self):
        run = self.last_run
        if not run or run.phase != 'LEAVE' or run.terminal_loss:
            return None
        status = Status.COMPLETED if run.completed else Status.SKIPPED
        return HandlerResult(status, run.reason, {
            'completed': run.completed, 'attacks': run.attacks, 'target': self.settings.times,
            'ticket_reserve': self.settings.ticket_reserve, 'tickets_before': run.tickets_before,
            'tickets_remaining': run.tickets_remaining,
            'shards_total': run.shards_total if run.shard_read_games else None,
            'shard_read_games': run.shard_read_games,
        })
