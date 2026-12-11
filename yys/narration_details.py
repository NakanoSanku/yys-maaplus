"""Formatting and bounded state used by task narration."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import re
import time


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

@dataclass
class _TaskEvidence:
    milestones: deque = field(default_factory=lambda: deque(maxlen=256))
    misses: deque = field(default_factory=lambda: deque(maxlen=64))
    cleanup_steps: deque = field(default_factory=lambda: deque(maxlen=EVIDENCE_LIMIT))
    last_input: tuple | None = None
    last_hit: tuple | None = None
    defeat: tuple | None = None

    def append(self, event, fields):
        record = (time.time(), event, fields)
        if event == 'recognition' and not fields.get('hit'):
            self.misses.append(record)
        else:
            self.milestones.append(record)
        if event == 'battle.defeat':
            self.defeat = record
        elif event == 'controller.action':
            self.last_input = record
        elif fields.get('hit'):
            self.last_hit = record

    def records(self):
        anchors = [r for r in (self.defeat, self.last_input, self.last_hit) if r is not None]
        remaining = [r for r in (*self.milestones, *self.misses) if all(r is not anchor for anchor in anchors)]
        return sorted(anchors + remaining, key=lambda r: r[0])
