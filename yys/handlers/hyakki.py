"""百鬼夜行的押注、投豆和结算。"""
import random

from maaplus import CONTINUE

from ..logic import countdown
from ..steps import now, region_box
from ..ui.screens.hyakki.hyakki_entry import HyakkiAdmissionUI, is_entry
from ..ui.screens.hyakki.hyakki_throw import HyakkiHUDUI
from .activities import ManualHandler, Screens, Spec


GHOSTS = ((225, 397, 285, 539), (595, 362, 690, 548), (963, 363, 1060, 491))
THROW = (555, 274, 1239, 511)


class HyakkiScreens(Screens):
    def page(self):
        return is_entry(self.tick)

    def advance(self):
        r = self.r
        if r.phase == 'GHOST_RETURN':
            self.returned()
        elif r.active and self.hit('百鬼结束'):
            self.confirm_start()
            self.phase('GHOST_RETURN')
            self.press('百鬼结束')
        elif r.active and self.tick.match(HyakkiHUDUI.百鬼豆袋):
            self.confirm_start()
            self.throw()
        elif r.phase in ('PAGE', 'PICK'):
            start = self.hit('百鬼开始')
            if start and self.label():
                self.pick(start.box)
            elif self.page():
                self.enter()
        return CONTINUE

    def enter(self):
        if self.r.active:
            raise RuntimeError('已点击百鬼夜行开始，返回入口时未见投豆界面或结算')
        tickets = self.tick.match(HyakkiAdmissionUI.百鬼门票)
        if tickets and tickets.text and int(tickets.text) == 0:
            self.stop('百鬼夜行门票已用完')
        else:
            self.press('百鬼进入', limit=self.spec.attempts)

    def pick(self, start_box):
        r = self.r
        self.phase('PICK')
        if self.hit('百鬼押中'):
            if self.press('百鬼开始', limit=self.spec.attempts):
                r.active = True
        elif not r.active and start_box:
            if r.ghost_slot is None:
                r.ghost_slot = random.randrange(len(GHOSTS))
            r.gate.target(self.tick, '百鬼选鬼王', start_box,
                          region_box(GHOSTS[r.ghost_slot]), limit=self.spec.attempts)

    def confirm_start(self):
        if not self.r.entered:
            self.r.entered = True
            self.r.attacks += 1
            self.r.gate.next_at = now(self.tick)
            self.phase('THROW')

    def throw(self):
        r = self.r
        if now(self.tick) < r.gate.next_at:
            return
        r.gate.next_at = now(self.tick) + random.randint(400, 3000)
        remaining = self.tick.match(HyakkiHUDUI.百鬼倒计时)
        if remaining and remaining.text:
            seconds = int(remaining.text)
            countdown(self.tick, seconds)
            if seconds == 0:
                return
        if self.hit('百鬼无豆'):
            return
        beans = self.tick.match(HyakkiHUDUI.百鬼豆数)
        if beans and beans.text and int(beans.text) > 0:
            self.tick.click_area(region_box(THROW))

    def returned(self):
        r = self.r
        if not self.page():
            self.press('百鬼结束')
            return
        r.completed += 1
        r.ghost_slot = None
        r.next_battle(now(self.tick))
        if r.completed >= self.settings.times:
            self.stop('requested games reached')


class HyakkiHandler(ManualHandler):
    policy = Spec('准备', ('百鬼进入',), (), attempts=6, label='百鬼夜行')
    screens_type = HyakkiScreens
