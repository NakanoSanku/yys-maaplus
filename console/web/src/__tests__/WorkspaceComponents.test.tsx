import { act, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { LayerProvider } from '@astryxdesign/core/Layer';
import { Theme } from '@astryxdesign/core/theme';
import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { themes } from '../../astryx-themes.js';
import type { BackupImportResult, Device, LogEntry, QueueItem, QueuePreset, ScheduleRule, SchedulesState, TaskCatalogEntry, WorkerState } from '../api/types';
import { consoleApi } from '../api/client';
import { LogPanel } from '../components/LogPanel';
import { RunControls, type RunControlsProps } from '../components/RunControls';
import { ScreenPreviewCard } from '../components/ScreenPreviewCard';
import { StatusBar } from '../components/StatusBar';
import { SchedulesView, type ScheduleIntent } from '../views/SchedulesView';
import { SettingsView } from '../views/SettingsView';
import TaskPlansView from '../views/TaskPlansView';

vi.mock('../api/client', () => ({
  requestJson: vi.fn(async (url: string) => {
    if (url.startsWith('/api/stats/anomalies')) return {classifications: {}, ineffective_clicks: [], unrecognized_scenes: {}};
    throw new Error('未配置的工作台测试接口 '+url);
  }),
  consoleApi: {
    exportBackup: vi.fn(),
    importBackup: vi.fn(),
    logsDownloadUrl: () => '/mock-logs',
    screenshotUrl: (deviceId: string, version: string) => `/mock-screenshots/${deviceId}/${version}`,
    listFailureImages: async () => ({ images: [{ index: 0, roles: [] }, { index: 1, roles: [] }] }),
    failureImageUrl: () => '/mock-frame',
    upsertSchedule: vi.fn(async (rule: Record<string, unknown>) => ({ ...rule, id: rule.id ?? 'sched-new' })),
    clearMissedSchedules: vi.fn(async () => ({})),
    getConfig: vi.fn(async () => ({
      path: 'config.toml',
      exists: true,
      raw_toml: '',
      settings: { guards: { auto_login: false, auto_confirm_kicked: false } },
      validation_error: '',
      has_backup: false,
    })),
    saveConfig: vi.fn(async () => ({ saved: true, requires_confirmation: false, path: 'config.toml', backup_path: '', warnings: [] })),
    getNotificationSettings: vi.fn(async () => ({
      enabled: false,
      provider: 'wxpusher',
      on_success: true,
      on_failure: true,
      task_keys: null,
      uid: 'UID_123',
      has_token: true,
    })),
    saveNotificationSettings: vi.fn(async (payload: Record<string, unknown>) => ({
      enabled: Boolean(payload.enabled),
      provider: (payload.provider as 'wxpusher' | 'pushplus') ?? 'wxpusher',
      on_success: Boolean(payload.on_success),
      on_failure: Boolean(payload.on_failure),
      task_keys: null,
      uid: String(payload.uid ?? ''),
      has_token: true,
    })),
    testNotification: vi.fn(async () => ({ ok: true })),
    getLanInfo: vi.fn(async () => ({ lan: false, urls: [], session_count: 0 })),
    revokeAllSessions: vi.fn(async () => ({ lan: true, urls: ['http://192.168.1.5:8765/?pair=newtok'], session_count: 0 })),
    getMaintenance: vi.fn(async () => ({
      enabled: true,
      policy: { images_days: 7, run_days: 14, runs_max_bytes: 512 * 1024 * 1024, native_keep: 5, native_days: 7, protect_hours: 24 },
      defaults: { images_days: 7, run_days: 14, runs_max_bytes: 512 * 1024 * 1024, native_keep: 5, native_days: 7, protect_hours: 24 },
      last_result: null,
      running: false,
      usage: { runs: 1024 * 1024, native: 2 * 1024 * 1024, captures: 0 },
    })),
    saveMaintenance: vi.fn(async (payload: Record<string, unknown>) => ({
      enabled: Boolean(payload.enabled),
      policy: payload.policy,
      defaults: payload.policy,
      last_result: null,
      running: false,
      usage: { runs: 1024 * 1024, native: 2 * 1024 * 1024, captures: 0 },
    })),
    runMaintenance: vi.fn(async () => ({
      dry_run: false,
      freed_bytes: 1024 * 1024,
      images_removed: 2,
      runs_removed: 1,
      logs_removed: 0,
      runs_bytes_after: 0,
      finished_at: '',
      errors: [],
    })),
    updateDevice: vi.fn(async () => ({})),
    deleteDevice: vi.fn(async () => ({ ok: true })),
    discoverDevices: vi.fn(async () => ({ devices: [] })),
    addDevice: vi.fn(async () => ({})),
  },
}));

function Providers({ children }: { children: ReactNode }) {
  return <Theme theme={themes.neutral} mode="light"><LayerProvider>{children}</LayerProvider></Theme>;
}

function queueItem(status: QueueItem['status']): QueueItem {
  return {
    id: 'item', task: 'exploration', task_name: '探索', status, times: 5, completed: 0,
    options: {}, result: null, error: '', report_path: '', schedule_id: '',
    created_at: '', started_at: '', finished_at: '',
  };
}

function device(state: WorkerState = 'idle', currentItem: QueueItem | null = null): Device {
  return {
    id: 'device-a', name: '模拟器 A', serial: 'test-device', enabled: true, safe_mode: false,
    adb_path: '', config_file: 'config.toml', identity: '', queue_length: 0, pending_count: 0,
    next_schedule_at: '', last_error: '',
    worker: { device_id: 'device-a', state, last_error: '', current_item: currentItem, has_screenshot: false, last_screenshot_at: '' },
  };
}

function loadScreenshot(image: HTMLImageElement, width: number, height: number) {
  Object.defineProperties(image, { naturalWidth: { value: width }, naturalHeight: { value: height } });
  fireEvent.load(image);
}

it('sizes the preview to the visible frame until a new screenshot loads', () => {
  const selected = device();
  const props = { device: selected, isCapturing: false, isPhone: false, onScreenAction: vi.fn() };
  const { rerender } = render(<ScreenPreviewCard {...props} />, { wrapper: Providers });
  const stage = screen.getByRole('button', { name: '点击刷新游戏画面' }).closest('.yys-screen-stage')!;
  const ratio = () => stage.closest<HTMLElement>('.yys-screen-media')?.style.getPropertyValue('--yys-screen-ratio');
  const firstVersion = '2026-11-24T08:00:00Z';
  const secondVersion = '2026-11-24T08:00:05Z';

  expect(ratio()).toBe(String(16 / 9));
  rerender(<ScreenPreviewCard {...props} screenshotVersion={firstVersion} />);
  const first = screen.getByAltText('模拟器 A 游戏画面');
  loadScreenshot(first as HTMLImageElement, 1024, 768);
  expect(ratio()).toBe(String(4 / 3));

  rerender(<ScreenPreviewCard {...props} screenshotVersion={secondVersion} />);
  expect(screen.getByAltText('模拟器 A 游戏画面')).toBe(first);
  expect(ratio()).toBe(String(4 / 3));
  const next = stage.querySelector<HTMLImageElement>('img[hidden]')!;
  loadScreenshot(next, 1920, 1080);
  expect(screen.getByAltText('模拟器 A 游戏画面')).toBe(next);
  expect(ratio()).toBe(String(16 / 9));
});

describe('manual screen input', () => {
  function preview(state: WorkerState = 'idle', onScreenAction = vi.fn()) {
    render(<ScreenPreviewCard
      device={device(state)}
      isCapturing={false}
      isPhone
      onScreenAction={onScreenAction}
      screenshotVersion="2026-11-24T08:00:00Z"
    />, { wrapper: Providers });
    const image = screen.getByAltText('模拟器 A 游戏画面') as HTMLImageElement;
    const rect = new DOMRect(0, 0, 640, 480);
    vi.spyOn(image, 'getBoundingClientRect').mockReturnValue(rect);
    loadScreenshot(image, 1280, 720);
    return {
      stage: image.parentElement!,
      toggle: screen.getByRole('switch', { name: '手动操作' }),
      onScreenAction,
    };
  }

  function pointer(stage: HTMLElement, type: string, x: number, y: number, pointerType = 'mouse') {
    const event = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y });
    Object.defineProperties(event, {
      isPrimary: { value: true },
      pointerId: { value: 1 },
      pointerType: { value: pointerType },
    });
    fireEvent(stage, event);
  }

  function tap(stage: HTMLElement, x: number, y: number) {
    pointer(stage, 'pointerdown', x, y);
    pointer(stage, 'pointerup', x, y);
  }

  it('leaves manual input off by default and still refreshes from the preview', () => {
    const { stage, toggle, onScreenAction } = preview();
    expect(toggle).not.toBeChecked();
    tap(stage, 320, 240);
    expect(onScreenAction).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: '点击刷新游戏画面' }));
    expect(onScreenAction).toHaveBeenCalledExactlyOnceWith('device-a');
  });

  it('disables the switch and explains that a running task must be paused', () => {
    const { stage, toggle, onScreenAction } = preview('running');
    expect(toggle).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByText('先暂停任务')).toBeVisible();
    fireEvent.click(toggle);
    tap(stage, 320, 240);
    expect(toggle).not.toBeChecked();
    expect(onScreenAction).not.toHaveBeenCalled();
  });

  it('sends a tap, blocks a second gesture until it settles, and displays the rejection', async () => {
    let rejectInput!: (error: Error) => void;
    const action = vi.fn(() => new Promise<void>((_, reject) => { rejectInput = reject; }));
    const { stage, toggle } = preview('idle', action);
    fireEvent.click(toggle);
    tap(stage, 320, 20);
    expect(action).not.toHaveBeenCalled();
    tap(stage, 320, 240);
    expect(action).toHaveBeenCalledExactlyOnceWith('device-a', { type: 'tap', x: 640, y: 360 });
    expect(stage.querySelector('.yys-screen-marker')).toBeInTheDocument();
    tap(stage, 400, 250);
    expect(action).toHaveBeenCalledTimes(1);
    rejectInput(new Error('任务运行中，先暂停再手动操作'));
    expect(await screen.findByRole('alert')).toHaveTextContent('任务运行中，先暂停再手动操作');
  });

  it('samples a touch drag into a swipe', async () => {
    const { stage, toggle, onScreenAction } = preview('paused');
    fireEvent.click(toggle);
    pointer(stage, 'pointerdown', 20, 100, 'touch');
    pointer(stage, 'pointermove', 40, 130, 'touch');
    await act(async () => pointer(stage, 'pointerup', 100, 140, 'touch'));
    expect(onScreenAction).toHaveBeenCalledExactlyOnceWith('device-a', {
      type: 'swipe', points: [[40, 80], [80, 140], [200, 160]], duration_ms: 100,
    });
  });
});

