import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type {
  Device,
  HistoryItem,
  QueueItem,
  ScheduleRule,
  SchedulesState,
  TaskCatalogEntry,
  TimelineEntry,
} from '../api/types';

const mocks = vi.hoisted(() => ({
  getTimeline: vi.fn(),
  listHistory: vi.fn(),
  reorderQueue: vi.fn(),
  removeQueueItem: vi.fn(),
  upsertSchedule: vi.fn(),
  updateFosterSchedule: vi.fn(),
  clearMissedSchedules: vi.fn(),
  deleteSchedule: vi.fn(),
  getAuthStatus: vi.fn(),
  getSnapshot: vi.fn(),
  getUiConfig: vi.fn(),
  connect: vi.fn(),
  getQueue: vi.fn(),
  getLogs: vi.fn(),
}));

vi.mock('../api/client', () => ({
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
  consoleApi: {
    getTimeline: mocks.getTimeline,
    listHistory: mocks.listHistory,
    reorderQueue: mocks.reorderQueue,
    removeQueueItem: mocks.removeQueueItem,
    upsertSchedule: mocks.upsertSchedule,
    updateFosterSchedule: mocks.updateFosterSchedule,
    clearMissedSchedules: mocks.clearMissedSchedules,
    deleteSchedule: mocks.deleteSchedule,
    getAuthStatus: mocks.getAuthStatus,
    getSnapshot: mocks.getSnapshot,
    getUiConfig: mocks.getUiConfig,
    getQueue: mocks.getQueue,
    getLogs: mocks.getLogs,
    historyAssetUrl: (runId: string, relPath: string) =>
      `/api/history/${encodeURIComponent(runId)}/asset?path=${encodeURIComponent(relPath)}`,
    screenshotUrl: (deviceId: string) => `/api/devices/${deviceId}/screenshot`,
  },
  connectConsoleWs: (...args: unknown[]) => mocks.connect(...args),
}));

import App from '../App';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';

const localIso = (year: number, month: number, day: number, hh: number, mm: number): string =>
  new Date(year, month - 1, day, hh, mm, 0).toISOString();

function makeDevice(id: string, name: string): Device {
  return {
    id,
    name,
    serial: `127.0.0.1:${id === 'd1' ? '16384' : '16416'}`,
    adb_path: 'adb',
    config_file: 'config.toml',
    identity: `id-${id}`,
    enabled: true,
    safe_mode: false,
    last_error: '',
    queue_length: 2,
    pending_count: 2,
    next_schedule_at: '',
    worker: {
      device_id: id,
      state: 'running',
      last_error: '',
      current_item: {
        id: 'q-run',
        task: 'soul_11',
        task_name: '魂十一',
        times: 10,
        options: { preset_team: 2 },
        status: 'running',
        completed: 4,
        result: null,
        error: '',
        report_path: '',
        created_at: '2026-11-15T10:00:00+08:00',
        started_at: '2026-11-15T10:00:00+08:00',
        finished_at: '',
        schedule_id: '',
      },
      has_screenshot: false,
      last_screenshot_at: '',
    },
  };
}

