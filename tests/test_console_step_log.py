"""The console log tells each step in plain words instead of repeating per-tick bookkeeping."""
import logging

from maaplus import GuardResult, TaskResult

from yys.console.logs import DeviceLogStore, EventBroadcaster, ConsoleTraceSession, is_routine_trace
from yys.console.narration import StepNarrator, friendly_error

NAV_ERROR = {'type': 'NavigationError',
             'message': "context <Scene.COURTYARD_AGENCY: '庭院事务'> exceeded navigation timeout 30000 ms"}


def narrate(events, clock=None):
    out = []
    now = clock or [0.0]
    narrator = StepNarrator(lambda **entry: out.append(entry), clock=lambda: now[0])
    for item in events:
        if isinstance(item, (int, float)):
            now[0] += item
        else:
            narrator.feed(item[0], item[1])
    return [(entry['level'], entry['task'], entry['message']) for entry in out]


def hit(name, box, image='a'):
    return ('recognition', {'name': name, 'hit': True, 'box': box, 'image_sha256': image})


def tick(task, result='CONTINUE'):
    return ('task.tick', {'task': task, 'result': result})


def ignore(task, guard='通用弹窗'):
    return ('guard.checked', {'task': task, 'guard': guard, 'decision': GuardResult.IGNORE})


def test_a_run_reads_as_steps_and_idle_ticks_add_nothing():
    lines = narrate([
        ignore('领取邮箱'),
        hit('MailUI.邮箱入口图片', [1138, 23, 34, 23]),
        ('controller.action', {'action': 'click', 'point': [1165, 29]}),
        tick('领取邮箱'),
        *[item for _ in range(20) for item in (ignore('领取邮箱'), tick('领取邮箱'))],
        hit('MailUI.一键领取', [60, 580, 80, 60], image='b'),
        ('controller.action', {'action': 'click', 'point': [125, 614]}),
        tick('领取邮箱', TaskResult.DONE),
    ])
    assert lines == [
        ('INFO', '领取邮箱', '开始任务「领取邮箱」'),
        ('INFO', '领取邮箱', '点击「邮箱入口图片」（1165, 29）'),
        ('INFO', '领取邮箱', '点击「一键领取」（125, 614）'),
        ('INFO', '领取邮箱', '任务「领取邮箱」完成'),
    ]


def test_click_names_come_from_the_current_frame_only():
    lines = narrate([
        tick('探索'),
        hit('X.旧按钮', [100, 100, 50, 50], image='old'),
        ('recognition', {'name': 'X.别的', 'hit': False, 'box': None, 'image_sha256': 'new'}),
        ('controller.action', {'action': 'click', 'point': [120, 120]}),
    ])
    assert lines[-1] == ('INFO', '探索', '点击 （120, 120）')


def test_long_wait_says_how_long_and_what_the_screen_shows_then_the_plain_reason():
    lines = narrate([
        tick('每日一签'),
        hit('CourtyardUI.加成', [370, 56, 16, 16]),
        6, tick('每日一签'), 1, tick('每日一签'),        # one notice at 5 s, not one per tick
        10, tick('每日一签'),
        ('task.failed', {'task': '每日一签', 'error': NAV_ERROR, 'report_path': 'r/summary.md'}),
        ('task.failed', {'task': '一键每日', 'status': 'failed',
                         'error': "Tasks failed: '每日一签': NavigationError: " + NAV_ERROR['message']}),
    ])
    assert lines == [
        ('INFO', '每日一签', '开始任务「每日一签」'),
        ('INFO', '每日一签', '等待中，已 6 秒没有操作；画面上认出：加成'),
        ('WARNING', '每日一签', '等待中，已 17 秒没有操作；画面上认出：加成'),
        ('ERROR', '每日一签', '任务「每日一签」失败：前往「庭院事务」超时（30 秒），一直没有到达这个界面'),
        ('INFO', '每日一签', '失败报告已保存：r/summary.md'),
        ('ERROR', '一键每日', '任务「一键每日」失败：子任务「每日一签」失败：前往「庭院事务」超时（30 秒），一直没有到达这个界面'),
    ]


def test_guards_speak_only_when_they_act():
    lines = narrate([
        tick('单人副本'),
        ignore('单人副本'),
        ('guard.checked', {'task': '单人副本', 'guard': '通用弹窗', 'decision': GuardResult.HANDLED}),
        ('guard.handled', {'task': '单人副本', 'guard': '通用弹窗'}),
        ('guard.checked', {'task': '单人副本', 'guard': '意外购买弹窗', 'decision': 'ABORT'}),
    ])
    assert lines[1:] == [
        ('INFO', '单人副本', '守卫「通用弹窗」处理了当前画面'),
        ('ERROR', '单人副本', '守卫「意外购买弹窗」中止了任务'),
    ]


def test_ignored_guard_checks_are_routine_whether_enum_or_text():
    # Live 2026-11-15: the enum form slipped through and one run logged 224 empty guard lines.
    assert is_routine_trace('guard.checked', {'decision': GuardResult.IGNORE})
    assert is_routine_trace('guard.checked', {'decision': 'IGNORE'})
    assert not is_routine_trace('guard.checked', {'decision': GuardResult.HANDLED})


def test_unknown_errors_keep_their_text():
    assert friendly_error({'type': 'TimeoutError', 'message': 'Reward did not return'}) == 'TimeoutError: Reward did not return'
    assert friendly_error('') == '未知错误'


def test_trace_session_writes_steps_and_drops_framework_bookkeeping(tmp_path):
    from yys.console.logs import ensure_log_capture_installed, log_context
    store = DeviceLogStore(EventBroadcaster())
    trace = ConsoleTraceSession(tmp_path, device_id='d', log_store=store, broadcaster=EventBroadcaster(), task_name='探索')
    ensure_log_capture_installed()
    with log_context(device_id='d', task_name='探索', store=store):
        logging.getLogger('maaplus.scheduler').info('task requested task=%s priority=%d trigger=submit', '探索', 10)
        logging.getLogger('maaplus.scheduler').warning('recurring task paused after terminal failure task=%s', '探索')
        for _ in range(30):
            trace.write('guard.checked', task='探索', guard='通用弹窗', decision=GuardResult.IGNORE)
            trace.write('task.tick', task='探索', result=TaskResult.CONTINUE)
    entries = store.query('d', limit=0)
    assert [(e['kind'], e['message']) for e in entries] == [
        ('log', 'recurring task paused after terminal failure task=探索'),
        ('step', '开始任务「探索」'),
    ]


def test_a_task_that_handed_over_the_screen_is_reported_as_continuing():
    lines = narrate([
        tick('探索', 'YIELD'),
        tick('寄养', TaskResult.DONE),
        tick('探索', 'YIELD'),
        tick('探索', TaskResult.DONE),
        tick('探索'),                      # a later, separate run of the same task starts again
    ])
    assert [message for _level, _task, message in lines] == [
        '开始任务「探索」', '开始任务「寄养」', '任务「寄养」完成',
        '回到任务「探索」，从上次的进度继续', '任务「探索」完成', '开始任务「探索」',
    ]
