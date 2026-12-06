"""Project framework events into a compact, task-scoped diagnostic log."""
from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import logging
import json
from pathlib import Path
import re
import shutil
import threading
import time
import traceback

from maaplus.dev import JsonlTrace, TraceSession
from .failure_images import snapshot_pixels, write_raw_png


WAIT_NOTICE_S = 10
WAIT_NOTICES_BY_PHASE = {
    'BATTLE': (45, ('检测在战斗场景', '战斗界面鬼火8')),
    'BOSS_BATTLE': (75, ('检测在战斗场景', '战斗界面鬼火8')),
    'OPENING': (25, ('椒图开启', '椒图开启一', '椒图确定一', '开局跳过', '开局柔风')),
    'THROW': (45, ('百鬼豆袋',)),
}
WAIT_NOTICES_BY_TASK_PHASE = {'契灵': {'battle.BATTLE': 70}}
PROGRESS_INTERVAL = 10
EVIDENCE_LIMIT = 64
VISIBLE_LIMIT = 4
_SCENE = re.compile(r"context <[\w.]+: '([^']+)'> exceeded navigation timeout (\d+) ms")
_NAV_NAME = re.compile(r'Navigation to (\w+) timed out')
_SUBTASK = re.compile(r"^Tasks failed: '([^']+)': (?:\w+: )?")
_FRAMEWORK_DUPLICATES = ('task tick failed', 'task failed', 'failure report task=', 'invalid task result')
_PROGRESS_UNITS = {'探索': '章', '个人突破': '胜', '寮突': '胜', '探查': '胜',
                   '百鬼夜行': '局', '六道椒图': '轮极评分', '六道觉': '轮极评分', '契灵': '次捕获'}
_TARGET_REACHED = {'requested victories reached', 'requested games reached', 'requested 极 clears reached',
                   'requested count reached', 'requested challenge count reached'}
_RESULT_TEXT = {'no claimable mail': '邮箱没有可领取的邮件', 'claimed': '已领取',
                'nothing claimable': '没有可领取的奖励', 'free tasks claimed': '已领取免费任务奖励',
                'no individually recognized free row': '没有识别到可领取的免费项目',
                'individual free row reward observed': '已确认单项免费奖励',
                'no guild attempts': '寮突次数已用完', 'no guild selected': '未选择对手寮',
                'guild target already defeated': '对手寮已攻破',
                'placement confirmed': '已确认寄养成功', 'existing foster countdown read': '已读取寄养倒计时',
                'no active foster observed': '已核对可寄养空位',
                'no usable friend barriers': '没有可寄养的好友结界',
                'three low ratings in a row': '连续三轮未获「极」评分'}


def diagnostic_record(record):
    """Warnings and errors that are independent of the scheduler's terminal trace."""
    return (record.levelno >= logging.WARNING
            and not (record.name == 'maaplus.scheduler' and str(record.msg).startswith(_FRAMEWORK_DUPLICATES)))


@contextmanager
def filter_framework_log():
    logger = logging.getLogger('maaplus.scheduler')
    logger.addFilter(diagnostic_record)
    try:
        yield
    finally:
        logger.removeFilter(diagnostic_record)


def decision_name(value):
    return str(getattr(value, 'name', value) or '').rsplit('.', 1)[-1].upper()


def _active_wait_notice(task, phase, visible):
    name = phase.rsplit('.', 1)[-1].upper()
    seconds, markers = WAIT_NOTICES_BY_PHASE.get(name, (WAIT_NOTICE_S, ()))
    if any(marker.endswith(markers) for marker in visible):
        return WAIT_NOTICES_BY_TASK_PHASE.get(task, {}).get(phase, seconds)
    return WAIT_NOTICE_S


