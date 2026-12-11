"""Focused tests for the compact task log and failure evidence."""
import json
import logging
from pathlib import Path

from maaplus import GuardResult, TaskResult

from yys.console.feedback import steps_from_trace
from yys.console.history import load_archived_run_logs
from yys.console.logs import ConsoleTraceSession, DeviceLogStore, EventBroadcaster, ensure_log_capture_installed, log_context
from yys.narration import EVIDENCE_LIMIT, StepNarrator, TaskTraceSession, friendly_error


def tick(task, result=TaskResult.CONTINUE):
    return ('task.tick', {'task': task, 'result': result})


def narrate(events):
    entries = []
    now = [0.0]
    narrator = StepNarrator(lambda **entry: entries.append(entry), clock=lambda: now[0])
    for item in events:
        if isinstance(item, (int, float)):
            now[0] += item
        else:
            narrator.feed(*item)
    return entries


def test_ticks_and_inputs_stay_quiet_and_the_result_is_emitted_once():
    entries = narrate([
        ('guard.checked', {'task': '领取邮箱', 'decision': GuardResult.IGNORE}),
        ('task.phase', {'task': '领取邮箱', 'phase': 'WAIT_CONFIRM'}),
        ('controller.action', {'action': 'click', 'point': [1165, 29]}),
        *[tick('领取邮箱') for _ in range(20)],
        ('task.outcome', {'task': '领取邮箱', 'status': 'done', 'completed': 1, 'reason': 'claimed'}),
        tick('领取邮箱', TaskResult.DONE),
        ('task.done', {'task': '领取邮箱', 'completed': 1}),
    ])
    assert [entry['event'] for entry in entries] == ['task.started', 'task.phase', 'task.done']
    assert entries[-1]['fields']['completed'] == 1


def test_initial_start_is_quiet_but_keeps_phase_when_the_first_screen_stalls():
    entries = narrate([('task.phase', {'task': '寄养', 'phase': 'start'}), 11, tick('寄养')])
    assert [e['event'] for e in entries] == ['task.started', 'task.waiting']
    assert entries[-1]['fields']['phase'] == 'start'


def test_same_phase_can_warn_again_after_one_hundred_rounds():
    task = '业原火'
    rounds = [('task.progress', {'task': task, 'completed': i, 'target': 101}) for i in range(1, 101)]
    entries = narrate([('task.phase', {'task': task, 'phase': 'BATTLE'}), 11, tick(task), *rounds,
                       11, tick(task), 11, tick(task)])
    waits = [e['fields'] for e in entries if e['event'] == 'task.waiting']
    assert len(waits) == 2
    assert waits[-1]['completed'] == 100 and waits[-1]['phase'] == 'BATTLE'


def test_wait_and_failure_have_current_evidence_and_one_report_line():
    entries = narrate([
        tick('领取邮箱'),
        ('task.phase', {'task': '领取邮箱', 'phase': 'WAIT_REWARD'}),
        ('recognition', {'name': 'Mail.旧按钮', 'image_sha256': 'a', 'hit': True}),
        ('controller.action', {'action': 'click', 'point': [100, 200]}),
        ('recognition', {'name': 'Mail.一键领取', 'image_sha256': 'b', 'hit': True}),
        11, tick('领取邮箱'), 20, tick('领取邮箱'),
        ('task.failed', {'task': '领取邮箱', 'error': '领取结果未知', 'report_path': 'failures/summary.md'}),
        ('task.failed', {'task': '领取邮箱', 'error': '重复的队列异常'}),
    ])
    assert [entry['event'] for entry in entries] == ['task.started', 'task.phase', 'task.waiting', 'task.failed']
    for entry in entries[-2:]:
        assert entry['fields']['phase'] == 'WAIT_REWARD'
        assert entry['fields']['visible'] == ['一键领取']
        assert entry['fields']['last_action'] == '点击 (100, 200)'
    failure = entries[-1]
    assert failure['fields']['reason'] == '领取结果未知'
    assert failure['fields']['report_path'] == 'failures/summary.md'