type Control = keyof Pick<RunControlsProps, 'onStart' | 'onContinueManual' | 'onDismissManual' | 'onPause' | 'onResume' | 'onSkip' | 'onStop'>;
type ControlCase = {
  name: string;
  state: WorkerState;
  pending?: boolean;
  item?: QueueItem['status'];
  disabled?: boolean;
  busy?: boolean;
  manual?: boolean;
  buttons: [label: string, action?: Control][];
};

describe('RunControls', () => {
  const cases: ControlCase[] = [
    { name: 'idle with an empty queue', state: 'idle', buttons: [] },
    { name: 'idle with pending work', state: 'idle', pending: true, buttons: [['开始运行', 'onStart']] },
    { name: 'disabled device', state: 'idle', pending: true, disabled: true, buttons: [['开始运行']] },
    { name: 'starting', state: 'starting', pending: true, buttons: [['启动中…'], ['跳过'], ['停止', 'onStop']] },
    { name: 'running', state: 'running', item: 'running', buttons: [['暂停', 'onPause'], ['跳过', 'onSkip'], ['停止', 'onStop']] },
    { name: 'between running items', state: 'running', pending: true, item: 'done', buttons: [['暂停', 'onPause'], ['跳过'], ['停止', 'onStop']] },
    { name: 'pausing', state: 'pausing', buttons: [['继续', 'onResume'], ['跳过'], ['停止', 'onStop']] },
    { name: 'paused', state: 'paused', item: 'paused', buttons: [['继续', 'onResume'], ['跳过', 'onSkip'], ['停止', 'onStop']] },
    { name: 'paused without a current item', state: 'paused', pending: true, buttons: [['继续', 'onResume'], ['跳过'], ['停止', 'onStop']] },
    { name: 'stopping', state: 'stopping', buttons: [['停止中…']] },
    { name: 'error with pending work', state: 'error', pending: true, buttons: [['开始运行', 'onStart']] },
    { name: 'error with no pending work', state: 'error', buttons: [] },
    { name: 'manual hold', state: 'idle', manual: true, buttons: [['处理好了，继续', 'onContinueManual'], ['放弃挂起', 'onDismissManual']] },
    { name: 'manual hold on a disabled device', state: 'idle', manual: true, disabled: true, buttons: [['处理好了，继续'], ['放弃挂起', 'onDismissManual']] },
    { name: 'busy with a control request', state: 'running', item: 'running', busy: true, buttons: [['暂停'], ['跳过'], ['停止']] },
  ];

  it.each(cases)('shows and dispatches the available controls for $name', ({ state, pending, item, disabled, busy, manual, buttons }) => {
    const selected = device(state, item ? queueItem(item) : null);
    if (disabled) selected.enabled = false;
    if (manual) selected.manual_hold = { run_id: 'manual-run', task_name: '花合战', reason: '需要选择' };
    const callbacks = {
      onStart: vi.fn(), onContinueManual: vi.fn(), onDismissManual: vi.fn(), onPause: vi.fn(),
      onResume: vi.fn(), onSkip: vi.fn(), onStop: vi.fn(),
    };
    render(
      <RunControls device={selected} queue={pending ? [queueItem('pending')] : []} busy={Boolean(busy)} {...callbacks} />,
      { wrapper: Providers },
    );
    const controls = within(screen.getByTestId('run-controls'));
    expect(controls.queryAllByRole('button')).toHaveLength(buttons.length);
    if (state === 'pausing') expect(controls.getByText(/暂停中/)).toBeInTheDocument();
    for (const [label, action] of buttons) {
      const button = controls.getByRole('button', { name: label });
      expect(button.matches(':disabled, [aria-disabled="true"]')).toBe(!action);
      if (action) {
        fireEvent.click(button);
        expect(callbacks[action]).toHaveBeenCalledTimes(1);
        if (action === 'onContinueManual' || action === 'onDismissManual') expect(callbacks[action]).toHaveBeenCalledWith('manual-run');
      }
    }
  });
});

it('shows the current six-paths phase and latest step in the running status', () => {
  const active = { ...queueItem('running'), task: 'liudao', task_name: '六道椒图' };
  const selected = device('running', active);
  const props = { device: selected, queue: [active], tasks: [], busy: false, canAdmin: true,
    onOpenLogs: vi.fn(), onOpenFailureImage: vi.fn() };
  const snapshot = { ...selected.worker, current_phase: 'LIUDAO_SELECT_ISLAND', current_step: '选择神秘之屿（柔风抱暖 3 级）' };
  const { rerender } = render(<StatusBar {...props} snapshot={snapshot} />, { wrapper: Providers });
  expect(screen.getByText('选择岛屿')).toBeInTheDocument();
  expect(screen.getByText(snapshot.current_step)).toBeInTheDocument();
  rerender(<StatusBar {...props} snapshot={{
    ...snapshot, current_phase: 'LIUDAO_REST_ISLAND', current_step: '已购买柔风抱暖，升至 4 级',
  }} />);
  expect(screen.getByText('查看宁息之屿商店')).toBeInTheDocument();
  expect(screen.getByText('已购买柔风抱暖，升至 4 级')).toBeInTheDocument();
  expect(screen.queryByText(snapshot.current_step)).not.toBeInTheDocument();
});

it('updates elapsed time and ETA while running and hides ETA during both pause states', () => {
  vi.useFakeTimers();
  try {
    const timestamp = new Date('2026-11-23T08:00:00Z');
    vi.setSystemTime(timestamp);
    const active = {
      ...queueItem('running'), round: 2, rounds: 5, completed: 2, progress_target: 5,
      started_at: new Date(timestamp.getTime() - 59_500).toISOString(),
    };
    const props = { queue: [active], tasks: [], busy: false, canAdmin: true, onOpenLogs: vi.fn(), onOpenFailureImage: vi.fn() };
    const bar = (state: WorkerState, item = active) => {
      const selected = device(state, item);
      return <StatusBar {...props} device={selected} snapshot={selected.worker} />;
    };
    const { rerender, unmount } = render(bar('running'), { wrapper: Providers });
    expect(screen.getByText('第 2/5 轮')).toBeInTheDocument();
    expect(screen.getByText(/已运行 00:59.*剩余约 1 分/)).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1000); });
    expect(screen.getByText(/已运行 01:00.*剩余约 2 分/)).toBeInTheDocument();
    rerender(bar('pausing'));
    expect(screen.queryByText(/剩余约/)).not.toBeInTheDocument();
    rerender(bar('paused'));
    act(() => { vi.advanceTimersByTime(20_000); });
    expect(screen.getByText('已运行 01:00')).toBeInTheDocument();
    expect(screen.queryByText(/剩余约/)).not.toBeInTheDocument();
    rerender(bar('running', { ...active, started_at: new Date(Date.now() + 1000).toISOString() }));
    expect(screen.getByText('已运行 00:00')).toBeInTheDocument();
    unmount();
  } finally {
    vi.useRealTimers();
  }
});

function logEntry(seq: number, deviceId = 'device-a'): LogEntry {
  return {
    seq, ts: '2026-11-23T08:00:00', level: 'INFO', device_id: deviceId,
    logger: 'test', task: '探索', message: `日志正文 ${seq}`, fields: {}, kind: 'log', event: '',
  };
}