def friendly_error(error):
    kind = ''
    if isinstance(error, BaseException):
        kind = type(error).__name__
    elif isinstance(error, dict):
        kind, error = str(error.get('type') or ''), error.get('message')
    text = str(error or '').strip()
    text = _SUBTASK.sub(lambda m: f'子任务「{m.group(1)}」失败：', text)
    match = _SCENE.search(text)
    if match:
        text = _SCENE.sub(f'前往「{match.group(1)}」超时（{int(match.group(2)) / 1000:g} 秒）', text)
    elif _NAV_NAME.search(text):
        text = _NAV_NAME.sub(lambda m: f'前往 {m.group(1)} 超时', text)
    elif kind and kind not in text:
        text = f'{kind}: {text}' if text else kind
    return text or '未知错误'


@dataclass
class _TaskLog:
    last_progress: float
    phase: str = ''
    phases_seen: set[str] = field(default_factory=set)
    waits_seen: set[str] = field(default_factory=set)
    guards_seen: set[tuple[str, str]] = field(default_factory=set)
    last_logic: str = ''
    last_action: str = ''
    last_hit: str = ''
    guard: str = ''
    scene: str = ''
    preset_step: str = ''
    wait_notice: int = WAIT_NOTICE_S
    remaining_seconds: int | None = None
    completed: int | None = None
    target: int | None = None
    counts: dict = field(default_factory=dict)
    outcome: dict = field(default_factory=dict)


