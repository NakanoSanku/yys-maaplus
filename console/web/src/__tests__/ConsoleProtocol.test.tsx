import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ConsoleSnapshot, ConsoleWsEvent, LogEntry, QueueItem } from '../api/types';
import { mergeLogEntries } from '../api/logBuffer';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';
import { resetMemoryStorageForTests } from '../guide/storage';
import { App } from '../App';

const mocks = vi.hoisted(() => ({
  snapshot: vi.fn(),
  uiConfig: vi.fn(),
  connect: vi.fn(),
  toast: vi.fn(),
  queue: vi.fn(),
  logs: vi.fn(),
  schedules: vi.fn(),
  discover: vi.fn(),
  enqueue: vi.fn(),
}));

vi.mock('../api/client', () => ({
  consoleApi: {
    getSnapshot: mocks.snapshot,
    getUiConfig: mocks.uiConfig,
    getQueue: mocks.queue,
    getLogs: mocks.logs,
    listSchedules: mocks.schedules,
    discoverDevices: mocks.discover,
    enqueue: mocks.enqueue,
    screenshotUrl: () => '',
    logsDownloadUrl: () => '',
  },
  connectConsoleWs: mocks.connect,
}));
vi.mock('@astryxdesign/core/Toast', () => ({ useToast: () => mocks.toast, ToastViewport: () => null }));

const empty: ConsoleSnapshot = {
  tasks: [],
  devices: [],
  presets: [],
  queues: {},
  schedules: {
    rules: [],
    missed: [],
    foster: {
      auto_refoster: false,
      device_id: '',
      auto_start: false,
      last_triggered_due: '',
      missed_due_at: '',
      exists: false,
      path: '',
      next_due_epoch: 0,
      next_due_at: '',
      reason: '',
    },
  },
};

const device = {
  id: 'd1',
  name: 'Original',
  serial: 'fake',
  identity: 'fake',
  adb_path: 'adb',
  config_file: 'config.toml',
  enabled: true,
  safe_mode: false,
  last_error: '',
  queue_length: 0,
  pending_count: 0,
  next_schedule_at: '',
  worker: {
    device_id: 'd1',
    state: 'idle' as const,
    last_error: '',
    current_item: null,
    has_screenshot: false,
    last_screenshot_at: '',
  },
};

const queuedMail: QueueItem = {
  id: 'mail-1', task: 'mail', task_name: '领取邮箱', times: 1, options: {},
  status: 'pending', completed: 0, result: null, error: '', report_path: '',
  created_at: '', started_at: '', finished_at: '', schedule_id: '',
};

function entry(seq: number, message = `line-${seq}`): LogEntry {
  return {
    seq,
    ts: '',
    device_id: 'd1',
    level: 'INFO',
    logger: 'yys',
    task: 'solo',
    message,
    kind: 'log',
    event: '',
    fields: {},
  };
}

let emit: (event: ConsoleWsEvent) => void;
let setConnected: (connected: boolean) => void;

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  resetMemoryStorageForTests();
  mocks.snapshot.mockResolvedValue(empty);
  mocks.uiConfig.mockResolvedValue(DEFAULT_UI_CONFIG);
  mocks.queue.mockResolvedValue({ items: [] });
  mocks.logs.mockResolvedValue({ entries: [] });
  mocks.schedules.mockResolvedValue(empty.schedules);
  mocks.discover.mockResolvedValue({ groups: [] });
  mocks.enqueue.mockReset();
  mocks.connect.mockImplementation(({ onEvent, onStatusChange }) => {
    emit = onEvent;
    setConnected = onStatusChange;
    return () => {};
  });
});