def test_intermediate_progress_prevents_false_waits_and_is_available_on_failure():
    task = '觉醒'

    def progress(completed):
        return ('task.progress', {'task': task, 'completed': completed, 'target': 20})

    entries = narrate([
        tick(task), progress(1), 6, progress(2), 6, progress(3), tick(task),
        ('task.failed', {'task': task, 'error': '回复超时'}),
    ])
    assert [entry['event'] for entry in entries] == ['task.started', 'task.progress', 'task.failed']
    assert (entries[-1]['fields']['completed'], entries[-1]['fields']['target']) == (3, 20)


def test_lost_panel_failure_identifies_prior_hit_and_swipe_without_claiming_panel_is_visible():
    task = '个人突破'
    entries = narrate([
        ('task.phase', {'task': task, 'phase': 'PRESET'}),
        ('recognition', {'name': 'PresetUI.预设组名', 'hit': True, 'image_sha256': 'panel'}),
        ('controller.action', {'action': 'swipe', 'points': [[464, 200], [464, 350], [464, 486]]}),
        ('recognition', {'name': 'PresetUI.预设滑块', 'hit': False, 'image_sha256': 'board'}),
        ('task.failed', {'task': task, 'error': '选择预设时面板已关闭'}),
    ])
    fields = entries[-1]['fields']
    assert fields['visible'] == []
    assert fields['last_hit'] == '预设组名'
    assert fields['last_action'] == '滑动 (464, 200) → (464, 486)'
    assert '此前命中 预设组名' in entries[-1]['message']


def test_receipt_resets_wait_clock_but_repeated_message_does_not():
    task = '每周商店'
    receipt = ('logic.step', {'task': task, 'message': '购买已确认 · 御行达摩'})
    entries = narrate([tick(task), 8, receipt, 5, tick(task), receipt, 6, tick(task)])
    assert [entry['event'] for entry in entries] == ['task.started', 'logic.step', 'task.waiting']
    assert entries[-1]['fields']['waited_s'] == 11


def test_latest_step_is_scoped_to_the_running_task(tmp_path):
    entries = []
    trace = TaskTraceSession(tmp_path, emit=lambda **entry: entries.append(entry), task_name='六道椒图')
    assert trace.latest_step('六道椒图') is None
    trace.write('logic.step', task='六道椒图', message='选择神秘之屿')
    assert trace.latest_step('六道椒图') == '选择神秘之屿'
    trace.write('logic.step', task='六道椒图', message='已购买柔风抱暖')
    assert trace.latest_step('六道椒图') == '已购买柔风抱暖'
    assert trace.latest_step('探索') is None
    trace.write('task.done', task='六道椒图')
    assert trace.latest_step('六道椒图') is None
    assert [entry['message'] for entry in entries if entry['event'] == 'logic.step'] == [
        '选择神秘之屿', '已购买柔风抱暖',
    ]


def test_battle_wait_requires_a_confirmed_combat_screen():
    phase = ('task.phase', {'task': '探索', 'phase': 'BATTLE'})
    marker = ('recognition', {'name': 'BattleUI.自动战斗_战斗界面鬼火8', 'hit': True})
    confirmed = narrate([phase, marker, 12, tick('探索'), 33, tick('探索')])
    assert [e['fields']['waited_s'] for e in confirmed if e['event'] == 'task.waiting'] == [45]
    missed = narrate([phase, 10, tick('探索')])
    assert missed[-1]['event'] == 'task.waiting' and missed[-1]['fields']['waited_s'] == 10
    dungeon = ('task.phase', {'task': '组队战斗', 'phase': 'battle.BATTLE'})
    entries = narrate([dungeon, marker, 10, tick('组队战斗'), 35, tick('组队战斗')])
    assert [e['fields']['waited_s'] for e in entries if e['event'] == 'task.waiting'] == [45]
    contract = ('task.phase', {'task': '契灵', 'phase': 'battle.BATTLE'})
    entries = narrate([contract, marker, 56, tick('契灵'), 14, tick('契灵')])
    assert [e['fields']['waited_s'] for e in entries if e['event'] == 'task.waiting'] == [70]
    unknown = narrate([contract, 10, tick('契灵')])
    assert [e['fields']['waited_s'] for e in unknown if e['event'] == 'task.waiting'] == [10]