describe('LogPanel', () => {
  it('follows the latest sequence past the display limit, preserves a review scroll, and resets the device scroll', () => {
    const entries = Array.from({ length: 300 }, (_, index) => logEntry(index + 1));
    const { rerender } = render(<LogPanel deviceId="device-a" isPhone={false} entries={entries} />, { wrapper: Providers });
    const viewport = screen.getByTestId('log-viewport');
    let scrollHeight = 900;
    Object.defineProperties(viewport, {
      scrollHeight: { get: () => scrollHeight },
      clientHeight: { value: 100 },
    });
    viewport.scrollTop = 800;
    fireEvent.scroll(viewport);

    scrollHeight = 940;
    const more = [...entries, logEntry(301)];
    rerender(<LogPanel deviceId="device-a" isPhone={false} entries={more} />);
    expect(within(viewport).getAllByRole('button')).toHaveLength(300);
    expect(within(viewport).getByText('日志正文 301')).toBeInTheDocument();
    expect(viewport.scrollTop).toBe(940);

    viewport.scrollTop = 50;
    fireEvent.scroll(viewport);
    scrollHeight = 980;
    const newest = [...more, logEntry(302)];
    rerender(<LogPanel deviceId="device-a" isPhone={false} entries={newest} />);
    expect(viewport.scrollTop).toBe(50);

    rerender(<LogPanel deviceId="device-b" isPhone={false} entries={newest.map((entry) => ({ ...entry, device_id: 'device-b' }))} />);
    expect(viewport.scrollTop).toBe(980);
  });

  it('exposes diagnostic events and searches their structured fields', () => {
    const debug = { ...logEntry(2), ts: '2026-11-23T08:00:00.218Z', level: 'DEBUG', event: 'recognition',
      fields: { image_sha256: 'fixture-frame' } };
    render(<LogPanel deviceId="device-a" isPhone={false} entries={[logEntry(1), debug]} />, { wrapper: Providers });
    expect(screen.getByRole('heading', { name: '开发日志' })).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: '日志级别' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: '下载日志' })).toHaveAttribute('href', '/mock-logs');
    fireEvent.change(screen.getByRole('textbox', { name: '搜索日志' }), { target: { value: 'fixture-frame' } });
    expect(screen.queryByText('日志正文 1')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /08:00:00\.218 调试 recognition.*日志正文 2/ })).toBeInTheDocument();
  });

  it('reports log row expansion and opens the failure screenshot with desktop controls', async () => {
    const failure = { ...logEntry(1), run_id: 'run-1', fields: {
      report_path: 'run-1/failures/report-1/summary.md', traceback: 'RuntimeError: fixture failure',
    } };
    render(<LogPanel deviceId="device-a" isPhone={false} entries={[failure]} />, { wrapper: Providers });
    const row = screen.getByRole('button', { name: /日志正文 1/ });
    expect(row).toHaveAttribute('aria-expanded', 'false');
    fireEvent.click(row);
    expect(row).toHaveAttribute('aria-expanded', 'true');
    const details = within(await screen.findByRole('dialog', { name: '日志详情' }));
    expect(details.getByText(/"run_id": "run-1"/)).toBeInTheDocument();
    expect(details.getByText('RuntimeError: fixture failure')).toBeInTheDocument();
    expect(details.getByRole('button', { name: '复制记录' })).toBeInTheDocument();
    fireEvent.click(details.getByRole('button', { name: '查看故障截图' }));
    const dialog = within(await screen.findByRole('dialog', { name: '故障截图' }));
    expect(await dialog.findByRole('combobox', { name: '选择故障画面' })).toBeInTheDocument();
    expect(dialog.queryByRole('button', { name: '下一张故障截图' })).not.toBeInTheDocument();
    fireEvent.click(dialog.getByRole('button', { name: '返回日志' }));
    expect(await screen.findByRole('dialog', { name: '日志详情' })).toBeInTheDocument();
  });
});