describe('console protocol', () => {
  it('handles devices_updated invalidation payload directly in single-device Home view', async () => {
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device] });
    render(<App />);
    await screen.findByText('连接地址：fake', { exact: false });
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [{ ...device, name: 'Renamed' }] });
    act(() => emit({ type: 'devices_updated' }));
    await waitFor(() => expect(screen.getAllByText('Renamed').length).toBeGreaterThan(0));
    expect(mocks.snapshot).toHaveBeenCalledTimes(2);
  });

  it('merges batches without duplicates and replaces server buffers when logs panel is opened', async () => {
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device] });
    render(<App />);
    await screen.findByText('连接地址：fake', { exact: false });

    // Logs start collapsed by default; expand collapsible to inspect logs.
    fireEvent.click(screen.getByRole('button', { name: /查看日志/ }));
    await screen.findByTestId('log-viewport');

    act(() => {
      emit({ type: 'log_backlog', device_id: 'd1', entries: [entry(1), entry(2)], replace: true });
      emit({ type: 'log', device_id: 'd1', entry: entry(2) });
      emit({ type: 'log', device_id: 'd1', entry: entry(3) });
    });
    await screen.findByText('3 条');
    expect(screen.getAllByTestId('virtualized-log-row')).toHaveLength(3);
    act(() => emit({ type: 'log_backlog', device_id: 'd1', entries: [entry(1, 'new-server')], replace: true }));
    expect(screen.getByText('1 条')).toBeInTheDocument();
    expect(screen.getByText('new-server')).toBeInTheDocument();
    expect(screen.queryByText('line-3')).not.toBeInTheDocument();
  });

  it('keeps the picker open on a rejected add and uses the queue event on retry', async () => {
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: [] },
      tasks: [{ key: 'mail', name: '领取邮箱', scene: '庭院', start_hint: '庭院',
        enabled_by_default: true, takes_times: false, category: 'routine' }],
    });
    mocks.enqueue.mockRejectedValueOnce(new Error('队列暂时不可用')).mockImplementationOnce(async () => {
      emit({ type: 'queue_updated', device_id: 'd1', items: [queuedMail] });
      return { item: queuedMail };
    });
    render(<App />);
    await screen.findByText('连接地址：fake', { exact: false });
    act(() => setConnected(true));
    mocks.queue.mockClear();
    mocks.logs.mockClear();

    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    const picker = await screen.findByTestId('add-task-dialog');
    fireEvent.click(within(picker).getByRole('button', { name: '加入队列' }));
    expect(await within(picker).findByText('队列暂时不可用')).toBeInTheDocument();
    fireEvent.click(within(picker).getByRole('button', { name: '重试加入' }));
    await waitFor(() => expect(screen.queryByTestId('add-task-dialog')).not.toBeInTheDocument());
    expect(within(screen.getByTestId('queue-panel')).getByText('领取邮箱')).toBeInTheDocument();
    expect(mocks.enqueue).toHaveBeenCalledTimes(2);
    expect(mocks.queue).not.toHaveBeenCalled();
    expect(mocks.logs).not.toHaveBeenCalled();
  });

  it('loads only the open device history and ignores a delayed read after log replacement', async () => {
    let finishLogs!: (response: { entries: LogEntry[] }) => void;
    mocks.snapshot.mockResolvedValue({ ...empty, devices: [device], queues: { d1: [] } });
    mocks.queue.mockResolvedValue({ items: [queuedMail] });
    mocks.logs.mockReturnValue(new Promise((resolve) => { finishLogs = resolve; }));
    render(<App />);
    const queue = await screen.findByTestId('queue-panel');
    expect(await within(queue).findByText('领取邮箱')).toBeInTheDocument();
    expect(mocks.logs).not.toHaveBeenCalled();
    expect(mocks.connect).toHaveBeenLastCalledWith(expect.objectContaining({ logBacklog: false }));
    fireEvent.click(screen.getByRole('button', { name: /查看日志/ }));
    expect(await screen.findByText('正在读取历史日志…')).toHaveAttribute('role', 'status');
    expect(mocks.logs).toHaveBeenCalledWith('d1', { limit: 20000 }, expect.any(AbortSignal));
    act(() => {
      setConnected(true);
      emit({ type: 'log_backlog', device_id: 'd1', entries: [entry(20, '实时日志')], replace: true });
    });
    await act(async () => finishLogs({ entries: [entry(2, '较早的 HTTP 日志')] }));
    expect(screen.getByText('实时日志')).toBeInTheDocument();
    expect(screen.queryByText('较早的 HTTP 日志')).not.toBeInTheDocument();
  });

  it('retries a history error in the pane and reloads the open device on a fresh snapshot', async () => {
    const snapshot = { ...empty, devices: [device], queues: { d1: [] } };
    mocks.snapshot.mockResolvedValue(snapshot);
    mocks.logs.mockRejectedValueOnce(new Error('历史记录暂不可用'))
      .mockResolvedValueOnce({ entries: [entry(1, '首次读取内容')] })
      .mockResolvedValueOnce({ entries: [entry(1, '重连后内容')] });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: /查看日志/ }));
    expect(await screen.findByText('历史记录暂不可用')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '重试读取' }));
    expect(await screen.findByText('首次读取内容')).toBeInTheDocument();

    act(() => emit({ ...snapshot, type: 'snapshot' }));
    expect(await screen.findByText('重连后内容')).toBeInTheDocument();
    expect(screen.queryByText('首次读取内容')).not.toBeInTheDocument();
    expect(mocks.logs.mock.calls.map(([id]) => id)).toEqual(['d1', 'd1', 'd1']);
  });

  it('shows initial loading and fetch failure, then supports retry', async () => {
    mocks.snapshot.mockRejectedValue(new Error('backend unavailable'));
    render(<App />);
    expect(await screen.findByText('正在加载控制台…')).toHaveAttribute('role', 'status');
    expect(await screen.findByText('backend unavailable')).toBeInTheDocument();
    mocks.snapshot.mockResolvedValue(empty);
    fireEvent.click(screen.getByRole('button', { name: '重新加载' }));
    await waitFor(() => expect(screen.queryByText('backend unavailable')).not.toBeInTheDocument());
  });

  it('switches the Astryx root theme and preserves missed schedule notifications', async () => {
    // Pre-mark guide dismissed so we inspect empty Home directly.
    localStorage.setItem(
      'yys-console-guide-progress',
      JSON.stringify({ completed: false, dismissed: true, currentStep: 0 }),
    );
    render(<App />);
    await screen.findByText('还没有连接模拟器');
    fireEvent.click(screen.getByRole('button', { name: '深色模式' }));
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark');
    expect(localStorage.getItem('yys-console-theme')).toBe('dark');
    act(() =>
      emit({
        type: 'schedule_missed',
        kind: 'schedule',
        rule_id: 'r1',
        name: 'Daily',
        device_id: 'd1',
        missed_at: 'yesterday',
        reason: 'closed',
      }),
    );
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ type: 'error' }));
  });

  it('keeps a bounded sorted ring across overlapping replay batches', () => {
    const existing = Array.from({ length: 20000 }, (_, i) => entry(i + 1));
    const merged = mergeLogEntries(existing, [entry(19999), entry(20001), entry(20002)]);
    expect(merged).toHaveLength(20000);
    expect(merged[0].seq).toBe(3);
    expect(merged.at(-1)?.seq).toBe(20002);
    expect(new Set(merged.map((e) => e.seq)).size).toBe(20000);
    const appended = mergeLogEntries(merged, [entry(20003), entry(20004)]);
    expect(appended).toHaveLength(20000);
    expect(appended[0].seq).toBe(5);
    expect(appended.at(-1)?.seq).toBe(20004);
    expect(mergeLogEntries(appended, [entry(20004), entry(10000)])).toBe(appended);
  });
});
