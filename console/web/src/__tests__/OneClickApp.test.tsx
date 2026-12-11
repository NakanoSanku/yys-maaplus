import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ConfigView, ConsoleSnapshot, ConsoleWsEvent, Device, HistoryStats, LogEntry, QueueItem, ScheduleRule, TaskCatalogEntry } from '../api/types';

const wsHandlers = {
  onEvent: null as ((event: ConsoleWsEvent) => void) | null,
  onStatusChange: null as ((connected: boolean) => void) | null,
};

const apiMocks = vi.hoisted(() => ({
  getAuthStatus: vi.fn(),
  pair: vi.fn(),
  getLanInfo: vi.fn(),
  revokeAllSessions: vi.fn(),
  getSnapshot: vi.fn(),
  getUiConfig: vi.fn(async () => ({ quick_actions: [] })),
  saveUiConfig: vi.fn(),
  discoverDevices: vi.fn(),
  addDevice: vi.fn(),
  updateDevice: vi.fn(),
  deleteDevice: vi.fn(),
  getQueue: vi.fn(),
  getDeviceHistory: vi.fn(),
  getHistoryStats: vi.fn(),
  getRosterPresets: vi.fn(),
  getRosterAudit: vi.fn(),
  getTaskDefaults: vi.fn(),
  enqueue: vi.fn(),
  reorderQueue: vi.fn(),
  prioritizeQueueItem: vi.fn(),
  moveQueueItem: vi.fn(),
  updateQueueItem: vi.fn(),
  clearQueue: vi.fn(),
  retryQueueItem: vi.fn(),
  removeQueueItem: vi.fn(),
  savePreset: vi.fn(),
  deletePreset: vi.fn(),
  applyPreset: vi.fn(),
  controlDevice: vi.fn(),
  controlGlobal: vi.fn(),
  captureScreenshot: vi.fn(),
  screenshotUrl: vi.fn((id: string, key: string | number) => `/api/devices/${id}/screenshot?v=${key}`),
  getScreenshotGift: vi.fn(),
  getLogs: vi.fn(),
  listFailureImages: vi.fn(),
  failureImageUrl: vi.fn((id: string, runId: string, reportId: string) => `/api/devices/${id}/logs/failure-image?run_id=${runId}&report_id=${reportId}`),
  logsDownloadUrl: vi.fn((id: string) => `/api/devices/${id}/logs/download`),
  createFeedback: vi.fn(),
  clearLogs: vi.fn(),
  listSchedules: vi.fn(),
  upsertSchedule: vi.fn(),
  setScheduleEnabled: vi.fn(),
  deleteSchedule: vi.fn(),
  setQueueLoop: vi.fn(),
  clearMissedSchedules: vi.fn(),
  getConfig: vi.fn(),
  saveConfig: vi.fn(),
  createConfigFromExample: vi.fn(),
  getNotificationSettings: vi.fn(),
  saveNotificationSettings: vi.fn(),
  testNotification: vi.fn(),
  getMaintenance: vi.fn(),
  saveMaintenance: vi.fn(),
  runMaintenance: vi.fn(),
}));
const scheduleChunk = vi.hoisted(() => ({ delay: undefined as Promise<void> | undefined }));

vi.mock('../views/SchedulesView', async (importOriginal) => {
  if (scheduleChunk.delay) await scheduleChunk.delay;
  return importOriginal();
});

vi.mock('../api/client', () => ({
  requestJson: vi.fn(async (url: string) => {
    if (url.startsWith('/api/stats/anomalies')) return {classifications: {}, ineffective_clicks: [], unrecognized_scenes: {}};
    throw new Error('未配置的工作台测试接口 '+url);
  }),
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
  consoleApi: apiMocks,
  connectConsoleWs: vi.fn((handlers: { onEvent: (e: ConsoleWsEvent) => void; onStatusChange?: (c: boolean) => void }) => {
    wsHandlers.onEvent = handlers.onEvent;
    wsHandlers.onStatusChange = handlers.onStatusChange ?? null;
    queueMicrotask(() => handlers.onStatusChange?.(true));
    return () => {
      wsHandlers.onEvent = null;
      wsHandlers.onStatusChange = null;
    };
  }),
}));

import { App } from '../App';

const SAMPLE_TASKS: TaskCatalogEntry[] = [
  { key: 'foster', supports_cut_in: true, default_cut_in: true, name: '寄养', scene: '庭院', start_hint: '庭院', enabled_by_default: true, takes_times: false, category: 'routine' },
  { key: 'agency', supports_cut_in: true, name: '一键完成庭院事务', scene: '庭院事务', start_hint: '庭院事务', enabled_by_default: true, takes_times: false, category: 'routine' },
  { key: 'bond', supports_cut_in: true, name: '一键祝福吉闻', scene: '吉闻', start_hint: '庭院', enabled_by_default: true, takes_times: false, category: 'routine' },
  {
    key: 'mail', supports_cut_in: true, name: '一键领取邮箱奖励', scene: '庭院', start_hint: '庭院', enabled_by_default: true, takes_times: false, category: 'routine',
    challenge_options: { confirm_wait_seconds: { label: '领取确认框等待时限', values: [0, 5, 10, 15, 30, 60] } },
  },
  {
    key: 'weekly_shop', supports_cut_in: true, name: '每周商店购买', scene: '杂货铺', start_hint: '庭院', enabled_by_default: true, takes_times: false, category: 'routine',
    challenge_options: { selected_products: {
      kind: 'multiple', label: '商品清单', all_value: 'all',
      groups: { 特殊: ['特殊/御灵门票'], 勋章: ['勋章/奉为达摩'], 友情页: ['友情页/奉为达摩'], 功勋商店: ['功勋商店/功勋_功勋礼包'] },
      group_labels: { 勋章: '杂货铺·勋章', 功勋商店: '阴阳寮·功勋商店' },
      value_labels: { all: '全部商品', '特殊/御灵门票': '御灵境之钥', '勋章/奉为达摩': '奉为达摩',
        '友情页/奉为达摩': '奉为达摩', '功勋商店/功勋_功勋礼包': '功勋礼包' },
    } },
  },
  { key: 'exploration', supports_cut_in: true, name: '探索', scene: '探索', start_hint: '探索', enabled_by_default: true, takes_times: true, category: 'battle' },
  { key: 'personal', supports_cut_in: true, name: '个人突破', scene: '突破', start_hint: '庭院', enabled_by_default: true, takes_times: true, category: 'battle' },
  { key: 'roster_catalog', name: '读取队伍预设', scene: '式神录', start_hint: '庭院', enabled_by_default: true, takes_times: false, category: 'routine', internal: true },
];

function makeDevice(overrides: Partial<Device> = {}): Device {
  return {
    id: 'dev-1',
    name: 'MuMu 模拟器',
    serial: '127.0.0.1:16384',
    adb_path: 'adb',
    config_file: 'config.toml',
    enabled: true,
    safe_mode: false,
    identity: 'id-1',
    last_error: '',
    worker: {
      device_id: 'dev-1',
      state: 'idle',
      last_error: '',
      current_item: null,
      has_screenshot: false,
      last_screenshot_at: '',
    },
    queue_length: 0,
    pending_count: 0,
    next_schedule_at: '',
    ...overrides,
  };
}

function makeQueueItem(overrides: Partial<QueueItem> = {}): QueueItem {
  return {
    id: 'q-mail',
    task: 'mail',
    task_name: '一键领取邮箱奖励',
    times: null,
    options: {},
    status: 'pending',
    completed: 0,
    result: null,
    error: '',
    report_path: '',
    created_at: '',
    started_at: '',
    finished_at: '',
    schedule_id: '',
    ...overrides,
  };
}

function makeRule(overrides: Partial<ScheduleRule> = {}): ScheduleRule {
  return {
    id: 'sched-1',
    name: '14:00 寄养',
    device_id: 'dev-1',
    kind: 'daily',
    time_hhmm: '14:00',
    weekdays: [0, 1, 2, 3, 4, 5, 6],
    interval_minutes: 0,
    run_at: '',
    target_type: 'task',
    target_key: 'foster',
    times: null,
    options: {},
    auto_start: true,
    enabled: true,
    retry_limit: 0,
    retry_delay_minutes: 5,
    retry: null,
    cut_in: true,
    last_run_at: '',
    next_run_at: new Date(Date.now() + 90 * 60 * 1000).toISOString(),
    missed_at: '',
    missed_reason: '',
    last_error: '',
    ...overrides,
  };
}

function makeSnapshot(devices: Device[], queues: Record<string, QueueItem[]> = {}): ConsoleSnapshot {
  return {
    tasks: SAMPLE_TASKS,
    devices,
    presets: [
      {
        id: 'plan-daily',
        name: '一键日常',
        rounds: 1,
        rest: false,
        created_at: '',
        items: [
          { task: 'signin', times: null, options: {} },
          { task: 'mail', times: null, options: {} },
        ],
      },
      {
        id: 'plan-scroll',
        name: '一键绘卷',
        rounds: 5,
        rest: true,
        created_at: '',
        items: [
          { task: 'exploration', times: 20, options: { profile: 'scroll' } },
          { task: 'personal', times: 30, options: { profile: 'scroll' } },
        ],
      },
    ],
    schedules: {
      rules: [],
      missed: [],
    },
    queues,
  };
}

beforeEach(() => {
  window.history.replaceState(null, '', '/');
  vi.clearAllMocks();
  window.localStorage.clear();
  window.sessionStorage.clear();
  apiMocks.getAuthStatus.mockResolvedValue({ lan: false, remote: false, paired: true, can_admin: true });
  apiMocks.discoverDevices.mockResolvedValue({ groups: [] });
  apiMocks.createConfigFromExample.mockResolvedValue({ created: true, already_exists: false, path: 'config.toml' });
  apiMocks.getTaskDefaults.mockResolvedValue({ defaults: {} });
  apiMocks.getRosterPresets.mockResolvedValue({ updated_at: '', groups: [] });
  apiMocks.getRosterAudit.mockResolvedValue({ updated_at: '', errors: 0, warnings: 0, rows: [] });
  apiMocks.getDeviceHistory.mockResolvedValue({ items: [] });
  apiMocks.getLogs.mockResolvedValue({ entries: [] });
  apiMocks.getConfig.mockResolvedValue({
    path: 'config.toml',
    exists: true,
    raw_toml: '',
    settings: {
      foster: { strategy: 'all_cards', search_scope: 'all' },
      guards: { auto_login: true, restart_on_disconnect: true, auto_confirm_kicked: false },
    },
    validation_error: '',
    has_backup: false,
  });
  apiMocks.saveConfig.mockResolvedValue({ saved: true, requires_confirmation: false, warnings: [], path: 'config.toml', backup_path: '' });
  apiMocks.getNotificationSettings.mockResolvedValue({
    enabled: false,
    provider: 'wxpusher',
    on_success: true,
    on_failure: true,
    task_keys: null,
    uid: '',
    has_token: false,
  });
  apiMocks.getLanInfo.mockResolvedValue({ lan: false, urls: [], session_count: 0 });
  apiMocks.getMaintenance.mockResolvedValue({
    enabled: true,
    policy: { images_days: 7, run_days: 30, runs_max_bytes: 2 * 1024 ** 3, native_keep: 10, native_days: 14, protect_hours: 6 },
    defaults: { images_days: 7, run_days: 30, runs_max_bytes: 2 * 1024 ** 3, native_keep: 10, native_days: 14, protect_hours: 6 },
    last_result: null,
    running: false,
    usage: { runs: 15 * 1024 ** 2, native: 2 * 1024 ** 2, captures: 1 * 1024 ** 2 },
  });
});