const SAMPLE_TASKS: TaskCatalogEntry[] = [
  {
    key: 'soul_11',
    name: '魂十一',
    scene: '探索',
    start_hint: '停在庭院或御魂界面',
    enabled_by_default: true,
    takes_times: true,
    category: 'battle',
    summary: '自动刷取八岐大蛇十一层御魂。',
    stop_when: '完成设定次数或体力不足后结束。',
    start_screen: '庭院、探索地图或魂十一房间界面',
    notes: '需先解锁魂十一并在游戏内配置好御魂方案队伍。',
    verified: true,
  },
  {
    key: 'daily',
    name: '每日日常',
    scene: '庭院',
    start_hint: '停在庭院',
    enabled_by_default: true,
    takes_times: false,
    category: 'routine',
    summary: '串联执行每日固定收菜流程。',
    stop_when: '所有已启用子步骤跑完或跳过后返回庭院结束。',
    start_screen: '庭院主界面',
    notes: '具体执行哪些项以设备配置文件为准。',
    verified: true,
  },
  {
    key: 'golden',
    name: '金币大作战',
    scene: '活动',
    start_hint: '停在活动界面',
    enabled_by_default: false,
    takes_times: false,
    category: 'activity',
    summary: '领取金币大作战日常阶段奖励。',
    stop_when: '无可领取或可挑战项目时退出。',
    start_screen: '活动聚合页',
    notes: '默认禁用任务，实测尚待验证。',
    verified: false,
  },
  {
    key: 'foster',
    name: '式神寄养',
    scene: '阴阳寮结界',
    start_hint: '停在结界或庭院',
    enabled_by_default: true,
    takes_times: false,
    category: 'routine',
    summary: '进入好友或寮结界完成式神寄养并记录剩余时间。',
    stop_when: '寄养确认提交成功或已无可用坑位后返回。',
    start_screen: '庭院或阴阳寮结界界面',
    notes: '会同步更新时间轴上的寄养到期时间。',
    verified: true,
  },
];

const SAMPLE_QUEUE_D1: QueueItem[] = [
  {
    id: 'q-1',
    task: 'daily',
    task_name: '每日日常',
    times: 1,
    options: { skip_bounty: true },
    status: 'pending',
    completed: 0,
    result: null,
    error: '',
    report_path: '',
    created_at: '2026-11-15T10:02:00+08:00',
    started_at: '',
    finished_at: '',
    schedule_id: '',
  },
  {
    id: 'q-2',
    task: 'golden',
    task_name: '金币大作战',
    times: 1,
    options: {},
    status: 'pending',
    completed: 0,
    result: null,
    error: '',
    report_path: '',
    created_at: '2026-11-15T10:03:00+08:00',
    started_at: '',
    finished_at: '',
    schedule_id: '',
  },
];

const SAMPLE_RULES: ScheduleRule[] = [
  {
    id: 'r1',
    name: '每日早课',
    device_id: 'd1',
    kind: 'daily',
    time_hhmm: '14:00',
    weekdays: [0, 1, 2, 3, 4, 5, 6],
    interval_minutes: 60,
    run_at: '',
    target_type: 'task',
    target_key: 'daily',
    times: 2,
    options: { dry_run: false },
    auto_start: false,
    enabled: true,
    last_run_at: '',
    next_run_at: '2026-11-15T14:00:00+08:00',
    missed_at: '',
    missed_reason: '',
    last_error: '',
  },
];

const SAMPLE_SCHEDULES: SchedulesState = {
  rules: SAMPLE_RULES,
  missed: [],
  foster: {
    auto_refoster: true,
    device_id: 'd1',
    auto_start: true,
    last_triggered_due: '',
    missed_due_at: '',
    exists: true,
    path: '',
    next_due_epoch: 1794800000,
    next_due_at: '2026-11-16T08:30:00+08:00',
    reason: '',
  },
};

