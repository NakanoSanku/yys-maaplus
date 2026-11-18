"""Regressions from the live run of 2026-11-16 (每日一签, 寄养, 探索 ×30)."""
from dataclasses import replace
from types import SimpleNamespace

from maaplus import App, CONTINUE
import pytest

from yys.navigation import Scene, create_navigator
from yys.settings import Settings
from .fakes import Frame, FakeDevice, evidence


def test_closing_the_sign_in_card_confirms_the_claim(monkeypatch):
    # Live: 每日一签 showed only the sign-in card (no 获得奖励); the flow closed it, never counted it
    # as the reward and timed out on the agency page.
    import yys.handlers.claims as claims
    from yys.steps import Outcome
    from yys.handlers.signin import SigninHandler
    clock = [0]
    shown = ['签到界面红叉']

    def fake_click(tick, group, key):
        if shown and key == shown[0]:
            shown.pop()
            return True
        return False

    monkeypatch.setattr(claims, 'now', lambda tick: clock[0])
    monkeypatch.setattr(claims, 'step', lambda *a, **kw: Outcome.NONE)
    monkeypatch.setattr(claims, 'click', fake_click)
    navigator = SimpleNamespace(detect=lambda tick: Scene.COURTYARD_AGENCY)
    handler = SigninHandler(Settings().signin, navigator)
    steps = 0
    for value in handler.reward(SimpleNamespace(tick=None)):
        assert value is CONTINUE
        clock[0] += 500
        steps += 1
        assert steps < 10, 'the closed sign-in card was not taken as the claim'


def _foster_frames(first_entry):
    home = evidence(('庭院灯笼', '加成'))
    barrier = evidence(('寄养', '好友寄养界面'), ('寄养', '返回庭院'))
    from yys.ui import locator
    from yys.ui.ocr import OCR
    confirm = evidence(('寄养', '结界卡确认'))
    confirm[id(OCR.cancel)] = (350, 500, 80, 30)
    confirm[id(locator('寄养', '结界卡确认'))] = (800, 500, 80, 30)
    return [
        Frame('foster', evidence(('寄养', '寄养界面')), 'list'),
        Frame('list', evidence(('寄养', '进入结界2')), first_entry),
        # The panel shows for a moment, then the friend's barrier main page stays (live 03:06:26).
        Frame('flash', evidence(('寄养', '结界好友位')), after_captures=(1, 'barrier')),
        Frame('barrier', barrier, 'panel'),
        Frame('panel', evidence(('寄养', '结界好友位')), 'confirm'),
        Frame('confirm', confirm, 'success'),
        Frame('success', evidence(('寄养', '寄养成功_友'), ('寄养', '寄养返回')), 'left'),
        Frame('left', barrier, 'home'),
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


def test_exploration_reports_ticket_full_without_removed_count_limits():
    from yys.handlers.exploration import ExitReason
    from yys.handlers.exploration import ExploreRun
    from yys.handlers.exploration import ExplorationHandler
    settings = replace(Settings().exploration, times=30)
    handler = ExplorationHandler(None, settings, None)
    run = ExploreRun(attacks=3, entries=1, exit_reason=ExitReason.LIMIT)
    assert handler._stop_reason(run, False) == ''
    assert '突破券已满' in handler._stop_reason(run, True)
    run = ExploreRun(attacks=1, entries=1, exit_reason=ExitReason.BOSS, completed=1)
    assert handler._stop_reason(run, False) == ''
    assert handler._stop_reason(replace(run, completed=30), False) == ''
