import type { PresetItemSpec, QueueItem, ScheduleRule, TaskCatalogEntry } from '../api/types';

export interface PlanQueueSource {
  deviceName: string;
  items: PresetItemSpec[];
}

export function formatScheduleRuleName(
  rule: Pick<ScheduleRule, 'kind' | 'time_hhmm' | 'interval_minutes' | 'name'>,
  targetName?: string,
): string {
  if (!targetName) return rule.name;
  const prefix = rule.kind === 'daily'
    ? `${rule.time_hhmm} `
    : rule.kind === 'interval'
      ? `每${rule.interval_minutes}分 `
      : '单次 ';
  return rule.name.startsWith(prefix) ? `${prefix}${targetName}` : rule.name;
}

export function presetItemsFromQueue(queue: QueueItem[], tasks: TaskCatalogEntry[]): PresetItemSpec[] {
  const taskKeys = new Set(tasks.filter((task) => !task.internal).map((task) => task.key));
  return queue
    .filter((item) => taskKeys.has(item.task) && ['pending', 'running', 'paused'].includes(item.status))
    .map(({ task, times, options, account_id }) => ({
      task,
      ...(account_id ? { account_id } : {}),
      times,
      options: Object.fromEntries(Object.entries(options ?? {}).filter(([key]) => key !== 'rest_s')),
    }));
}