const SAMPLE_ENTRIES: TimelineEntry[] = [
  {
    id: 'hist-h-fail',
    device_id: 'd1',
    device_name: '主机',
    source: 'history',
    task_key: 'daily',
    task_name: '每日日常',
    times: 1,
    completed: 0,
    status: 'failed',
    planned_at: localIso(2026, 11, 15, 9, 0),
    expected_start: localIso(2026, 11, 15, 9, 0),
    expected_end: localIso(2026, 11, 15, 9, 4),
    estimate_seconds: 240,
    estimate_basis: 'history',
    schedule_id: '',
    schedule_name: '',
    queue_item_id: 'h-fail',
    auto_start: true,
    note: '未找到按钮',
  },
  {
    id: 'run-q-run',
    device_id: 'd1',
    device_name: '主机',
    source: 'running',
    task_key: 'soul_11',
    task_name: '魂十一',
    times: 10,
    completed: 4,
    status: 'running',
    planned_at: localIso(2026, 11, 15, 10, 0),
    expected_start: localIso(2026, 11, 15, 10, 0),
    expected_end: localIso(2026, 11, 15, 10, 15),
    estimate_seconds: 900,
    estimate_basis: 'history',
    schedule_id: '',
    schedule_name: '',
    queue_item_id: 'q-run',
    auto_start: true,
    note: '',
  },
  {
    id: 'queue-q-1',
    device_id: 'd1',
    device_name: '主机',
    source: 'queue',
    task_key: 'daily',
    task_name: '每日日常',
    times: 1,
    completed: 0,
    status: 'pending',
    planned_at: localIso(2026, 11, 15, 10, 15),
    expected_start: localIso(2026, 11, 15, 10, 15),
    expected_end: localIso(2026, 11, 15, 10, 20),
    estimate_seconds: 300,
    estimate_basis: 'history',
    schedule_id: '',
    schedule_name: '',
    queue_item_id: 'q-1',
    auto_start: true,
    note: '',
  },
  {
    id: 'queue-q-2',
    device_id: 'd1',
    device_name: '主机',
    source: 'queue',
    task_key: 'golden',
    task_name: '金币大作战',
    times: 1,
    completed: 0,
    status: 'waiting_start',
    planned_at: localIso(2026, 11, 15, 10, 20),
    expected_start: localIso(2026, 11, 15, 10, 20),
    expected_end: localIso(2026, 11, 15, 10, 23),
    estimate_seconds: 180,
    estimate_basis: 'default',
    schedule_id: '',
    schedule_name: '',
    queue_item_id: 'q-2',
    auto_start: false,
    note: '需要点开始',
  },
  {
    id: 'sched-r1',
    device_id: 'd1',
    device_name: '主机',
    source: 'schedule',
    task_key: 'daily',
    task_name: '每日日常',
    times: 2,
    completed: 0,
    status: 'scheduled',
    planned_at: localIso(2026, 11, 15, 14, 0),
    expected_start: localIso(2026, 11, 15, 14, 10),
    expected_end: localIso(2026, 11, 15, 14, 18),
    estimate_seconds: 480,
    estimate_basis: 'default',
    schedule_id: 'r1',
    schedule_name: '每日早课',
    queue_item_id: '',
    auto_start: false,
    note: '前面任务未完成，会顺延',
  },
  {
    id: 'foster-1',
    device_id: 'd1',
    device_name: '主机',
    source: 'foster',
    task_key: 'foster',
    task_name: '式神寄养',
    times: 1,
    completed: 0,
    status: 'scheduled',
    planned_at: localIso(2026, 11, 16, 8, 30),
    expected_start: localIso(2026, 11, 16, 8, 30),
    expected_end: localIso(2026, 11, 16, 8, 33),
    estimate_seconds: 180,
    estimate_basis: 'unknown',
    schedule_id: 'foster',
    schedule_name: '寄养到期自动续期',
    queue_item_id: '',
    auto_start: true,
    note: '',
  },
];

const SAMPLE_HISTORY_ITEMS: HistoryItem[] = [
  {
    id: 'h-fail',
    source: 'run_dir',
    run_id: 'run-fail-1',
    device_id: 'd1',
    device_name: '主机',
    task: 'daily',
    task_name: '每日日常',
    outcome: 'failed',
    completed: 0,
    times: 1,
    result: null,
    error: '定位庭院入口超时',
    report_path: 'runs/run-fail-1',
    started_at: '2026-11-15T09:00:00+08:00',
    finished_at: '2026-11-15T09:04:00+08:00',
    duration_seconds: 240,
    timestamp: '2026-11-15T09:04:00+08:00',
    failures: [
      {
        id: 'rep-1',
        report_dir: 'failures/rep-1',
        summary: { stage: '庭院识别' },
        summary_md: '未匹配到探索灯笼',
        traceback: 'TimeoutError: missing target',
        images: ['failures/rep-1/shot.png'],
      },
    ],
  },
  ...Array.from({ length: 6 }, (_, idx) => ({
    id: `h-daily-${idx + 1}`,
    source: 'queue' as const,
    run_id: `run-d-${idx + 1}`,
    device_id: 'd1',
    device_name: '主机',
    task: 'daily',
    task_name: '每日日常',
    outcome: 'done',
    completed: 1,
    times: 1,
    result: null,
    error: '',
    report_path: '',
    started_at: `2026-11-1${idx}T08:00:00+08:00`,
    finished_at: `2026-11-1${idx}T08:04:00+08:00`,
    duration_seconds: 240,
    timestamp: `2026-11-1${idx}T08:04:00+08:00`,
    failures: [],
  })),
  {
    id: 'h-other-task',
    source: 'queue',
    run_id: 'run-other',
    device_id: 'd1',
    device_name: '主机',
    task: 'soul_11',
    task_name: '魂十一',
    outcome: 'done',
    completed: 10,
    times: 10,
    result: null,
    error: '',
    report_path: '',
    started_at: '2026-11-14T12:00:00+08:00',
    finished_at: '2026-11-14T12:15:00+08:00',
    duration_seconds: 900,
    timestamp: '2026-11-14T12:15:00+08:00',
    failures: [],
  },
];