class StepNarrator:
    """One shared projection for live logs, command-line output and old traces."""

    def __init__(self, emit, *, clock=time.monotonic, task_name=''):
        self._emit = emit
        self._clock = clock
        self._default_task = task_name
        self._lock = threading.Lock()
        self._task = ''
        self._running = {}
        self._finished = {}
        self._image = None
        self._visible = {}

    @property
    def current_task(self):
        return self._task

    def preset_step(self, task):
        with self._lock:
            if state := self._running.get(task):
                return state.preset_step or None

    def latest_step(self, task):
        with self._lock:
            if state := self._running.get(task):
                return state.last_logic or None

    def feed(self, event, fields):
        handler = getattr(self, '_on_' + event.replace('.', '_'), None)
        if handler is not None:
            with self._lock:
                handler(fields)

    def _enter(self, task):
        if not task:
            return None
        state = self._running.get(task)
        if self._task == task and state is not None:
            return state
        self._task = task
        self._visible.clear()
        if state is None:
            self._finished.pop(task, None)
            state = self._running[task] = _TaskLog(self._clock())
            self._say('task.started', task, '开始任务')
        else:
            self._progress(state)
            self._say('task.resumed', task, '恢复任务', phase=state.phase)
        return state

    def _progress(self, state):
        state.last_progress = self._clock()

    def _say(self, event, task, message, *, level='INFO', **fields):
        self._emit(event=event, task=task or self._default_task, level=level, message=message, fields=fields)

    def _on_recognition(self, fields):
        image = fields.get('image_sha256')
        if image != self._image:
            self._image = image
            self._visible.clear()
        name = str(fields.get('name') or '').split('.', 1)[-1]
        if name:
            if fields.get('hit'):
                self._visible[name] = None
                state = self._running.get(self._task)
                if state:
                    state.last_hit = name
                    state.wait_notice = max(state.wait_notice, _active_wait_notice(self._task, state.phase, (name,)))
            else:
                self._visible.pop(name, None)

    def _on_controller_action(self, fields):
        state = self._running.get(self._task)
        if state is None:
            return
        action = fields.get('action')
        point = fields.get('point')
        if action == 'click' and isinstance(point, (list, tuple)) and len(point) == 2:
            state.last_action = f'点击 ({point[0]}, {point[1]})'
        elif action == 'swipe':
            points = fields.get('points')
            state.last_action = '滑动'
            if isinstance(points, (list, tuple)) and len(points) >= 2:
                start, end = points[0], points[-1]
                if all(isinstance(p, (list, tuple)) and len(p) == 2 for p in (start, end)):
                    state.last_action += f' ({start[0]}, {start[1]}) → ({end[0]}, {end[1]})'
        else:
            state.last_action = str(action or '')

    def _on_task_phase(self, fields):
        task = str(fields.get('task') or self._task)
        state = self._enter(task)
        phase = str(fields.get('phase') or '')
        if state is None or not phase or state.phase == phase:
            return
        state.phase = phase
        state.wait_notice = _active_wait_notice(task, phase, self._visible)
        state.remaining_seconds = None
        state.preset_step = ''
        self._progress(state)
        if phase.lower() != 'start' and phase not in state.phases_seen:
            state.phases_seen.add(phase)
            self._say('task.phase', task, f'阶段 {phase}', phase=phase)

    def _on_task_started(self, fields):
        self._enter(str(fields.get('task') or self._default_task))

    def _on_task_requested(self, fields):
        # A new submission can fail while capturing its first frame, before any tick is traced.
        self._finished.pop(str(fields.get('task') or ''), None)

    def _on_task_scheduled(self, fields):
        when = fields.get('when')
        if when:
            due = when.isoformat() if hasattr(when, 'isoformat') else str(when)
            self._say('task.scheduled', str(fields.get('task') or ''), f'下次执行 {due}', when=due)

    def _on_task_progress(self, fields):
        task = str(fields.get('task') or self._task)
        state = self._enter(task)
        completed = fields.get('completed')
        if state is None:
            return
        state.target = fields.get('target')
        state.counts.update({key: fields[key] for key in ('attacks', 'victories', 'settlements', 'give_ups')
                             if key in fields})
        if completed is not None and completed != state.completed:
            state.completed = completed
            self._progress(state)
            if completed > 0 and completed != state.target and (completed == 1 or completed % PROGRESS_INTERVAL == 0):
                progress = f'{completed}/{state.target}' if state.target else str(completed)
                self._say('task.progress', task, f'已完成 {progress} {_PROGRESS_UNITS.get(task, "次")}',
                          completed=completed, target=state.target)

    def _on_task_countdown(self, fields):
        state = self._running.get(str(fields.get('task') or self._task))
        remaining = fields.get('remaining_seconds')
        if state is not None and type(remaining) is int and remaining >= 0:
            if state.remaining_seconds is None or remaining < state.remaining_seconds:
                state.remaining_seconds = remaining
                self._progress(state)

    def _on_navigation_scene(self, fields):
        state = self._running.get(str(fields.get('task') or self._task))
        scene = str(fields.get('scene') or '')
        if state is not None and scene and scene != state.scene:
            state.scene = scene
            self._progress(state)

    def _on_preset_observed(self, fields):
        state = self._running.get(str(fields.get('task') or self._task))
        step = str(fields.get('step') or '')
        if state is not None and step and step != state.preset_step:
            state.preset_step = step
            self._progress(state)

    def _on_logic_step(self, fields):
        task = str(fields.get('task') or self._task or self._default_task)
        state = self._enter(task)
        message = str(fields.get('message') or '').strip()
        if state is None or not message or message == state.last_logic:
            return
        state.last_logic = message
        self._progress(state)
        if fields.get('wait_seconds'):
            state.last_progress = self._clock() + fields['wait_seconds']
        context = {key: value for key, value in fields.items() if key not in ('task', 'message', 'level')}
        self._say('logic.step', task, message, level=str(fields.get('level') or 'INFO'), **context)

    def _on_guard_checked(self, fields):
        state = self._enter(str(fields.get('task') or ''))
        if state is not None and decision_name(fields.get('decision')) == 'ABORT':
            state.guard = str(fields.get('guard') or '')

    def _on_guard_handled(self, fields):
        task = str(fields.get('task') or self._task)
        state = self._enter(task)
        guard = str(fields.get('guard') or '')
        if state is not None and guard:
            state.guard = guard
            marker = (state.phase, guard)
            if marker not in state.guards_seen:
                state.guards_seen.add(marker)
                self._say('guard.handled', task, f'守卫处理「{guard}」', guard=guard,
                          decision=decision_name(fields.get('decision')))

    def _on_task_guard(self, fields):
        self._wait(str(fields.get('task') or self._task))

    def _on_task_outcome(self, fields):
        state = self._enter(str(fields.get('task') or self._task))
        if state is not None:
            state.outcome = fields

    def _on_task_tick(self, fields):
        task = str(fields.get('task') or self._task)
        state = self._enter(task)
        if state is None:
            return
        if decision_name(fields.get('result')) == 'DONE':
            self._finish(task, state.outcome or {'status': 'done'})
        else:
            state.guard = ''
            self._wait(task)

    def _context(self, task):
        state = self._running.get(task)
        if state is None:
            return {}
        visible = list(self._visible)[-VISIBLE_LIMIT:] if task == self._task else []
        context = {'phase': state.phase, 'visible': visible,
                   'last_action': state.last_action, 'guard': state.guard}
        if state.scene:
            context['scene'] = state.scene
        if state.preset_step:
            context['preset_step'] = state.preset_step
        if state.remaining_seconds is not None:
            context['remaining_seconds'] = state.remaining_seconds
        if not visible and state.last_hit:
            context['last_hit'] = state.last_hit
        return context

    @staticmethod
    def _context_text(context):
        parts = []
        if context.get('phase'):
            parts.append(f"阶段 {context['phase']}")
        if context.get('scene'):
            parts.append(f"最近确认页面 {context['scene']}")
        if context.get('preset_step'):
            parts.append(context['preset_step'])
        if 'remaining_seconds' in context:
            parts.append(f"游戏倒计时 {context['remaining_seconds']} 秒")
        if context.get('visible'):
            parts.append('最近识别 ' + '、'.join(context['visible']))
        elif context.get('last_hit'):
            parts.append('此前命中 ' + context['last_hit'])
        if context.get('last_action'):
            parts.append('最近输入 ' + context['last_action'])
        if context.get('guard'):
            parts.append('守卫 ' + context['guard'])
        return '（' + '，'.join(parts) + '）' if parts else ''

    def _wait(self, task):
        state = self._running.get(task)
        if state is None or state.phase in state.waits_seen:
            return
        seconds = int(self._clock() - state.last_progress)
        if seconds >= state.wait_notice:
            state.waits_seen.add(state.phase)
            context = self._context(task)
            self._say('task.waiting', task, f'已等待 {seconds} 秒' + self._context_text(context),
                      level='WARNING', waited_s=seconds, **context)

    def _on_task_failed(self, fields):
        task = str(fields.get('task') or self._task or self._default_task)
        if fields.get('retry_scheduled'):
            reason = friendly_error(fields.get('error'))
            context = self._context(task)
            self._say('task.retry', task, f'失败，等待重试 · {reason}' + self._context_text(context),
                      level='WARNING', reason=reason, attempt=fields.get('attempt'), **context)
            self._running.pop(task, None)
            if self._task == task:
                self._task = ''
            return
        self._finish(task, {**fields, 'status': 'failed'})

    def _on_task_done(self, fields):
        self._finish(str(fields.get('task') or self._default_task), fields)

    def _on_task_skipped(self, fields):
        self._finish(str(fields.get('task') or self._default_task), {**fields, 'status': 'skipped'})

    def _on_task_cancelled(self, fields):
        self._finish(str(fields.get('task') or self._default_task), {**fields, 'status': 'cancelled'})

    def _finish(self, task, fields):
        status = str(fields.get('status') or 'done')
        previous = self._finished.get(task)
        if previous is not None and (previous == status or status == 'done'):
            return
        self._finished[task] = status
        reason = fields.get('reason')
        child_reported = False
        if status == 'failed':
            error = reason or fields.get('error')
            child = _SUBTASK.match(str(error or ''))
            child_reported = bool(child and self._finished.get(child[1]) == 'failed')
            reason = f'子任务「{child[1]}」失败' if child_reported else friendly_error(error)
        elif not reason:
            reason = fields.get('error')
        state = self._running.get(task)
        completed = fields.get('completed', state.completed if state else None)
        target = fields.get('target', state.target if state else None)
        goal_met = status == 'done' and fields.get('goal_met') is True
        previewed = status == 'done' and fields.get('previewed') is True
        message = '预览完成' if previewed else {'done': '完成', 'failed': '失败', 'skipped': '跳过',
                                            'cancelled': '已停止'}.get(status, status)
        counts = dict(state.counts) if state else {}
        counts.update({key: fields[key] for key in ('attacks', 'victories', 'settlements', 'give_ups') if key in fields})
        hide_progress = previewed or (status == 'skipped' and not completed and not any(counts.values()))
        if not hide_progress and completed is not None and (target is not None or counts or task in _PROGRESS_UNITS or completed > 1):
            progress = f'{completed}/{target}' if target is not None and not goal_met else str(completed)
            message += f' {progress} {_PROGRESS_UNITS.get(task, "次")}'
        if not hide_progress and 'attacks' in counts:
            if task == '百鬼夜行':
                if counts['attacks'] != completed:
                    message += f"，确认开局 {counts['attacks']} 次"
            else:
                message += f"，进攻 {counts['attacks']} 次"
        if 'victories' in counts and counts['victories'] != completed:
            message += f"，胜利 {counts['victories']} 次"
        if 'settlements' in counts and counts['settlements'] != completed:
            message += f"，结算 {counts['settlements']} 次"
        if counts.get('give_ups'):
            message += f"，放弃 {counts['give_ups']} 次"
        if reason and not (status == 'done' and target == completed and str(reason) in _TARGET_REACHED):
            message += ' · ' + _RESULT_TEXT.get(str(reason), str(reason))
        context = self._context(task) if status == 'failed' and not child_reported else {}
        if fields.get('report_path'):
            context['report_path'] = str(fields['report_path'])
        if status == 'failed':
            message += self._context_text(context)
        if context.get('report_path'):
            message += ' · 报告 ' + context['report_path']
        early_stop = status == 'done' and not (goal_met or previewed) and target and completed is not None and completed < target
        level = 'ERROR' if status == 'failed' else 'WARNING' if early_stop else 'INFO'
        self._say(f'task.{status}', task, message, level=level,
                  status=status, completed=completed, target=target, reason=reason,
                  **{key: True for key, value in (('goal_met', goal_met), ('previewed', previewed)) if value},
                  **counts, **context)
        self._running.pop(task, None)
        if self._task == task:
            self._task = ''
            self._visible.clear()


