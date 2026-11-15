"""Confirmation policy: default deny, and unexpected purchase prompts are never answered."""
from maaplus import ExecutionContext, GuardResult, Tick
import pytest

from yys.guards import (GENERIC_CONFIRM_TASKS, OWN_CONFIRM_TASKS, PURCHASE_PROMPTS, popup_guard,
                        purchase_prompt_guard)
from yys.tasks import ALL_TASKS
from .fakes import FakeDevice, Frame, evidence

ALL_NAMES = [spec.name for spec in ALL_TASKS]
CONFIRM_DIALOG = (('单人挑战', '不再提醒1'), ('单人挑战', '不再提醒2'), ('单人挑战', '确定'))


def make_tick(task_name, *pairs):
    device = FakeDevice([Frame('frame', evidence(*pairs))], 'frame', None)
    return Tick(device, device.screenshot(), ExecutionContext(task_name)), device


def test_every_task_is_classified_exactly_once():
    names = set(ALL_NAMES)
    assert not GENERIC_CONFIRM_TASKS & OWN_CONFIRM_TASKS
    unclassified = names - GENERIC_CONFIRM_TASKS - OWN_CONFIRM_TASKS
    assert not unclassified, f'decide the confirmation policy for: {sorted(unclassified)}'
    assert not (GENERIC_CONFIRM_TASKS | OWN_CONFIRM_TASKS) - names, 'stale task name in the policy sets'


@pytest.mark.parametrize('task_name', sorted(OWN_CONFIRM_TASKS) + ['某个以后新增的任务'])
def test_generic_confirm_never_clicks_outside_the_allow_list(task_name):
    tick, device = make_tick(task_name, *CONFIRM_DIALOG)
    assert popup_guard(tick) is GuardResult.IGNORE
    assert device.actions == []


@pytest.mark.parametrize('task_name', sorted(GENERIC_CONFIRM_TASKS))
def test_generic_confirm_still_works_for_allow_listed_tasks(task_name):
    tick, device = make_tick(task_name, *CONFIRM_DIALOG)
    assert popup_guard(tick) is GuardResult.HANDLED
    assert len(device.actions) == 1


@pytest.mark.parametrize('prompt, owners', PURCHASE_PROMPTS)
def test_purchase_prompt_aborts_with_zero_clicks_for_every_other_task(prompt, owners):
    for task_name in ALL_NAMES + ['某个以后新增的任务']:
        # The prompt arrives with everything a generic handler could be tempted to press.
        tick, device = make_tick(task_name, prompt, *CONFIRM_DIALOG)
        result = purchase_prompt_guard(tick)
        if task_name in owners:
            assert result is GuardResult.IGNORE, task_name
        else:
            assert result is GuardResult.ABORT, task_name
        assert device.actions == [], task_name


def test_purchase_prompt_owners_are_real_tasks():
    for _prompt, owners in PURCHASE_PROMPTS:
        assert owners <= set(ALL_NAMES)


def test_registered_guards_stop_a_battle_task_before_the_generic_confirm_runs():
    """End to end through App: 单人副本 meets 购买万相赐福 + 不再提醒 + 确定 → fails, nothing clicked."""
    from maaplus import App, CONTINUE, TaskFailedError
    from yys.guards import register_guards
    from yys.settings import Settings

    hits = evidence(('六道椒图', '购买万相赐福'), *CONFIRM_DIALOG)
    device = FakeDevice([Frame('ask', hits, 'ask')], 'ask')
    calls = []
    with App.from_runtime(device) as app:
        register_guards(app, Settings())
        app.task('单人副本', lambda tick: calls.append(tick) or CONTINUE).submit()
        with pytest.raises(TaskFailedError):
            app.run(interval=0, max_duration=1000, raise_on_failure=True)
    assert calls == []
    assert device.actions == []