const originalMatchMedia = window.matchMedia;

function setPhoneViewport(isPhoneWidth: boolean) {
  const width = isPhoneWidth ? 360 : 1280;
  Object.defineProperty(window, 'innerWidth', { configurable: true, writable: true, value: width });
  Object.defineProperty(window, 'matchMedia', {
    configurable: true,
    writable: true,
    value: (query: string): MediaQueryList => {
      const maxMatch = query.match(/\(max-width:\s*(\d+)px\)/);
      const matches = maxMatch ? width <= Number(maxMatch[1]) : !isPhoneWidth;
      return {
        matches,
        media: query,
        onchange: null,
        addListener: () => {},
        removeListener: () => {},
        addEventListener: () => {},
        removeEventListener: () => {},
        dispatchEvent: () => true,
      };
    },
  });
}

describe('Home schedules section', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setPhoneViewport(false);
    mocks.getTimeline.mockResolvedValue({
      now: localIso(2026, 11, 15, 10, 10),
      hours: 24,
      device_id: 'd1',
      entries: SAMPLE_ENTRIES,
    });
    mocks.listHistory.mockResolvedValue({ items: SAMPLE_HISTORY_ITEMS });
    mocks.reorderQueue.mockResolvedValue({ items: SAMPLE_QUEUE_D1 });
    mocks.removeQueueItem.mockResolvedValue({ items: [SAMPLE_QUEUE_D1[1]] });
    mocks.upsertSchedule.mockResolvedValue({ rule: { ...SAMPLE_RULES[0], enabled: false } });
    mocks.getAuthStatus.mockResolvedValue({ lan: false, remote: false, paired: true, can_admin: true });
    mocks.getUiConfig.mockResolvedValue(DEFAULT_UI_CONFIG);
    mocks.connect.mockReturnValue(() => {});
    mocks.getQueue.mockResolvedValue({ items: SAMPLE_QUEUE_D1 });
    mocks.getLogs.mockResolvedValue({ entries: [] });
    mocks.getSnapshot.mockResolvedValue({
      devices: [makeDevice('d1', '主机')],
      tasks: SAMPLE_TASKS,
      presets: [],
      schedules: SAMPLE_SCHEDULES,
      queues: { d1: SAMPLE_QUEUE_D1 },
    });
  });

  afterEach(() => {
    cleanup();
    Object.defineProperty(window, 'matchMedia', {
      configurable: true,
      writable: true,
      value: originalMatchMedia,
    });
  });

  it('定时计划 is a section of the home page with the rule list only', async () => {
    render(<App />);

    await screen.findByTestId('home-device-workspace');
    expect(screen.queryByTestId('next-up-card')).not.toBeInTheDocument();
    // No page of its own any more: the section sits inside the home workspace, rules first.
    const section = await screen.findByTestId('schedules-view');
    expect(screen.getByTestId('home-device-workspace')).toContainElement(section);
    expect(screen.queryByRole('button', { name: '计划' })).not.toBeInTheDocument();
    expect(within(section).getByRole('button', { name: '新建计划' })).toBeInTheDocument();
    expect(within(section).getByText('我的计划')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '时间轴' })).not.toBeInTheDocument();
  });
});

