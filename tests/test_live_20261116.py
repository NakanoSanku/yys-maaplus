"""Regressions from the live run of 2026-11-16 (每日一签, 寄养, 探索 ×30)."""

from maaplus import App, CONTINUE
import pytest

from yys.navigation import create_navigator
from yys.settings import Settings
from .fakes import Frame, FakeDevice, evidence


def _foster_frames(first_entry):
    home = evidence(('庭院灯笼', '加成'))
    barrier = evidence(('寄养', '好友寄养界面'), ('寄养', '返回庭院'))
    from yys.ui import locator
    from yys.ui.ocr import OCR
    confirm = evidence(('寄养', '结界卡确认'))
    confirm[id(OCR.cancel)] = (350, 500, 80, 30)
    confirm[id(locator('寄养', '结界卡确认'))] = (800, 500, 80, 30)
    own_panel = evidence(('寄养', '寄养界面'), ('寄养', '已寄养'))
    own_barrier = evidence(('寄养', '结界换肤'), ('寄养', '一键返回'), ('barrier', '式神育成界面'))
    guild = evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回'))
    countdown = evidence(('寄养', '剩余时间')) | {
        id(locator('foster_countdown', 'foster_time')): {'text': '剩余时间5小时32分48秒'},
    }
    return [
        Frame('foster', evidence(('寄养', '寄养界面')), 'list'),
        Frame('list', evidence(('寄养', '进入结界2')), first_entry),
        # The panel shows for a moment, then the friend's barrier main page stays (live 03:06:26).
        Frame('flash', evidence(('寄养', '结界好友位')), after_captures=(1, 'barrier')),
        Frame('barrier', barrier, 'panel'),
        Frame('panel', evidence(('寄养', '结界好友位')), 'confirm'),
        Frame('confirm', confirm, 'success'),
        Frame('success', evidence(('寄养', '寄养成功_友'), ('寄养', '寄养返回')), 'left'),
        Frame('left', barrier, 'home_after_success'),
        Frame('home_after_success', home | evidence(('寄养', '阴阳寮')), 'own_guild'),
        Frame('own_guild', guild, 'own_barrier'),
        Frame('own_barrier', own_barrier, 'own_panel'),
        Frame('own_panel', own_panel, 'countdown'),
        Frame('countdown', countdown, 'close_panel'),
        Frame('close_panel', own_panel, 'close_barrier'),
        Frame('close_barrier', own_barrier, 'close_guild'),
        Frame('close_guild', guild, 'home'),
        Frame('home', home),
    ]


@pytest.mark.parametrize('first_entry', ['flash', 'barrier'])
def test_foster_reopens_the_panel_from_the_friends_barrier_without_reentering(fake_clock, tmp_path,
                                                                            monkeypatch, first_entry):
    from yys.handlers.foster import Candidate
    from yys.handlers.common import Status
    from yys.handlers.foster import FosterHandler
    from yys.persistence import FosterDeadline
    settings = Settings()
    chosen = Candidate('太鼓76', 0, 0, 0)

    def scan(self, s, run):
        yield CONTINUE
        return [chosen]

    def select(self, s, run, card):
        yield CONTINUE

    monkeypatch.setattr(FosterHandler, 'scan', scan)
    monkeypatch.setattr(FosterHandler, 'select', select)
    device = FakeDevice(_foster_frames(first_entry), 'foster', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = FosterHandler(settings.foster, app.navigator,
                             FosterDeadline(tmp_path), clock=lambda: 1000)
        app.task('foster', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is Status.COMPLETED
        assert handler.result.details['next_due'] == 1000 + 5 * 3600 + 32 * 60 + 49
    # One tap on 进入结界2: the panel is reopened from the barrier's 式神育成 board, never by
    # going back through the friend list (that would enter a barrier not checked again).
    assert [frame for frame, _ in device.actions].count('list') == 1
    assert ('barrier', (599, 296, 31, 91)) in device.actions
    assert device.current == 'home'


def test_foster_refuses_to_reenter_from_an_unknown_page(fake_clock, tmp_path, monkeypatch):
    from yys.handlers.foster import FosterHandler
    from yys.persistence import FosterDeadline
    from yys.handlers.foster import Candidate
    settings = Settings()

    def scan(self, s, run):
        yield CONTINUE
        return [Candidate('太鼓76', 0, 0, 0)]

    def select(self, s, run, card):
        yield CONTINUE

    monkeypatch.setattr(FosterHandler, 'scan', scan)
    monkeypatch.setattr(FosterHandler, 'select', select)
    frames = [Frame('foster', evidence(('寄养', '寄养界面')), 'list'),
              Frame('list', evidence(('寄养', '进入结界2')), 'flash'),
              Frame('flash', evidence(('寄养', '结界好友位')), after_captures=(1, 'unknown')),
              Frame('unknown')]
    device = FakeDevice(frames, 'foster', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = FosterHandler(settings.foster, app.navigator,
                             FosterDeadline(tmp_path), clock=lambda: 1000)
        app.task('foster', handler, retries=0).submit()
        app.run(interval=0, raise_on_failure=False)
        assert 'did not settle' in str(app.failures[0].error)
    assert [frame for frame, _ in device.actions].count('list') == 1
