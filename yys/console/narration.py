"""Turns the raw trace of a run into a short step-by-step log a person can follow.

One line per thing that happened: a task starting, a click and what was clicked, a guard
stepping in, a wait that is taking long (with what the screen currently shows), the outcome.
Per-tick bookkeeping never reaches the log; it stays in run.jsonl.
"""
from __future__ import annotations

import re
import threading
import time
from typing import Any, Callable

WAIT_NOTICES = (5, 15, 30, 60, 120, 300, 600)
_SCENE = re.compile(r"context <[\w.]+: '([^']+)'> exceeded navigation timeout (\d+) ms")
_NAV_NAME = re.compile(r'Navigation to (\w+) timed out')
_SUBTASK = re.compile(r"^Tasks failed: '([^']+)': (?:\w+: )?")


def display_name(name: Any) -> str:
    text = str(name or '').split('.', 1)[-1]
    return text[7:] if text.startswith('guards_') else text


def decision_name(value: Any) -> str:
    return str(getattr(value, 'name', value) or '').rsplit('.', 1)[-1].upper()


def friendly_error(error: Any) -> str:
    kind = ''
    if isinstance(error, dict):
        kind, error = str(error.get('type') or ''), error.get('message')
    text = str(error or '').strip()
    text = _SUBTASK.sub(lambda m: f'子任务「{m.group(1)}」失败：', text)
    match = _SCENE.search(text)
    if match:
        seconds = int(match.group(2)) // 1000
        text = _SCENE.sub(f'前往「{match.group(1)}」超时（{seconds} 秒），一直没有到达这个界面', text)
    elif _NAV_NAME.search(text):
        text = _NAV_NAME.sub(lambda m: f'前往 {m.group(1)} 超时，一直没有到达这个界面', text)
    elif kind and kind not in text:
        text = f'{kind}: {text}' if text else kind
    return text or '未知错误'


def _distance(box, point) -> float:
    """0 inside the box, otherwise how far outside; a click may land in a named area around the match."""
    try:
        x, y, w, h = box
        dx = max(x - point[0], 0, point[0] - (x + w))
        dy = max(y - point[1], 0, point[1] - (y + h))
        return float(max(dx, dy))
    except (TypeError, ValueError):
        return float('inf')


NEARBY = 120