def test_hyakki_does_not_warn_at_ten_seconds_when_the_throwing_screen_is_visible():
    name = '百鬼夜行'
    phase = ('task.phase', {'task': name, 'phase': 'THROW'})
    hud = ('recognition', {'name': 'HyakkiHUDUI.百鬼豆袋', 'hit': True})
    countdown = lambda seconds: ('task.countdown', {'task': name, 'remaining_seconds': seconds})
    entries = narrate([tick(name), hud, phase, 10, tick(name), countdown(34), 30, countdown(15),
                       30, tick(name), countdown(15), 15, tick(name)])
    warning, = [entry for entry in entries if entry['event'] == 'task.waiting']
    assert warning['fields']['waited_s'] == 45
    assert warning['fields']['remaining_seconds'] == 15
    assert not any(entry['event'] == 'task.countdown' for entry in entries)
    entries = narrate([phase, 10, tick(name)])
    assert entries[-1]['event'] == 'task.waiting' and entries[-1]['fields']['waited_s'] == 10


def test_six_paths_opening_animation_and_confirmed_boss_allow_normal_waits():
    name = '六道椒图'
    entries = narrate([
        ('task.phase', {'task': name, 'phase': 'OPENING'}),
        ('recognition', {'name': 'LiudaoOpeningUI.开局柔风', 'hit': True, 'image_sha256': 'opening'}),
        12, tick(name),
        ('recognition', {'name': 'BattleUI.准备_检测在战斗场景', 'hit': True, 'image_sha256': 'boss'}),
        ('task.phase', {'task': name, 'phase': 'BOSS_BATTLE'}),
        65, tick(name), 10, tick(name),
    ])
    warning, = [entry for entry in entries if entry['event'] == 'task.waiting']
    assert warning['fields']['phase'] == 'BOSS_BATTLE'
    assert warning['fields']['waited_s'] == 75


def test_recognized_navigation_changes_keep_waits_quiet_until_the_page_stalls():
    name = '每日一签'
    observe = lambda scene: ('navigation.scene', {'task': name, 'scene': scene})
    entries = narrate([tick(name), observe('觉醒挑战'), 6, observe('探索主界面'), 6,
                       observe('庭院'), tick(name), 7, observe('庭院'), tick(name), 3, tick(name)])
    assert [entry['event'] for entry in entries] == ['task.started', 'task.waiting']
    assert entries[-1]['fields']['scene'] == '庭院'
    assert entries[-1]['fields']['waited_s'] == 10


def test_preset_wait_reports_the_last_confirmed_selection_once():
    name = '探索'
    observe = lambda step: ('preset.observed', {'task': name, 'step': step})
    team = '已选中队伍「探索」'
    entries = narrate([tick(name), ('task.phase', {'task': name, 'phase': 'PRESET'}), 4,
                       observe('已打开队伍预设面板'), 6, observe('已选中小组「日常」'), 5,
                       observe(team), tick(name), 7, observe(team), tick(name), 3, tick(name)])
    assert [entry['event'] for entry in entries] == ['task.started', 'task.phase', 'task.waiting']
    assert entries[-1]['fields']['preset_step'] == team
    assert entries[-1]['fields']['waited_s'] == 10


def test_summary_distinguishes_chapters_from_battles_and_mail_checks_from_rewards():
    entries = narrate([
        ('task.done', {'task': '探索', 'completed': 6, 'target': 6, 'attacks': 42, 'victories': 42}),
        ('task.done', {'task': '领取邮箱', 'completed': 1, 'reason': 'no claimable mail'}),
        ('task.failed', {'task': '百鬼夜行', 'completed': 3, 'target': 8, 'attacks': 4, 'error': '等待结算超时'}),
        ('task.done', {'task': '个人突破', 'completed': 9, 'target': 9, 'reason': 'requested victories reached'}),
    ])
    assert entries[0]['message'] == '完成 6/6 章，进攻 42 次，胜利 42 次'
    assert entries[1]['message'] == '完成 · 邮箱没有可领取的邮件'
    assert entries[1]['fields']['completed'] == 1
    assert entries[2]['message'] == '失败 3/8 局，确认开局 4 次 · 等待结算超时'
    assert entries[3]['message'] == '完成 9/9 胜'
    assert entries[3]['fields']['reason'] == 'requested victories reached'


