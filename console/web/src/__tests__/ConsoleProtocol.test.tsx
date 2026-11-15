import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ConsoleSnapshot, ConsoleWsEvent, LogEntry } from '../api/types';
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
}));

vi.mock('../api/client', () => ({
  consoleApi: {
    getSnapshot: mocks.snapshot,
    getUiConfig: mocks.uiConfig,
    getQueue: mocks.queue,
    getLogs: mocks.logs,
    listSchedules: mocks.schedules,
    discoverDevices: mocks.discover,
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
  mocks.connect.mockImplementation(({ onEvent }) => {
    emit = onEvent;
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
    await screen.findByText('3 / 3 条');
    expect(screen.getAllByTestId('virtualized-log-row')).toHaveLength(3);
    act(() => emit({ type: 'log_backlog', device_id: 'd1', entries: [entry(1, 'new-server')], replace: true }));
    expect(screen.getByText('1 / 1 条')).toBeInTheDocument();
    expect(screen.getByText('new-server')).toBeInTheDocument();
    expect(screen.queryByText('line-3')).not.toBeInTheDocument();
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
  });
});
