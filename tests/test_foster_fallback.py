from dataclasses import replace
from types import SimpleNamespace

from maaplus import ExecutionContext, Tick
import pytest

from yys.handlers.barrier_card import access_option
from yys.handlers.foster import Candidate, CandidateUnavailable, FosterHandler, FosterRun
from yys.settings import Settings
from yys.ui import locator
from .fakes import FakeDevice, Frame


def test_changed_foster_card_reuses_second_ranked_candidate(monkeypatch):
    handler = FosterHandler(Settings().foster, None)
    first, second = Candidate('太鼓76', 0, 0, 1), Candidate('太鼓67', 0, 0, 2)
    run = FosterRun(chosen=first, alternates=[second])
    def select(s, state, card):
        if card == first:
            raise CandidateUnavailable('收益改变')
        yield from ()
    monkeypatch.setattr(handler, 'select', select)
    monkeypatch.setattr(handler, 'explain', lambda *a, **k: None)
    monkeypatch.setattr('yys.handlers.foster.navigate', lambda *a, **k: iter(()))
    with pytest.raises(StopIteration) as next_phase:
        next(handler.verify_candidate(None, run))
    assert next_phase.value.value == handler.verify_candidate and run.chosen == second and first in run.rejected
    with pytest.raises(StopIteration) as ready:
        next(handler.verify_candidate(None, run))
    assert ready.value.value == handler.confirm_placement


@pytest.mark.parametrize('clock,chosen', [(3500, '太鼓67'), (3420, '太鼓76')])
def test_foster_hourly_threshold_and_friend_priority(clock, chosen, monkeypatch):
    settings = replace(Settings().foster, trusted_friends=['同伴'], min_reward=70, relaxed_min_reward=60,
                       relax_before_hour_seconds=120)
    handler = FosterHandler(settings, None, clock=lambda: clock)
    first, friend = Candidate('太鼓76', 0, 0, 1), Candidate('太鼓67', 0, 0, 2)
    run = FosterRun(friend_names={friend: '同伴'})
    def scan(s, state):
        yield from ()
        return [first, friend]
    monkeypatch.setattr(handler, 'scan', scan)
    monkeypatch.setattr(handler, 'explain', lambda *a, **k: None)
    with pytest.raises(StopIteration) as selected:
        next(handler.select_card(SimpleNamespace(), run))
    assert selected.value.value == handler.verify_candidate and run.chosen.reward == chosen


@pytest.mark.parametrize('checked', [True, False])
def test_private_barrier_access_is_confirmed_by_the_checkbox_beside_its_label(checked):
    label = (705, 578, 71, 30)
    hits = {id(locator('barrier_cards', '权限')): {'text': '仅邀请', 'box': label},
            id(locator('barrier_cards', '选中')): ((653 if checked else 848), 573, 27, 31)}
    device = FakeDevice([Frame('preview', hits)], 'preview')
    tick = Tick(device, device.screenshot(), ExecutionContext('放置结界卡'))
    assert access_option(tick, 'invite_only') == (label, checked)
    assert access_option(tick, 'friends') == (None, False)


@pytest.mark.parametrize('returned', [False, True])
def test_unconfirmed_foster_intent_times_out_or_reselects_after_two_empty_frames(fake_clock, tmp_path, returned):
    from yys.handlers.foster import FosterListUI, FosterPlacementUI
    from yys.persistence import FosterDeadline
    settings = replace(Settings().foster, wait_timeout_ms=1500)
    ledger = FosterDeadline(tmp_path)
    ledger.save(43210, 'placement intent: outcome unknown')
    first, second = Candidate('太鼓76', 0, 0, 0), Candidate('太鼓67', 0, 0, 1)
    handler = FosterHandler(settings, None, deadline=ledger)
    run = FosterRun(chosen=first, alternates=[second])
    hits = {id(mark): (10, 10, 30, 30) for mark in
            (FosterListUI.列表已就绪, FosterListUI.列表标题, FosterPlacementUI.可寄养式神)} if returned else {}
    device = FakeDevice([Frame('wait', hits)], 'wait', fake_clock)
    context = ExecutionContext('寄养')
    script = SimpleNamespace(tick=Tick(device, device.screenshot(), context))
    settlement = handler.settlement(script, run)
    started = fake_clock[0]
    next(settlement)
    if returned:
        script.tick = Tick(device, device.screenshot(), context)
        with pytest.raises(StopIteration) as step:
            next(settlement)
        assert step.value.value == handler.verify_candidate and run.chosen == second and first in run.rejected
    else:
        with pytest.raises(TimeoutError, match='保留待核对记录'):
            for _ in range(6):
                script.tick = Tick(device, device.screenshot(), context)
                next(settlement)
        assert fake_clock[0] - started <= 2 and ledger.due() == 43210
    assert not device.actions