function emitSnapshot(snap: ConsoleSnapshot) {
  act(() => {
    wsHandlers.onEvent?.({ type: 'snapshot', ...snap });
  });
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

/** Picks a device from the top-bar Selector (a listbox, not a native select). */
async function chooseDevice(user: ReturnType<typeof userEvent.setup> | null, name: RegExp) {
  const trigger = screen.getByRole('combobox', { name: '切换模拟器' });
  if (user) await user.click(trigger);
  else fireEvent.click(trigger);
  const option = await screen.findByRole('option', { name });
  if (user) await user.click(option);
  else fireEvent.click(option);
}

async function renderSnapshot(snap: ConsoleSnapshot) {
  apiMocks.getSnapshot.mockResolvedValue(snap);
  render(<App />);
  await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
  await act(async () => { wsHandlers.onEvent?.({ type: 'snapshot', ...snap }); });
}

describe('One-Click Refactored UI', () => {
  it('discards a cross-page schedule intent when navigating away during the first lazy load', async () => {
    const load = deferred<void>();
    scheduleChunk.delay = load.promise;
    const user = userEvent.setup();
    try {
      const snap = makeSnapshot([makeDevice()]);
      snap.schedules.rules = [makeRule()];
      await renderSnapshot(snap);
      await user.click(within(screen.getByTestId('upcoming-schedules')).getByRole('button', { name: /寄养/ }));
      expect(screen.getByText('正在加载定时…')).toBeInTheDocument();
      await user.click(screen.getByRole('button', { name: '挂机' }));
      expect(screen.getByTestId('home-workspace')).toBeInTheDocument();
    } finally {
      load.resolve();
      scheduleChunk.delay = undefined;
    }
    await user.click(screen.getByRole('button', { name: '定时' }));
    await screen.findByTestId('schedules-view');
    expect(screen.queryByRole('dialog', { name: '编辑定时' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '新建定时' }));
    expect(await screen.findByRole('dialog', { name: '新建定时' })).toBeInTheDocument();
  });

  it('shows a separate task plans page in the main navigation', async () => {
    const snap = makeSnapshot([makeDevice()]);
    apiMocks.getSnapshot.mockResolvedValue(snap);
    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    expect(await screen.findByTestId('home-workspace')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '挂机' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '任务方案' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '定时' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '设置' })).toBeInTheDocument();
    expect(screen.queryByText(/开发者工作台/)).not.toBeInTheDocument();
    expect(screen.queryByText(/新手引导/)).not.toBeInTheDocument();
  });

  it('auto-scans emulators when none configured and connects in one click', async () => {
    const user = userEvent.setup();
    const emptySnap = makeSnapshot([]);
    const connectedDevice = makeDevice();
    apiMocks.getSnapshot.mockResolvedValueOnce(emptySnap).mockResolvedValue(makeSnapshot([connectedDevice]));
    apiMocks.discoverDevices.mockResolvedValue({
      groups: [
        { identity: 'mumu-1', addresses: ['127.0.0.1:16384'], adb_path: 'adb', selected_address: '127.0.0.1:16384', model: 'MuMu12' },
      ],
    });
    apiMocks.addDevice.mockResolvedValue(connectedDevice);

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(emptySnap);

    expect(await screen.findByText('MuMu12')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '一键连接' }));

    await waitFor(() => {
      expect(apiMocks.createConfigFromExample).toHaveBeenCalledWith('config.toml');
      expect(apiMocks.addDevice).toHaveBeenCalledWith(expect.objectContaining({
        serial: '127.0.0.1:16384',
        config_file: 'config.toml',
        safe_mode: false,
        enabled: true,
      }));
    });
  });

  it('adds a task without settings directly to the queue', async () => {
    const user = userEvent.setup();
    const item = makeQueueItem({ id: 'q-agency', task: 'agency', task_name: '一键完成庭院事务', times: 1 });
    apiMocks.enqueue.mockResolvedValue({ item });
    await renderSnapshot(makeSnapshot([makeDevice()]));

    await user.click(await screen.findByTestId('open-all-tasks'));
    const modal = await screen.findByTestId('all-tasks-modal');
    expect(within(modal).queryByRole('button', { name: /^运行/ })).not.toBeInTheDocument();
    expect(within(modal).queryByRole('button', { name: /^设置 / })).not.toBeInTheDocument();
    expect(within(modal).getByRole('button', { name: '添加 一键祝福吉闻' })).toBeInTheDocument();
    await user.click(within(modal).getByRole('button', { name: '添加 一键完成庭院事务' }));

    await waitFor(() => {
      expect(apiMocks.enqueue).toHaveBeenCalledExactlyOnceWith('dev-1', { task: 'agency', times: 1, options: undefined });
    });
    expect(screen.queryByTestId('task-customize-modal')).not.toBeInTheDocument();
    expect(apiMocks.controlDevice).not.toHaveBeenCalled();
    expect(await within(modal).findByText('本次已添加 1 项任务')).toBeInTheDocument();

    act(() => {
      wsHandlers.onEvent?.({ type: 'queue_updated', device_id: 'dev-1', items: [item] });
    });
    expect(await within(modal).findByText('队列中 1')).toBeInTheDocument();
    await user.click(within(modal).getByRole('button', { name: '完成' }));
    expect(screen.queryByTestId('all-tasks-modal')).not.toBeInTheDocument();

    const row = within(await screen.findByTestId('queue-item-q-agency'));
    expect(row.getByText('一键完成庭院事务')).toBeInTheDocument();
    expect(row.queryByRole('button', { name: '编辑 一键完成庭院事务' })).not.toBeInTheDocument();
    expect(row.getByRole('button', { name: '移除 一键完成庭院事务' })).toBeInTheDocument();
  });

  it('inherits weekly shop products from the device and enqueues the edited selection', async () => {
    const user = userEvent.setup();
    apiMocks.getTaskDefaults.mockResolvedValue({ defaults: {
      weekly_shop: { selected_products: ['友情页/奉为达摩'], products: ['友情页/奉为达摩'] },
    } });
    const item = makeQueueItem({ id: 'q-weekly', task: 'weekly_shop', task_name: '每周商店购买', times: 1 });
    apiMocks.enqueue.mockResolvedValue({ item });
    await renderSnapshot(makeSnapshot([makeDevice()]));

    await user.click(await screen.findByTestId('open-all-tasks'));
    await user.click(within(await screen.findByTestId('all-tasks-modal')).getByRole('button', { name: '添加 每周商店购买' }));
    const config = within(await screen.findByTestId('task-customize-modal'));
    const selectAll = config.getByRole('checkbox', { name: '全选商品' });
    const medal = within(config.getByRole('group', { name: '杂货铺·勋章' })).getByRole('checkbox', { name: '奉为达摩' });
    const friendship = within(config.getByRole('group', { name: '友情页' })).getByRole('checkbox', { name: '奉为达摩' });
    const submit = config.getByRole('button', { name: '加入队列' });
    expect(config.queryByText('货架范围')).not.toBeInTheDocument();
    expect(friendship).toBeChecked();
    expect(medal).not.toBeChecked();

    await user.click(friendship);
    expect(submit).toHaveAttribute('aria-disabled', 'true');
    await user.click(selectAll);
    await user.click(medal);
    expect(medal).not.toBeChecked();
    expect(friendship).toBeChecked();
    expect(selectAll).toBePartiallyChecked();
    await user.click(submit);

    await waitFor(() => expect(apiMocks.enqueue).toHaveBeenCalledExactlyOnceWith('dev-1', {
      task: 'weekly_shop', times: 1, options: { selected_products: ['特殊/御灵门票', '友情页/奉为达摩', '功勋商店/功勋_功勋礼包'] },
    }));
  });

  it('shows the configured products when editing an older weekly shop queue item', async () => {
    const user = userEvent.setup();
    apiMocks.getTaskDefaults.mockResolvedValue({ defaults: {
      weekly_shop: { shelf: '友情页', pages: ['友情页', '特殊'], products: ['友情页/奉为达摩'], selected_products: ['友情页/奉为达摩'] },
    } });
    const item = makeQueueItem({ id: 'q-weekly', task: 'weekly_shop', task_name: '每周商店购买', times: 1,
      options: { shelf: '特殊', products: ['all'] } });
    apiMocks.updateQueueItem.mockResolvedValue({ items: [item] });
    await renderSnapshot(makeSnapshot([makeDevice()], { 'dev-1': [item] }));

    await user.click(screen.getByRole('button', { name: '编辑 每周商店购买' }));
    const config = within(await screen.findByTestId('task-customize-modal'));
    expect(config.getAllByRole('checkbox', { checked: true })).toHaveLength(1);
    expect(config.getByRole('checkbox', { name: '御灵境之钥' })).toBeChecked();
    await user.click(config.getByRole('button', { name: '保存修改' }));
    await waitFor(() => expect(apiMocks.updateQueueItem).toHaveBeenCalledExactlyOnceWith('dev-1', item.id, {
      task: 'weekly_shop', times: 1, expected_status: 'pending', options: item.options,
    }));
  });

  it('queues without re-calling start when device is already running', async () => {
    const user = userEvent.setup();
    const runningDevice = makeDevice({
      worker: {
        device_id: 'dev-1',
        state: 'running',
        last_error: '',
        current_item: {
          id: 'q0',
          task: 'signin',
          task_name: '每日一签',
          times: 1,
          options: {},
          status: 'running',
          completed: 0,
          result: null,
          error: '',
          report_path: '',
          created_at: '',
          started_at: '2026-11-21T10:00:00Z',
          finished_at: '',
          schedule_id: '',
        },
        has_screenshot: false,
        last_screenshot_at: '',
      },
    });
    const snap = makeSnapshot([runningDevice]);
    apiMocks.getSnapshot.mockResolvedValue(snap);
    apiMocks.enqueue.mockResolvedValue({ item: { id: 'q2', task: 'exploration', task_name: '探索', status: 'pending' } });

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    await user.click(await screen.findByTestId('open-all-tasks'));
    const modal = await screen.findByTestId('all-tasks-modal');
    await user.click(within(modal).getByRole('button', { name: '添加 探索' }));
    await user.click(within(await screen.findByTestId('task-customize-modal')).getByRole('button', { name: '加入队列' }));

    await waitFor(() => {
      expect(apiMocks.enqueue).toHaveBeenCalledWith('dev-1', { task: 'exploration', times: null, options: undefined });
    });
    expect(apiMocks.controlDevice).not.toHaveBeenCalled();
  });

  it('offers one-click safety confirmation when a task hits confirmation required', async () => {
    const user = userEvent.setup();
    const error = '需要在配置编辑器明确确认并保存后运行 (confirmation required): guards.auto_login';
    const erroredDevice = makeDevice({
      last_error: error,
      last_error_run_id: 'run-confirm',
    });
    const snap = makeSnapshot([erroredDevice], {
      'dev-1': [
        makeQueueItem({ id: 'q-confirm', run_id: 'run-confirm', status: 'failed', error }),
        makeQueueItem({ id: 'q-unrelated', run_id: 'run-unrelated', status: 'failed', error: '旧错误' }),
      ],
    });
    apiMocks.getSnapshot.mockResolvedValue(snap);
    apiMocks.retryQueueItem.mockResolvedValue({ items: [] });
    apiMocks.saveConfig
      .mockResolvedValueOnce({
        saved: false,
        requires_confirmation: true,
        warnings: [{ key: 'guards.auto_login', label: 'guards.auto_login', old_value: false, new_value: true, reason: '自动重新登录' }],
        path: 'config.toml',
        backup_path: '',
      })
      .mockResolvedValueOnce({ saved: true, requires_confirmation: false, warnings: [], path: 'config.toml', backup_path: '' });

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    await user.click(await screen.findByRole('button', { name: '一键确认安全配置' }));
    const approval = await screen.findByRole('alertdialog');
    expect(approval).toHaveTextContent('全局保护 · 自动登录');
    expect(approval).not.toHaveTextContent('guards.auto_login');
    await user.click(within(approval).getByRole('button', { name: '确认并继续运行' }));

    await waitFor(() => {
      expect(apiMocks.saveConfig).toHaveBeenCalledWith({ device_id: 'dev-1', patch: {}, confirmed: true });
      expect(apiMocks.retryQueueItem.mock.calls).toEqual([['dev-1', 'q-confirm']]);
    });
  });

  it('binds the status bar retry, screenshot and log focus to the same run', async () => {
    const user = userEvent.setup();
    const failure = makeQueueItem({ id: 'q-match', run_id: 'run-match', status: 'failed', error: 'RuntimeError: navigation failed in yys/engine.py' });
    const stale = makeQueueItem({
      id: 'q-stale', run_id: 'run-stale', status: 'failed',
      report_path: 'runs/run-stale/failures/old-report/summary.md',
    });
    const device = makeDevice({ last_error: failure.error, last_error_run_id: 'run-match', last_error_task: failure.task_name });
    apiMocks.retryQueueItem.mockResolvedValue({ items: [] });
    await renderSnapshot(makeSnapshot([device], { 'dev-1': [failure, stale] }));

    const status = within(screen.getByTestId('status-bar'));
    expect(status.queryByRole('button', { name: '现场图' })).not.toBeInTheDocument();
    expect(status.getByText('请检查模拟器和游戏画面后重试。')).toBeInTheDocument();
    expect(status.queryByText(/engine\.py/)).not.toBeInTheDocument();
    await user.click(status.getByRole('button', { name: '查看开发日志' }));
    expect(apiMocks.getLogs).toHaveBeenCalledWith('dev-1', expect.objectContaining({ run_id: 'run-match' }), expect.anything());
    await user.click(status.getByRole('button', { name: '重试' }));
    expect(apiMocks.retryQueueItem.mock.calls).toEqual([['dev-1', 'q-match']]);
  });

  it('keeps the previous task error out of the next task’s running status', async () => {
    const failed = makeQueueItem({
      id: 'q-guild', task: 'guild', task_name: '寮突', status: 'failed', run_id: 'run-guild', error: '寮突选敌超时',
    });
    const current = makeQueueItem({
      id: 'q-personal', task: 'personal', task_name: '个人突破', status: 'running', run_id: 'run-personal',
    });
    const device = makeDevice({ last_error: failed.error, last_error_run_id: failed.run_id, last_error_task: failed.task_name });
    device.worker = { ...device.worker, state: 'running', current_item: current, last_error: failed.error };
    await renderSnapshot(makeSnapshot([device], { 'dev-1': [failed, current] }));

    const status = within(screen.getByTestId('status-bar'));
    expect(status.getByText('个人突破')).toBeInTheDocument();
    expect(status.queryByRole('alert')).not.toBeInTheDocument();

    act(() => wsHandlers.onEvent?.({ type: 'device_state', ...device.worker, state: 'idle', current_item: null }));
    expect(status.getByRole('alert')).toHaveTextContent('「寮突」执行失败');
  });

  it('shows connection troubleshooting and hides the unrelated retry and screenshot', async () => {
    const user = userEvent.setup();
    const old = makeQueueItem({
      status: 'failed', run_id: 'earlier', error: '旧错误',
      report_path: 'runs/earlier/failures/old-report/summary.md',
    });
    const raw = '连接失败：模拟器离线 (adb=C:/Maa/bin/adb.exe)';
    const device = makeDevice({ last_error: old.error, last_error_run_id: 'earlier' });
    device.worker = { ...device.worker, state: 'error', last_error: raw };
    await renderSnapshot(makeSnapshot([device], { 'dev-1': [old] }));
    const statusBar = screen.getByTestId('status-bar');
    const status = within(statusBar);

    expect(status.getByRole('alert')).toHaveTextContent('模拟器连接失败');
    expect(status.getByRole('alert')).not.toHaveTextContent('C:/Maa');
    expect(status.getByRole('alert')).toHaveTextContent('连不上模拟器');
    expect(status.getByRole('button', { name: '查看开发日志' })).toBeInTheDocument();
    expect(status.queryByRole('button', { name: '重试' })).not.toBeInTheDocument();
    expect(status.queryByRole('button', { name: '现场图' })).not.toBeInTheDocument();
    await user.click(status.getByRole('button', { name: '模拟器设置' }));
    expect(await screen.findByRole('heading', { name: '模拟器' })).toBeInTheDocument();
    expect(apiMocks.retryQueueItem).not.toHaveBeenCalled();
  });

  it('keeps finished items in their disclosure and opens schedules from waiting items', async () => {
    const done = makeQueueItem({ id: 'q-done', status: 'done', task_name: '每日一签', task: 'signin' });
    await renderSnapshot(makeSnapshot([makeDevice()], { 'dev-1': [done, makeQueueItem()] }));
    const queue = within(screen.getByTestId('queue-card'));
    expect(queue.getByText('每日一签').closest('details')).not.toHaveAttribute('open');
    expect(queue.getByText('一键领取邮箱奖励')).toBeInTheDocument();
    expect(queue.queryByRole('radio', { name: /记录/ })).not.toBeInTheDocument();
    expect(queue.getByRole('button', { name: /设为定时/ })).toBeInTheDocument();
    expect(queue.queryByRole('button', { name: /上移|下移/ })).not.toBeInTheDocument();
    // A lone task still shows the grip, so its name lines up with longer queues; it just cannot drag.
    const lone = screen.getByTestId('queue-item-q-mail');
    expect(lone.querySelector('.yys-drag-handle')).not.toBeNull();
    expect(lone).toHaveAttribute('draggable', 'false');
    expect(within(lone).queryByRole('button', { name: /拖动调整/ })).not.toBeInTheDocument();
  });

  it('loads the execution records on demand and opens the chosen archived run', async () => {
    const user = userEvent.setup();
    const completed = makeQueueItem({ id: 'history-mail', status: 'done', finished_at: '2026-11-28T08:00:00+07:00' });
    const failure = makeQueueItem({
      id: 'history-explore', task: 'exploration', task_name: '探索', status: 'failed',
      error: '等待战斗结算超时', run_id: 'run-history-failed', started_at: '2026-11-28T08:10:00+07:00',
      finished_at: '2026-11-28T08:12:35+07:00', completed: 1, progress_target: 3,
    });
    apiMocks.getDeviceHistory.mockResolvedValue({ items: [completed, failure] });
    await renderSnapshot(makeSnapshot([makeDevice()]));
    expect(apiMocks.getDeviceHistory).not.toHaveBeenCalled();

    await act(async () => { await user.click(screen.getByRole('button', { name: '执行记录' })); });
    const list = within(await screen.findByRole('list', { name: '任务执行记录' }));
    expect(list.getAllByRole('listitem')[0]).toHaveTextContent('探索');
    expect(list.getByText('一键领取邮箱奖励')).toBeInTheDocument();
    expect(apiMocks.getDeviceHistory).toHaveBeenCalledWith('dev-1', expect.any(AbortSignal));

    await user.click(screen.getByRole('combobox', { name: '筛选执行结果' }));
    await user.click(await screen.findByRole('option', { name: '失败' }));
    expect(list.queryByText('一键领取邮箱奖励')).not.toBeInTheDocument();
    fireEvent.change(screen.getByRole('textbox', { name: '搜索执行记录' }), { target: { value: 'missing' } });
    expect(await screen.findByText('没有匹配的记录')).toBeInTheDocument();
    fireEvent.change(screen.getByRole('textbox', { name: '搜索执行记录' }), { target: { value: 'run-history-failed' } });
    await user.click(await screen.findByRole('button', { name: /探索/ }));

    const detail = within(screen.getByRole('dialog', { name: '探索' }));
    expect(detail.getByText('等待战斗结算超时')).toBeInTheDocument();
    expect(detail.getByText('2 分 35 秒')).toBeInTheDocument();
    expect(detail.getByText('1 / 3 章')).toBeInTheDocument();
    await act(async () => { await user.click(detail.getByRole('button', { name: '查看日志' })); });
    expect(screen.getByRole('heading', { name: '探索 · 开发日志' })).toBeInTheDocument();
    await waitFor(() => expect(apiMocks.getLogs).toHaveBeenCalledWith(
      'dev-1', expect.objectContaining({ archive: true, run_id: failure.run_id }), expect.any(AbortSignal),
    ));
  });

  it('keeps execution records scoped to the selected device and refreshes after a task ends', async () => {
    const user = userEvent.setup();
    const pendingFirstDevice = deferred<{ items: QueueItem[] }>();
    const completed = makeQueueItem({ id: 'history-device-b', status: 'done', task_name: '设备 B 执行结果' });
    apiMocks.getDeviceHistory.mockReturnValueOnce(pendingFirstDevice.promise).mockResolvedValueOnce({ items: [] })
      .mockResolvedValue({ items: [completed] });
    await renderSnapshot(makeSnapshot([makeDevice({ name: '模拟器 A' }), makeDevice({ id: 'dev-2', name: '模拟器 B' })]));
    await user.click(screen.getByRole('button', { name: '执行记录' }));
    await waitFor(() => expect(apiMocks.getDeviceHistory).toHaveBeenCalledWith('dev-1', expect.any(AbortSignal)));
    await chooseDevice(user, /^模拟器 B/);
    expect(await screen.findByText('暂无执行记录')).toBeInTheDocument();

    await act(async () => pendingFirstDevice.resolve({ items: [makeQueueItem({ status: 'done', task_name: '设备 A 执行结果' })] }));
    expect(screen.queryByText('设备 A 执行结果')).not.toBeInTheDocument();
    act(() => wsHandlers.onEvent?.({ type: 'task_finished', device_id: 'dev-2', device_name: '模拟器 B', item: completed }));
    expect(within(await screen.findByRole('list', { name: '任务执行记录' })).getByText('设备 B 执行结果')).toBeInTheDocument();
  });

  it('renders sortable history statistics and drills into the failed task records', async () => {
    const user = userEvent.setup();
    const stats: HistoryStats = {
      overview: { runs: 4, done: 3, failed: 1, skipped: 0, cancelled: 0, success_rate: 0.75, duration_seconds: 480 },
      tasks: [
        { task: 'mail', task_name: '领取邮箱', runs: 1, success_rate: 1, average_seconds: 30,
          median_seconds: 30, average_unit_seconds: null },
        { task: 'exploration', task_name: '探索', runs: 3, success_rate: 2 / 3, average_seconds: 150,
          median_seconds: 120, average_unit_seconds: 45 },
      ],
      daily: [{ date: '2026-12-07', runs: 4, duration_seconds: 480 }],
      failures: [{ task: 'exploration', task_name: '探索', reason: '等待结算超时', count: 1,
        last_at: '2026-12-07T08:00:00+08:00' }],
    };
    apiMocks.getHistoryStats.mockResolvedValue(stats);
    apiMocks.getDeviceHistory.mockResolvedValue({ items: [
      makeQueueItem({ id: 'success', task: 'exploration', task_name: '探索', status: 'done' }),
      makeQueueItem({ id: 'failure', task: 'exploration', task_name: '探索', status: 'failed', error: '等待结算超时' }),
      makeQueueItem({ id: 'other', task_name: '领取邮箱', status: 'failed', error: '探索后领取失败' }),
    ] });
    await renderSnapshot(makeSnapshot([makeDevice()]));
    await user.click(screen.getByRole('button', { name: '执行记录' }));
    expect(await screen.findByRole('tab', { name: '记录列表' })).toHaveAttribute('aria-selected', 'true');
    expect(apiMocks.getHistoryStats).not.toHaveBeenCalled();

    await user.click(screen.getByRole('tab', { name: '统计' }));
    const totals = within(await screen.findByRole('group', { name: '统计总览' }));
    expect(totals.getByText('75%')).toBeInTheDocument();
    expect(totals.getByText('8 分')).toBeInTheDocument();
    expect(apiMocks.getHistoryStats).toHaveBeenCalledWith(7, 'dev-1', expect.any(AbortSignal));
    expect(within(screen.getByRole('list', { name: '每日运行次数' })).getByRole('listitem'))
      .toHaveAttribute('title', '2026-12-07 · 4 次');
    const table = within(screen.getByRole('table', { name: '按任务统计' }));
    const firstTask = () => within(table.getAllByRole('row')[1]).getAllByRole('cell')[0];
    const sortButton = (name: RegExp) => within(table.getByRole('columnheader', { name })).getByRole('button');
    expect(firstTask()).toHaveTextContent('探索');
    await user.click(sortButton(/平均耗时/));
    expect(firstTask()).toHaveTextContent('领取邮箱');
    await user.click(sortButton(/成功率/));
    expect(firstTask()).toHaveTextContent('探索');
    await user.click(sortButton(/成功率/));
    expect(firstTask()).toHaveTextContent('领取邮箱');
    await user.click(sortButton(/^次数/));
    expect(firstTask()).toHaveTextContent('领取邮箱');
    await user.click(sortButton(/^次数/));
    expect(firstTask()).toHaveTextContent('探索');
    expect(table.getByText('45 秒 / 章')).toBeInTheDocument();
    expect(table.getByText('2 分')).toBeInTheDocument();

    const reasons = within(screen.getByRole('list', { name: '常见失败原因' }));
    await user.click(reasons.getByRole('button', { name: /探索/ }));
    expect(screen.getByRole('tab', { name: '记录列表' })).toHaveAttribute('aria-selected', 'true');
    const archive = within(await screen.findByRole('list', { name: '任务执行记录' }));
    expect(archive.getAllByRole('listitem')).toHaveLength(1);
    expect(archive.getByText('探索')).toBeInTheDocument();
    expect(archive.getByText('失败')).toBeInTheDocument();
  });

  it('refreshes statistics for a changed range and device and renders the empty state', async () => {
    const user = userEvent.setup();
    const delayed = deferred<HistoryStats>();
    const empty: HistoryStats = {
      overview: { runs: 0, done: 0, failed: 0, skipped: 0, cancelled: 0, success_rate: null, duration_seconds: 0 },
      tasks: [], daily: [], failures: [],
    };
    apiMocks.getHistoryStats.mockReturnValueOnce(delayed.promise).mockResolvedValue(empty);
    await renderSnapshot(makeSnapshot([makeDevice({ name: '模拟器 A' }), makeDevice({ id: 'dev-2', name: '模拟器 B' })]));
    await user.click(screen.getByRole('button', { name: '执行记录' }));
    await user.click(await screen.findByRole('tab', { name: '统计' }));
    const first = apiMocks.getHistoryStats.mock.calls[0][2] as AbortSignal;
    await user.click(screen.getByRole('radio', { name: '今天' }));
    expect(first.aborted).toBe(true);
    expect(await screen.findByText('暂无统计数据')).toBeInTheDocument();
    expect(apiMocks.getHistoryStats).toHaveBeenLastCalledWith(1, 'dev-1', expect.any(AbortSignal));
    expect(screen.queryByRole('table', { name: '按任务统计' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: '近 30 天' }));
    expect(apiMocks.getHistoryStats).toHaveBeenLastCalledWith(30, 'dev-1', expect.any(AbortSignal));
    await chooseDevice(user, /^模拟器 B/);
    expect(apiMocks.getHistoryStats).toHaveBeenLastCalledWith(30, 'dev-2', expect.any(AbortSignal));
    await act(async () => delayed.resolve({ ...empty, overview: { ...empty.overview, runs: 1 } }));
    expect(screen.getByText('暂无统计数据')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: '统计' })).toHaveAttribute('aria-selected', 'true');
  });

  it('edits a pending queue item in place', async () => {
    const user = userEvent.setup();
    const item = makeQueueItem({ id: 'q-exp', task: 'exploration', task_name: '探索', times: 5 });
    apiMocks.updateQueueItem.mockResolvedValue({ items: [{ ...item, times: 10 }] });
    await renderSnapshot(makeSnapshot([makeDevice()], { 'dev-1': [item] }));

    await user.click(screen.getByRole('button', { name: '编辑 探索' }));
    const modal = within(await screen.findByTestId('task-customize-modal'));
    expect(modal.getByText('编辑「探索」')).toBeInTheDocument();
    expect(modal.queryByRole('button', { name: '立即开始' })).not.toBeInTheDocument();
    await user.click(modal.getByRole('button', { name: /^10/ }));
    await user.click(modal.getByRole('button', { name: '保存修改' }));

    await waitFor(() => {
      expect(apiMocks.updateQueueItem).toHaveBeenCalledWith('dev-1', 'q-exp', expect.objectContaining({
        task: 'exploration',
        times: 10,
        expected_status: 'pending',
      }));
    });
    expect(apiMocks.enqueue).not.toHaveBeenCalled();
  });

  it('keeps the configured task open when enqueue fails', async () => {
    const user = userEvent.setup();
    await renderSnapshot(makeSnapshot([makeDevice()]));
    apiMocks.enqueue.mockRejectedValueOnce(new Error('设备配置不可用'));
    await user.click(screen.getByTestId('open-all-tasks'));
    await user.click(within(screen.getByTestId('all-tasks-modal')).getByRole('button', { name: '添加 探索' }));
    const modal = within(await screen.findByTestId('task-customize-modal'));
    await user.click(modal.getByRole('button', { name: '加入队列' }));
    expect(await modal.findByText(/任务未能加入队列/)).toBeInTheDocument();
    expect(modal.getByRole('button', { name: '加入队列' })).toBeEnabled();
  });

  it('moves pending items from the accessible ordering menu', async () => {
    const user = userEvent.setup();
    const a = makeQueueItem({ id: 'q-a' });
    const b = makeQueueItem({ id: 'q-b', task: 'signin', task_name: '每日一签' });
    await renderSnapshot(makeSnapshot([makeDevice()], { 'dev-1': [a, b] }));
    apiMocks.prioritizeQueueItem.mockResolvedValue({ items: [b, a] });
    apiMocks.moveQueueItem.mockResolvedValue({ items: [a, b] });
    await user.click(screen.getByRole('button', { name: '调整 每日一签 顺序' }));
    await user.click((await screen.findAllByRole('menuitem', { name: '置顶' })).find(
      (item) => item.getAttribute('aria-disabled') !== 'true')!);
    expect(apiMocks.prioritizeQueueItem).toHaveBeenCalledWith('dev-1', 'q-b');
    await user.click(screen.getByRole('button', { name: '调整 每日一签 顺序' }));
    await user.click((await screen.findAllByRole('menuitem', { name: '下移' })).find(
      (item) => item.getAttribute('aria-disabled') !== 'true')!);
    expect(apiMocks.moveQueueItem).toHaveBeenCalledWith('dev-1', 'q-b', 2);
  });

  it('reorders pending items by dragging and by keyboard on the handle', async () => {
    const user = userEvent.setup();
    const first = makeQueueItem({ id: 'q-a' });
    const second = makeQueueItem({ id: 'q-b', task: 'signin', task_name: '每日一签' });
    apiMocks.reorderQueue.mockResolvedValue({ items: [second, first] });
    await renderSnapshot(makeSnapshot([makeDevice()], { 'dev-1': [first, second] }));

    const dataTransfer = { setData: vi.fn(), getData: vi.fn(() => 'q-b'), effectAllowed: '', dropEffect: '' };
    const source = screen.getByTestId('queue-item-q-b');
    const target = screen.getByTestId('queue-item-q-a');
    fireEvent.dragStart(source, { dataTransfer });
    fireEvent.dragOver(target, { dataTransfer, clientY: 0 });
    fireEvent.drop(target, { dataTransfer, clientY: 0 });
    await waitFor(() => expect(apiMocks.reorderQueue).toHaveBeenCalledWith('dev-1', ['q-b', 'q-a']));

    // Move the mail task back up with the keyboard.
    apiMocks.reorderQueue.mockClear();
    apiMocks.reorderQueue.mockResolvedValue({ items: [first, second] });
    screen.getByRole('button', { name: /拖动调整 一键领取邮箱奖励/ }).focus();
    await user.keyboard('{ArrowUp}');
    await waitFor(() => expect(apiMocks.reorderQueue).toHaveBeenCalledWith('dev-1', ['q-a', 'q-b']));
  });

  it('groups Settings into a side menu without a raw TOML editor', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    apiMocks.getSnapshot.mockResolvedValue(snap);
    apiMocks.runMaintenance.mockResolvedValue({
      dry_run: false,
      freed_bytes: 12 * 1024 ** 2,
      images_removed: 3,
      runs_removed: 1,
      logs_removed: 0,
      runs_bytes_after: 0,
      finished_at: '2026-11-21T10:00:00Z',
      errors: [],
    });

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    await user.click(await screen.findByRole('button', { name: '设置' }));
    const settings = await screen.findByTestId('settings-view');

    const nav = within(settings).getByRole('navigation', { name: '设置分组' });
    expect(within(settings).getByRole('heading', { name: '模拟器' })).toBeInTheDocument();

    await user.click(within(nav).getByRole('button', { name: '任务配置' }));
    expect(within(settings).getByRole('heading', { name: '任务配置' })).toBeInTheDocument();
    expect(within(settings).queryByRole('heading', { name: '模拟器' })).not.toBeInTheDocument();

    await user.click(await within(nav).findByRole('button', { name: '消息推送' }));
    expect(within(settings).getByRole('heading', { name: '消息推送' })).toBeInTheDocument();
    await user.click(await within(nav).findByRole('button', { name: '手机遥控' }));
    expect(within(settings).getByTestId('lan-section')).toBeInTheDocument();
    await user.click(within(nav).getByRole('button', { name: '存储与反馈' }));
    expect(within(settings).getByRole('heading', { name: '存储与反馈' })).toBeInTheDocument();
    expect(within(settings).queryByText(/TOML/i)).not.toBeInTheDocument();
    expect(within(settings).queryByText(/引导与提示/)).not.toBeInTheDocument();

    await user.click(within(settings).getByRole('button', { name: '一键清理缓存' }));
    await waitFor(() => {
      expect(apiMocks.runMaintenance).toHaveBeenCalledWith(false);
    });
  });

  it('supports searching for a task and reviewing its settings before adding it', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    apiMocks.getSnapshot.mockResolvedValue(snap);
    apiMocks.enqueue.mockResolvedValue({ item: makeQueueItem({ id: 'q3' }) });
    apiMocks.controlDevice.mockResolvedValue({ device_id: 'dev-1', state: 'running', last_error: '', current_item: null, has_screenshot: false, last_screenshot_at: '' });

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    await user.click(await screen.findByTestId('open-all-tasks'));
    const modal = await screen.findByTestId('all-tasks-modal');
    await user.type(within(modal).getByPlaceholderText(/输入关键词/), '邮箱');
    await user.click(within(modal).getByRole('button', { name: '添加 一键领取邮箱奖励' }));
    const config = within(await screen.findByTestId('task-customize-modal'));
    expect(config.getByText('领取确认框等待时限')).toBeInTheDocument();
    expect(config.queryByRole('button', { name: '立即开始' })).not.toBeInTheDocument();
    expect(apiMocks.enqueue).not.toHaveBeenCalled();
    await user.click(config.getByRole('button', { name: '加入队列' }));

    await waitFor(() => {
      expect(apiMocks.enqueue).toHaveBeenCalledWith('dev-1', { task: 'mail', times: 1, options: undefined });
    });
    expect(apiMocks.controlDevice).not.toHaveBeenCalled();
  });

  it('shows manual hold prompt and continues with manualRunId', async () => {
    const user = userEvent.setup();
    const heldDevice = makeDevice({
      manual_hold: {
        run_id: 'run-42',
        task_name: '一键领取邮箱奖励',
        reason: '请在游戏内处理弹窗后继续',
      },
    });
    const snap = makeSnapshot([heldDevice]);
    apiMocks.getSnapshot.mockResolvedValue(snap);
    apiMocks.controlDevice.mockResolvedValue({ device_id: 'dev-1', state: 'running', last_error: '', current_item: null, has_screenshot: false, last_screenshot_at: '' });

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    expect(await screen.findByText(/一键领取邮箱奖励需要手动处理/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '处理好了，继续' }));

    await waitFor(() => {
      expect(apiMocks.controlDevice).toHaveBeenCalledWith('dev-1', 'start', 'run-42');
    });
  });

  it.each(['device_state', 'snapshot'] as const)('keeps the final %s when the stop response arrives late', async (eventType) => {
    const user = userEvent.setup();
    const device = makeDevice();
    const item = makeQueueItem({ id: 'q-running', status: 'running' });
    const pending = makeQueueItem({ id: 'q-next' });
    const running = { ...device.worker, state: 'running', current_item: item } as const;
    const stopping = { ...running, state: 'stopping' } as const;
    const reply = deferred<Device['worker']>();
    apiMocks.controlDevice.mockReturnValueOnce(reply.promise);
    await renderSnapshot(makeSnapshot([{ ...device, worker: running }], { [device.id]: [item, pending] }));
    const controls = within(screen.getByTestId('run-controls'));

    await user.click(controls.getByRole('button', { name: '停止' }));
    expect(apiMocks.controlDevice).toHaveBeenCalledExactlyOnceWith(device.id, 'stop');
    act(() => wsHandlers.onEvent?.({ type: 'device_state', ...stopping }));
    expect(controls.getByRole('button', { name: '停止中…' })).toBeInTheDocument();

    const queue = [{ ...item, status: 'cancelled' as const }, pending];
    if (eventType === 'snapshot') {
      emitSnapshot(makeSnapshot([device], { [device.id]: queue }));
    } else {
      act(() => {
        wsHandlers.onEvent?.({ type: 'queue_updated', device_id: device.id, items: queue });
        wsHandlers.onEvent?.({ type: 'device_state', ...device.worker });
      });
    }
    expect(controls.getByRole('button', { name: '开始运行' })).toBeInTheDocument();

    await act(async () => { reply.resolve(stopping); });
    expect(controls.getByRole('button', { name: '开始运行' })).toBeEnabled();
    expect(controls.queryByRole('button', { name: '停止中…' })).not.toBeInTheDocument();
  });

  it('keeps the final worker state when an older HTTP snapshot arrives', async () => {
    const device = makeDevice();
    const stopping = { ...device, worker: { ...device.worker, state: 'stopping' as const } };
    const queue = { [device.id]: [makeQueueItem()] };
    const snapshot = makeSnapshot([stopping], queue);
    await renderSnapshot(snapshot);
    const controls = within(screen.getByTestId('run-controls'));
    expect(controls.getByRole('button', { name: '停止中…' })).toBeInTheDocument();

    const reply = deferred<ConsoleSnapshot>();
    apiMocks.getSnapshot.mockReturnValueOnce(reply.promise);
    act(() => wsHandlers.onEvent?.({ type: 'devices_updated' }));
    act(() => wsHandlers.onEvent?.({ type: 'device_state', ...device.worker }));
    expect(controls.getByRole('button', { name: '开始运行' })).toBeEnabled();

    await act(async () => { reply.resolve(snapshot); });
    expect(controls.getByRole('button', { name: '开始运行' })).toBeEnabled();
    expect(controls.queryByRole('button', { name: '停止中…' })).not.toBeInTheDocument();
  });

  it('allows dismissing stale error alert and shows the log panel on the home page', async () => {
    const user = userEvent.setup();
    const erroredDevice = makeDevice({
      last_error: 'device offline',
      last_error_run_id: 'run-err-1',
      last_error_task: 'mitama',
    });
    const snap = makeSnapshot([erroredDevice]);
    apiMocks.getSnapshot.mockResolvedValue(snap);

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    const statusBar = await screen.findByTestId('status-bar');
    expect(within(statusBar).getByRole('alert')).toBeInTheDocument();
    await user.click(within(statusBar).getByRole('button', { name: '忽略此提示' }));
    expect(within(statusBar).queryByRole('alert')).not.toBeInTheDocument();

    // Switching tabs and returning keeps the same stale error dismissed
    await user.click(screen.getByRole('button', { name: '定时' }));
    await user.click(screen.getByRole('button', { name: '挂机' }));
    expect(within(await screen.findByTestId('status-bar')).queryByRole('alert')).not.toBeInTheDocument();

    const logPanel = await screen.findByTestId('log-panel');
    expect(within(logPanel).getByTestId('log-viewport')).toBeInTheDocument();
    expect(within(logPanel).queryByRole('button', { name: '仅看异常' })).not.toBeInTheDocument();
  });

  it('keeps dismissed errors independent by device across page switches', async () => {
    const user = userEvent.setup();
    const first = makeDevice({ name: '模拟器 A', last_error: '设备 A 异常' });
    const second = makeDevice({ id: 'dev-2', name: '模拟器 B', last_error: '设备 B 异常' });
    await renderSnapshot(makeSnapshot([first, second]));

    await user.click(within(screen.getByTestId('status-bar')).getByRole('button', { name: '忽略此提示' }));
    await chooseDevice(user, /^模拟器 B/);
    expect(within(screen.getByTestId('status-bar')).getByRole('alert')).toHaveTextContent('设备 B 异常');
    await user.click(within(screen.getByTestId('status-bar')).getByRole('button', { name: '忽略此提示' }));
    await chooseDevice(user, /^模拟器 A/);
    await user.click(screen.getByRole('button', { name: '定时' }));
    await screen.findByTestId('schedules-view');
    await user.click(screen.getByRole('button', { name: '挂机' }));
    expect(within(screen.getByTestId('status-bar')).queryByRole('alert')).not.toBeInTheDocument();
  });

  it('retries unavailable history and clears run focus when returning to a device', async () => {
    const user = userEvent.setup();
    const entry: LogEntry = {
      seq: 1, ts: '2026-11-23T08:00:00', device_id: 'dev-1', level: 'ERROR', logger: 'test',
      task: '领取邮箱', message: '历史日志已读取', kind: 'log', event: '', run_id: 'run-match', fields: {},
    };
    apiMocks.getLogs.mockRejectedValueOnce(new Error('读取失败')).mockResolvedValue({ entries: [entry] });
    const first = makeDevice({ name: '模拟器 A', last_error: '任务错误', last_error_run_id: 'run-match', last_error_task: '领取邮箱' });
    const second = makeDevice({ id: 'dev-2', name: '模拟器 B' });
    await renderSnapshot(makeSnapshot([first, second]));

    const panel = within(screen.getByTestId('log-panel'));
    await user.click(await panel.findByRole('button', { name: '重试' }));
    await panel.findByText('历史日志已读取');
    await user.click(within(screen.getByTestId('status-bar')).getByRole('button', { name: '查看开发日志' }));
    expect(panel.getByRole('combobox', { name: '日志级别' })).toHaveTextContent('警告及以上');
    expect(panel.getByRole('heading', { name: '领取邮箱 · 开发日志' })).toBeInTheDocument();

    await chooseDevice(user, /^模拟器 B/);
    await chooseDevice(user, /^模拟器 A/);
    expect(panel.getByRole('combobox', { name: '日志级别' })).toHaveTextContent('全部级别');
    expect(panel.getByRole('heading', { name: '开发日志' })).toBeInTheDocument();
  });

  it('adds a custom preset from the add-task dialog without starting', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.presets = [
      ...snap.presets,
      {
        id: 'custom-night',
        name: '睡前清体力',
        description: '清魂土+突破',
        created_at: '2026-01-01T00:00:00Z',
        items: [
          { task: 'mitama', times: 50, options: {} },
          { task: 'realm_raid', times: 30, options: {} },
        ],
      },
    ];
    apiMocks.getSnapshot.mockResolvedValue(snap);
    apiMocks.applyPreset.mockResolvedValue({ items: [] });
    apiMocks.controlDevice.mockResolvedValue({ device_id: 'dev-1', state: 'running', last_error: '', current_item: null, has_screenshot: false, last_screenshot_at: '' });

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    await user.click(await screen.findByTestId('open-all-tasks'));
    const modal = await screen.findByTestId('all-tasks-modal');
    const modalScope = within(modal);
    // Switching to a task category hides presets; switching to "任务方案" shows only presets.
    await user.click(modalScope.getByRole('button', { name: '日常收菜' }));
    expect(modalScope.queryByRole('button', { name: '添加 睡前清体力' })).not.toBeInTheDocument();
    await user.click(modalScope.getByRole('button', { name: '任务方案' }));
    expect(modalScope.queryByRole('button', { name: '添加 一键完成庭院事务' })).not.toBeInTheDocument();
    await user.click(modalScope.getByRole('button', { name: '添加 睡前清体力' }));

    await waitFor(() => {
      expect(apiMocks.applyPreset).toHaveBeenCalledWith('dev-1', 'custom-night');
    });
    expect(await modalScope.findByText('已添加 1 次')).toBeInTheDocument();
    expect(modalScope.getByText('本次已添加 2 项任务')).toBeInTheDocument();
    expect(apiMocks.controlDevice).not.toHaveBeenCalled();
    await user.click(modalScope.getByRole('button', { name: '完成' }));
    expect(screen.queryByTestId('all-tasks-modal')).not.toBeInTheDocument();
  });

  it('copies queue tasks into a plan that can be edited, applied, and deleted', async () => {
    const user = userEvent.setup();
    const selectedProducts = ['勋章/奉为达摩', '功勋商店/功勋_功勋礼包'];
    const snap = makeSnapshot([makeDevice()], { 'dev-1': [
      makeQueueItem({ id: 'explore-active', task: 'exploration', task_name: '探索', times: 7, status: 'paused', completed: 2 }),
      makeQueueItem({ id: 'shop-waiting', task: 'weekly_shop', task_name: '每周商店购买',
        options: { selected_products: selectedProducts, rest_s: 60 }, schedule_id: 'scheduled' }),
      makeQueueItem({ id: 'mail-past', status: 'done' }),
      makeQueueItem({ id: 'internal', task: 'roster_catalog' }),
    ] });
    snap.presets = [];
    apiMocks.savePreset.mockImplementation(async (payload) => ({ ...payload, id: payload.id ?? 'plan-copied', created_at: '' }));
    apiMocks.applyPreset.mockResolvedValue({ items: [] });
    apiMocks.deletePreset.mockResolvedValue({ ok: true });
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '存为方案' }));
    const page = within(await screen.findByTestId('task-plans-view'));
    expect(page.getByRole('heading', { name: '从队列创建方案' })).toBeInTheDocument();
    const steps = within(page.getByTestId('plan-editor-steps')).getAllByRole('listitem');
    expect(steps).toHaveLength(2);
    expect(steps[0]).toHaveTextContent('探索');
    expect(steps[1]).toHaveTextContent('每周商店购买');
    fireEvent.change(page.getByRole('textbox', { name: /方案名称/ }), { target: { value: '每周补给' } });
    await user.click(page.getByRole('button', { name: '保存方案' }));
    expect(apiMocks.savePreset).toHaveBeenLastCalledWith({
      name: '每周补给', description: '', rounds: 1, rest: false,
      items: [{ task: 'exploration', times: 7, options: {} }, { task: 'weekly_shop', times: null, options: { selected_products: selectedProducts } }],
    });
    expect(apiMocks.removeQueueItem).not.toHaveBeenCalled();

    await user.click(await page.findByRole('button', { name: '编辑方案 每周补给' }));
    const dragHandle = page.getByRole('button', { name: /拖动调整 探索/ });
    dragHandle.focus();
    await user.keyboard('{ArrowDown}');
    await user.click(page.getByRole('button', { name: '编辑 探索' }));
    const taskEditor = within(await screen.findByTestId('task-customize-modal'));
    await user.click(taskEditor.getByRole('button', { name: '10 章' }));
    await user.click(taskEditor.getByRole('button', { name: '保存修改' }));
    fireEvent.change(page.getByRole('textbox', { name: /方案名称/ }), { target: { value: '修改后的补给' } });
    await user.click(page.getByRole('button', { name: '保存方案' }));
    expect(apiMocks.savePreset).toHaveBeenLastCalledWith({
      id: 'plan-copied', name: '修改后的补给', description: '', rounds: 1, rest: false,
      items: [{ task: 'weekly_shop', times: null, options: { selected_products: selectedProducts } }, { task: 'exploration', times: 10, options: {} }],
    });

    await user.click(await page.findByRole('button', { name: '加入队列' }));
    expect(apiMocks.applyPreset).toHaveBeenCalledWith('dev-1', 'plan-copied');
    expect(apiMocks.controlDevice).not.toHaveBeenCalled();
    await user.click(page.getByRole('button', { name: '更多操作 修改后的补给' }));
    await user.click(await screen.findByRole('menuitem', { name: /删除方案/ }));
    const confirmation = within(await screen.findByRole('alertdialog'));
    expect(apiMocks.deletePreset).not.toHaveBeenCalled();
    await user.click(confirmation.getByRole('button', { name: '删除方案' }));
    expect(apiMocks.deletePreset).toHaveBeenCalledWith('plan-copied');
    expect(await page.findByRole('heading', { name: '还没有任务方案' })).toBeInTheDocument();
  });

  it('creates a plan without a device, batch-adds simple tasks, and protects a plan referenced by a schedule', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([]);
    snap.presets = [{ id: 'plan-ref', name: '定时方案', created_at: '', items: [{ task: 'agency' }] }];
    snap.schedules.rules = [makeRule({ name: '每日例行', target_type: 'preset', target_key: 'plan-ref', enabled: false })];
    apiMocks.savePreset.mockImplementation(async (payload) => ({ ...payload, id: 'plan-empty', created_at: '' }));
    await renderSnapshot(snap);
    await user.click(screen.getByRole('button', { name: '任务方案' }));
    const page = within(await screen.findByTestId('task-plans-view'));
    expect(page.getByRole('button', { name: '从当前队列创建' })).toHaveAttribute('aria-disabled', 'true');
    expect(page.getByText('定时 · 每日例行')).toBeInTheDocument();
    await user.click(page.getByRole('button', { name: '更多操作 定时方案' }));
    const deleteItem = await screen.findByRole('menuitem', { name: /删除方案/ });
    expect(deleteItem).toHaveAttribute('aria-disabled', 'true');
    expect(deleteItem).toHaveTextContent('每日例行');
    await user.keyboard('{Escape}');

    await user.click(page.getByRole('button', { name: '新建方案' }));
    const save = page.getByRole('button', { name: '保存方案' });
    expect(save).toHaveAttribute('aria-disabled', 'true');
    await user.click(page.getAllByRole('button', { name: '添加任务' })[0]);
    const picker = within(await screen.findByTestId('plan-task-picker-modal'));
    await user.click(picker.getByRole('button', { name: '添加 一键完成庭院事务' }));
    await user.click(picker.getByRole('button', { name: '添加 一键祝福吉闻' }));
    expect(screen.queryByTestId('task-customize-modal')).not.toBeInTheDocument();
    expect(picker.getByText('本次已添加 2 项任务')).toBeInTheDocument();
    await user.click(picker.getByRole('button', { name: '完成' }));

    fireEvent.change(page.getByRole('textbox', { name: /方案名称/ }), { target: { value: '庭院日常' } });
    await user.click(save);
    expect(apiMocks.savePreset).toHaveBeenCalledWith({
      name: '庭院日常', description: '', rounds: 1, rest: false,
      items: [{ task: 'agency', times: 1, options: {} }, { task: 'bond', times: 1, options: {} }],
    });
    expect(await page.findByRole('heading', { name: '庭院日常' })).toBeInTheDocument();
  });

  it('imports another saved plan into a plan draft via the unified picker and updates task counts', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.presets = [
      {
        id: 'plan-daily',
        name: '基础日常包',
        description: '庭院与商店',
        created_at: '',
        rounds: 3,
        rest: true,
        items: [
          { task: 'agency', times: 1, options: {} },
          { task: 'weekly_shop', times: null, options: { selected_products: ['友情页/奉为达摩'] } },
        ],
      },
      {
        id: 'plan-other',
        name: '周末扫荡',
        created_at: '',
        rounds: 1,
        rest: false,
        items: [{ task: 'bond', times: 1, options: {} }],
      },
    ];
    apiMocks.savePreset.mockImplementation(async (payload) => ({ ...payload, id: payload.id ?? 'plan-composed', created_at: '' }));
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '任务方案' }));
    const page = within(await screen.findByTestId('task-plans-view'));

    // Creating a new plan can search and import steps from existing plans.
    await user.click(page.getByRole('button', { name: '新建方案' }));
    await user.click(page.getAllByRole('button', { name: '添加任务' })[0]);
    const picker = within(await screen.findByTestId('plan-task-picker-modal'));

    // Searching by preset description matches the preset without showing an empty state.
    await user.type(picker.getByPlaceholderText(/输入关键词/), '庭院与商店');
    expect(picker.queryByText(/没有找到匹配/)).not.toBeInTheDocument();
    expect(picker.getByText('导入 2 项步骤 · 庭院与商店')).toBeInTheDocument();
    await user.click(picker.getByRole('button', { name: '添加 基础日常包' }));
    expect(picker.getByText('已添加 1 次')).toBeInTheDocument();
    expect(picker.getByText('本次已添加 2 项任务')).toBeInTheDocument();

    // Clearing search reveals incremented per-task counts for every imported step.
    await user.clear(picker.getByPlaceholderText(/输入关键词/));
    expect(picker.getAllByText('已选 1 次')).toHaveLength(2);
    await user.click(picker.getByRole('button', { name: '完成' }));

    fireEvent.change(page.getByRole('textbox', { name: /方案名称/ }), { target: { value: '组合日常' } });
    await user.click(page.getByRole('button', { name: '保存方案' }));
    expect(apiMocks.savePreset).toHaveBeenCalledWith({
      name: '组合日常',
      description: '',
      rounds: 1,
      rest: false,
      items: [
        { task: 'agency', times: 1, options: {} },
        { task: 'weekly_shop', times: null, options: { selected_products: ['友情页/奉为达摩'] } },
      ],
    });

    // Editing an existing plan hides itself while keeping other plans importable.
    await user.click(await page.findByRole('button', { name: '编辑方案 组合日常' }));
    await user.click(page.getByRole('button', { name: '添加任务' }));
    const editPicker = within(await screen.findByTestId('plan-task-picker-modal'));
    expect(editPicker.queryByRole('button', { name: '添加 组合日常' })).not.toBeInTheDocument();
    expect(editPicker.getByRole('button', { name: '添加 基础日常包' })).toBeInTheDocument();
    expect(editPicker.getByRole('button', { name: '添加 周末扫荡' })).toBeInTheDocument();
  });

  it('switches plans in master-detail, shows rest status, duplicates a plan, guards unsaved edits, and opens linked schedules', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.presets = [
      ...snap.presets,
      { id: 'plan-3', name: '魂土清体力', created_at: '', rounds: 1, rest: false, items: [{ task: 'foster', times: 1, options: {} }] },
      { id: 'plan-4', name: '每周采购', created_at: '', rounds: 1, rest: false, items: [{ task: 'weekly_shop', times: 1, options: {} }] },
    ];
    snap.schedules.rules = [makeRule({ id: 'sched-scroll', name: '晚间绘卷', target_type: 'preset', target_key: 'plan-scroll' })];
    apiMocks.savePreset.mockImplementation(async (payload) => ({ ...payload, id: 'plan-scroll-copy', created_at: '' }));
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '任务方案' }));
    const page = within(await screen.findByTestId('task-plans-view'));
    // Search input appears when >= 4 plans exist.
    const searchInput = page.getByRole('textbox', { name: '搜索方案' });
    await user.type(searchInput, '绘卷');
    const list = within(page.getByTestId('task-plan-list'));
    expect(list.getAllByTestId('task-plan-card')).toHaveLength(1);
    await user.click(list.getByRole('button', { name: /一键绘卷/ }));
    expect(page.getByRole('heading', { name: '一键绘卷' })).toBeInTheDocument();
    expect(page.getByText('轮间随机休息')).toBeInTheDocument();

    // Duplicate the selected plan and verify unsaved-changes guard on switch.
    await user.click(page.getByRole('button', { name: '更多操作 一键绘卷' }));
    await user.click(await screen.findByRole('menuitem', { name: '复制方案' }));
    expect(page.getByRole('heading', { name: '复制为新方案' })).toBeInTheDocument();
    expect(page.getByRole('textbox', { name: /方案名称/ })).toHaveValue('一键绘卷 副本');
    await user.click(page.getByRole('button', { name: '取消' }));
    const discardDialog = within(await screen.findByRole('alertdialog'));
    expect(discardDialog.getByText('放弃未保存的修改？')).toBeInTheDocument();
    await user.click(discardDialog.getByRole('button', { name: '继续编辑' }));
    await user.click(page.getByRole('button', { name: '保存方案' }));
    expect(apiMocks.savePreset).toHaveBeenCalledWith({
      name: '一键绘卷 副本',
      description: '',
      rounds: 5,
      rest: true,
      items: [
        { task: 'exploration', times: 20, options: { profile: 'scroll' } },
        { task: 'personal', times: 30, options: { profile: 'scroll' } },
      ],
    });
    expect(await page.findByRole('heading', { name: '一键绘卷 副本' })).toBeInTheDocument();

    // Jump straight to the referencing schedule from the detail token.
    await user.click(list.getByRole('button', { name: /一键绘卷(?! 副本)/ }));
    await user.click(page.getByRole('button', { name: '定时 · 晚间绘卷' }));
    expect(await screen.findByRole('dialog', { name: '编辑定时' })).toBeInTheDocument();
  });

  it('syncs auto-named schedule badges immediately when a plan is renamed', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.presets = [{ id: 'plan-old', name: '旧名称', created_at: '', items: [{ task: 'agency', times: 1, options: {} }] }];
    snap.schedules.rules = [
      makeRule({ id: 'sched-auto', name: '08:00 历史旧名', kind: 'daily', time_hhmm: '08:00', target_type: 'preset', target_key: 'plan-old' }),
    ];
    apiMocks.savePreset.mockImplementation(async (payload) => ({ ...payload, id: payload.id ?? 'plan-old', created_at: '' }));
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '任务方案' }));
    const page = within(await screen.findByTestId('task-plans-view'));
    // Even an already-stale auto-name renders with the live preset name.
    expect(page.getByRole('button', { name: '定时 · 08:00 旧名称' })).toBeInTheDocument();

    await user.click(page.getByRole('button', { name: '编辑方案 旧名称' }));
    fireEvent.change(page.getByRole('textbox', { name: /方案名称/ }), { target: { value: '一键日常' } });
    await user.click(page.getByRole('button', { name: '保存方案' }));
    expect(await page.findByRole('button', { name: '定时 · 08:00 一键日常' })).toBeInTheDocument();
    expect(page.queryByText(/旧名称|历史旧名/)).not.toBeInTheDocument();
  });

  it('lists upcoming schedules under the queue and opens the rule editor', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.schedules.rules = [
      makeRule(),
      makeRule({ id: 'sched-other', device_id: 'dev-2', target_key: 'mail' }),
      makeRule({ id: 'sched-off', enabled: false, target_key: 'signin' }),
    ];
    apiMocks.getSnapshot.mockResolvedValue(snap);

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    const upcoming = await screen.findByTestId('upcoming-schedules');
    const rows = within(upcoming).getAllByRole('button', { name: /寄养/ });
    expect(rows).toHaveLength(1);
    expect(within(upcoming).queryByText(/领取邮箱|每日一签/)).not.toBeInTheDocument();
    expect(rows[0]).toHaveTextContent('插队');

    await user.click(rows[0]);
    const drawer = await screen.findByRole('dialog', { name: '编辑定时' });
    expect(within(drawer).getAllByText('编辑定时').length).toBeGreaterThan(0);
  });

  it('updates upcoming countdowns and promotes later rules as earlier ones expire', async () => {
    vi.useFakeTimers();
    try {
      vi.setSystemTime(new Date('2026-11-23T08:00:00Z'));
      const at = (seconds: number) => new Date(Date.now() + seconds * 1000).toISOString();
      const snap = makeSnapshot([makeDevice()]);
      snap.schedules.rules = [
        makeRule({ id: 'expired', target_key: 'signin', next_run_at: at(-1) }),
        makeRule({ id: 'now', target_key: 'signin', next_run_at: at(0) }),
        makeRule({ id: 'invalid', target_key: 'signin', next_run_at: 'invalid' }),
        makeRule({ id: 'later', target_key: 'personal', next_run_at: at(180) }),
        makeRule({ id: 'next', target_key: 'mail', next_run_at: at(95) }),
      ];
      await act(async () => { render(<App />); });
      await act(async () => { emitSnapshot(snap); });
      const upcoming = within(screen.getByTestId('upcoming-schedules'));
      expect(upcoming.getByRole('button', { name: /领取邮箱/ })).toHaveTextContent('还有 2 分');
      expect(upcoming.queryByRole('button', { name: /寄养续期/ })).not.toBeInTheDocument();
      expect(upcoming.getByRole('button', { name: /个人突破/ })).toBeInTheDocument();
      expect(upcoming.queryByRole('button', { name: /每日一签/ })).not.toBeInTheDocument();

      await act(async () => { vi.advanceTimersByTime(30_000); });
      expect(upcoming.getByRole('button', { name: /领取邮箱/ })).toHaveTextContent('还有 1 分');
      await act(async () => { vi.advanceTimersByTime(60_000); });
      expect(upcoming.getByRole('button', { name: /领取邮箱/ })).toHaveTextContent('即将开始');
      await act(async () => { vi.advanceTimersByTime(30_000); });
      expect(upcoming.queryByRole('button', { name: /领取邮箱/ })).not.toBeInTheDocument();
      expect(upcoming.getByRole('button', { name: /个人突破/ })).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it('offers every device and a settings shortcut in the top-bar switcher', async () => {
    const user = userEvent.setup();
    await renderSnapshot(makeSnapshot([makeDevice()]));
    const switcher = screen.getByRole('combobox', { name: '切换模拟器' });
    expect(switcher).toHaveTextContent('MuMu 模拟器');
    await user.click(switcher);
    expect(await screen.findByRole('option', { name: /^MuMu 模拟器/ })).toHaveAttribute('aria-selected', 'true');
    expect(screen.queryByRole('option', { name: '全部设备总览' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('option', { name: '管理模拟器…' }));
    expect(await screen.findByTestId('settings-view')).toBeInTheDocument();
  });

  it('shows the multi-device overview and controls the device on the chosen card', async () => {
    const user = userEvent.setup();
    const running = makeQueueItem({ task: 'exploration', task_name: '探索', status: 'running', completed: 2, progress_target: 4 });
    const a = makeDevice({ name: '模拟器 A', pending_count: 2 });
    const b = makeDevice({ id: 'dev-2', name: '模拟器 B', worker: {
      ...a.worker, device_id: 'dev-2', state: 'running', current_item: running, has_screenshot: true,
      last_screenshot_at: '2026-12-07T08:00:00+08:00',
    } });
    const c = makeDevice({ id: 'dev-3', name: '模拟器 C', worker: {
      ...a.worker, device_id: 'dev-3', state: 'paused',
    } });
    apiMocks.controlDevice.mockResolvedValue(undefined);
    await renderSnapshot(makeSnapshot([a, b, c]));
    await chooseDevice(user, /^全部设备总览/);

    const overview = within(await screen.findByRole('list', { name: '设备总览' }));
    const [first, second, third] = overview.getAllByRole('listitem').map((card) => within(card));
    expect(first.getByText('待运行 2 项')).toBeInTheDocument();
    expect(first.getByText('暂无截图')).toBeInTheDocument();
    expect(second.getByText('运行中')).toBeInTheDocument();
    expect(second.getByText('2/4章')).toBeInTheDocument();
    expect(second.getByRole('progressbar', { name: '探索 进度' })).toBeInTheDocument();
    expect(second.getByRole('img', { name: '模拟器 B最近截图' })).toBeInTheDocument();
    expect(apiMocks.screenshotUrl).toHaveBeenCalledWith('dev-2', b.worker.last_screenshot_at, true);
    expect(apiMocks.captureScreenshot).not.toHaveBeenCalled();
    await user.click(first.getByRole('button', { name: '开始运行' }));
    await user.click(second.getByRole('button', { name: '暂停' }));
    await user.click(third.getByRole('button', { name: '继续' }));
    expect(apiMocks.controlDevice.mock.calls).toEqual([['dev-1', 'start'], ['dev-2', 'pause'], ['dev-3', 'resume']]);

    act(() => wsHandlers.onEvent?.({ type: 'queue_updated', device_id: 'dev-2', items: [makeQueueItem()] }));
    expect(second.getByText('待运行 1 项')).toBeInTheDocument();
    act(() => wsHandlers.onEvent?.({
      type: 'manual_hold_updated', device_id: 'dev-1',
      manual_hold: { run_id: 'fake-run', task_name: '探索', reason: '请先选择奖励' },
    }));
    expect(first.getByText('待手动处理')).toBeInTheDocument();
    await user.click(first.getByRole('button', { name: '处理好了，继续' }));
    expect(apiMocks.controlDevice).toHaveBeenLastCalledWith('dev-1', 'start', 'fake-run');
    expect(screen.getByRole('heading', { name: '多设备总览' })).toBeInTheDocument();

    await user.click(second.getByRole('button', { name: '打开 模拟器 B 的挂机页' }));
    expect(screen.getByTestId('home-workspace')).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: '切换模拟器' })).toHaveTextContent('模拟器 B');
    expect(screen.queryByRole('heading', { name: '多设备总览' })).not.toBeInTheDocument();
  });

  it('keeps enabled and auto_start when saving an inactive schedule', async () => {
    const user = userEvent.setup();
    const rule = makeRule({ enabled: false, auto_start: false });
    const snap = makeSnapshot([makeDevice()]);
    snap.schedules.rules = [rule];
    apiMocks.upsertSchedule.mockResolvedValue(rule);
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '定时' }));
    await user.click(await screen.findByRole('button', { name: `编辑 ${rule.name}` }));
    const drawer = await screen.findByRole('dialog', { name: '编辑定时' });
    const form = within(drawer);
    expect(form.getByRole('radio', { name: '每天定时' })).toBeChecked();
    const time = form.getByRole('textbox', { name: '时间' });
    await user.clear(time);
    await user.type(time, '09:35');
    await user.tab();
    const days = within(form.getByRole('group', { name: '重复日期' }));
    await user.click(days.getByRole('button', { name: '工作日' }));
    expect(days.getByRole('button', { name: '周一' })).toHaveAttribute('aria-pressed', 'true');
    expect(days.getByRole('button', { name: '周日' })).toHaveAttribute('aria-pressed', 'false');
    await user.click(form.getByRole('button', { name: '保存' }));

    expect(apiMocks.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      id: rule.id, enabled: false, auto_start: false, weekdays: [0, 1, 2, 3, 4], time_hhmm: '09:35',
    }));
    await waitFor(() => expect(drawer).not.toHaveAttribute('open'));
    expect(drawer).toBeInTheDocument();
  });

  it('lets a new weekly shop schedule save the checked products', async () => {
    const user = userEvent.setup();
    const rule = makeRule({ name: '08:00 每周商店购买', target_key: 'weekly_shop' });
    apiMocks.upsertSchedule.mockResolvedValue(rule);
    await renderSnapshot(makeSnapshot([makeDevice()]));

    await user.click(screen.getByRole('button', { name: '定时' }));
    await user.click(await screen.findByRole('button', { name: '新建定时' }));
    const form = within(await screen.findByRole('dialog', { name: '新建定时' }));
    await user.click(form.getByRole('button', { name: /要运行的任务/ }));
    await user.click(await screen.findByRole('option', { name: '每周商店购买' }));

    const selectAll = form.getByRole('checkbox', { name: '全选商品' });
    expect(selectAll).toBeChecked();
    expect(form.getByRole('group', { name: '杂货铺·勋章' })).toBeInTheDocument();
    const merit = within(form.getByRole('group', { name: '阴阳寮·功勋商店' })).getByRole('checkbox', { name: '功勋礼包' });
    const save = form.getByRole('button', { name: '保存' });
    await user.click(selectAll);
    expect(save).toHaveAttribute('aria-disabled', 'true');
    await user.click(merit);
    await user.click(save);

    expect(apiMocks.upsertSchedule).toHaveBeenCalledOnce();
    expect(apiMocks.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      target_type: 'task', target_key: 'weekly_shop', device_id: 'dev-1', times: 1,
      options: { selected_products: ['功勋商店/功勋_功勋礼包'] },
    }));
  });

  it.each([
    { selected_products: ['勋章/奉为达摩'] },
    { shelf: '勋章', products: ['all'] },
  ])('shows the existing selection and updates a weekly shop schedule with %j', async (options) => {
    const user = userEvent.setup();
    const rule = makeRule({ name: '08:00 每周商店购买', target_key: 'weekly_shop', options });
    const snap = makeSnapshot([makeDevice()]);
    snap.schedules.rules = [rule];
    apiMocks.getTaskDefaults.mockResolvedValue({ defaults: {
      weekly_shop: { shelf: '友情页', pages: ['友情页'], products: ['友情页/奉为达摩'], selected_products: ['友情页/奉为达摩'] },
    } });
    apiMocks.upsertSchedule.mockResolvedValue(rule);
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '定时' }));
    await user.click(await screen.findByRole('button', { name: `编辑 ${rule.name}` }));
    const form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    const medal = within(await form.findByRole('group', { name: '杂货铺·勋章' })).getByRole('checkbox', { name: '奉为达摩' });
    const friendship = within(form.getByRole('group', { name: '友情页' })).getByRole('checkbox', { name: '奉为达摩' });
    expect(medal).toBeChecked();
    expect(friendship).not.toBeChecked();
    await user.click(friendship);
    await user.click(medal);
    await user.click(form.getByRole('button', { name: '保存' }));

    expect(apiMocks.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      id: rule.id, target_key: 'weekly_shop', options: { selected_products: ['友情页/奉为达摩'] },
    }));
  });

  it('can edit the Yin Gate team preset from the schedule using the device roster', async () => {
    const user = userEvent.setup();
    const rule = makeRule({ name: '阴界之门', target_key: 'yinjie', options: { team_preset: '1-1' } });
    const snap = makeSnapshot([makeDevice()]);
    snap.tasks = [...snap.tasks, { ...SAMPLE_TASKS[0], key: 'yinjie', name: '阴界之门', supports_team_preset: true }];
    snap.schedules.rules = [rule];
    apiMocks.getRosterPresets.mockResolvedValue({
      updated_at: '2026-11-24T12:00:00+08:00', groups: [{ name: '日常', teams: ['阴界队'] }],
    });
    apiMocks.upsertSchedule.mockImplementation(async (payload: Partial<ScheduleRule>) => {
      const saved = { ...rule, ...payload };
      snap.schedules.rules = [saved];
      return saved;
    });
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '定时' }));
    await user.click(await screen.findByRole('button', { name: `编辑 ${rule.name}` }));
    const dialog = await screen.findByRole('dialog', { name: '编辑定时' });
    const form = within(dialog);
    const preset = form.getByRole('button', { name: /^队伍预设/ });
    expect(preset).toHaveTextContent('1-1');
    await form.findByText(/1 支预设/);
    await user.click(preset);
    await user.click(await screen.findByRole('option', { name: '日常 / 阴界队' }));
    await user.click(form.getByRole('button', { name: '保存' }));

    expect(apiMocks.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      id: rule.id, target_key: 'yinjie', options: { team_preset: '日常/阴界队' },
    }));
    await waitFor(() => expect(dialog).not.toHaveAttribute('open'));
    await user.click(await screen.findByRole('button', { name: /编辑.*阴界之门/ }));
    expect(within(await screen.findByRole('dialog', { name: '编辑定时' }))
      .getByRole('button', { name: /^队伍预设/ })).toHaveTextContent('日常 / 阴界队');
  });

  it('saves both Six Paths soul presets from the schedule form', async () => {
    const user = userEvent.setup();
    const rule = makeRule({ name: '六道椒图', target_key: 'liudao', options: {} });
    const snap = makeSnapshot([makeDevice()]);
    snap.tasks = [...snap.tasks, { ...SAMPLE_TASKS[0], key: 'liudao', name: '六道椒图', supports_team_preset: true, team_preset_count: 2 }];
    snap.schedules.rules = [rule];
    apiMocks.upsertSchedule.mockResolvedValue(rule);
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '定时' }));
    await user.click(await screen.findByRole('button', { name: `编辑 ${rule.name}` }));
    const form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    await user.click(form.getByRole('combobox', { name: '御魂方案' }));
    await user.click(await screen.findByRole('option', { name: '应用两套御魂方案' }));
    for (const [label, slot] of [['第一套御魂方案', '7-1'], ['第二套御魂方案', '7-2']]) {
      await user.click(form.getByRole('button', { name: new RegExp(`^${label}`) }));
      const options = within(await screen.findByRole('listbox', { name: label }));
      await user.click(options.getByRole('option', { name: new RegExp(`^${slot} ·`) }));
    }
    await user.click(form.getByRole('button', { name: '保存' }));
    expect(apiMocks.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      id: rule.id, target_key: 'liudao', options: { team_preset: ['7-1', '7-2'] },
    }));
  });

  it('can edit the saved card priority of a countdown schedule', async () => {
    const user = userEvent.setup();
    const runAt = '2026-12-02T12:11:33+08:00';
    const rule = makeRule({ name: '放置结界卡', target_key: 'barrier_card', kind: 'once', run_at: runAt,
      options: { card_types: ['斗鱼', '太鼓'] }, cut_in: true });
    const snap = makeSnapshot([makeDevice()]);
    snap.tasks = [...snap.tasks, {
      ...SAMPLE_TASKS[0], key: 'barrier_card', name: '放置结界卡', card_types: ['太鼓', '斗鱼', '太阴符咒'],
    }];
    snap.schedules.rules = [rule];
    apiMocks.upsertSchedule.mockResolvedValue(rule);
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '定时' }));
    await user.click(await screen.findByRole('button', { name: `编辑 ${rule.name}` }));
    const form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    expect(form.getByRole('checkbox', { name: '使用设备默认优先级' })).not.toBeChecked();
    await user.click(form.getByRole('button', { name: '上移 太鼓' }));
    await user.click(form.getByRole('button', { name: '保存' }));

    expect(apiMocks.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      id: rule.id, run_at: runAt, cut_in: true, options: { card_types: ['太鼓', '斗鱼'] },
    }));
  });

  it('resets times, cut-in and inherited options when selecting a different target', async () => {
    const user = userEvent.setup();
    const rule = makeRule({ target_key: 'exploration', times: 5, options: { profile: 'scroll' }, cut_in: true });
    const snap = makeSnapshot([makeDevice()]);
    snap.schedules.rules = [rule];
    apiMocks.upsertSchedule.mockResolvedValue(rule);
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '定时' }));
    await user.click(await screen.findByRole('button', { name: `编辑 ${rule.name}` }));
    const form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    expect(form.getByRole('checkbox', { name: /到点时允许插队/ })).toBeChecked();
    await user.click(form.getByRole('button', { name: /要运行的任务/ }));
    await user.click(await screen.findByRole('option', { name: '个人突破' }));
    expect(form.queryByText('带入的任务参数')).not.toBeInTheDocument();
    expect(form.getByRole('textbox', { name: /运行次数/ })).toHaveValue('');
    expect(form.getByRole('checkbox', { name: /到点时允许插队/ })).not.toBeChecked();
    await user.click(form.getByRole('button', { name: '保存' }));
    const [payload] = apiMocks.upsertSchedule.mock.calls[0];
    expect(payload).toMatchObject({ target_key: 'personal', times: null, cut_in: false });
    expect(payload).not.toHaveProperty('options');
  });

  it('shows only interval chips in the week view when there are no dates, with their device names', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice({ name: '模拟器 A' }), makeDevice({ id: 'dev-2', name: '模拟器 B' })]);
    snap.schedules.rules = [makeRule({ device_id: 'dev-2', kind: 'interval', interval_minutes: 45 })];
    await renderSnapshot(snap);
    await user.click(screen.getByRole('button', { name: '定时' }));
    const week = within(await screen.findByTestId('schedule-week'));
    expect(week.getByRole('button', { name: '每 45 分 · 寄养 · 模拟器 B' })).toBeInTheDocument();
    expect(week.queryByText('周一')).not.toBeInTheDocument();
  });

  it('marks queue items added by a cut-in schedule', async () => {
    const snap = makeSnapshot([makeDevice()], {
      'dev-1': [
        makeQueueItem({ id: 'q-foster', task: 'foster', task_name: '寄养', schedule_id: 'rule-gone', cut_in: true }),
        makeQueueItem({ id: 'q-cut-in', schedule_id: 'sched-1' }),
        makeQueueItem({ id: 'q-scheduled', schedule_id: 'sched-ordinary' }),
      ],
    });
    snap.schedules.rules = [makeRule(), makeRule({ id: 'sched-ordinary', cut_in: false })];
    apiMocks.getSnapshot.mockResolvedValue(snap);

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    const row = await screen.findByTestId('queue-item-q-foster');
    expect(within(row).getByText('定时插队')).toBeInTheDocument();
    expect(within(screen.getByTestId('queue-item-q-cut-in')).getByText('定时插队')).toBeInTheDocument();
    expect(within(screen.getByTestId('queue-item-q-scheduled')).getByText('定时加入')).toBeInTheDocument();
  });

  it('toggles the queue loop with the switch as its only indicator', async () => {
    const user = userEvent.setup();
    const device = makeDevice();
    const items = [
      makeQueueItem({ id: 'q-mail' }),
      makeQueueItem({ id: 'q-sched', task: 'signin', task_name: '每日一签', schedule_id: 'sched-1', cut_in: true }),
    ];
    apiMocks.setQueueLoop.mockResolvedValue({ ...device, queue_loop: true });
    await renderSnapshot(makeSnapshot([device], { 'dev-1': items }));

    const queue = within(screen.getByTestId('queue-card'));
    const toggle = queue.getByRole('switch', { name: '循环' });
    await user.click(toggle);
    await waitFor(() => expect(apiMocks.setQueueLoop).toHaveBeenCalledWith('dev-1', true));
    await waitFor(() => expect(toggle).toBeChecked());
    // No repeated "循环中" badges or per-row loop icons: the switch alone shows the state.
    expect(screen.queryByText('循环中')).not.toBeInTheDocument();
    expect(within(screen.getByTestId('queue-item-q-mail')).queryByLabelText('循环')).not.toBeInTheDocument();
    // Scheduled rows say they run once.
    expect(within(screen.getByTestId('queue-item-q-sched')).getByText('定时插队').parentElement)
      .toHaveAttribute('title', expect.stringContaining('只跑一次，不参与循环'));
  });

  it('colors the brand by the selected device state and the connection', async () => {
    const running = makeDevice({ worker: { ...makeDevice().worker, state: 'running' } });
    await renderSnapshot(makeSnapshot([running]));
    const top = within(screen.getByRole('navigation', { name: '设备与运行' }));
    expect(top.getByRole('status', { name: /运行中/ })).toHaveAttribute('data-tone', 'running');
    act(() => { wsHandlers.onStatusChange?.(false); });
    expect(top.getByRole('status', { name: /连接中断/ })).toHaveAttribute('data-tone', 'offline');
  });

  it('explains that an old backend cannot loop the queue', async () => {
    const user = userEvent.setup();
    const { ApiError } = await import('../api/client');
    apiMocks.setQueueLoop.mockRejectedValue(new (ApiError as unknown as new (s: number, m: string) => Error)(405, 'Method Not Allowed'));
    await renderSnapshot(makeSnapshot([makeDevice()], { 'dev-1': [makeQueueItem()] }));
    await user.click(within(screen.getByTestId('queue-card')).getByRole('switch', { name: '循环' }));
    expect(await screen.findByText(/后台还是旧版本，不支持队列循环/)).toBeInTheDocument();
  });

  it('shows the loop switched off after the backend stops it on a failure', async () => {
    const looping = makeDevice({ queue_loop: true });
    const snap = makeSnapshot([looping], { 'dev-1': [makeQueueItem()] });
    await renderSnapshot(snap);
    expect(within(screen.getByTestId('queue-card')).getByRole('switch', { name: '循环' })).toBeChecked();
    act(() => {
      wsHandlers.onEvent?.({ type: 'snapshot', ...makeSnapshot([makeDevice({ queue_loop: false })], { 'dev-1': [makeQueueItem()] }) });
    });
    expect(within(screen.getByTestId('queue-card')).getByRole('switch', { name: '循环' })).not.toBeChecked();
  });

  it('no longer offers the built-in foster auto-renewal on the Schedules page', async () => {
    const user = userEvent.setup();
    await renderSnapshot(makeSnapshot([makeDevice()]));
    await user.click(screen.getByRole('button', { name: '定时' }));
    await screen.findByTestId('schedules-view');
    expect(screen.queryByText('寄养到期自动续签')).not.toBeInTheDocument();
    expect(screen.queryByRole('switch', { name: '开启寄养自动续签' })).not.toBeInTheDocument();
  });

  it('keeps 读取队伍预设 out of the add-task list and the queue', async () => {
    const user = userEvent.setup();
    const reading = makeQueueItem({ id: 'q-roster', task: 'roster_catalog', task_name: '读取队伍预设' });
    await renderSnapshot(makeSnapshot([makeDevice()], { 'dev-1': [reading, makeQueueItem()] }));
    const queue = within(screen.getByTestId('queue-card'));
    expect(queue.queryByText('读取队伍预设')).not.toBeInTheDocument();
    expect(queue.getByText('一键领取邮箱奖励')).toBeInTheDocument();
    await user.click(screen.getByTestId('open-all-tasks'));
    const modal = within(await screen.findByTestId('all-tasks-modal'));
    expect(modal.queryByRole('button', { name: '添加 读取队伍预设' })).not.toBeInTheDocument();
    expect(modal.getByRole('button', { name: '添加 一键领取邮箱奖励' })).toBeInTheDocument();
  });

  it('saves battle defaults for the selected device and shows the new value in the queue form', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.tasks = snap.tasks.map((task) => task.key === 'exploration' ? {
      ...task,
      times_label: '目标通关章数',
      challenge_options: {
        chapter: { label: '探索章节', values: [27, 28], value_labels: { '27': '第27章', '28': '第28章' } },
        start_wait_seconds: { label: '入战等待时限', values: [0, 15], value_labels: { '0': '沿用任务等待时限', '15': '入战等待 15 秒' } },
      },
    } : task);
    const config: ConfigView = {
      path: 'config.toml', exists: true, raw_toml: '', validation_error: '', has_backup: false,
      settings: { exploration: { times: 3, chapter: 27, start_wait_seconds: 0, fodder: 'off' } },
    };
    apiMocks.getConfig.mockResolvedValueOnce(config);
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '任务配置' }));
    const form = within(await settings.findByRole('form', { name: '任务配置' }));
    expect(form.getByRole('region', { name: '寄养与结界' })).toBeInTheDocument();
    expect(form.getByRole('region', { name: '守卫与恢复' })).toBeInTheDocument();
    const battle = within(form.getByRole('region', { name: '战斗默认选项' }));
    const times = battle.getByRole('textbox', { name: '默认目标通关章数' });
    expect(times).toHaveValue('3');
    const chapter = battle.getByRole('combobox', { name: '探索章节' });
    expect(chapter).toHaveTextContent('第27章');
    await user.click(chapter);
    expect(screen.queryByRole('option', { name: /按设备配置/ })).not.toBeInTheDocument();
    await user.click(await screen.findByRole('option', { name: '第28章' }));

    fireEvent.change(times, { target: { value: '0' } });
    const save = settings.getByRole('button', { name: '保存偏好' });
    expect(save).toHaveAttribute('aria-disabled', 'true');
    fireEvent.change(times, { target: { value: '8' } });
    const patch = { exploration: { times: 8, chapter: 28 } };
    apiMocks.getConfig.mockResolvedValueOnce({
      ...config,
      settings: { exploration: { ...config.settings.exploration, ...patch.exploration } },
    });
    apiMocks.getTaskDefaults.mockResolvedValue({ defaults: { exploration: { chapter: 28, start_wait_seconds: 0 } } });
    await user.click(times);
    await user.keyboard('{Enter}');
    expect(apiMocks.saveConfig).toHaveBeenCalledExactlyOnceWith({ device_id: 'dev-1', patch, confirmed: false });
    expect(await settings.findByRole('textbox', { name: '默认目标通关章数' })).toHaveValue('8');

    await user.click(screen.getByRole('button', { name: '挂机' }));
    await user.click(await screen.findByTestId('open-all-tasks'));
    await user.click(within(await screen.findByTestId('all-tasks-modal')).getByRole('button', { name: '添加 探索' }));
    const modal = within(await screen.findByTestId('task-customize-modal'));
    await waitFor(() => expect(modal.getByRole('combobox', { name: '探索章节' })).toHaveTextContent('按设备配置 · 第28章'));
  });

  it('edits mode-dependent battle defaults with a valid device patch', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.tasks.push({
      key: 'qiling', name: '契灵', scene: '探索', start_hint: '探索', enabled_by_default: true, takes_times: true, category: 'battle',
      device_options: {
        mode: { label: '契灵参与方式', values: ['single', 'member'], value_labels: { single: '单人', member: '组队队员' } },
        target_policy: {
          label: '目标处理方式', values: ['search', 'existing_only'],
          value_labels: { search: '未出现时探查', existing_only: '仅结契已有目标' },
          visible_when: { field: 'mode', equals: 'single' },
        },
        teammate_wait_seconds: {
          label: '等候队友或邀请', values: [15, 30], value_labels: { '15': '15 秒', '30': '30 秒' },
          visible_when: { field: 'mode', equals: 'member' },
        },
        search_attack_limit: {
          label: '探查上限', kind: 'number', min_value: 0, max_value: 20, unit: '场',
          visible_when: { all_of: [{ field: 'mode', equals: 'single' }, { field: 'target_policy', equals: 'search' }] },
        },
      },
    });
    apiMocks.getConfig.mockResolvedValueOnce({
      path: 'config.toml', exists: true, raw_toml: '', validation_error: '', has_backup: false,
      settings: { qiling: { times: 4, mode: 'single', target_policy: 'existing_only', teammate_wait_seconds: 15, search_attack_limit: 5 } },
    });
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '任务配置' }));
    const battle = within(await settings.findByRole('region', { name: '战斗默认选项' }));
    const mode = battle.getByRole('combobox', { name: '契灵参与方式' });
    const policy = battle.getByRole('combobox', { name: '目标处理方式' });
    expect(policy).toHaveTextContent('仅结契已有目标');
    await user.click(policy);
    await user.click(await screen.findByRole('option', { name: '未出现时探查' }));
    fireEvent.change(battle.getByRole('textbox', { name: '探查上限' }), { target: { value: '21' } });
    expect(settings.getByRole('button', { name: '保存偏好' })).toHaveAttribute('aria-disabled', 'true');
    await user.click(mode);
    await user.click(await screen.findByRole('option', { name: '组队队员' }));
    expect(battle.queryByRole('combobox', { name: '目标处理方式' })).not.toBeInTheDocument();
    await user.click(battle.getByRole('combobox', { name: '等候队友或邀请' }));
    await user.click(await screen.findByRole('option', { name: '30 秒' }));
    await user.click(settings.getByRole('button', { name: '保存偏好' }));
    expect(apiMocks.saveConfig).toHaveBeenCalledExactlyOnceWith({
      device_id: 'dev-1', patch: { qiling: { mode: 'member', target_policy: 'search', teammate_wait_seconds: 30 } }, confirmed: false,
    });
  });

  it('shows failed roster references with their source and keeps alerts scoped to the selected device', async () => {
    const user = userEvent.setup();
    apiMocks.getRosterAudit.mockImplementation(async (id) => id === 'dev-1' ? {
      errors: 1, warnings: 0, rows: [{ task: 'personal', origin: 'plan', source: '刷材料', reference: '日常/主队',
        level: 'error', issues: [{ code: 'missing_souls', level: 'error', message: '游戏预设显示「御魂不全」' }] }],
    } : { errors: 0, warnings: 0, rows: [] });
    await renderSnapshot(makeSnapshot([makeDevice(), makeDevice({ id: 'dev-2', name: '备用模拟器' })]));
    await chooseDevice(user, /^MuMu 模拟器/);
    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '队伍预设' }));
    const audit = within(await settings.findByRole('region', { name: '战前阵容体检' }));
    expect(audit.getByText('阵容体检发现 1 条异常引用')).toBeInTheDocument();
    expect(audit.queryByText(/御魂不全/)).not.toBeInTheDocument();
    await user.click(audit.getByRole('button', { name: '查看详情' }));
    expect(audit.getByText(/御魂不全/)).toBeInTheDocument();
    expect(audit.getByText(/方案 · 刷材料/)).toBeInTheDocument();
    await chooseDevice(user, /^备用模拟器/);
    await waitFor(() => expect(settings.queryByRole('region', { name: '战前阵容体检' })).not.toBeInTheDocument());
  });

  it('saves a task default from the device roster after configuration confirmation', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.tasks = snap.tasks.map((task) => task.key === 'exploration' || task.key === 'personal'
      ? { ...task, supports_team_preset: true } : task);
    apiMocks.getRosterPresets.mockResolvedValue({
      updated_at: '2026-11-24T12:00:00+07:00', groups: [{ name: '日常', teams: ['突破队'] }],
    });
    apiMocks.saveConfig.mockResolvedValueOnce({
      saved: false, requires_confirmation: true, path: 'config.toml', backup_path: '',
      warnings: [{ key: 'personal.preset_enabled', label: '启用队伍预设', reason: '需确认', old_value: false, new_value: true }],
    });
    await renderSnapshot(snap);
    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '任务配置' }));
    expect(settings.queryByRole('button', { name: '同步游戏队伍预设' })).not.toBeInTheDocument();
    await user.click(await settings.findByRole('checkbox', { name: '被顶号时自动确认重连' }));

    await user.click(settings.getByRole('button', { name: '队伍预设' }));
    expect(settings.getByRole('heading', { name: '队伍预设' })).toBeInTheDocument();
    expect(await settings.findByText(/MuMu 模拟器 · 1 个分组 · 1 支队伍/)).toBeInTheDocument();
    expect(settings.queryByText('一键领取邮箱奖励')).not.toBeInTheDocument();
    const personalRow = within(settings.getByTestId('team-preset-row-personal'));
    await user.click(personalRow.getByRole('button', { name: /个人突破/ }));
    const preset = personalRow.getByRole('button', { name: /^默认阵容 / });
    expect(preset).toHaveTextContent('沿用当前阵容');
    await user.click(preset);
    await user.click(await screen.findByRole('option', { name: '日常 / 突破队' }));
    expect(personalRow.getByText('已修改')).toBeInTheDocument();
    await user.click(settings.getByRole('button', { name: '保存队伍预设' }));

    const patch = { personal: { preset_enabled: true, preset: '日常/突破队' } };
    expect(apiMocks.saveConfig).toHaveBeenCalledExactlyOnceWith({ device_id: 'dev-1', patch, confirmed: false });
    apiMocks.getConfig.mockResolvedValueOnce({
      path: 'config.toml', exists: true, raw_toml: '', settings: patch, validation_error: '', has_backup: false,
    });
    await user.click(await screen.findByRole('button', { name: '确认保存' }));
    expect(apiMocks.saveConfig).toHaveBeenLastCalledWith({ device_id: 'dev-1', patch, confirmed: true });
    expect(await settings.findByRole('button', { name: /^默认阵容 日常 \/ 突破队/ })).toBeInTheDocument();
    expect(settings.getByText('已配置 1 / 2')).toBeInTheDocument();
    expect(settings.queryByRole('button', { name: '保存队伍预设' })).not.toBeInTheDocument();
    await user.click(settings.getByRole('button', { name: '任务配置' }));
    expect(await settings.findByRole('checkbox', { name: '被顶号时自动确认重连' })).toBeChecked();
    expect(settings.getByRole('button', { name: '保存偏好' })).toBeInTheDocument();
  });

  it('filters team presets, toggles the synced roster directory, and restores a task to default lineup', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.tasks = snap.tasks.map((task) => task.key === 'exploration' || task.key === 'personal'
      ? { ...task, supports_team_preset: true } : task);
    apiMocks.getConfig.mockResolvedValue({
      path: 'config.toml', exists: true, raw_toml: '', validation_error: '', has_backup: false,
      settings: { personal: { preset_enabled: true, preset: '日常/突破队' } },
    });
    apiMocks.getRosterPresets.mockResolvedValue({
      updated_at: '2026-11-24T12:00:00+07:00',
      groups: [
        { name: '日常', teams: ['突破队', '魂土队'] },
        { name: '活动', teams: ['爬塔队'] },
      ],
    });
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '队伍预设' }));
    expect(await settings.findByText('已配置 1 / 2')).toBeInTheDocument();

    // Toggle synced roster directory preview.
    await user.click(settings.getByRole('button', { name: '查看队伍目录' }));
    const dir = within(settings.getByRole('region', { name: '已同步队伍目录' }));
    expect(dir.getByText('魂土队')).toBeInTheDocument();
    expect(dir.getByText('爬塔队')).toBeInTheDocument();
    await user.click(settings.getByRole('button', { name: '收起队伍目录' }));
    expect(settings.queryByRole('region', { name: '已同步队伍目录' })).not.toBeInTheDocument();

    // Filter to configured-only tasks.
    await user.click(settings.getByRole('button', { name: '已配置 1' }));
    expect(settings.getByTestId('team-preset-row-personal')).toBeInTheDocument();
    expect(settings.queryByTestId('team-preset-row-exploration')).not.toBeInTheDocument();

    // Expand configured row and restore to default lineup.
    const personalRow = within(settings.getByTestId('team-preset-row-personal'));
    await user.click(personalRow.getByRole('button', { name: /个人突破/ }));
    await user.click(personalRow.getByRole('button', { name: '恢复沿用当前阵容' }));
    expect(settings.getByText('已修改 1 项队伍预设，保存后生效')).toBeInTheDocument();
    await user.click(settings.getByRole('button', { name: '保存队伍预设' }));
    expect(apiMocks.saveConfig).toHaveBeenCalledExactlyOnceWith({
      device_id: 'dev-1', patch: { personal: { preset_enabled: false } }, confirmed: false,
    });
  });

  it('switches battle defaults via chips, resets per-task edits, and adds barrier cards via quick chips', async () => {
    const user = userEvent.setup();
    const snap = makeSnapshot([makeDevice()]);
    snap.tasks.push(
      { key: 'barrier_card', supports_cut_in: true, default_cut_in: true, name: '自动放结界卡', scene: '阴阳寮', start_hint: '庭院', enabled_by_default: true, takes_times: false, category: 'routine', card_types: ['太鼓', '斗鱼', '太阴符咒'] },
      { key: 'duel', name: '斗技', scene: '町中', start_hint: '町中', enabled_by_default: true, takes_times: true, category: 'activity' },
    );
    apiMocks.getConfig.mockResolvedValue({
      path: 'config.toml', exists: true, raw_toml: '', validation_error: '', has_backup: false,
      settings: {
        exploration: { times: 3 },
        personal: { times: 5 },
        duel: { times: 2 },
        barrier_card: { card_types: ['太鼓'] },
      },
    });
    await renderSnapshot(snap);

    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '任务配置' }));
    const battle = within(await settings.findByRole('region', { name: '战斗默认选项' }));

    // Edit exploration times then switch to personal and back, and reset exploration individually.
    const exploreTimes = battle.getByRole('textbox', { name: '默认运行次数' });
    fireEvent.change(exploreTimes, { target: { value: '9' } });
    expect(battle.getByText('已修改')).toBeInTheDocument();
    await user.click(battle.getByRole('button', { name: /个人突破/ }));
    expect(battle.getByRole('textbox', { name: '默认运行次数' })).toHaveValue('5');
    await user.click(battle.getByRole('button', { name: /玩法与活动/ }));
    expect(battle.getByRole('textbox', { name: '默认运行次数' })).toHaveValue('2');
    await user.click(battle.getByRole('button', { name: /副本与突破/ }));
    await user.click(battle.getByRole('button', { name: '撤销此项' }));
    expect(battle.getByRole('textbox', { name: '默认运行次数' })).toHaveValue('3');

    // Add a barrier card via desktop quick chip button and save.
    const barrier = within(settings.getByRole('region', { name: '寄养与结界' }));
    await user.click(barrier.getByRole('button', { name: '添加 斗鱼' }));
    await user.click(settings.getByRole('button', { name: '保存偏好' }));
    expect(apiMocks.saveConfig).toHaveBeenCalledExactlyOnceWith({
      device_id: 'dev-1', patch: { barrier_card: { card_types: ['太鼓', '斗鱼'] } }, confirmed: false,
    });
  });

  it('queues roster sync for the selected device and refreshes its directory when it finishes', async () => {
    const user = userEvent.setup();
    const item = makeQueueItem({ id: 'q-roster', task: 'roster_catalog', task_name: '读取队伍预设' });
    apiMocks.enqueue.mockResolvedValue({ item });
    const device = makeDevice();
    apiMocks.controlDevice.mockResolvedValue({ ...device.worker, state: 'running' });
    await renderSnapshot(makeSnapshot([makeDevice({ id: 'dev-2', name: '备用模拟器' }), device]));
    await chooseDevice(user, /^MuMu 模拟器/);
    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '队伍预设' }));
    expect(await settings.findByText(/尚未同步游戏队伍预设/)).toBeInTheDocument();
    await user.click(settings.getByRole('button', { name: '同步游戏队伍预设' }));
    expect(apiMocks.enqueue).toHaveBeenCalledExactlyOnceWith('dev-1', { task: 'roster_catalog', times: null, options: undefined });
    expect(apiMocks.controlDevice).toHaveBeenCalledWith('dev-1', 'start');

    apiMocks.getRosterPresets.mockResolvedValue({
      updated_at: '2026-11-24T12:00:00+07:00', groups: [{ name: '日常', teams: ['觉醒队', '御魂队'] }],
    });
    act(() => {
      wsHandlers.onEvent?.({ type: 'task_finished', device_id: 'dev-1', device_name: device.name, item: { ...item, status: 'done' } });
    });
    expect(await settings.findByText(/1 个分组 · 2 支队伍/)).toBeInTheDocument();
  });

  it('hides admin-only sections in Settings for remote phone clients', async () => {
    const user = userEvent.setup();
    apiMocks.getAuthStatus.mockResolvedValue({ lan: true, remote: true, paired: true, can_admin: false });
    const snap = makeSnapshot([]);
    apiMocks.getSnapshot.mockResolvedValue(snap);

    render(<App />);
    await waitFor(() => expect(wsHandlers.onEvent).not.toBeNull());
    emitSnapshot(snap);

    await user.click(await screen.findByRole('button', { name: '设置' }));
    const settings = await screen.findByTestId('settings-view');

    expect(within(settings).getByText('当前为手机遥控模式')).toBeInTheDocument();
    const nav = within(settings).getByRole('navigation', { name: '设置分组' });
    expect(within(nav).queryByRole('button', { name: '消息推送' })).not.toBeInTheDocument();
    expect(within(nav).queryByRole('button', { name: '手机遥控' })).not.toBeInTheDocument();
    expect(apiMocks.getNotificationSettings).not.toHaveBeenCalled();
    expect(apiMocks.getLanInfo).not.toHaveBeenCalled();
    await user.click(within(nav).getByRole('button', { name: '任务配置' }));
    expect(await within(settings).findByRole('checkbox', { name: '断线后自动重新登录' })).toHaveAttribute('aria-disabled', 'true');
    await user.click(within(nav).getByRole('button', { name: '存储与反馈' }));
    expect(within(settings).getByText('连接模拟器后可提交问题反馈。')).toBeInTheDocument();
    expect(within(settings).queryByRole('button', { name: '一键清理缓存' })).not.toBeInTheDocument();
  });

  it('keeps settings navigation visible when data fails and offers retry in the same group', async () => {
    const user = userEvent.setup();
    apiMocks.getNotificationSettings.mockRejectedValueOnce(new Error('推送暂不可用'));
    await renderSnapshot(makeSnapshot([makeDevice()]));
    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    const nav = within(settings.getByRole('navigation', { name: '设置分组' }));
    expect(nav.getByRole('button', { name: '手机遥控' })).toBeInTheDocument();
    await user.click(nav.getByRole('button', { name: '消息推送' }));
    expect(await settings.findByRole('alert')).toHaveTextContent('推送暂不可用');
    await user.click(settings.getByRole('button', { name: '重试' }));
    expect(await settings.findByRole('checkbox', { name: '开启微信通知' })).toBeInTheDocument();
    expect(nav.getByRole('button', { name: '消息推送' })).toHaveAttribute('aria-current', 'page');
  });

  it('cancels a stale settings read and saves only the active device draft after its config loads', async () => {
    const user = userEvent.setup();
    const first = deferred<ConfigView>();
    const second = deferred<ConfigView>();
    apiMocks.getConfig.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    const config = (path: string, auto_login: boolean): ConfigView => ({
      path, exists: true, raw_toml: '', settings: { guards: { auto_login } }, validation_error: '', has_backup: false,
    });
    await renderSnapshot(makeSnapshot([makeDevice({ name: '模拟器 A' }), makeDevice({ id: 'dev-2', name: '模拟器 B', config_file: 'b.toml' })]));
    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '任务配置' }));
    const firstSignal: AbortSignal = apiMocks.getConfig.mock.calls[0][1];

    await chooseDevice(user, /^模拟器 B/);
    expect(firstSignal.aborted).toBe(true);
    expect(settings.getByText('正在读取任务配置…')).toBeInTheDocument();
    expect(settings.queryByRole('button', { name: '保存偏好' })).not.toBeInTheDocument();

    await act(async () => { second.resolve(config('b.toml', false)); });
    const guard = settings.getByRole('checkbox', { name: '断线后自动重新登录' });
    expect(guard).not.toBeChecked();
    await user.click(guard);
    await act(async () => { first.resolve(config('a.toml', true)); });
    expect(guard).toBeChecked();
    await user.click(settings.getByRole('button', { name: '保存偏好' }));
    expect(apiMocks.saveConfig.mock.calls).toEqual([
      [{ device_id: 'dev-2', patch: { guards: { auto_login: true } }, confirmed: false }],
    ]);
  });

  it('clears safety confirmation when the selected device changes', async () => {
    const user = userEvent.setup();
    apiMocks.saveConfig.mockResolvedValueOnce({
      saved: false, requires_confirmation: true, path: 'config.toml', backup_path: '',
      warnings: [{ key: 'guards.auto_confirm_kicked', label: '自动确认重连', reason: '需确认', old_value: false, new_value: true }],
    });
    await renderSnapshot(makeSnapshot([makeDevice({ name: '模拟器 A' }), makeDevice({ id: 'dev-2', name: '模拟器 B' })]));
    await user.click(screen.getByRole('button', { name: '设置' }));
    const settings = within(await screen.findByTestId('settings-view'));
    await user.click(settings.getByRole('button', { name: '任务配置' }));
    await user.click(await settings.findByRole('checkbox', { name: '被顶号时自动确认重连' }));
    await user.click(settings.getByRole('button', { name: '保存偏好' }));
    expect(await screen.findByRole('button', { name: '确认保存' })).toBeInTheDocument();

    await chooseDevice(null, /^模拟器 B/);
    await user.click(await screen.findByRole('button', { name: '放弃并离开' }));
    expect(await settings.findByRole('checkbox', { name: '被顶号时自动确认重连' })).not.toBeChecked();
    expect(screen.queryByRole('button', { name: '确认保存' })).not.toBeInTheDocument();
    expect(settings.queryByRole('button', { name: '保存偏好' })).not.toBeInTheDocument();
  });

  it('shows PairingGate when remote client is not paired', async () => {
    apiMocks.getAuthStatus.mockResolvedValue({ lan: true, remote: true, paired: false, can_admin: false });
    render(<App />);
    expect(await screen.findByTestId('pairing-gate')).toBeInTheDocument();
  });

  it('exposes the brand connection, collapses navigation and persists the theme', async () => {
    const user = userEvent.setup();
    await renderSnapshot(makeSnapshot([makeDevice()]));

    const top = within(screen.getByRole('navigation', { name: '设备与运行' }));
    expect(top.getByText('MaaPlus')).toBeInTheDocument();
    const brand = top.getByRole('status', { name: '控制台状态：MuMu 模拟器 · 空闲' });
    expect(brand).toHaveTextContent('MaaPlus');
    expect(brand).toHaveAttribute('data-tone', 'idle');
    expect(screen.getByRole('combobox', { name: '切换模拟器' })).not.toHaveTextContent('空闲');
    expect(screen.queryByRole('heading', { level: 1 })).not.toBeInTheDocument();

    expect(top.queryByRole('button', { name: '收起侧栏' })).not.toBeInTheDocument();
    const collapse = screen.getByRole('button', { name: '收起侧栏' });
    expect(collapse).toHaveAttribute('aria-expanded', 'true');
    await user.click(collapse);
    expect(screen.getByRole('button', { name: '展开侧栏' })).toHaveAttribute('aria-expanded', 'false');
    expect(screen.getByRole('button', { name: '挂机' })).toHaveAttribute('aria-current', 'page');

    await user.click(top.getByRole('button', { name: '切换深色外观' }));
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(window.localStorage.getItem('yys.console.theme.v1')).toBe('dark');
  });
});
