import type { BadgeVariant } from '@astryxdesign/core/Badge';
import type { Device, QueueStatus, TaskCatalogEntry, WorkerState } from '../api/types';

export interface StateMeta {
  label: string;
  badgeVariant: BadgeVariant;
}

export const STATE_META: Record<WorkerState, StateMeta> = {
  idle: { label: '空闲', badgeVariant: 'neutral' },
  starting: { label: '启动中', badgeVariant: 'info' },
  running: { label: '运行中', badgeVariant: 'success' },
  pausing: { label: '暂停中', badgeVariant: 'warning' },
  paused: { label: '已暂停', badgeVariant: 'warning' },
  stopping: { label: '停止中', badgeVariant: 'warning' },
  error: { label: '出错', badgeVariant: 'error' },
};

export function deviceStateMeta(device: Device): StateMeta {
  if (!device.enabled) return { label: '已停用', badgeVariant: 'neutral' };
  const state = device.worker?.state ?? 'idle';
  if (state === 'idle' && device.last_error) return { label: '上次失败', badgeVariant: 'error' };
  return STATE_META[state] ?? STATE_META.idle;
}

export const QUEUE_STATUS_META: Record<QueueStatus, StateMeta> = {
  pending: { label: '排队中', badgeVariant: 'neutral' },
  running: { label: '运行中', badgeVariant: 'info' },
  paused: { label: '已暂停', badgeVariant: 'warning' },
  done: { label: '已完成', badgeVariant: 'success' },
  failed: { label: '失败', badgeVariant: 'error' },
  cancelled: { label: '已取消', badgeVariant: 'neutral' },
  skipped: { label: '已跳过', badgeVariant: 'neutral' },
};

export type TaskGroupKey = 'routine' | 'battle' | 'activity' | 'other';

export const TASK_GROUP_ORDER: TaskGroupKey[] = ['routine', 'battle', 'activity', 'other'];

export const TASK_GROUP_LABELS: Record<TaskGroupKey, string> = {
  routine: '日常',
  battle: '战斗',
  activity: '活动',
  other: '其他',
};

export function classifyTaskGroup(task: TaskCatalogEntry): TaskGroupKey {
  if (!task.enabled_by_default) return 'other';
  if (task.category === 'routine') return 'routine';
  if (task.category === 'battle') return 'battle';
  if (task.category === 'activity') return 'activity';
  return 'other';
}

export function getTaskStartHint(task: Pick<TaskCatalogEntry, 'start_screen' | 'start_hint' | 'scene'>): string {
  return task.start_screen || task.start_hint || task.scene;
}

export function formatActionableError(error: unknown, fallback = '操作未完成，请稍后重试。'): string {
  const raw = error instanceof Error ? error.message : String(error ?? '').trim();
  if (!raw) return fallback;

  const lower = raw.toLowerCase();
  if (lower === 'tick_busy') return '当前操作正在使用画面，请稍后再刷新。';
  if (lower === 'task_frame_pending') return '任务正在获取第一帧，请稍后刷新。';
  if (lower === 'worker_idle') return '当前没有可用的截图连接，请检查设备地址后重试。';
  if (lower === 'capture_failed') return '获取画面失败，请检查模拟器和 ADB 连接后重试。';
  if (raw.includes('另一个 live') || lower === 'device_busy') {
    return '设备被其他程序占用，请先结束命令行或其他控制台中的运行再试。';
  }
  if (lower.includes('disabled by default') || lower.includes('page_title')) {
    return '请先在「设置 → 配置」核对当前活动名称并启用对应任务，再重试；涉及资源的开关仍需确认保存。';
  }
  if (lower.includes('--live-check')) {
    return `安全试运行条件未满足，请在「设置 → 配置」核对端口和次数后重试。${raw.replaceAll('--live-check', '安全试运行')}`;
  }
  if (lower.includes('adb') && (lower.includes('not found') || lower.includes('invalid') || lower.includes('path') || lower.includes('missing'))) {
    return '未找到有效的 ADB 工具，请到「设置 → 设备」确认连接工具路径后重试。';
  }
  if (lower.includes('another') && lower.includes('running') || lower.includes('lease') || lower.includes('busy')) {
    return '这台设备正在运行其他任务，请等待当前任务完成或先点击停止后再试。';
  }
  if (lower.includes('no serial') || lower.includes('offline') || lower.includes('cannot connect') || lower.includes('connection refused') || lower.includes('not connected')) {
    return '连接模拟器失败，请先确认模拟器已启动并开启 ADB 调试，然后点击重试。';
  }
  if (lower.includes('127.0.0.1:16384') || lower.includes('live settings') || lower.includes('safe_mode')) {
    return '安全试运行仅允许使用默认端口（127.0.0.1:16384）和 1～3 次；如需自定义设备或更多次数，请切换到「我的配置」并关闭安全试运行。';
  }
  if (lower.includes('non-battle flows execute once') || lower.includes('must be 1 for routine task')) {
    return '该日常任务每次固定只执行 1 次，次数已限制为 1。';
  }
  if (lower.includes('unknown task key')) {
    return '选择的任务标识不存在，请刷新列表后重新选择。';
  }
  if (lower.includes('confirmed') && lower.includes('false')) {
    return '此设置更改涉及连接或安全限制，请在确认框中确认后再保存。';
  }
  return raw;
}