it.each<{ intent: ScheduleIntent; message: string }>([
  { intent: { type: 'create', deviceId: 'deleted-device', taskKey: 'exploration', times: 5, options: {}, nonce: 1 }, message: '来源模拟器已移除，无法从该队列任务创建定时。' },
  { intent: { type: 'edit', ruleId: 'deleted-rule', nonce: 2 }, message: '该定时规则已不存在。' },
])('reports an invalid schedule intent: $message', ({ intent, message }) => {
  const schedules: SchedulesState = {
    rules: [], missed: [],
  };
  const onNotify = vi.fn();
  const onIntentHandled = vi.fn();
  render(
    <SchedulesView
      devices={[device()]} selectedDeviceId="device-a" tasks={[]} presets={[]} schedules={schedules} isPhone={false}
      intent={intent} onIntentHandled={onIntentHandled} onRuleCreated={vi.fn()} onRuleEnabled={vi.fn()}
      onRefresh={vi.fn()} onNotify={onNotify}
    />,
    { wrapper: Providers },
  );
  expect(onNotify).toHaveBeenCalledWith(message, true);
  expect(onIntentHandled).toHaveBeenCalledTimes(1);
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

describe('SchedulesView', () => {
  const scheduleTasks: TaskCatalogEntry[] = [
    { key: 'mail', name: '领取邮件', supports_cut_in: true, scene: '庭院', start_hint: '庭院', enabled_by_default: true, takes_times: false, category: 'routine' },
  ];
  const schedulePreset: QueuePreset = {
    id: 'preset-1',
    name: '每日一轮',
    description: '',
    rounds: 1,
    rest: false,
    created_at: '',
    items: [{ task: 'mail', times: 1, options: {} }],
  };
  const makeScheduleRule = (overrides: Partial<ScheduleRule> = {}): ScheduleRule => ({
    id: 'rule-1',
    name: '08:00 领取邮件',
    device_id: 'device-a',
    kind: 'daily',
    time_hhmm: '08:00',
    weekdays: [0, 2],
    interval_minutes: 120,
    run_at: '',
    target_type: 'task',
    target_key: 'mail',
    times: 1,
    options: {},
    auto_start: true,
    enabled: true,
    retry_limit: 0,
    retry_delay_minutes: 5,
    retry: null,
    cut_in: false,
    last_run_at: '',
    next_run_at: '',
    missed_at: '',
    missed_reason: '',
    last_error: '',
    ...overrides,
  });

  it('validates and saves retry settings for a new rule', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.upsertSchedule).mockClear();
    render(
      <SchedulesView
        devices={[device()]} selectedDeviceId="device-a" tasks={scheduleTasks} presets={[]}
        schedules={{ rules: [], missed: [] }} isPhone={false}
        onRuleCreated={vi.fn()} onRuleEnabled={vi.fn()} onRefresh={vi.fn(async () => {})} onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    await user.click(screen.getByRole('button', { name: '新建定时' }));
    const dialog = within(await screen.findByRole('dialog', { name: '新建定时' }));
    const retry = within(dialog.getByRole('group', { name: '失败后重试' }));
    const attempts = retry.getByRole('textbox', { name: '次数（0 为不重试）' });
    const delay = retry.getByRole('textbox', { name: '首次间隔（分钟）' });
    expect(attempts).toHaveValue('0');
    expect(delay).toHaveValue('5');
    expect(dialog.getByText('间隔逐次加倍，最长 120 分钟。')).toBeInTheDocument();

    await user.clear(attempts);
    await user.type(attempts, '6');
    await user.clear(delay);
    await user.type(delay, '1.5');
    await user.click(dialog.getByRole('button', { name: '保存' }));
    expect(retry.getByText('请输入 0 到 5 的整数')).toBeInTheDocument();
    expect(retry.getByText('请输入 1 到 120 的整数')).toBeInTheDocument();
    expect(attempts).toHaveFocus();
    expect(consoleApi.upsertSchedule).not.toHaveBeenCalled();

    await user.clear(attempts);
    await user.type(attempts, '5');
    await user.clear(delay);
    await user.type(delay, '120');
    await user.click(dialog.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).toHaveBeenCalledOnce();
    expect(consoleApi.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      retry_limit: 5, retry_delay_minutes: 120,
    }));
  });

  it('loads, validates and saves the random schedule delay', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.upsertSchedule).mockClear();
    const rule = makeScheduleRule({ jitter_minutes: 12 });
    render(
      <SchedulesView
        devices={[device()]} selectedDeviceId="device-a" tasks={scheduleTasks} presets={[]}
        schedules={{ rules: [rule], missed: [] }} isPhone={false}
        onRuleCreated={vi.fn()} onRuleEnabled={vi.fn()} onRefresh={vi.fn(async () => {})} onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );
    await user.click(screen.getByRole('button', { name: `编辑 ${rule.name}` }));
    const dialog = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    const jitter = dialog.getByRole('textbox', { name: '随机推迟（分钟）', hidden: true });
    expect(jitter).toHaveValue('12');
    await user.clear(jitter);
    await user.type(jitter, '61');
    await user.click(dialog.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).not.toHaveBeenCalled();
    await user.clear(jitter);
    await user.type(jitter, '0');
    await user.click(dialog.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({ jitter_minutes: 0 }));
  });

  it('shows only pending retries in the list and loads saved settings in the mobile editor', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.upsertSchedule).mockClear();
    const waiting = makeScheduleRule({
      retry_limit: 3, retry_delay_minutes: 10,
      retry: { attempt: 2, limit: 3, next_at: '2026-12-07T09:05:00+08:00' },
    });
    render(
      <SchedulesView
        devices={[device()]} selectedDeviceId="device-a" tasks={scheduleTasks} presets={[]}
        schedules={{
          rules: [waiting, makeScheduleRule({ id: 'rule-2', name: '另一条规则', retry_limit: 2 })],
          missed: [],
        }}
        isPhone
        onRuleCreated={vi.fn()} onRuleEnabled={vi.fn()} onRefresh={vi.fn(async () => {})} onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    expect(screen.getByText('将在 09:05 重试（第 2/3 次）')).toBeInTheDocument();
    expect(screen.getAllByText(/将在.*重试/)).toHaveLength(1);
    await user.click(screen.getByRole('button', { name: `编辑 ${waiting.name}` }));
    const dialog = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    const attempts = dialog.getByRole('textbox', { name: '次数（0 为不重试）' });
    expect(attempts).toHaveValue('3');
    expect(dialog.getByRole('textbox', { name: '首次间隔（分钟）' })).toHaveValue('10');
    await user.clear(attempts);
    await user.type(attempts, '0');
    await user.click(dialog.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      id: waiting.id, retry_limit: 0, retry_delay_minutes: 10,
    }));
    expect(vi.mocked(consoleApi.upsertSchedule).mock.calls[0][0]).not.toHaveProperty('retry');
  });

  it('renders empty state with a single primary button disabled when no devices exist', () => {
    const schedules: SchedulesState = { rules: [], missed: [] };
    render(
      <SchedulesView
        devices={[]}
        selectedDeviceId=""
        tasks={scheduleTasks}
        presets={[]}
        schedules={schedules}
        isPhone={false}
        onRuleCreated={vi.fn()}
        onRuleEnabled={vi.fn()}
        onRefresh={vi.fn(async () => {})}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    expect(screen.getByText('还没有定时任务')).toBeInTheDocument();
    expect(screen.getByText('连接模拟器后即可新建定时。')).toBeInTheDocument();
    const createButtons = screen.getAllByRole('button', { name: '新建定时' });
    expect(createButtons).toHaveLength(1);
    expect(createButtons[0]).toHaveAttribute('data-variant', 'primary');
    expect(createButtons[0]).toHaveAttribute('aria-disabled', 'true');
  });

  it('uses checkbox for save-pending cutIn and switches wording between task and preset', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.upsertSchedule).mockClear();
    const onRuleCreated = vi.fn();
    const onRefresh = vi.fn(async () => {});
    render(
      <SchedulesView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={scheduleTasks}
        presets={[schedulePreset]}
        schedules={{ rules: [], missed: [] }}
        isPhone={false}
        onRuleCreated={onRuleCreated}
        onRuleEnabled={vi.fn()}
        onRefresh={onRefresh}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    await user.click(screen.getByRole('button', { name: '新建定时' }));
    const dialog = await screen.findByRole('dialog', { name: '新建定时' });
    const modalLayout = dialog.querySelector('.astryx-layout');
    expect(modalLayout).toHaveAttribute('data-height', 'fill');
    const form = within(dialog);
    expect(form.queryByRole('switch', { name: /到点时/ })).not.toBeInTheDocument();
    const taskCutIn = form.getByRole('checkbox', { name: '到点时允许插队' });
    expect(taskCutIn).not.toBeChecked();

    await user.click(form.getByRole('button', { name: /要运行的任务/ }));
    await user.click(await screen.findByRole('option', { name: '方案 · 每日一轮' }));
    const presetCutIn = form.getByRole('checkbox', { name: '到点时排到队首' });
    expect(presetCutIn).not.toBeChecked();

    await user.click(presetCutIn);
    expect(presetCutIn).toBeChecked();
    expect(consoleApi.upsertSchedule).not.toHaveBeenCalled();

    await user.click(form.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      target_type: 'preset',
      target_key: 'preset-1',
      cut_in: true,
    }));
    expect(onRuleCreated).toHaveBeenCalledTimes(1);
    expect(onRefresh).toHaveBeenCalledTimes(1);
  });

  it.each([
    { key: 'foster', name: '寄养' }, { key: 'barrier_card', name: '放置结界卡' },
  ])('defaults $name to cut-in and lets the user opt out', async ({ key, name }) => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.upsertSchedule).mockClear();
    render(
      <SchedulesView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={[...scheduleTasks, { ...scheduleTasks[0], key, name, default_cut_in: true }]}
        presets={[]}
        schedules={{ rules: [], missed: [] }}
        isPhone={false}
        onRuleCreated={vi.fn()}
        onRuleEnabled={vi.fn()}
        onRefresh={vi.fn(async () => {})}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    await user.click(screen.getByRole('button', { name: '新建定时' }));
    const form = within(await screen.findByRole('dialog', { name: '新建定时' }));
    await user.click(form.getByRole('button', { name: /要运行的任务/ }));
    await user.click(await screen.findByRole('option', { name }));
    const cutIn = form.getByRole('checkbox', { name: /到点时允许插队/ });
    expect(cutIn).toBeChecked();
    await user.click(cutIn);
    await user.click(form.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({ target_key: key, cut_in: false }));
  });

  it.each([
    { key: 'barrier_card', name: '放置结界卡', label: '到点时允许插队' },
    { key: 'yinjie', name: '阴界之门', label: '到点时允许插队' },
  ])('can save the $name cut-in setting without changing the scheduled time', async ({ key, name, label }) => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.upsertSchedule).mockClear();
    const runAt = '2026-12-02T12:11:33+08:00';
    const schedule = makeScheduleRule({
      name: `单次 ${name}`, target_key: key, kind: 'once', run_at: runAt, next_run_at: runAt, cut_in: false,
    });
    const task = { ...scheduleTasks[0], key, name };
    render(
      <SchedulesView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={[task]}
        presets={[]}
        schedules={{ rules: [schedule], missed: [] }}
        isPhone={false}
        onRuleCreated={vi.fn()}
        onRuleEnabled={vi.fn()}
        onRefresh={vi.fn(async () => {})}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    await user.click(screen.getByRole('button', { name: `编辑 ${schedule.name}` }));
    const form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    const cutIn = form.getByRole('checkbox', { name: label });
    expect(cutIn).not.toBeChecked();
    await user.click(cutIn);
    await user.click(form.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      id: schedule.id, target_key: key, cut_in: true, run_at: runAt,
    }));
  });

  it('renders single-column agenda instead of 7-column grid on phone screens', () => {
    const schedules: SchedulesState = {
      rules: [makeScheduleRule({ weekdays: [0, 2] })],
      missed: [],
    };
    const { container } = render(
      <SchedulesView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={scheduleTasks}
        presets={[]}
        schedules={schedules}
        isPhone
        onRuleCreated={vi.fn()}
        onRuleEnabled={vi.fn()}
        onRefresh={vi.fn(async () => {})}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    const agenda = within(screen.getByTestId('schedule-week-agenda'));
    expect(agenda.getByText('周一')).toBeInTheDocument();
    expect(agenda.getByText('周三')).toBeInTheDocument();
    const todayIndex = (new Date().getDay() + 6) % 7;
    if (todayIndex !== 1) expect(agenda.queryByText('周二')).not.toBeInTheDocument();
    expect(container.querySelector('.yys-schedule-week-grid')).toBeNull();
  });

  it('clears missed schedules when clicking 知道了 in the missed banner', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.clearMissedSchedules).mockClear();
    const onRefresh = vi.fn(async () => {});
    const schedules: SchedulesState = {
      rules: [],
      missed: [{ kind: 'missed', rule_id: 'rule-1', name: '08:00 领取邮件', device_id: 'device-a', missed_at: '2026-11-24T08:00:00', reason: '设备离线' }],
    };
    render(
      <SchedulesView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={scheduleTasks}
        presets={[]}
        schedules={schedules}
        isPhone={false}
        onRuleCreated={vi.fn()}
        onRuleEnabled={vi.fn()}
        onRefresh={onRefresh}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    expect(screen.getByText('有 1 条定时未能按时执行')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '知道了' }));
    expect(consoleApi.clearMissedSchedules).toHaveBeenCalledTimes(1);
    expect(onRefresh).toHaveBeenCalledTimes(1);
  });

  it('restores clean values and clears errors when reopening modal after invalid TimeInput, NumberInput, or DateInput entry', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.upsertSchedule).mockClear();
    const intervalRule = makeScheduleRule({ id: 'rule-interval', name: '每120分 领取邮件', kind: 'interval', interval_minutes: 120 });
    const onceRule = makeScheduleRule({ id: 'rule-once', name: '单次 领取邮件', kind: 'once', run_at: '2026-11-25T10:00' });
    render(
      <SchedulesView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={scheduleTasks}
        presets={[]}
        schedules={{ rules: [intervalRule, onceRule], missed: [] }}
        isPhone={false}
        onRuleCreated={vi.fn()}
        onRuleEnabled={vi.fn()}
        onRefresh={vi.fn(async () => {})}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    // 1. TimeInput in create modal
    await user.click(screen.getByRole('button', { name: '新建定时' }));
    let form = within(await screen.findByRole('dialog', { name: '新建定时' }));
    const timeInput = form.getByRole('textbox', { name: '时间' });
    expect(timeInput).toHaveValue('08:00');
    await user.clear(timeInput);
    await user.type(timeInput, 'abc');
    await user.tab();
    expect(form.getByText('请输入有效的时间（例如 08:00）')).toBeInTheDocument();
    expect(form.queryByText('Invalid time')).not.toBeInTheDocument();

    await user.click(form.getByRole('button', { name: '取消' }));
    await user.click(screen.getByRole('button', { name: '新建定时' }));
    form = within(await screen.findByRole('dialog', { name: '新建定时' }));
    expect(form.getByRole('textbox', { name: '时间' })).toHaveValue('08:00');
    expect(form.queryByText('请输入有效的时间（例如 08:00）')).not.toBeInTheDocument();
    expect(form.queryByText('Invalid time')).not.toBeInTheDocument();
    await user.click(form.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({ time_hhmm: '08:00' }));

    // 2. NumberInput in interval edit modal
    await user.click(screen.getByRole('button', { name: `编辑 ${intervalRule.name}` }));
    form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    const intervalInput = form.getByRole('spinbutton', { name: '每隔多少分钟运行一次' });
    expect(intervalInput).toHaveValue('120');
    await user.clear(intervalInput);
    await user.type(intervalInput, 'abc');
    await user.tab();
    expect(form.getByText('间隔分钟数须为正整数')).toBeInTheDocument();
    expect(form.queryByText('Invalid number')).not.toBeInTheDocument();

    await user.click(form.getByRole('button', { name: '取消' }));
    await user.click(screen.getByRole('button', { name: `编辑 ${intervalRule.name}` }));
    form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    expect(form.getByRole('spinbutton', { name: '每隔多少分钟运行一次' })).toHaveValue('120');
    expect(form.queryByText('间隔分钟数须为正整数')).not.toBeInTheDocument();
    expect(form.queryByText('Invalid number')).not.toBeInTheDocument();
    await user.click(form.getByRole('button', { name: '取消' }));

    // 3. DateInput in once edit modal
    await user.click(screen.getByRole('button', { name: `编辑 ${onceRule.name}` }));
    form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    const dateInput = form.getByRole('combobox', { name: '执行日期' });
    expect(dateInput).toHaveValue('2026年11月25日');
    await user.clear(dateInput);
    await user.type(dateInput, 'not-a-date');
    await user.tab();
    expect(form.getByText('请选择有效的执行日期')).toBeInTheDocument();
    expect(form.queryByText('Invalid date')).not.toBeInTheDocument();

    await user.click(form.getByRole('button', { name: '取消' }));
    await user.click(screen.getByRole('button', { name: `编辑 ${onceRule.name}` }));
    form = within(await screen.findByRole('dialog', { name: '编辑定时' }));
    expect(form.getByRole('combobox', { name: '执行日期' })).toHaveValue('2026年11月25日');
    expect(form.queryByText('请选择有效的执行日期')).not.toBeInTheDocument();
    expect(form.queryByText('Invalid date')).not.toBeInTheDocument();
  });

  it('rejects invalid once time with Chinese error and blocks saving', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.upsertSchedule).mockClear();
    render(
      <SchedulesView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={scheduleTasks}
        presets={[]}
        schedules={{ rules: [], missed: [] }}
        isPhone={false}
        onRuleCreated={vi.fn()}
        onRuleEnabled={vi.fn()}
        onRefresh={vi.fn(async () => {})}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    await user.click(screen.getByRole('button', { name: '新建定时' }));
    const form = within(await screen.findByRole('dialog', { name: '新建定时' }));
    await user.click(form.getByRole('radio', { name: '单次执行' }));

    const onceTimeInput = form.getByRole('textbox', { name: '执行时间' });
    await user.clear(onceTimeInput);
    await user.type(onceTimeInput, 'abc');
    await user.tab();
    expect(form.getByText('请输入有效的时间（例如 08:00）')).toBeInTheDocument();
    expect(form.queryByText('Invalid time')).not.toBeInTheDocument();

    await user.click(form.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).not.toHaveBeenCalled();
    expect(form.getByText('请选择有效的执行日期和时间')).toBeInTheDocument();

    await user.clear(onceTimeInput);
    await user.type(onceTimeInput, '10:30');
    await user.tab();
    expect(form.queryByText('请输入有效的时间（例如 08:00）')).not.toBeInTheDocument();

    await user.click(form.getByRole('button', { name: '保存' }));
    expect(consoleApi.upsertSchedule).toHaveBeenCalledWith(expect.objectContaining({
      kind: 'once',
      run_at: expect.stringMatching(/^\d{4}-\d{2}-\d{2}T10:30$/),
    }));
  });

  it('emits zero English fallback strings in phone daily/once modals, DialogHeader, and Selector', async () => {
    const user = userEvent.setup();
    const OriginalResizeObserver = globalThis.ResizeObserver;
    globalThis.ResizeObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    } as typeof ResizeObserver;

    const forbiddenStrings = [
      'Date',
      'Time',
      'Save',
      'Reset',
      'Save date',
      'Done',
      'Close',
      'Search options',
      'Invalid time',
      'Invalid date',
      'Invalid number',
      'Required',
      'Optional',
      'Choose date and time',
      'Open calendar',
      'Previous month',
      'Next month',
      'Hour',
      'Minute',
    ];

    const collectLeaks = () => {
      const texts: string[] = [];
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let node = walker.nextNode();
      while (node) {
        const value = node.textContent?.trim();
        if (value) texts.push(value);
        node = walker.nextNode();
      }
      const attrs = Array.from(document.body.querySelectorAll('*')).flatMap((el) => [
        el.getAttribute('aria-label'),
        el.getAttribute('placeholder'),
        el.getAttribute('title'),
        el instanceof HTMLInputElement ? el.value : null,
      ]).filter((v): v is string => Boolean(v && v.trim()));
      const all = [...texts, ...attrs];
      return forbiddenStrings.filter((token) =>
        all.some((text) => text === token || text.includes(`Open ${token}`) || text.includes(`Clear ${token}`)),
      );
    };

    try {
      const dailyRule = makeScheduleRule({ id: 'rule-daily', name: '每日领取' });
      const onceRule = makeScheduleRule({ id: 'rule-once', name: '单次领取', kind: 'once', run_at: '2026-11-25T10:00' });
      render(
        <SchedulesView
          devices={[device()]}
          selectedDeviceId="device-a"
          tasks={scheduleTasks}
          presets={[]}
          schedules={{ rules: [dailyRule, onceRule], missed: [] }}
          isPhone
          onRuleCreated={vi.fn()}
          onRuleEnabled={vi.fn()}
          onRefresh={vi.fn(async () => {})}
          onNotify={vi.fn()}
        />,
        { wrapper: Providers },
      );

      // Phone daily modal + TimeInput bottom-sheet + Selector search
      await user.click(screen.getByRole('button', { name: `编辑 ${dailyRule.name}` }));
      let dialog = await screen.findByRole('dialog', { name: '编辑定时' });
      expect(collectLeaks()).toEqual([]);

      await user.click(within(dialog).getByRole('combobox', { name: '时间' }));
      expect(await screen.findByRole('dialog', { name: '时间' })).toBeInTheDocument();
      expect(collectLeaks()).toEqual([]);
      await user.click(within(screen.getByRole('dialog', { name: '时间' })).getByRole('button', { name: '保存' }));

      await user.click(within(dialog).getByRole('button', { name: /要运行的任务/ }));
      expect(collectLeaks()).toEqual([]);
      await user.keyboard('{Escape}');
      await user.click(within(dialog).getByRole('button', { name: '取消' }));

      // Phone once modal + DateInput bottom-sheet + TimeInput bottom-sheet
      await user.click(screen.getByRole('button', { name: `编辑 ${onceRule.name}` }));
      dialog = await screen.findByRole('dialog', { name: '编辑定时' });
      expect(within(dialog).getByRole('combobox', { name: '执行日期' })).toHaveValue('2026年11月25日');
      expect(collectLeaks()).toEqual([]);

      await user.click(within(dialog).getByRole('combobox', { name: '执行日期' }));
      expect(await screen.findByRole('dialog', { name: '选择日期' })).toBeInTheDocument();
      expect(collectLeaks()).toEqual([]);
      await user.click(within(screen.getByRole('dialog', { name: '选择日期' })).getByRole('button', { name: '保存' }));

      await user.click(within(dialog).getByRole('combobox', { name: '执行时间' }));
      expect(await screen.findByRole('dialog', { name: '执行时间' })).toBeInTheDocument();
      expect(collectLeaks()).toEqual([]);
    } finally {
      globalThis.ResizeObserver = OriginalResizeObserver;
    }
  });

  it('disables controls while saving and opens edit modal when clicking a week chip', async () => {
    const user = userEvent.setup();
    let resolveSave: ((value: ScheduleRule) => void) | undefined;
    vi.mocked(consoleApi.upsertSchedule).mockImplementationOnce(
      () => new Promise((resolve) => { resolveSave = resolve; }),
    );
    const rule = makeScheduleRule({ weekdays: [0], time_hhmm: '08:00' });
    render(
      <SchedulesView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={scheduleTasks}
        presets={[]}
        schedules={{ rules: [rule], missed: [] }}
        isPhone={false}
        onRuleCreated={vi.fn()}
        onRuleEnabled={vi.fn()}
        onRefresh={vi.fn(async () => {})}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    const week = within(screen.getByTestId('schedule-week'));
    await user.click(week.getByRole('button', { name: /08:00.*领取邮件/ }));
    const dialog = await screen.findByRole('dialog', { name: '编辑定时' });
    expect(dialog).toHaveAttribute('open');
    const form = within(dialog);

    const saveBtn = form.getByRole('button', { name: '保存' });
    await user.click(saveBtn);

    expect(saveBtn).toHaveAttribute('aria-busy', 'true');
    expect(form.getByRole('button', { name: /要运行的任务/ })).toHaveAttribute('aria-disabled', 'true');
    expect(form.getByRole('radio', { name: '每天定时' })).toHaveAttribute('aria-disabled', 'true');
    expect(form.getByRole('textbox', { name: '时间' })).toHaveAttribute('aria-disabled', 'true');
    expect(form.getByRole('button', { name: '周一' })).toHaveAttribute('aria-disabled', 'true');
    expect(form.getByRole('checkbox', { name: /到点时允许插队/ })).toHaveAttribute('aria-disabled', 'true');
    expect(form.getByRole('button', { name: '取消' })).toHaveAttribute('aria-disabled', 'true');

    await act(async () => {
      resolveSave?.({ ...rule });
    });
    expect(dialog).not.toHaveAttribute('open');
  });
});