def test_new_submission_reports_an_immediate_failure_after_the_same_task_failed():
    requested = ('task.requested', {'task': '探索'})
    failed = ('task.failed', {'task': '探索', 'error': '设备截图失败'})
    entries = narrate([requested, failed, failed, requested, failed])
    assert [entry['event'] for entry in entries] == ['task.failed', 'task.failed']


def test_empty_quota_skip_reports_the_reason_without_repeating_zero_progress():
    entry, = narrate([('task.skipped', {'task': '地域鬼王', 'completed': 0, 'target': 0,
                                      'attacks': 0, 'reason': '今日可用挑战位已用完'})])
    assert entry['message'] == '跳过 · 今日可用挑战位已用完'
    assert entry['fields']['completed'] == entry['fields']['target'] == entry['fields']['attacks'] == 0


def test_scheduler_failure_wins_over_unconfirmed_handler_outcome():
    entries = narrate([
        tick('领取邮箱'),
        ('task.outcome', {'task': '领取邮箱', 'status': 'done', 'completed': 1}),
        ('task.failed', {'task': '领取邮箱', 'error': '任务超时'}),
    ])
    assert [entry['event'] for entry in entries] == ['task.started', 'task.failed']


def test_guard_streak_reports_once_then_failure_includes_abort_source():
    handled = {'task': '探索', 'guard': '网络恢复', 'decision': GuardResult.HANDLED}
    entries = narrate([
        tick('探索'),
        ('guard.handled', {**handled, 'consecutive': 1}),
        ('guard.handled', {**handled, 'consecutive': 2}),
        tick('探索'),
        ('guard.handled', {**handled, 'consecutive': 1}),
        ('guard.checked', {'task': '探索', 'guard': '意外购买', 'decision': GuardResult.ABORT}),
        ('task.failed', {'task': '探索', 'error': '守卫已中止'}),
    ])
    assert [entry['event'] for entry in entries] == ['task.started', 'guard.handled', 'task.failed']
    assert entries[-1]['fields']['guard'] == '意外购买'


def test_resuming_after_a_cut_in_preserves_phase_and_counts_as_one_run():
    entries = narrate([
        tick('探索', TaskResult.YIELD),
        ('task.phase', {'task': '探索', 'phase': 'ENTER'}),
        tick('寄养', TaskResult.DONE),
        tick('探索'),
        tick('探索', TaskResult.DONE),
        tick('探索'),
    ])
    assert [entry['event'] for entry in entries] == [
        'task.started', 'task.phase', 'task.started', 'task.done', 'task.resumed', 'task.done', 'task.started',
    ]
    assert entries[4]['fields']['phase'] == 'ENTER'


def test_console_streams_sampled_diagnostics_and_archives_them_alongside_compact_steps(tmp_path):
    store = DeviceLogStore(EventBroadcaster())
    trace = ConsoleTraceSession(tmp_path / '.maaplus/runs', device_id='d', log_store=store, task_name='探索')
    trace.archive_developer_log = True
    ensure_log_capture_installed()
    with trace, log_context(device_id='d', task_name='探索', store=store, run_id=trace.run_id):
        logging.getLogger('maaplus.scheduler').info('task requested task=探索')
        logging.getLogger('maaplus.scheduler').warning('recurring task paused after terminal failure task=探索')
        trace.write('task.started', task='探索')
        trace.write('recognition', name='Mail.一键领取', hit=False, elapsed_ms=15.5)
        for _ in range(30):
            trace.write('guard.checked', task='探索', guard='通用弹窗', decision=GuardResult.IGNORE)
            trace.write('recognition', name='Mail.一键领取', image_sha256='frame', hit=True, box=[1, 2, 3, 4])
            trace.write('task.tick', task='探索', result=TaskResult.CONTINUE, tick_ms=41.2)
        trace.write('controller.action', action='click', point=[123, 456], duration_ms=50)
        trace.write('task.tick', task='探索', result=TaskResult.DONE)
    entries = store.query('d', limit=0)
    assert [(e['kind'], e['message']) for e in entries if e['kind'] != 'trace'] == [
        ('log', 'recurring task paused after terminal failure task=探索'),
        ('step', '开始任务'), ('step', '完成'),
    ]
    recognition = [e for e in entries if e['event'] == 'recognition']
    assert [e['fields']['hit'] for e in recognition] == [False, True]
    assert recognition[-1]['fields']['box'] == [1, 2, 3, 4]
    click, = store.query('d', level='DEBUG', search='"point":[123,456]')
    assert click['event'] == 'controller.action' and click['run_id'] == trace.run_id
    assert {e['fields']['result'] for e in entries if e['event'] == 'task.tick'} == {'CONTINUE', 'DONE'}
    store.clear('d')
    assert load_archived_run_logs(tmp_path, 'd', trace.run_id) == entries
    records = [json.loads(raw) for raw in trace.path.read_text(encoding='utf-8').splitlines()]
    assert [row['event'] for row in records] == ['task.started', 'task.done']
    assert all(row['key_log'] for row in records)
    assert [line.split('[探索] ', 1)[1] for line in steps_from_trace(trace.path).splitlines()] == ['开始任务', '完成']


