import pytest
from maaplus import Tick
from yys.steps import Outcome, expand, step
from yys.ui import GROUPS
from .fakes import FakeDevice, Frame, evidence


def tick_for(*pairs):
    device = FakeDevice([Frame('frame', evidence(*pairs))], 'frame')
    return Tick(device, device.screenshot()), device


def test_alias_and_group():
    assert expand('fail') == ('settleFail',)
    assert len(expand('胜利结算')) == 7
    with pytest.raises(ValueError):
        expand('invalid')


@pytest.mark.parametrize('name', list(GROUPS['结算'].SETTLEMENTS))
def test_every_settlement_uses_resolved_click_area(name):
    tick, device = tick_for(('结算', 'settlements/' + name))
    assert step(tick, success=(name,), failure=(), intermediate=(), choose=lambda areas: areas[0]) is Outcome.SUCCESS
    assert device.actions[0][1] == tuple(GROUPS['结算'].SETTLEMENTS[name]['areas'][0])


def test_failure_has_priority_over_success():
    tick, device = tick_for(('结算','settlements/失败结算通用'), ('结算','settlements/单人副本结算'))
    assert step(tick, success=('单人副本结算',)) is Outcome.FAILURE
    assert len(device.actions) == 1


@pytest.mark.parametrize('guard', GROUPS['结算'].DATA['exitGuards'])
def test_modal_blocks_settlement_input(guard):
    popup = ('bounty_invitation', '悬赏封印') if guard == '悬赏封印' else ('结算', 'guards/' + guard)
    tick, device = tick_for(('结算', 'settlements/单人副本结算'), popup)
    assert step(tick, success=('单人副本结算',)) is Outcome.BLOCKED
    assert device.actions == []


def test_legacy_bounty_checkmark_alone_does_not_block_settlement():
    tick, device = tick_for(('结算', 'settlements/单人副本结算'), ('结算', 'guards/悬赏封印'))
    assert step(tick, success=('单人副本结算',)) is Outcome.SUCCESS
    assert len(device.actions) == 1
