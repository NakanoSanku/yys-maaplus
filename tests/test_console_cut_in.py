"""A due 寄养 cuts into the running task at its round boundary; the task then continues with its counts."""
from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace

from maaplus import App, TaskResult
import pytest

from yys import bootstrap
from yys.console import worker as worker_mod
from dataclasses import dataclass

from yys.console.models import ScheduleRule
from yys.console.service import ConsoleService
from yys.tasks import ALL_TASKS, INTERRUPT_PRIORITY, find_task

from .test_console_worker_logs import _FakeRuntime, _wait_until

# A user-made cut-in schedule for 寄养 (the built-in foster auto-renewal was removed).
FOSTER = ScheduleRule(id='foster', name='寄养', device_id='d1', target_key='foster', times=1,
                      options={}, cut_in=True, auto_start=True)


@dataclass(frozen=True)
class Counted:
    times: int = 520


def rule(target, *, cut_in, times=None, target_type='task'):
    return ScheduleRule(id='r1', name='R1', device_id='d1', target_type=target_type, target_key=target,
                        times=times, cut_in=cut_in, auto_start=True)


class Scenario:
    """A fake main task that plays rounds, and a fake 寄养. `order` records who had the screen."""

    def __init__(self, *, rounds=6, boundary=TaskResult.YIELD, foster_error=None, spirit_rounds=1):
        self.order: list[str] = []
        self.rounds = rounds
        self.boundary = boundary
        self.foster_error = foster_error
        self.reached_round_two = threading.Event()
        self.go_on = threading.Event()
        self.spirit_rounds = spirit_rounds
        self.finish_spirit = threading.Event()
        self.main = SimpleNamespace(completed=0, result=None)
        self.foster = SimpleNamespace(completed=0, result=None)
        self.spirit = SimpleNamespace(completed=0, result=None, settings=Counted())
        self.mail = SimpleNamespace(completed=1, result=None)

    def register(self, app, settings, overrides=None):
        def play(key):
            def tick(_tick):
                self.order.append(key)
                self.main.completed += key == 'exploration'
                if key == 'exploration' and self.main.completed == 2:
                    self.reached_round_two.set()
                    assert self.go_on.wait(timeout=5.0)
                if key == 'spirit':
                    if self.spirit_rounds > 1 and self.spirit.completed == 1:
                        assert self.finish_spirit.wait(timeout=5.0)
                    self.spirit.completed += 1
                    if self.spirit.completed < self.spirit_rounds:
                        return TaskResult.CONTINUE
                if key != 'exploration' or self.main.completed >= self.rounds:
                    return TaskResult.DONE
                return self.boundary
            return tick

        def foster_tick(_tick):
            self.order.append('foster')
            if self.foster_error:
                raise self.foster_error
            self.foster.completed = 1
            return TaskResult.DONE

        return {
            'exploration': (app.task('探索', play('exploration'), priority=10, retries=0), self.main),
            'spirit': (app.task('御灵', play('spirit'), priority=10, retries=0), self.spirit),
            'mail': (app.task('一键领取邮箱奖励', play('mail'), priority=10, retries=0), self.mail),
            'solo': (app.task('单人副本', play('solo'), priority=10, retries=0), SimpleNamespace(completed=1, result=None)),
            'foster': (app.task('寄养', foster_tick, priority=INTERRUPT_PRIORITY, retries=0), self.foster),
        }


@pytest.fixture
def console(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    (tmp_path / 'config.toml').write_text(
        '[device]\nserial = "127.0.0.1:16384"\npackage = "com.netease.onmyoji"\n'
        '[guards]\nauto_login = false\nrestart_on_disconnect = false\n', encoding='utf-8')
    services = []

    def make(scenario):
        monkeypatch.setattr(worker_mod, 'register_tasks', scenario.register)
        svc = ConsoleService(
            workspace_dir=tmp_path, start_scheduler=False, discovery_runner=lambda *a, **kw: None,
            app_builder=lambda *, device, settings, debug_images, trace: App.from_runtime(_FakeRuntime(trace=trace), trace=trace))
        svc.add_device({'id': 'd1', 'name': 'D1', 'serial': '127.0.0.1:16384', 'identity': 'SAME'})
        services.append(svc)
        return svc

    yield make
    for svc in services:
        svc.stop_all(wait=True)
        svc.close()


def idle(svc):
    return _wait_until(lambda: svc.pool.get('d1').status_snapshot()['state'] == 'idle')


def by_task(svc):
    return {item['task']: item for item in svc.get_queue('d1')}


def test_foster_cuts_in_at_the_round_boundary_and_the_task_continues_its_count(console):
    scenario = Scenario()
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.enqueue('d1', task='spirit', times=1)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5.0)

    svc._handle_schedule_trigger(FOSTER, 'foster@1')
    during = by_task(svc)
    assert during['foster']['status'] == 'running' and during['exploration']['status'] == 'running'
    scenario.go_on.set()
    assert idle(svc)

    # Round 2 ends, 寄养 runs once, then rounds 3..6 continue: the count was kept, not restarted.
    assert scenario.order == ['exploration'] * 2 + ['foster'] + ['exploration'] * 4 + ['spirit']
    items = by_task(svc)
    assert items['exploration']['status'] == 'done' and items['exploration']['completed'] == 6
    assert items['foster']['status'] == 'done' and items['foster']['schedule_id'] == 'foster'
    assert items['foster']['options'] == {}
    assert items['foster']['run_id'] == items['exploration']['run_id']
    assert items['spirit']['status'] == 'done'
    history = {entry['task']: entry['outcome'] for entry in svc.list_history(device_id='d1')}
    assert history == {'exploration': 'done', 'foster': 'done', 'spirit': 'done'}
    messages = [entry['message'] for entry in svc.query_logs('d1', limit=0)]
    assert any('「寄养」到点' in m and '回到「探索」继续' in m for m in messages)