def test_developer_log_includes_original_exception_stack_and_report(tmp_path):
    store = DeviceLogStore(EventBroadcaster())
    with ConsoleTraceSession(tmp_path, device_id='d', log_store=store, task_name='探索') as trace:
        try:
            raise RuntimeError('fixture navigation failure')
        except RuntimeError as error:
            report = trace.failure_report('探索', error, attempts=2)
    entry, = store.query('d', level='ERROR', run_id=trace.run_id)
    assert entry['event'] == 'task.exception'
    assert entry['fields']['attempts'] == 2
    assert entry['fields']['report_path'] == str(report)
    assert 'raise RuntimeError' in entry['fields']['traceback']
    exported = store.export_text('d', run_id=trace.run_id)
    assert '[task.exception]' in exported and 'Traceback (most recent call last)' in exported


def test_failure_keeps_only_a_bounded_window_of_raw_evidence(tmp_path):
    with TaskTraceSession(tmp_path, emit=lambda **entry: None) as trace:
        trace.write('task.started', task='探索')
        trace.write('controller.action', action='click', point=[123, 456])
        image = tmp_path / 'recognition.png'
        image.write_bytes(b'fixture image')
        for number in range(EVIDENCE_LIMIT + 20):
            trace.write('recognition', name=f'UI.button_{number}', hit=False,
                        locator={'large': 'unneeded'}, debug_path=image)
        report = trace.failure_report('探索', RuntimeError('stuck'), attempts=1)
        trace.write('task.failed', task='探索', error='stuck', report_path=report)
    rows = [json.loads(raw) for raw in trace.path.read_text(encoding='utf-8').splitlines()]
    assert [row['event'] for row in rows] == ['task.started', 'task.failed']
    assert all(row['key_log'] for row in rows)
    assert Path(rows[-1]['report_path']) == report
    evidence = [json.loads(raw) for raw in report.with_name('evidence.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(evidence) == EVIDENCE_LIMIT + 1
    assert evidence[0]['point'] == [123, 456]
    assert evidence[1]['name'] == 'UI.button_20'
    assert (report.parent / evidence[-1]['debug_path']).read_bytes() == image.read_bytes()
    assert all('locator' not in row for row in evidence)
    assert 'stuck' in report.with_name('traceback.txt').read_text(encoding='utf-8')


def test_business_failure_retains_evidence_without_a_false_success_line(tmp_path):
    entries = []
    with TaskTraceSession(tmp_path, emit=lambda **entry: entries.append(entry)) as trace:
        trace.write('task.tick', task='商店', result=TaskResult.CONTINUE)
        trace.write('recognition', name='Shop.确认', hit=True)
        trace.write('task.outcome', task='商店', status='failed', reason='购买结果未知')
        trace.write('task.tick', task='商店', result=TaskResult.DONE)
    assert [entry['event'] for entry in entries] == ['task.started', 'task.failed']
    rows = [json.loads(raw) for raw in trace.path.read_text(encoding='utf-8').splitlines()]
    assert [row['event'] for row in rows] == ['task.started', 'task.failed']
    report = Path(rows[-1]['report_path'])
    assert json.loads(report.with_name('evidence.jsonl').read_text(encoding='utf-8'))['name'] == 'Shop.确认'


def test_failure_evidence_preserves_last_hit_and_input_before_long_sequence_of_misses(tmp_path):
    with TaskTraceSession(tmp_path, emit=lambda **entry: None) as trace:
        trace.write('recognition', name='PresetUI.预设组名', hit=True)
        trace.write('controller.action', action='swipe', points=[[464, 200], [464, 486]])
        for number in range(EVIDENCE_LIMIT + 1):
            trace.write('recognition', name=f'miss_{number}', hit=False)
        report = trace.failure_report('个人突破', RuntimeError('面板已关闭'), attempts=1)
    rows = [json.loads(line) for line in report.with_name('evidence.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows) == EVIDENCE_LIMIT + 2
    assert rows[0]['name'] == 'PresetUI.预设组名'
    assert rows[1]['points'] == [[464, 200], [464, 486]]
    assert rows[-1]['name'] == f'miss_{EVIDENCE_LIMIT}'


def test_cut_in_failure_keeps_separate_evidence_for_the_resuming_task(tmp_path):
    with TaskTraceSession(tmp_path, emit=lambda **entry: None) as trace:
        trace.write('task.started', task='探索')
        trace.write('recognition', name='小怪', hit=True)
        trace.write('controller.action', action='click', point=[10, 20])
        trace.write('guard.checked', task='寄养', guard='截图尺寸', decision=GuardResult.IGNORE)
        for _ in range(EVIDENCE_LIMIT + 8):
            trace.write('recognition', name='寄养成功', hit=False)
        child = trace.failure_report('寄养', TimeoutError(), attempts=1)
        trace.write('task.failed', task='寄养', error='超时', report_path=child)
        trace.write('guard.checked', task='探索', guard='截图尺寸', decision=GuardResult.IGNORE)
        parent = trace.failure_report('探索', TimeoutError(), attempts=1)
    missed = [json.loads(line) for line in child.with_name('evidence.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(missed) == EVIDENCE_LIMIT and all(r['name'] == '寄养成功' for r in missed)
    first, second = map(json.loads, parent.with_name('evidence.jsonl').read_text(encoding='utf-8').splitlines())
    assert first['name'] == '小怪' and second['point'] == [10, 20]


def test_verbose_preserves_raw_events_and_screenshot_retention(tmp_path):
    with TaskTraceSession(tmp_path, emit=lambda **entry: None, verbose=True) as trace:
        image = tmp_path / 'verbose.png'
        image.write_bytes(b'verbose fixture')
        trace.write('recognition', name='Shop.确认', hit=True, debug_path=image, locator={'threshold': 0.9})
        report = trace.failure_report('商店', RuntimeError('stuck'), attempts=1)
    rows = [json.loads(raw) for raw in trace.path.read_text(encoding='utf-8').splitlines()]
    assert [r['event'] for r in rows] == ['recognition', 'evidence.retained']
    assert rows[0]['locator']['threshold'] == 0.9
    assert Path(rows[1]['path']).read_bytes() == (report.parent / 'images' / image.name).read_bytes()


def test_verbose_child_failure_only_retains_the_childs_annotated_images(tmp_path, monkeypatch):
    with TaskTraceSession(tmp_path, emit=lambda **entry: None, verbose=True) as trace:
        for task in ('探索', '寄养'):
            trace.write('guard.checked', task=task, guard='截图尺寸', decision=GuardResult.IGNORE)
            image = tmp_path / f'{task}.png'
            image.write_bytes(task.encode())
            trace.write('recognition', name=task, hit=True, debug_path=image)
        # The complete verbose run may be much larger than available memory.
        def reject_full_read(*args, **kwargs):
            raise AssertionError('failure report reread the whole run')

        with monkeypatch.context() as patch:
            patch.setattr(Path, 'read_text', reject_full_read)
            report = trace.failure_report('寄养', RuntimeError('未确认'), attempts=1)
        assert [p.name for p in (report.parent / 'images').iterdir()] == ['寄养.png']
    raw = [json.loads(line) for line in trace.path.read_text(encoding='utf-8').splitlines()]
    assert [row['task'] for row in raw if row['event'] == 'recognition'] == ['探索', '寄养']


def test_friendly_errors_keep_the_cause():
    assert friendly_error({'type': 'TimeoutError', 'message': 'Reward did not return'}) == 'TimeoutError: Reward did not return'
    assert friendly_error("context <Scene.MAIL: '邮箱'> exceeded navigation timeout 30000 ms") == '前往「邮箱」超时（30 秒）'
    assert friendly_error('') == '未知错误'