describe('TaskPlansView', () => {
  const planTasks: TaskCatalogEntry[] = [
    { key: 'agency', name: '一键完成庭院事务', scene: '庭院事务', start_hint: '庭院', enabled_by_default: true, takes_times: false, category: 'routine' },
    { key: 'exploration', name: '探索', scene: '探索', start_hint: '探索', enabled_by_default: true, takes_times: true, category: 'battle' },
    { key: 'personal', name: '个人突破', scene: '突破', start_hint: '庭院', enabled_by_default: true, takes_times: true, category: 'battle' },
  ];

  const basePreset: QueuePreset = {
    id: 'plan-1',
    name: '日常巡航',
    description: '先探索再突破',
    rounds: 1,
    rest: false,
    created_at: '',
    items: [
      { task: 'exploration', times: 10, options: {} },
      { task: 'personal', times: 15, options: {} },
    ],
  };

  it('adds customizable tasks via picker, drags steps to reorder, and unlocks rest when rounds > 1', async () => {
    const user = userEvent.setup();
    const onSave = vi.fn(async (payload) => ({ ...payload, id: payload.id ?? 'plan-1', created_at: '' }));
    render(
      <TaskPlansView
        device={device()}
        queue={[]}
        tasks={planTasks}
        presets={[basePreset]}
        rules={[]}
        isPhone={false}
        deviceBusy={false}
        onSave={onSave}
        onDelete={vi.fn()}
        onApply={vi.fn()}
        onNotify={vi.fn()}
      />,
      { wrapper: Providers },
    );

    await user.click(screen.getByRole('button', { name: '编辑方案 日常巡航' }));
    const restCheckbox = screen.getByRole('checkbox', { name: '多轮之间随机休息' });
    expect(restCheckbox).toHaveAttribute('aria-disabled', 'true');

    // Add a customizable task through the unified picker -> TaskCustomizeModal (single modal layer).
    await user.click(screen.getByRole('button', { name: '添加任务' }));
    const picker = within(await screen.findByTestId('plan-task-picker-modal'));
    // Editing an existing plan hides itself from the saved plans section, and every row uses unified "添加".
    expect(picker.queryByRole('button', { name: '添加 日常巡航' })).not.toBeInTheDocument();
    expect(picker.queryByRole('button', { name: /配置/ })).not.toBeInTheDocument();
    expect(picker.getAllByText('已选 1 次')).toHaveLength(2);
    await user.click(picker.getByRole('button', { name: '添加 探索' }));
    expect(screen.queryByTestId('plan-task-picker-modal')).not.toBeInTheDocument();
    const customize = within(await screen.findByTestId('task-customize-modal'));
    await user.click(customize.getByRole('button', { name: '5 章' }));
    await user.click(customize.getByRole('button', { name: '添加到方案' }));

    const stepItems = within(screen.getByTestId('plan-editor-steps')).getAllByRole('listitem');
    expect(stepItems).toHaveLength(3);

    // Drag the last step (id 2) before the first step (id 0).
    const dataTransfer = { setData: vi.fn(), getData: vi.fn(() => '2'), effectAllowed: '', dropEffect: '' };
    const dragged = screen.getByTestId('plan-step-2');
    const target = screen.getByTestId('plan-step-0');
    fireEvent.dragStart(dragged, { dataTransfer });
    fireEvent.dragOver(target, { dataTransfer, clientY: 0 });
    fireEvent.drop(target, { dataTransfer, clientY: 0 });

    await user.click(screen.getByRole('button', { name: '保存方案' }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
      id: 'plan-1',
      items: [
        { task: 'exploration', times: 5, options: {} },
        { task: 'exploration', times: 10, options: {} },
        { task: 'personal', times: 15, options: {} },
      ],
    }));
  });

  it('drills down from list to detail and reorders steps via mobile menu on phone screens', async () => {
    const user = userEvent.setup();
    const originalMatchMedia = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes('767px') || query.includes('1023px'),
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    try {
      const onSave = vi.fn(async (payload) => ({ ...payload, id: payload.id ?? 'plan-1', created_at: '' }));
      render(
        <TaskPlansView
          device={device()}
          queue={[]}
          tasks={planTasks}
          presets={[basePreset]}
          rules={[]}
          isPhone
          deviceBusy={false}
          onSave={onSave}
          onDelete={vi.fn()}
          onApply={vi.fn()}
          onNotify={vi.fn()}
        />,
        { wrapper: Providers },
      );

      // Mobile starts on list view without showing detail steps simultaneously.
      expect(screen.queryByTestId('plan-detail-steps')).not.toBeInTheDocument();
      await user.click(screen.getByRole('button', { name: /日常巡航/ }));
      expect(screen.getByTestId('plan-detail-steps')).toBeInTheDocument();

      // Enter edit mode and move step 1 down via the mobile MoreMenu.
      await user.click(screen.getByRole('button', { name: '编辑方案 日常巡航' }));
      await user.click(screen.getByRole('button', { name: '步骤操作 探索' }));
      await user.click(await screen.findByRole('button', { name: '下移' }));
      await user.click(screen.getByRole('button', { name: '保存方案' }));

      expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
        id: 'plan-1',
        items: [
          { task: 'personal', times: 15, options: {} },
          { task: 'exploration', times: 10, options: {} },
        ],
      }));

      // Return to list view from detail.
      await user.click(screen.getByRole('button', { name: '返回方案列表' }));
      expect(screen.getByTestId('task-plan-list')).toBeInTheDocument();
    } finally {
      window.matchMedia = originalMatchMedia;
    }
  });
});

