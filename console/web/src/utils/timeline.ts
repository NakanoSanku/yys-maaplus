import type { BadgeVariant } from '@astryxdesign/core/Badge';
import type { EstimateBasis, QueueItem, TimelineEntry } from '../api/types';

function pad2(n: number): string {
  return String(n).padStart(2, '0');
}

export function parseIsoDate(iso?: string): Date | null {
  if (!iso) return null;
  const parsed = new Date(iso);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

export function formatHHMM(iso?: string): string {
  const dt = parseIsoDate(iso);
  if (!dt) return '--:--';
  return `${pad2(dt.getHours())}:${pad2(dt.getMinutes())}`;
}

export function formatDateTimeShort(iso?: string): string {
  const dt = parseIsoDate(iso);
  if (!dt) return iso || '-';
  return `${pad2(dt.getMonth() + 1)}-${pad2(dt.getDate())} ${pad2(dt.getHours())}:${pad2(dt.getMinutes())}`;
}

export function formatEstimatedMinutes(seconds: number | null | undefined): string {
  if (seconds == null || seconds <= 0) return '耗时未知';
  return `预计 ${Math.max(1, Math.round(seconds / 60))} 分钟`;
}

export function formatDurationCompact(seconds: number | null | undefined): string {
  if (seconds == null || seconds <= 0) return '未知';
  if (seconds < 60) return `${Math.round(seconds)} 秒`;
  const mins = Math.round(seconds / 60);
  if (mins < 60) return `约 ${mins} 分钟`;
  const hours = Math.floor(mins / 60);
  const remMins = mins % 60;
  return remMins > 0 ? `约 ${hours} 小时 ${remMins} 分` : `约 ${hours} 小时`;
}

export function formatNextUpSubtitle(entry: TimelineEntry, nowIso = new Date().toISOString()): string {
  const dur = formatEstimatedMinutes(entry.estimate_seconds);
  if (entry.source === 'running') {
    if (entry.status === 'paused') return '已暂停 · 继续后重新估算';
    if (entry.estimate_basis === 'unknown') return '进行中 · 耗时未知';
    const end = formatHHMM(entry.expected_end);
    return end !== '--:--' ? `进行中 · 约 ${relativeClock(entry.expected_end, nowIso)} 结束` : `进行中 · ${dur}`;
  }
  if (entry.status === 'waiting_start') {
    return `待点开始 · ${dur}`;
  }
  return `约 ${relativeClock(entry.expected_start, nowIso)} 开始 · ${dur}`;
}

function relativeClock(iso: string, nowIso: string): string {
  const day = getDayGroupLabel(iso, nowIso);
  if (day === '后续') return formatDateTimeShort(iso);
  return `${day === '明天' ? '明天 ' : ''}${formatHHMM(iso)}`;
}

export function formatTimeRange(entry: TimelineEntry): string {
  const start = formatHHMM(entry.expected_start);
  if (entry.estimate_basis === 'unknown' && entry.source !== 'history') return `${start} · 结束时间未知`;
  const startDate = parseIsoDate(entry.expected_start);
  const endDate = parseIsoDate(entry.expected_end);
  const end = startDate && endDate && startDate.toDateString() !== endDate.toDateString()
    ? formatDateTimeShort(entry.expected_end) : formatHHMM(entry.expected_end);
  return end !== '--:--' && end !== start ? `${start}–${end}` : start;
}

export function getEstimateBasisLabel(basis: EstimateBasis): string {
  switch (basis) {
    case 'history':
      return '按历史平均';
    case 'default':
      return '粗略估计';
    default:
      return '时长未知';
  }
}

export function getSourceBadge(entry: TimelineEntry): { label: string; variant: BadgeVariant } {
  switch (entry.source) {
    case 'running':
      return { label: entry.status === 'paused' ? '已暂停' : '正在运行', variant: 'info' };
    case 'queue':
      return { label: '队列', variant: 'neutral' };
    case 'schedule':
      return {
        label: entry.schedule_name ? `计划:${entry.schedule_name}` : '计划',
        variant: 'purple',
      };
    case 'foster':
      return { label: '寄养', variant: 'orange' };
    case 'history':
      return {
        label: '已完成',
        variant: entry.status === 'failed' ? 'error' : 'success',
      };
  }
}

export function getDayGroupLabel(iso: string, nowIso: string): '今天' | '明天' | '后续' {
  const target = parseIsoDate(iso);
  const base = parseIsoDate(nowIso) ?? new Date();
  if (!target) return '今天';
  const targetDay = new Date(target.getFullYear(), target.getMonth(), target.getDate()).getTime();
  const baseDay = new Date(base.getFullYear(), base.getMonth(), base.getDate()).getTime();
  const diffDays = Math.round((targetDay - baseDay) / 86_400_000);
  if (diffDays <= 0) return '今天';
  if (diffDays === 1) return '明天';
  return '后续';
}

export function getTimelineWarnings(
  entry: TimelineEntry,
  enabledByDefault?: boolean,
): string[] {
  const warnings: string[] = [];
  if (entry.status === 'waiting_start' || entry.note === '需要点开始') {
    warnings.push('需要点开始');
  }
  if (entry.note && entry.note !== '需要点开始') {
    warnings.push(entry.note);
  }
  if (entry.source !== 'history' && enabledByDefault === false) {
    warnings.push('默认禁用任务');
  }
  if ((entry.source === 'schedule' || entry.source === 'foster') && !entry.auto_start) {
    warnings.push('到期仅入队');
  }
  return warnings;
}

export function computePendingSwapOrder(
  items: QueueItem[],
  itemId: string,
  direction: -1 | 1,
): string[] | null {
  const pendingIndices: number[] = [];
  items.forEach((item, idx) => {
    if (item.status === 'pending') pendingIndices.push(idx);
  });
  const targetIndex = items.findIndex((item) => item.id === itemId);
  const posInPending = pendingIndices.indexOf(targetIndex);
  if (posInPending === -1) return null;
  const swapPos = posInPending + direction;
  if (swapPos < 0 || swapPos >= pendingIndices.length) return null;
  const a = pendingIndices[posInPending];
  const b = pendingIndices[swapPos];
  const next = [...items];
  const tmp = next[a];
  next[a] = next[b];
  next[b] = tmp;
  return next.map((it) => it.id);
}

export const TIMELINE_OUTCOME_META: Record<string, { label: string; variant: BadgeVariant }> = {
  done: { label: '完成', variant: 'success' },
  failed: { label: '失败', variant: 'error' },
  cancelled: { label: '已取消', variant: 'orange' },
  skipped: { label: '已跳过', variant: 'purple' },
  recorded: { label: '已记录', variant: 'info' },
};