def test_same_occurrence_is_not_run_twice(console):
    scenario = Scenario()
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5.0)
    svc._handle_schedule_trigger(FOSTER, 'foster@1')
    svc._handle_schedule_trigger(FOSTER, 'foster@1')
    scenario.go_on.set()
    assert idle(svc)
    assert scenario.order.count('foster') == 1


def test_scheduled_foster_applies_its_scan_options_when_cutting_in(console):
    scenario = Scenario()
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5.0)

    trigger = rule('foster', cut_in=True)
    trigger.options = {'strategy': 'taiko_only', 'max_pages': 2, 'search_scope': 'friends'}
    svc._handle_schedule_trigger(trigger, 'prefer-taiko')
    assert by_task(svc)['foster']['options'] == trigger.options
    assert scenario.foster.settings.strategy == 'taiko_only'
    assert scenario.foster.settings.max_pages == 2
    assert scenario.foster.settings.search_scope == 'friends'

    scenario.go_on.set()
    assert idle(svc)
    assert scenario.order == ['exploration'] * 2 + ['foster'] + ['exploration'] * 4
    assert by_task(svc)['foster']['run_parameters'] == {
        'times': None, 'options': {**trigger.options},
    }


def test_foster_business_skip_has_a_reason_and_resumes_the_host(console):
    from yys.handlers.common import HandlerResult, Status
    scenario = Scenario()
    scenario.foster.result = HandlerResult(Status.SKIPPED, 'no usable friend barriers')
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5)
    svc._handle_schedule_trigger(FOSTER, 'foster@1')
    scenario.go_on.set()
    assert idle(svc)
    items = by_task(svc)
    assert items['exploration']['status'] == 'done' and items['exploration']['completed'] == 6
    assert (items['foster']['status'], items['foster']['error']) == ('skipped', '')
    history = next(h for h in svc.list_history(device_id='d1') if h['task'] == 'foster')
    assert (history['outcome'], history['reason']) == ('skipped', 'no usable friend barriers')


def test_a_task_that_never_yields_is_not_cut_and_foster_runs_right_after_it(console):
    scenario = Scenario(boundary=TaskResult.CONTINUE)      # e.g. 单人副本: no way back to its page
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.enqueue('d1', task='spirit', times=1)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5.0)
    svc._handle_schedule_trigger(FOSTER, 'foster@1')
    scenario.go_on.set()
    assert idle(svc)
    assert scenario.order == ['exploration'] * 6 + ['foster', 'spirit']
    assert by_task(svc)['foster']['status'] == 'done'


def test_with_nothing_running_foster_goes_to_the_front_of_the_queue(console):
    scenario = Scenario(rounds=1)
    scenario.go_on.set()
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=1)
    svc.enqueue('d1', task='spirit', times=1)
    svc._handle_schedule_trigger(FOSTER, 'foster@1')
    assert [item['task'] for item in svc.get_queue('d1')] == ['foster', 'exploration', 'spirit']
    assert idle(svc)                                       # auto_start started the device
    assert scenario.order == ['foster', 'exploration', 'spirit']