@dataclass
class _TaskEvidence:
    recent: deque = field(default_factory=lambda: deque(maxlen=EVIDENCE_LIMIT))
    cleanup_steps: deque = field(default_factory=lambda: deque(maxlen=EVIDENCE_LIMIT))
    last_input: tuple | None = None
    last_hit: tuple | None = None
    defeat: tuple | None = None

    def append(self, event, fields):
        record = (time.time(), event, fields)
        self.recent.append(record)
        if event == 'battle.defeat':
            self.defeat = record
        elif event == 'controller.action':
            self.last_input = record
        elif fields.get('hit'):
            self.last_hit = record

    def records(self):
        anchors = [r for r in (self.defeat, self.last_input, self.last_hit) if r is not None]
        remaining = [r for r in self.recent if all(r is not anchor for anchor in anchors)]
        return sorted(anchors + remaining[-(EVIDENCE_LIMIT - len(anchors)):], key=lambda r: r[0])


class TaskTraceSession(TraceSession):
    """Persist key diagnostics and retain a bounded window of raw failure evidence."""

    def __init__(self, root, *, emit, task_name='', verbose=False, run_id=None, emit_event=None):
        super().__init__(root, run_id=run_id)
        self._emit = emit
        self._emit_event = emit_event
        self._default_task = task_name
        self._verbose = verbose
        self._evidence = {}
        self._latest_frames = {}
        self.reporting_task = None
        self._evidence_lock = threading.Lock()
        self._report_lock = threading.Lock()
        self._narrator = StepNarrator(self._record, task_name=task_name)

    @property
    def verbose(self):
        return self._verbose

    def preset_step(self, task):
        return self._narrator.preset_step(task)

    def latest_step(self, task):
        return self._narrator.latest_step(task)

    def observe_frame(self, image, task):
        pixels = snapshot_pixels(image)
        with self._evidence_lock:
            self._latest_frames[task] = pixels

    def _record(self, *, event, task, level, message, fields):
        if event in ('task.failed', 'task.skipped') and not fields.get('report_path'):
            # A handler can return a business failure without a scheduler exception.
            try:
                reason = fields.get('reason') or message
                report = (self._skip_report(task, reason) if event == 'task.skipped' else
                          self.failure_report(task, RuntimeError(reason), attempts=1))
                if report is not None:
                    fields = {**fields, 'report_path': str(report)}
                    message += ' · 报告 ' + str(report)
            except OSError:
                logging.getLogger(__name__).warning('写入任务报告时遇到错误', exc_info=True)
        super().write(event, **fields, task=task, level=level, message=message, key_log=True)
        self._emit(event=event, task=task, level=level, message=message, fields=fields)
        if event in ('task.done', 'task.failed', 'task.skipped', 'task.cancelled', 'task.retry'):
            with self._evidence_lock:
                self._evidence.pop(task, None)
                self._latest_frames.pop(task, None)
            for debug in tuple(self._debugs):
                if discard := getattr(debug, 'discard_task', None):
                    discard(task)

    def write(self, event, **fields):
        is_evidence = event in ('recognition', 'controller.action', 'battle.defeat')
        is_cleanup = event == 'logic.step' and fields.get('cleanup')
        if (is_evidence or is_cleanup) and not fields.get('task') and self._narrator.current_task:
            fields['task'] = self._narrator.current_task
        if event == 'controller.action' and fields.get('action') in ('click', 'swipe'):
            for debug in tuple(self._debugs):
                record = getattr(debug, 'record_input', None)
                if record and (digest := record(fields.get('task'))):
                    fields['image_sha256'] = digest
                    break
        if self._verbose:
            super().write(event, **fields)
        if is_evidence:
            keys = ('name', 'hit', 'box', 'debug_path', 'image_sha256', 'elapsed_ms', 'action', 'point', 'duration_ms')
            entry = {key: fields[key] for key in keys if key in fields}
            if fields.get('points'):
                entry['points'] = [fields['points'][0], fields['points'][-1]]
        if is_evidence or is_cleanup:
            owner = fields.get('task') or ''
            with self._evidence_lock:
                evidence = self._evidence.get(owner)
                if evidence is None:
                    evidence = self._evidence[owner] = _TaskEvidence()
                if is_cleanup:
                    evidence.cleanup_steps.append(fields['message'])
                else:
                    evidence.append(event, entry)
        self._narrator.feed(event, fields)
        if self._emit_event is not None:
            self._emit_event(event, fields, self._narrator.current_task or self._default_task)

    def _report_path(self, task_name):
        safe_name = re.sub(r'[^\w.-]+', '-', task_name).strip('.-') or 'task'
        return self.failures_dir / f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S%fZ}-{safe_name}' / 'summary.md'

    def _skip_report(self, task_name, reason):
        with self._evidence_lock:
            pixels = self._latest_frames.get(task_name)
        if pixels is None:
            return None
        report = self._report_path(task_name)
        digest = sha256(pixels).hexdigest()
        image = report.parent / 'images' / f'frame-1-last-frame-{digest}.png'
        image.parent.mkdir(parents=True, exist_ok=True)
        write_raw_png(image, pixels, {'run_id': self.run_id, 'task': task_name, 'last_frame': True,
                                      'image_sha256': digest, 'raw': True})
        payload = {'schema': 1, 'run_id': self.run_id, 'task': task_name, 'status': 'skipped',
                   'reason': reason, 'trace_path': str(self.path), 'debug_paths': [str(image)]}
        report.with_suffix('.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
        link = image.relative_to(report.parent).as_posix()
        report.write_text(f'# {task_name}已跳过\n\n- 运行 `{self.run_id}`\n- 原因 {reason}\n'
                          f'- [最后一帧截图](<{link}>)\n', encoding='utf-8')
        return report

    def failure_report(self, task_name, error, *, attempts):
        with self._report_lock:
            self.reporting_task = task_name
            try:
                return self._write_failure_report(task_name, error, attempts)
            finally:
                self.reporting_task = None

    def _write_failure_report(self, task_name, error, attempts):
        with self._evidence_lock:
            evidence = self._evidence.pop(task_name, None)
            if evidence is None and not self._narrator.current_task:
                evidence = self._evidence.pop('', None)
            records = evidence.records() if evidence else []
        # A verbose run can be hundreds of MB and include other tasks' annotated images.
        # Build the report from the failed task's window without reopening the shared log.
        report = self._report_path(task_name)
        directory = report.parent
        directory.mkdir(parents=True, exist_ok=True)
        paths = [fields['debug_path'] for _, _, fields in records if fields.get('debug_path')]
        for debug in tuple(self._debugs):
            try:
                paths.extend(debug.flush())
            except Exception:
                logging.getLogger(__name__).warning('保存故障截图时遇到错误', exc_info=True)
        retained = []
        for source in dict.fromkeys(map(Path, paths)):
            if source.is_file():
                target = directory / 'images' / source.name
                target.parent.mkdir(exist_ok=True)
                shutil.copy2(source, target)
                retained.append(str(target))
                self.write('evidence.retained', task=task_name, source_path=source, path=target, retained=True)
        kind = type(error).__name__
        payload = {'schema': 1, 'run_id': self.run_id, 'task': task_name, 'attempts': attempts,
                   'error': {'type': kind, 'message': str(error)}, 'trace_path': str(self.path), 'debug_paths': retained}
        if evidence and evidence.cleanup_steps:
            payload['cleanup_steps'] = list(evidence.cleanup_steps)
        report.with_suffix('.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
        stack = ''.join(traceback.format_exception(type(error), error, error.__traceback__))
        (directory / 'traceback.txt').write_text(stack, encoding='utf-8')
        lines = [f'# {task_name}失败', '', f'- 运行 `{self.run_id}`', f'- 尝试次数 {attempts}',
                 f'- 原因 `{kind}: {error}`', '- [异常堆栈](traceback.txt)']
        for path in retained:
            image = Path(path)
            lines.append(f'- [{image.name}](<{image.relative_to(directory).as_posix()}>)')
        if records:
            raw_frames = {p.stem.rsplit('-', 1)[-1]: p.relative_to(report.parent).as_posix()
                          for p in (report.parent / 'images').glob('frame-*.png')}
            with JsonlTrace(report.with_name('evidence.jsonl'), run_id=self.run_id) as evidence:
                for when, event, fields in records:
                    if fields.get('debug_path'):
                        image = report.parent / 'images' / Path(fields['debug_path']).name
                        if image.is_file():
                            fields = {**fields, 'debug_path': image.relative_to(report.parent).as_posix()}
                    digest = fields.get('image_sha256')
                    if digest in raw_frames:
                        fields = {**fields, 'raw_path': raw_frames[digest]}
                    evidence.write(event, timestamp=datetime.fromtimestamp(when, timezone.utc).isoformat(), **fields)
            lines.append('- [故障前的识别与输入](evidence.jsonl)')
        if cleanup_steps := payload.get('cleanup_steps'):
            lines.extend(['', '## 清理步骤', '', *(f'- {message}' for message in cleanup_steps)])
        report.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return report