class StepNarrator:
    def __init__(self, emit: Callable[..., None], *, clock: Callable[[], float] = time.monotonic) -> None:
        self._emit = emit
        self._clock = clock
        self._lock = threading.Lock()
        self._task = ''
        self._unfinished: set[str] = set()
        self._image = None
        self._hits: dict[str, Any] = {}
        self._last_step = clock()
        self._notice = 0

    def feed(self, event: str, fields: dict[str, Any]) -> None:
        if event.startswith('maa.'):
            return
        handler = getattr(self, '_on_' + event.replace('.', '_'), None)
        if handler is None:
            return
        with self._lock:
            handler(fields)

    def _say(self, message: str, *, level: str = 'INFO', task: str = '', event: str = '', fields=None,
             step: bool = True) -> None:
        if step:
            self._last_step = self._clock()
            self._notice = 0
        self._emit(level=level, task=task or self._task, message=message, event=event, fields=fields or {})

    def _on_recognition(self, fields) -> None:
        image = fields.get('image_sha256')
        if image != self._image:
            self._image, self._hits = image, {}
        if fields.get('hit'):
            self._hits[display_name(fields.get('name'))] = fields.get('box')

    def _on_controller_action(self, fields) -> None:
        action = str(fields.get('action') or '')
        point = fields.get('point')
        where = f'（{int(point[0])}, {int(point[1])}）' if isinstance(point, (list, tuple)) and len(point) == 2 else ''
        if action == 'click':
            near = [(_distance(box, point), name) for name, box in self._hits.items() if name]
            near = [item for item in near if item[0] <= NEARBY]
            target = min(near)[1] if near else ''
            message = f'点击「{target}」{where}' if target else f'点击 {where}'.rstrip()
        elif action == 'swipe':
            message = f'滑动 {where}'.rstrip()
        else:
            message = f'操作 {action} {where}'.rstrip()
        self._say(message, event='controller.action', fields=fields)

    def _on_logic_step(self, fields) -> None:
        # The task explaining itself (yys/logic.py). Identical consecutive lines are said once.
        message = str(fields.get('message') or '').strip()
        task = str(fields.get('task') or self._task)
        if not message or (task, message) == getattr(self, '_last_logic', None):
            return
        self._last_logic = (task, message)
        self._say(f'【逻辑】{message}', task=task, event='logic.step', fields=fields)

    def _on_guard_handled(self, fields) -> None:
        self._say(f"守卫「{fields.get('guard')}」处理了当前画面", task=str(fields.get('task') or ''),
                  event='guard.handled', fields=fields)

    def _on_guard_checked(self, fields) -> None:
        self._enter(str(fields.get('task') or ''))  # the first guard check is the start of the first tick
        decision = decision_name(fields.get('decision'))
        if decision in ('IGNORE', 'HANDLED', ''):
            return  # HANDLED is reported by guard.handled
        level = 'ERROR' if decision == 'ABORT' else 'WARNING'
        what = '中止了任务' if decision == 'ABORT' else f'返回 {decision}'
        self._say(f"守卫「{fields.get('guard')}」{what}", level=level, task=str(fields.get('task') or ''),
                  event='guard.checked', fields=fields)

    def _enter(self, task: str) -> None:
        if task and task != self._task:
            self._task = task
            if task in self._unfinished:      # it gave the screen to another task and is back
                self._say(f'回到任务「{task}」，从上次的进度继续', event='task.resumed', fields={'task': task})
            else:
                self._unfinished.add(task)
                self._say(f'开始任务「{task}」', event='task.started', fields={'task': task})

    def _on_task_tick(self, fields) -> None:
        task = str(fields.get('task') or '')
        self._enter(task)
        if decision_name(fields.get('result')) == 'DONE':
            self._say(f'任务「{task}」完成', event='task.finished', fields=fields)
            self._unfinished.discard(task)
            self._task = ''
            return
        waited = self._clock() - self._last_step
        if self._notice < len(WAIT_NOTICES) and waited >= WAIT_NOTICES[self._notice]:
            while self._notice < len(WAIT_NOTICES) and waited >= WAIT_NOTICES[self._notice]:
                self._notice += 1
            seen = '、'.join(list(self._hits)[:6])
            screen = f'画面上认出：{seen}' if seen else '画面上没有认出任何已知元素'
            self._say(f'等待中，已 {int(waited)} 秒没有操作；{screen}', level='WARNING' if waited >= 15 else 'INFO',
                      event='task.waiting', fields={'waited_s': int(waited), 'visible': list(self._hits)}, step=False)

    def _on_task_failed(self, fields) -> None:
        task = str(fields.get('task') or '')
        reason = friendly_error(fields.get('error'))
        if fields.get('retry_scheduled'):
            self._say(f'任务「{task}」出错，稍后重试：{reason}', level='WARNING', task=task,
                      event='task.failed', fields=fields)
            return
        self._say(f'任务「{task}」失败：{reason}', level='ERROR', task=task, event='task.failed', fields=fields)
        self._unfinished.discard(task)
        if fields.get('report_path'):
            self._say(f"失败报告已保存：{fields['report_path']}", task=task, event='task.report')
        self._task = ''

    def _on_task_done(self, fields) -> None:
        task = str(fields.get('task') or '')
        done = fields.get('completed')
        self._say(f'「{task}」结束' + (f'，完成 {done} 次' if done not in (None, '') else ''), task=task,
                  event='task.done', fields=fields)
        self._task = ''