def test_failed_cut_in_is_reported_on_its_own_item_and_the_task_still_finishes(console):
    scenario = Scenario(foster_error=RuntimeError('没有可寄养的好友'))
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5.0)
    svc._handle_schedule_trigger(FOSTER, 'foster@1')
    scenario.go_on.set()
    assert idle(svc)
    items = by_task(svc)
    assert items['foster']['status'] == 'failed' and '没有可寄养的好友' in items['foster']['error']
    assert items['exploration']['status'] == 'done' and items['exploration']['completed'] == 6
    assert scenario.order == ['exploration'] * 2 + ['foster'] + ['exploration'] * 4
    report = Path(items['foster']['report_path'])
    assert report.is_file() and 'in foster_tick' in report.with_name('traceback.txt').read_text(encoding='utf-8')
    assert list(report.parent.parent.glob('*/summary.md')) == [report]
    history = {h['task']: h for h in svc.list_history(device_id='d1')}
    assert not history['exploration']['failures']
    assert [f['summary']['task'] for f in history['foster']['failures']] == ['寄养']
    from yys.console.history import append_queue_history, load_queue_history
    for entry in load_queue_history(svc.workspace_dir):
        append_queue_history(svc.workspace_dir, {**entry, 'report_path': '', 'status': 'failed'})
    historical = {h['task']: h for h in svc.list_history(device_id='d1')}
    assert Path(historical['foster']['report_path']) == report
    assert not historical['exploration']['failures'] and not historical['exploration']['report_path']


def test_foster_outranks_every_task_and_round_tasks_can_hand_over():
    foster = find_task('foster')
    assert all(spec.priority < foster.priority for spec in ALL_TASKS if spec.key != 'foster')
    for key in ('exploration', 'personal', 'guild', 'sougenbi', 'spirit', 'awakening'):
        assert find_task(key).preemptible, key
    assert not find_task('solo').preemptible          # manual entry: there is no route back


def test_round_boundary_yields_and_the_phase_clock_restarts_on_resume():
    from yys.steps import resumed, round_boundary
    tick = SimpleNamespace(context=SimpleNamespace(elapsed_ms=lambda _monotonic: 5000.0))
    run = SimpleNamespace(since=10.0, yielded=False)
    assert round_boundary(run, SimpleNamespace(preemptible=True)) is TaskResult.YIELD and run.yielded
    resumed(run, tick)
    assert run.yielded is False and run.since == 5000.0
    still = SimpleNamespace(since=10.0, yielded=False)
    assert round_boundary(still, SimpleNamespace(preemptible=False)) is TaskResult.CONTINUE
    resumed(still, tick)
    assert still.since == 10.0


def test_the_navigation_graph_can_go_to_foster_and_come_back_from_wherever_it_ends():
    """Offline check of the routes the cut-in relies on (the clicks themselves need a live run)."""
    from collections import deque
    from yys.navigation import Scene, create_navigator
    from yys.settings import Settings
    links = create_navigator(Settings())._links

    def reachable(start, goal):
        seen, todo = {start}, deque([start])
        while todo:
            scene = todo.popleft()
            if scene is goal:
                return True
            for link in links.get(scene, ()):
                if link[0] not in seen:
                    seen.add(link[0])
                    todo.append(link[0])
        return False

    round_pages = (Scene.EXPLORE, Scene.PERSONAL_BREAKTHROUGH, Scene.GUILD_BREAKTHROUGH,
                   Scene.SOUGENBI, Scene.SPIRIT, Scene.AWAKENING)
    for page in round_pages:
        assert reachable(page, Scene.FOSTER), f'{page.value} -> 寄养'
    foster_ends = (Scene.FOSTER, Scene.FOSTER_LIST, Scene.FOSTER_FRIEND, Scene.FRIEND_BARRIER,
                   Scene.FOSTER_TIME, Scene.BARRIER, Scene.GUILD, Scene.COURTYARD)
    task_pages = (Scene.EXPLORE_MAP, Scene.PERSONAL_BREAKTHROUGH, Scene.GUILD_BREAKTHROUGH,
                  Scene.SOUGENBI, Scene.SPIRIT, Scene.AWAKENING)
    for end in foster_ends:
        for page in task_pages:
            assert reachable(end, page), f'{end.value} -> {page.value}'


def start_exploration(console, scenario):
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5.0)
    return svc


def test_a_schedule_marked_cut_in_runs_inside_the_running_task_with_its_own_count(console):
    scenario = Scenario(spirit_rounds=2)
    svc = start_exploration(console, scenario)
    svc._handle_schedule_trigger(rule('spirit', cut_in=True, times=3), 'r1@1')
    scenario.go_on.set()
    try:
        assert _wait_until(lambda: by_task(svc)['spirit']['completed'] == 1)
        assert by_task(svc)['spirit']['progress_target'] == 3
        assert by_task(svc)['exploration']['completed'] == 2
    finally:
        scenario.finish_spirit.set()
    assert idle(svc)
    # 御灵 normally has the same priority as 探索; as a cut-in it takes the next round boundary.
    assert scenario.order == ['exploration'] * 2 + ['spirit'] * 2 + ['exploration'] * 4
    assert scenario.spirit.settings.times == 3          # the rule's count, not the config default
    items = by_task(svc)
    assert items['spirit']['status'] == 'done' and items['spirit']['schedule_id'] == 'r1'
    assert (items['spirit']['completed'], items['spirit']['progress_target']) == (2, 3)
    assert items['exploration']['status'] == 'done' and items['exploration']['completed'] == 6