describe('SettingsView', () => {
  const settingsTasks: TaskCatalogEntry[] = [
    { key: 'exploration', name: '探索', scene: '探索', start_hint: '探索', enabled_by_default: true, takes_times: true, category: 'battle' },
  ];

  const renderSettings = (overrides: Partial<React.ComponentProps<typeof SettingsView>> = {}) =>
    render(
      <SettingsView
        devices={[device()]}
        selectedDeviceId="device-a"
        tasks={settingsTasks}
        canAdmin
        remote={false}
        isPhone={false}
        rosterSyncBusy={false}
        onRefresh={vi.fn(async () => {})}
        onSelectDevice={vi.fn()}
        onRunRosterSync={vi.fn(async () => {})}
        onNotify={vi.fn()}
        {...overrides}
      />,
      { wrapper: Providers },
    );

  async function openStorage(user: ReturnType<typeof userEvent.setup>) {
    const nav = within(screen.getByRole('navigation', { name: '设置分组' }));
    await user.click(nav.getByRole('button', { name: '存储与反馈' }));
    return within(await screen.findByTestId('storage-section'));
  }

  it('requires a passphrase before exporting push credentials', async () => {
    const user = userEvent.setup();
    const exportBackup = vi.mocked(consoleApi.exportBackup).mockReset().mockRejectedValue(new Error('测试下载失败'));
    renderSettings();
    const storage = await openStorage(user);
    const secrets = storage.getByRole('checkbox', { name: '包含推送凭证' });
    const exportButton = storage.getByRole('button', { name: '导出配置' });

    await user.click(secrets);
    const warning = within(await screen.findByRole('alertdialog'));
    expect(warning.getByText(/备份将用口令加密/)).toBeInTheDocument();
    expect(secrets).not.toBeChecked();
    await user.click(warning.getByRole('button', { name: '取消' }));
    await user.click(exportButton);
    expect(exportBackup).toHaveBeenLastCalledWith(false);

    await user.click(secrets);
    await user.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: '确认包含' }));
    expect(secrets).toBeChecked();
    expect(exportBackup).toHaveBeenCalledTimes(1);
    expect(exportButton).toHaveAttribute('aria-disabled', 'true');
    await user.type(storage.getByLabelText('备份口令'), 'offline-password');
    await user.click(exportButton);
    expect(exportBackup).toHaveBeenLastCalledWith(true, 'offline-password');
    expect(secrets).not.toBeChecked();
  });

  it('previews the selected mode and categories before applying the ZIP', async () => {
    const user = userEvent.setup();
    const onRefresh = vi.fn(async () => {});
    const importBackup = vi.mocked(consoleApi.importBackup).mockReset().mockImplementation(async (_file, options) => {
      const empty = { present: false, selected: false, added: 0, overwritten: 0, skipped: 0, removed: 0 };
      const categories: BackupImportResult['categories'] = {
        devices: { ...empty, present: true, selected: !options.categories || options.categories.includes('devices'),
          added: 1, skipped: 2 },
        presets: { ...empty, present: true, selected: !options.categories || options.categories.includes('presets'),
          overwritten: Number(options.mode === 'replace'), skipped: Number(options.mode === 'merge') },
        ui: empty, schedules: empty, notifications: empty, task_configs: empty,
      };
      return { dry_run: options.dryRun, mode: options.mode, secrets_included: false, categories,
        warnings: ['模拟器的 ADB 路径在本机不存在。'], conflicts: options.mode === 'merge' ? ['方案已存在。'] : [],
        backup_dir: options.dryRun ? undefined : 'backup-before-import-synthetic' };
    });
    renderSettings({ onRefresh });
    const storage = await openStorage(user);
    const file = new File(['synthetic zip'], 'test-backup.zip', { type: 'application/zip' });
    await user.upload(storage.getByLabelText('选择备份文件'), file);
    const preview = within(await screen.findByRole('dialog', { name: '导入预览' }));
    expect(await preview.findByText('新增 1 · 覆盖 0 · 跳过 2')).toBeInTheDocument();
    expect(preview.getByText(/ADB 路径在本机不存在/)).toBeInTheDocument();
    expect(preview.getByText('方案已存在。')).toBeInTheDocument();
    expect(importBackup).toHaveBeenLastCalledWith(file, expect.objectContaining({ dryRun: true, mode: 'merge' }), expect.any(AbortSignal));

    await user.click(preview.getByRole('radio', { name: '替换所选类别' }));
    expect(await preview.findByText('新增 0 · 覆盖 1 · 跳过 0')).toBeInTheDocument();
    await user.click(preview.getByRole('checkbox', { name: '模拟器' }));
    expect(importBackup).toHaveBeenLastCalledWith(file,
      expect.objectContaining({ dryRun: true, mode: 'replace', categories: ['presets'] }), expect.any(AbortSignal));
    await user.click(preview.getByRole('button', { name: '确认导入' }));
    expect(importBackup).toHaveBeenLastCalledWith(file,
      expect.objectContaining({ dryRun: false, mode: 'replace', categories: ['presets'] }));
    const result = within(await screen.findByRole('dialog', { name: '导入完成' }));
    expect(result.getByText('新增 0 · 覆盖 1 · 跳过 0')).toBeInTheDocument();
    expect(result.getByText(/backup-before-import-synthetic/)).toBeInTheDocument();
    expect(onRefresh).toHaveBeenCalledTimes(1);
  });

  it.each(['running', 'paused'] as const)('disables backup import while any worker is %s', async (state) => {
    const user = userEvent.setup();
    renderSettings({ devices: [device(state)] });
    const storage = await openStorage(user);
    expect(storage.getByRole('button', { name: '导入配置' })).toHaveAttribute('aria-disabled', 'true');
    expect(storage.getByText(/请先停止任务再导入配置/)).toBeInTheDocument();
    expect(storage.getByRole('button', { name: '导出配置' })).not.toHaveAttribute('aria-disabled', 'true');
  });

  it('hides backup and migration controls from a remote session', async () => {
    const user = userEvent.setup();
    renderSettings({ canAdmin: false, remote: true });
    const storage = await openStorage(user);
    expect(storage.queryByRole('heading', { name: '备份与迁移' })).not.toBeInTheDocument();
    expect(storage.queryByRole('button', { name: /导入配置|导出配置/ })).not.toBeInTheDocument();
  });

  it('renders devices empty state, immediate device controls, and delete confirmation', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.updateDevice).mockClear();
    vi.mocked(consoleApi.deleteDevice).mockClear();

    const { rerender } = renderSettings({ devices: [], selectedDeviceId: '' });
    expect(screen.getByText('暂未连接任何模拟器')).toBeInTheDocument();

    const devA = device();
    const devB = { ...device(), id: 'device-b', name: '模拟器 B', serial: '127.0.0.1:7555', safe_mode: true };
    rerender(
      <SettingsView
        devices={[devA, devB]}
        selectedDeviceId="device-a"
        tasks={settingsTasks}
        canAdmin
        remote={false}
        isPhone={false}
        rosterSyncBusy={false}
        onRefresh={vi.fn(async () => {})}
        onSelectDevice={vi.fn()}
        onRunRosterSync={vi.fn(async () => {})}
        onNotify={vi.fn()}
      />,
    );

    expect(screen.getByText('当前')).toBeInTheDocument();
    expect(screen.getByText('试运行限制')).toBeInTheDocument();
    expect(screen.getByText('127.0.0.1:7555')).toBeInTheDocument();

    await user.click(screen.getByRole('switch', { name: '启用 模拟器 A' }));
    expect(consoleApi.updateDevice).toHaveBeenCalledWith('device-a', { enabled: false });

    await user.click(screen.getByRole('button', { name: '解除次数限制' }));
    expect(consoleApi.updateDevice).toHaveBeenCalledWith('device-b', { safe_mode: false });

    await user.click(screen.getByRole('button', { name: '添加模拟器' }));
    expect(screen.getByRole('region', { name: '添加模拟器' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '收起' }));
    expect(screen.queryByRole('region', { name: '添加模拟器' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: '删除 模拟器 B' }));
    const dialog = within(await screen.findByRole('alertdialog', { name: '移除模拟器' }));
    await user.click(dialog.getByRole('button', { name: '移除' }));
    expect(consoleApi.deleteDevice).toHaveBeenCalledWith('device-b');
  });

  it('guards Enter submit on clean notification form and keeps delete confirm open while deletingDevice is true', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.saveNotificationSettings).mockClear();
    vi.mocked(consoleApi.getNotificationSettings).mockResolvedValueOnce({
      enabled: true,
      provider: 'wxpusher',
      on_success: true,
      on_failure: true,
      task_keys: null,
      uid: 'UID_123',
      has_token: true,
    });

    let resolveDelete!: (value: { ok: boolean }) => void;
    vi.mocked(consoleApi.deleteDevice).mockImplementationOnce(
      () => new Promise<{ ok: boolean }>((resolve) => {
        resolveDelete = resolve;
      }),
    );

    renderSettings({
      devices: [device(), { ...device(), id: 'device-b', name: '模拟器 B', serial: '127.0.0.1:7555' }],
    });

    // 1. Pending delete keeps confirm dialog locked until deleteDevice resolves
    await user.click(screen.getByRole('button', { name: '删除 模拟器 B' }));
    const alertDialog = await screen.findByRole('alertdialog', { name: '移除模拟器' });
    const confirmBtn = within(alertDialog).getByRole('button', { name: '移除' });
    await user.click(confirmBtn);
    expect(consoleApi.deleteDevice).toHaveBeenCalledWith('device-b');
    expect(confirmBtn).toHaveAttribute('aria-disabled', 'true');
    await user.keyboard('{Escape}');
    expect(screen.getByRole('alertdialog', { name: '移除模拟器' })).toBeInTheDocument();

    await act(async () => {
      resolveDelete({ ok: true });
    });
    expect(screen.queryByRole('alertdialog', { name: '移除模拟器' })).not.toBeInTheDocument();

    // 2. Pressing Enter inside clean notification form does not trigger saveNotificationSettings
    const nav = within(screen.getByRole('navigation', { name: '设置分组' }));
    await user.click(nav.getByRole('button', { name: '消息推送' }));
    const notifSection = within(await screen.findByTestId('notifications-section'));
    const uidInput = await notifSection.findByLabelText('接收人 UID');
    await user.click(uidInput);
    await user.keyboard('{Enter}');
    expect(consoleApi.saveNotificationSettings).not.toHaveBeenCalled();
  });

  it('uses checkboxes for pending-save notification settings, supports cancel/save/test, and manages LAN & storage', async () => {
    const user = userEvent.setup();
    vi.mocked(consoleApi.saveNotificationSettings).mockClear();
    vi.mocked(consoleApi.testNotification).mockClear();
    vi.mocked(consoleApi.revokeAllSessions).mockClear();
    vi.mocked(consoleApi.runMaintenance).mockClear();
    vi.mocked(consoleApi.saveMaintenance).mockClear();
    vi.mocked(consoleApi.getLanInfo).mockResolvedValueOnce({
      lan: true,
      urls: ['http://10.0.0.8:8765/?pair=tok123', 'http://192.168.1.5:8765/?pair=tok123'],
      session_count: 2,
    });

    renderSettings();
    const nav = within(screen.getByRole('navigation', { name: '设置分组' }));

    // 1. Notifications sub-page
    await user.click(nav.getByRole('button', { name: '消息推送' }));
    const notifSection = within(await screen.findByTestId('notifications-section'));
    expect(notifSection.queryAllByRole('switch')).toHaveLength(0);
    const enableBox = notifSection.getByRole('checkbox', { name: '开启微信通知' });
    const successBox = notifSection.getByRole('checkbox', { name: '完成时推送' });
    const failureBox = notifSection.getByRole('checkbox', { name: '出错时推送' });
    expect(enableBox).not.toBeChecked();
    expect(successBox).toBeChecked();
    expect(failureBox).toBeChecked();

    await user.click(enableBox);
    expect(enableBox).toBeChecked();
    expect(consoleApi.saveNotificationSettings).not.toHaveBeenCalled();
    expect(notifSection.getByRole('button', { name: '发测试消息' })).toHaveAttribute('aria-disabled', 'true');
    expect(notifSection.getByRole('button', { name: '取消修改' })).toBeInTheDocument();

    await user.click(notifSection.getByRole('button', { name: '取消修改' }));
    expect(enableBox).not.toBeChecked();
    expect(notifSection.queryByRole('button', { name: '取消修改' })).not.toBeInTheDocument();

    await user.click(enableBox);
    await user.click(notifSection.getByRole('button', { name: '保存通知设置' }));
    expect(consoleApi.saveNotificationSettings).toHaveBeenCalledWith(expect.objectContaining({
      enabled: true,
      provider: 'wxpusher',
      on_success: true,
      on_failure: true,
      uid: 'UID_123',
    }));

    const testBtn = notifSection.getByRole('button', { name: '发测试消息' });
    expect(testBtn).not.toHaveAttribute('aria-disabled', 'true');
    await user.click(testBtn);
    expect(consoleApi.testNotification).toHaveBeenCalledTimes(1);

    // 2. LAN sub-page (online)
    await user.click(nav.getByRole('button', { name: '手机遥控' }));
    const lanSection = within(await screen.findByTestId('lan-section'));
    expect(lanSection.getByText('已连 2 台')).toBeInTheDocument();
    expect(lanSection.getByTestId('lan-qr-code')).toBeInTheDocument();
    expect(lanSection.getByRole('img', { name: '手机扫码配对二维码' })).toBeInTheDocument();
    expect(lanSection.getByRole('button', { name: '复制链接' })).toBeInTheDocument();
    expect(lanSection.getByRole('button', { name: '复制令牌' })).toBeInTheDocument();
    const qrPath = lanSection.getByRole('img').querySelector('path')?.getAttribute('d');
    expect(lanSection.getByText('http://192.168.1.5:8765/?pair=tok123')).toBeInTheDocument();
    await user.click(lanSection.getByRole('combobox', { name: /配对网卡地址/ }));
    await user.click(await screen.findByRole('option', { name: '10.0.0.8' }));
    expect(lanSection.getByText('http://10.0.0.8:8765/?pair=tok123')).toBeInTheDocument();
    expect(lanSection.getByRole('img').querySelector('path')?.getAttribute('d')).not.toBe(qrPath);
    await user.click(lanSection.getByRole('button', { name: '断开所有手机' }));
    expect(consoleApi.revokeAllSessions).toHaveBeenCalledTimes(1);

    // 3. Storage & Feedback sub-page
    await user.click(nav.getByRole('button', { name: '存储与反馈' }));
    const storageSection = within(await screen.findByTestId('storage-section'));
    expect(storageSection.getByText(/当前占用/)).toBeInTheDocument();
    await user.click(storageSection.getByRole('button', { name: '一键清理缓存' }));
    expect(consoleApi.runMaintenance).toHaveBeenCalledWith(false);
    await user.click(storageSection.getByRole('switch', { name: '每天自动清理过期调试截图和旧日志' }));
    expect(consoleApi.saveMaintenance).toHaveBeenCalledWith(expect.objectContaining({ enabled: false }));
    expect(storageSection.getByRole('button', { name: '反馈问题' })).toBeInTheDocument();
  });

  it('fills Webhook presets and switches the custom editor to a GET query template', async () => {
    const user = userEvent.setup();
    renderSettings();
    await user.click(within(screen.getByRole('navigation', { name: '设置分组' })).getByRole('button', { name: '消息推送' }));
    const section = within(await screen.findByTestId('notifications-section'));
    async function select(label: RegExp, name: string) {
      await user.click(section.getByRole('combobox', { name: label }));
      await user.click(await screen.findByRole('option', { name }));
    }
    await select(/推送平台/, 'Webhook');
    const address = section.getByLabelText('Webhook 地址');
    const body = section.getByLabelText('消息模板');
    const method = section.getByRole('combobox', { name: /请求方法/ });
    const contentType = section.getByRole('combobox', { name: /内容类型/ });

    for (const [name, example, content, bodyFragment] of [
      ['飞书机器人', 'https://open.feishu.cn/open-apis/bot/v2/hook/WEBHOOK_KEY', 'application/json', '"msg_type"'],
      ['钉钉机器人', 'https://oapi.dingtalk.com/robot/send?access_token=ACCESS_TOKEN', 'application/json', '"msgtype"'],
      ['企业微信机器人', 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=WEBHOOK_KEY', 'application/json', '"msgtype"'],
      ['Bark', 'https://api.day.app/DEVICE_KEY', 'application/json', '"body"'],
      ['ntfy', 'https://ntfy.sh/YOUR_TOPIC', 'text/plain', '{content}'],
      ['Telegram Bot', 'https://api.telegram.org/botBOT_TOKEN/sendMessage', 'application/json', 'CHAT_ID'],
      ['ServerChan（Server酱 Turbo）', 'https://sctapi.ftqq.com/SEND_KEY.send', 'application/x-www-form-urlencoded', 'desp={content}'],
      ['自定义', 'https://example.com/notify', 'application/json', '"content": "{content}"'],
    ]) {
      await select(/Webhook 预设/, name);
      expect(address).toHaveAttribute('placeholder', example);
      expect(address).toHaveValue('');
      expect(method).toHaveTextContent('POST');
      expect(contentType).toHaveTextContent(content);
      expect((body as HTMLTextAreaElement).value).toContain(bodyFragment);
    }
    await select(/请求方法/, 'GET');
    expect(contentType).toHaveAttribute('aria-disabled', 'true');
    expect(section.getByLabelText('查询串模板')).toHaveValue('title={title}&content={content}');
  });

  it('validates Webhook URL, template and headers before saving', async () => {
    const user = userEvent.setup();
    const saves = vi.mocked(consoleApi.saveNotificationSettings);
    saves.mockClear();
    renderSettings();
    await user.click(within(screen.getByRole('navigation', { name: '设置分组' })).getByRole('button', { name: '消息推送' }));
    const section = within(await screen.findByTestId('notifications-section'));
    await user.click(section.getByRole('combobox', { name: /推送平台/ }));
    await user.click(await screen.findByRole('option', { name: 'Webhook' }));
    const save = section.getByRole('button', { name: '保存通知设置' });
    await user.click(save);
    expect(section.getByRole('alert')).toHaveTextContent('有效的 HTTP 或 HTTPS Webhook 地址');

    const url = section.getByLabelText('Webhook 地址');
    fireEvent.change(url, { target: { value: 'file:///private' } });
    expect(section.getByRole('alert')).toHaveTextContent('有效的 HTTP 或 HTTPS Webhook 地址');
    fireEvent.change(url, { target: { value: 'http://127.0.0.1:18888/fixture' } });
    const body = section.getByLabelText('消息模板');
    fireEvent.change(body, { target: { value: '{"text": {title}}' } });
    expect(section.getByRole('alert')).toHaveTextContent('JSON 模板格式有误');
    fireEvent.change(body, { target: { value: '{"text":"{unknown}"}' } });
    expect(section.getByRole('alert')).toHaveTextContent('未知占位符');
    fireEvent.change(body, { target: { value: '{"text":"{title}"}' } });
    const headers = section.getByLabelText('请求头（JSON）');
    fireEvent.change(headers, { target: { value: '{"Authorization":1}' } });
    expect(section.getByRole('alert')).toHaveTextContent('请求头必须是 JSON 对象');
    expect(saves).not.toHaveBeenCalled();

    fireEvent.change(headers, { target: { value: '{"Authorization":"Bearer fake-header"}' } });
    await user.click(save);
    expect(saves).toHaveBeenCalledWith(expect.objectContaining({
      provider: 'webhook', url: 'http://127.0.0.1:18888/fixture', method: 'POST',
      body_template: '{"text":"{title}"}', content_type: 'application/json',
      headers: { Authorization: 'Bearer fake-header' },
      quiet_hours: { enabled: false, start: '23:00', end: '08:00' },
    }));
  });

  it('loads and saves quiet hours without sending the saved Webhook credentials back', async () => {
    const user = userEvent.setup();
    const saved = {
      enabled: false, provider: 'webhook', uid: '', has_token: false, task_keys: null, on_success: true,
      on_failure: true, method: 'POST', content_type: 'text/plain', body_template: '{content}',
      url_origin: 'https://example.test', has_headers: true,
      quiet_hours: { enabled: true, start: '22:30', end: '07:45' },
    } as const;
    const saves = vi.mocked(consoleApi.saveNotificationSettings);
    saves.mockClear();
    vi.mocked(consoleApi.getNotificationSettings).mockResolvedValueOnce(saved);
    saves.mockResolvedValueOnce({ ...saved, quiet_hours: { enabled: true, start: '23:15', end: '08:30' } });
    renderSettings();
    await user.click(within(screen.getByRole('navigation', { name: '设置分组' })).getByRole('button', { name: '消息推送' }));
    const section = within(await screen.findByTestId('notifications-section'));
    expect(section.getByRole('checkbox', { name: '启用免打扰时段' })).toBeChecked();
    expect(section.getByLabelText('Webhook 地址')).toHaveValue('');
    expect(section.getByLabelText('请求头（JSON）')).toHaveValue('');
    expect(section.getByRole('button', { name: '发测试消息' })).not.toHaveAttribute('aria-disabled', 'true');
    const start = section.getByLabelText('开始时间');
    const end = section.getByLabelText('结束时间');
    expect(start).toHaveValue('22:30');
    expect(end).toHaveValue('07:45');

    await user.click(start);
    fireEvent.change(start, { target: { value: '23:15' } });
    await user.tab();
    await user.click(end);
    fireEvent.change(end, { target: { value: '08:30' } });
    await user.tab();
    await user.click(section.getByRole('button', { name: '保存通知设置' }));
    expect(saves).toHaveBeenCalledWith(expect.objectContaining({
      provider: 'webhook', url: undefined, headers: undefined,
      quiet_hours: { enabled: true, start: '23:15', end: '08:30' },
    }));
    expect(section.getByLabelText('结束时间')).toHaveValue('08:30');
    expect(section.getByRole('button', { name: '发测试消息' })).not.toHaveAttribute('aria-disabled', 'true');
  });

  it('drills down cleanly on phone screens, preserves drafts across back navigation, and leaks zero English placeholders', async () => {
    const user = userEvent.setup();
    const OriginalResizeObserver = globalThis.ResizeObserver;
    globalThis.ResizeObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    } as typeof ResizeObserver;

    const forbiddenStrings = [
      'Select...',
      'Search...',
      'No options',
      'No results found',
      'Required',
      'Optional',
      'Close',
      'Content',
      'Loading',
      'More information',
    ];

    const collectLeaks = () => {
      const texts: string[] = [];
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let node = walker.nextNode();
      while (node) {
        const value = node.textContent?.trim();
        if (value) texts.push(value);
        node = walker.nextNode();
      }
      const attrs = Array.from(document.body.querySelectorAll('*')).flatMap((el) => [
        el.getAttribute('aria-label'),
        el.getAttribute('placeholder'),
        el.getAttribute('title'),
      ]).filter((v): v is string => Boolean(v && v.trim()));
      const all = [...texts, ...attrs];
      return forbiddenStrings.filter((token) => all.some((text) => text === token));
    };

    try {
      const { rerender } = renderSettings({ isPhone: true });
      // Starts on nav list without showing detail sub-pages
      const phoneNav = within(screen.getByRole('navigation', { name: '设置分组' }));
      expect(screen.queryByRole('button', { name: '返回设置' })).not.toBeInTheDocument();
      expect(collectLeaks()).toEqual([]);

      // Drill down into 任务配置 and modify a draft
      await user.click(phoneNav.getByRole('button', { name: '任务配置' }));
      expect(await screen.findByRole('button', { name: '返回设置' })).toBeInTheDocument();
      const guardCheckbox = await screen.findByRole('checkbox', { name: '断线后自动重新登录' });
      await user.click(guardCheckbox);
      expect(guardCheckbox).toBeChecked();

      // Return to nav and verify unsaved draft survives round-trip
      await user.click(screen.getByRole('button', { name: '返回设置' }));
      expect(screen.getByText('未保存')).toBeInTheDocument();
      await user.click(within(screen.getByRole('navigation', { name: '设置分组' })).getByRole('button', { name: '任务配置' }));
      expect(await screen.findByRole('checkbox', { name: '断线后自动重新登录' })).toBeChecked();

      // Drill into 消息推送 and open Selector bottom-sheet
      await user.click(screen.getByRole('button', { name: '返回设置' }));
      await user.click(within(screen.getByRole('navigation', { name: '设置分组' })).getByRole('button', { name: '消息推送' }));
      const notifSection = within(await screen.findByTestId('notifications-section'));
      await user.click(notifSection.getByRole('checkbox', { name: '开启微信通知' }));
      await user.click(notifSection.getByRole('combobox', { name: /推送平台/ }));
      expect(await screen.findByRole('dialog', { name: '推送平台' })).toBeInTheDocument();
      expect(collectLeaks()).toEqual([]);
      await user.keyboard('{Escape}');

      // If admin permission drops while on notify, guard returns cleanly to phone nav (devices)
      rerender(
        <SettingsView
          devices={[device()]}
          selectedDeviceId="device-a"
          tasks={settingsTasks}
          canAdmin={false}
          remote
          isPhone
          rosterSyncBusy={false}
          onRefresh={vi.fn(async () => {})}
          onSelectDevice={vi.fn()}
          onRunRosterSync={vi.fn(async () => {})}
          onNotify={vi.fn()}
        />,
      );
      expect(await screen.findByRole('navigation', { name: '设置分组' })).toBeInTheDocument();
      expect(screen.queryByTestId('notifications-section')).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: '返回设置' })).not.toBeInTheDocument();
    } finally {
      globalThis.ResizeObserver = OriginalResizeObserver;
    }
  });
});
