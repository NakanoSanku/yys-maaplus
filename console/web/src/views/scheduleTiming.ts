import type { ISODateString } from '@astryxdesign/core/Calendar';
import { type ISOTimeString } from '@astryxdesign/core/TimeInput';
import type { ScheduleRule } from '../api/types';

export const WEEKDAY_NAMES = ['一', '二', '三', '四', '五', '六', '日'];
export const EVERY_DAY = [0, 1, 2, 3, 4, 5, 6];
export const DEFAULT_TIME = '08:00' as ISOTimeString;
export const DEFAULT_RETRY_LIMIT = 0;
export const DEFAULT_RETRY_DELAY = 5;
export const MAX_RETRY_LIMIT = 5;
export const MAX_RETRY_DELAY = 120;
export const WEEKDAY_SHORTCUTS = [
  { label: '每天', days: EVERY_DAY },
  { label: '工作日', days: [0, 1, 2, 3, 4] },
  { label: '周末', days: [5, 6] },
];

export function defaultOnceDatetime(): string {
  const date = new Date(Date.now() + 30 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function normalizeTime(value: string): ISOTimeString | undefined {
  const m = /^(\d{1,2}):(\d{1,2})$/.exec(value.trim());
  if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) return undefined;
  return `${m[1].padStart(2, '0')}:${m[2].padStart(2, '0')}` as ISOTimeString;
}

export function splitOnceDatetime(runAt: string): { date?: ISODateString; time?: ISOTimeString } {
  const normalized = runAt.trim().replace(' ', 'T');
  if (!normalized) return { date: undefined, time: undefined };
  const [datePart = '', timePart = ''] = normalized.split('T');
  const date = /^\d{4}-\d{2}-\d{2}$/.test(datePart) ? (datePart as ISODateString) : undefined;
  const time = normalizeTime(timePart.slice(0, 5));
  return { date, time };
}

export function joinOnceDatetime(date?: string, time?: string): string {
  if (!date && !time) return '';
  return `${date ?? ''}T${time ?? ''}`;
}

export function parseBoundedInteger(value: string, min: number, max: number): number | undefined {
  const number = Number(value);
  return /^\d+$/.test(value.trim()) && number >= min && number <= max ? number : undefined;
}

/** Request from another page to open the schedule editor. */
interface WeekEntry {
  rule: ScheduleRule;
  time: string;
}

function startOfWeek(now: Date): Date {
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
  return start;
}

/** Daily rules and this week's one-off rules, grouped by weekday (0 = Monday). */
export function buildWeek(rules: ScheduleRule[], now: Date): WeekEntry[][] {
  const days: WeekEntry[][] = Array.from({ length: 7 }, () => []);
  const weekStart = startOfWeek(now);
  const weekEnd = new Date(weekStart);
  weekEnd.setDate(weekEnd.getDate() + 7);
  const pad = (n: number) => String(n).padStart(2, '0');
  for (const rule of rules) {
    if (rule.kind === 'daily') {
      for (const day of rule.weekdays) days[day]?.push({ rule, time: rule.time_hhmm });
    } else if (rule.kind === 'once' && rule.run_at) {
      const at = new Date(rule.run_at);
      if (at >= weekStart && at < weekEnd) {
        days[(at.getDay() + 6) % 7].push({ rule, time: `${pad(at.getHours())}:${pad(at.getMinutes())}` });
      }
    }
  }
  for (const day of days) day.sort((a, b) => a.time.localeCompare(b.time));
  return days;
}

export function describeTiming(rule: ScheduleRule): string {
  if (rule.kind === 'daily') {
    const days = rule.weekdays.length === 7
      ? '每天'
      : `每周${rule.weekdays.map((d) => WEEKDAY_NAMES[d] ?? d).join('、')}`;
    return `${days} ${rule.time_hhmm}`;
  }
  if (rule.kind === 'interval') {
    return `每隔 ${rule.interval_minutes} 分钟`;
  }
  return rule.run_at ? `单次 ${rule.run_at.replace('T', ' ').slice(0, 16)}` : '单次执行';
}