def test_awakening_cut_in_receives_the_rules_kirin_and_floor(console):
    class AwakeningScenario(Scenario):
        def register(self, app, settings, overrides=None):
            tasks = super().register(app, settings, overrides)
            handler = SimpleNamespace(completed=1, result=None, settings=settings.awakening)

            def awaken(_tick):
                self.order.append((handler.settings.kirin, handler.settings.difficulty, handler.settings.times))
                return TaskResult.DONE

            tasks['awakening'] = (app.task('单人觉醒', awaken, priority=10), handler)
            return tasks

    scenario = AwakeningScenario()
    svc = start_exploration(console, scenario)
    scheduled = rule('awakening', cut_in=True, times=1)
    scheduled.options = {'kirin': '水麒麟', 'difficulty': 9}
    svc._handle_schedule_trigger(scheduled, 'awakening@1')
    scenario.go_on.set()
    assert idle(svc)
    assert scenario.order == ['exploration'] * 2 + [('水麒麟', 9, 1)] + ['exploration'] * 4
    items = by_task(svc)
    assert items['awakening']['run_id'] == items['exploration']['run_id']


def test_a_schedule_without_cut_in_still_waits_at_the_end_of_the_queue(console):
    scenario = Scenario()
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.enqueue('d1', task='mail', times=1)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5.0)
    svc._handle_schedule_trigger(rule('spirit', cut_in=False, times=3), 'r1@1')
    assert [item['task'] for item in svc.get_queue('d1')] == ['exploration', 'mail', 'spirit']
    scenario.go_on.set()
    assert idle(svc)
    assert scenario.order == ['exploration'] * 6 + ['mail', 'spirit']


def test_cut_in_of_a_task_that_cannot_enter_by_itself_waits_at_the_front_instead(console):
    scenario = Scenario()
    svc = console(scenario)
    svc.enqueue('d1', task='exploration', times=6)
    svc.enqueue('d1', task='mail', times=1)
    svc.start_device('d1')
    assert scenario.reached_round_two.wait(timeout=5.0)
    svc._handle_schedule_trigger(rule('solo', cut_in=True, times=2), 'r1@1')      # manual-entry task
    assert [(item['task'], item['status']) for item in svc.get_queue('d1')] == [
        ('exploration', 'running'), ('solo', 'pending'), ('mail', 'pending')]
    scenario.go_on.set()
    assert idle(svc)
    assert scenario.order == ['exploration'] * 6 + ['solo', 'mail']


def test_cut_in_with_invalid_count_is_rejected_before_enqueue(console):
    scenario = Scenario()
    svc = start_exploration(console, scenario)
    with pytest.raises(ValueError, match='每次执行一次'):
        svc._handle_schedule_trigger(rule('mail', cut_in=True, times=3), 'r1@1')
    scenario.go_on.set()
    assert idle(svc)
    assert scenario.order == ['exploration'] * 6
    assert 'mail' not in by_task(svc)


def test_only_one_cut_in_at_a_time_and_the_second_waits_at_the_front(console):
    scenario = Scenario()
    svc = start_exploration(console, scenario)
    svc._handle_schedule_trigger(FOSTER, 'foster@1')
    svc._handle_schedule_trigger(rule('spirit', cut_in=True, times=1), 'r1@1')
    scenario.go_on.set()
    assert idle(svc)
    assert scenario.order == ['exploration'] * 2 + ['foster'] + ['exploration'] * 4 + ['spirit']


def test_cut_in_flag_is_saved_validated_and_defaults_to_off(console):
    svc = console(Scenario())
    base = {'name': 'R', 'device_id': 'd1', 'kind': 'daily', 'time_hhmm': '12:00',
            'target_type': 'task', 'target_key': 'mail'}
    assert svc.upsert_schedule(base)['cut_in'] is False
    saved = svc.upsert_schedule({**base, 'cut_in': True})
    assert saved['cut_in'] is True
    assert any(r['id'] == saved['id'] and r['cut_in'] for r in svc.list_schedules()['rules'])
    with pytest.raises(ValueError):
        svc.upsert_schedule({**base, 'cut_in': 'yes'})
