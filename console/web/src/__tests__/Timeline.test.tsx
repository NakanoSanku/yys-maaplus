import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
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
import { NextUpCard } from '../components/NextUpCard';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';
import { SchedulesView } from '../views/SchedulesView';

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
    notes: '需先解锁魂十一并在游戏内配置好御魂预设队伍。',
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

const wrap = (children: React.ReactNode) => (
  <Theme theme={themes[defaultThemeSlug]} mode="light">
    {children}
  </Theme>
);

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

describe('Timeline UI & NextUpCard', () => {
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

  it('NextUpCard renders running + next 3 items, warnings, and triggers onOpenTimeline', async () => {
    const onOpenTimeline = vi.fn();
    render(
      wrap(
        <NextUpCard
          device={makeDevice('d1', '主机')}
          tasks={SAMPLE_TASKS}
          queueItems={SAMPLE_QUEUE_D1}
          onOpenTimeline={onOpenTimeline}
        />,
      ),
    );

    const card = await screen.findByTestId('next-up-card');
    expect(within(card).getByText('魂十一')).toBeInTheDocument();
    expect(within(card).getByText(/进行中 · 约 10:15 结束/)).toBeInTheDocument();
    expect(within(card).getByText(/约 10:15 开始 · 预计 5 分钟/)).toBeInTheDocument();
    expect(within(card).getByText(/待点开始 · 预计 3 分钟/)).toBeInTheDocument();
    expect(within(card).getByText(/默认禁用任务/)).toBeInTheDocument();
    expect(within(card).queryByText('式神寄养')).not.toBeInTheDocument();

    fireEvent.click(within(card).getByRole('button', { name: '查看完整时间轴' }));
    expect(onOpenTimeline).toHaveBeenCalledTimes(1);
  });

  it('App Home -> 查看完整时间轴 navigates to 计划 and opens 时间轴 tab', async () => {
    render(<App />);

    const nextUpBtn = await screen.findByRole('button', { name: '查看完整时间轴' });
    fireEvent.click(nextUpBtn);

    const timelineTab = await screen.findByRole('button', { name: '时间轴' });
    expect(timelineTab).toHaveAttribute('aria-current', 'true');
    expect(await screen.findByTestId('timeline-now-marker')).toBeInTheDocument();
  });

  it('TimelineView groups history, now marker, running, 今天/明天, badges, warnings, device filter & 60s refresh', async () => {
    const intervalSpy = vi.spyOn(window, 'setInterval');
    const devices = [makeDevice('d1', '主机'), makeDevice('d2', '副号')];
    const onRefresh = vi.fn().mockResolvedValue(undefined);

    render(
      wrap(
        <SchedulesView
          devices={devices}
          tasks={SAMPLE_TASKS}
          presets={[]}
          schedules={SAMPLE_SCHEDULES}
          queuesByDevice={{ d1: SAMPLE_QUEUE_D1, d2: [] }}
          onRefresh={onRefresh}
          onNotify={vi.fn()}
        />,
      ),
    );

    expect(await screen.findByTestId('timeline-now-marker')).toHaveTextContent('现在 10:10');
    expect(screen.getByTestId('timeline-group-history')).toBeInTheDocument();
    expect(screen.getByTestId('timeline-group-running')).toBeInTheDocument();
    expect(screen.getByTestId('timeline-day-今天')).toBeInTheDocument();
    expect(screen.getByTestId('timeline-day-明天')).toBeInTheDocument();

    expect(screen.getByText('计划:每日早课')).toBeInTheDocument();
    expect(screen.getAllByText(/按历史平均/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/粗略估计/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/时长未知/).length).toBeGreaterThan(0);
    expect(screen.getByText('需要点开始')).toBeInTheDocument();
    expect(screen.getByText('前面任务未完成，会顺延')).toBeInTheDocument();
    expect(screen.getByText('到期仅入队')).toBeInTheDocument();

    // Check periodic refresh >= 60s and manual refresh
    expect(intervalSpy.mock.calls.some((call) => Number(call[1]) >= 60_000)).toBe(true);
    const initialCalls = mocks.getTimeline.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name: '刷新' }));
    await waitFor(() => expect(mocks.getTimeline.mock.calls.length).toBeGreaterThan(initialCalls));

    // Device filter shown because devices.length > 1
    const filterCombo = screen.getByRole('combobox', { name: '设备筛选' });
    fireEvent.click(filterCombo);
    fireEvent.click(await screen.findByRole('option', { name: '副号' }));
    await waitFor(() => expect(mocks.getTimeline).toHaveBeenCalledWith('d2', 24));
    intervalSpy.mockRestore();
  });

  it('Detail Drawer renders task metadata, parameters, last 5 runs, and executes queue, schedule, foster & history actions', async () => {
    const onRefresh = vi.fn().mockResolvedValue(undefined);
    const onReorderQueue = vi.fn().mockResolvedValue(undefined);
    const onRemoveQueueItem = vi.fn().mockResolvedValue(undefined);

    render(
      wrap(
        <SchedulesView
          devices={[makeDevice('d1', '主机')]}
          tasks={SAMPLE_TASKS}
          presets={[]}
          schedules={SAMPLE_SCHEDULES}
          queuesByDevice={{ d1: SAMPLE_QUEUE_D1 }}
          onRefresh={onRefresh}
          onNotify={vi.fn()}
          onReorderQueue={onReorderQueue}
          onRemoveQueueItem={onRemoveQueueItem}
        />,
      ),
    );

    // 1) Open queue entry -> check metadata, params, 5 history rows, reorder & remove
    fireEvent.click(await screen.findByTestId('timeline-card-queue-q-1'));
    const drawer = await screen.findByRole('dialog');
    expect(within(drawer).getByText('做什么')).toBeInTheDocument();
    expect(within(drawer).getByText('串联执行每日固定收菜流程。')).toBeInTheDocument();
    expect(within(drawer).getByText('什么时候结束')).toBeInTheDocument();
    expect(within(drawer).getByText('开始前停在')).toBeInTheDocument();
    expect(within(drawer).getByText('注意事项')).toBeInTheDocument();
    expect(within(drawer).getAllByText('已实测').length).toBeGreaterThan(0);
    expect(within(drawer).getByText('skip_bounty=是')).toBeInTheDocument();

    // Only 5 recent daily history rows rendered (even though 7 daily runs exist + 1 soul_11)
    await waitFor(() => expect(mocks.listHistory).toHaveBeenCalledWith(5, 'daily', 'd1'));
    expect(drawer.querySelectorAll('.timeline-history-row')).toHaveLength(5);

    fireEvent.click(within(drawer).getByRole('button', { name: '下移' }));
    await waitFor(() => expect(onReorderQueue).toHaveBeenCalledWith('d1', ['q-2', 'q-1']));

    fireEvent.click(within(drawer).getByRole('button', { name: '删除' }));
    const confirmDialog = await screen.findByRole('alertdialog');
    fireEvent.click(within(confirmDialog).getByRole('button', { name: '确认移除' }));
    await waitFor(() => expect(onRemoveQueueItem).toHaveBeenCalledWith('d1', 'q-1'));

    // 2) Open unverified task entry -> shows 未实测
    fireEvent.click(await screen.findByTestId('timeline-card-queue-q-2'));
    const unverifiedDrawer = await screen.findByRole('dialog');
    expect(within(unverifiedDrawer).getAllByText('未实测').length).toBeGreaterThan(0);
    fireEvent.click(within(unverifiedDrawer).getByRole('button', { name: '关闭' }));

    // 3) Open schedule entry -> pause & edit rule
    fireEvent.click(await screen.findByTestId('timeline-card-sched-r1'));
    const schedDrawer = await screen.findByRole('dialog');
    fireEvent.click(within(schedDrawer).getByRole('button', { name: '暂停此计划' }));
    await waitFor(() =>
      expect(mocks.upsertSchedule).toHaveBeenCalledWith(
        expect.objectContaining({ id: 'r1', enabled: false }),
      ),
    );

    fireEvent.click(within(schedDrawer).getByRole('button', { name: '编辑计划' }));
    expect(await screen.findByRole('button', { name: '保存计划' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '取消' }));

    // 4) Open history failed entry -> view failure report inline (no nested drawer)
    fireEvent.click(await screen.findByTestId('timeline-card-hist-h-fail'));
    const histDrawer = await screen.findByRole('dialog');
    const reportBtn = await within(histDrawer).findByRole('button', { name: '查看失败报告' });
    fireEvent.click(reportBtn);
    expect(await within(histDrawer).findByText('未匹配到探索灯笼')).toBeInTheDocument();
    expect(within(histDrawer).getByText('TimeoutError: missing target')).toBeInTheDocument();
    fireEvent.click(within(histDrawer).getByRole('button', { name: '关闭' }));

    // 5) Open foster entry -> jump to 计划列表 tab
    fireEvent.click(await screen.findByTestId('timeline-card-foster-1'));
    const fosterDrawer = await screen.findByRole('dialog');
    fireEvent.click(within(fosterDrawer).getByRole('button', { name: '管理寄养设置' }));
    expect(await screen.findByRole('button', { name: '保存寄养设置' })).toBeInTheDocument();
  });

  it('opens full-screen detail sheet cleanly on phone viewport', async () => {
    setPhoneViewport(true);
    render(
      wrap(
        <SchedulesView
          devices={[makeDevice('d1', '主机')]}
          tasks={SAMPLE_TASKS}
          presets={[]}
          schedules={SAMPLE_SCHEDULES}
          queuesByDevice={{ d1: SAMPLE_QUEUE_D1 }}
          onRefresh={vi.fn().mockResolvedValue(undefined)}
          onNotify={vi.fn()}
        />,
      ),
    );

    fireEvent.click(await screen.findByTestId('timeline-card-run-q-run'));
    const dialog = await screen.findByRole('dialog');
    expect(dialog).toBeInTheDocument();
    expect(within(dialog).getByText('自动刷取八岐大蛇十一层御魂。')).toBeInTheDocument();
  });

  it('includes Chinese trace task names and orders the last five by actual time', async () => {
    const sample = SAMPLE_HISTORY_ITEMS.find((item) => item.task === 'daily')!;
    mocks.listHistory.mockResolvedValue({ items: [
      { ...sample, id: 'old', task: '每日日常', timestamp: localIso(2026, 11, 15, 1, 0), duration_seconds: 11 },
      { ...sample, id: 'new', task: '每日日常', timestamp: localIso(2026, 11, 15, 9, 0), duration_seconds: 22 },
    ] });
    render(wrap(<SchedulesView devices={[makeDevice('d1', '主机')]} tasks={SAMPLE_TASKS}
      presets={[]} schedules={SAMPLE_SCHEDULES} queuesByDevice={{ d1: SAMPLE_QUEUE_D1 }}
      onRefresh={vi.fn()} onNotify={vi.fn()} />));
    fireEvent.click(await screen.findByTestId('timeline-card-queue-q-1'));
    const dialog = await screen.findByRole('dialog');
    await waitFor(() => expect(dialog.querySelectorAll('.timeline-history-row')).toHaveLength(2));
    expect(dialog.querySelector('.timeline-history-row')).toHaveTextContent('22 秒');
  });

  it('updates the open detail from refreshed entries and closes it if the entry disappears', async () => {
    const props = { devices: [makeDevice('d1', '主机')], tasks: SAMPLE_TASKS, presets: [],
      schedules: SAMPLE_SCHEDULES, queuesByDevice: { d1: SAMPLE_QUEUE_D1 },
      onRefresh: vi.fn(), onNotify: vi.fn() };
    const { rerender } = render(wrap(<SchedulesView {...props} timelineRevision={0} />));
    fireEvent.click(await screen.findByTestId('timeline-card-run-q-run'));
    const updated = SAMPLE_ENTRIES.map((entry) => entry.source === 'running' ? { ...entry, completed: 8 } : entry);
    mocks.getTimeline.mockResolvedValue({ now: localIso(2026, 11, 15, 10, 10), entries: updated });
    rerender(wrap(<SchedulesView {...props} timelineRevision={1} />));
    await waitFor(() => expect(within(screen.getByRole('dialog')).getByText('8 / 10')).toBeInTheDocument());
    mocks.getTimeline.mockResolvedValue({ now: localIso(2026, 11, 15, 10, 10), entries: [] });
    rerender(wrap(<SchedulesView {...props} timelineRevision={2} />));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });
});
