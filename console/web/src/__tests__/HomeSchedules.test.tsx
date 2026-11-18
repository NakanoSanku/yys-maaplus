import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Device, SchedulesState } from '../api/types';

const mocks = vi.hoisted(() => ({
  getAuthStatus: vi.fn(),
  getSnapshot: vi.fn(),
  getUiConfig: vi.fn(),
  connect: vi.fn(),
  getQueue: vi.fn(),
  getLogs: vi.fn(),
  setScheduleEnabled: vi.fn(),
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
    getAuthStatus: mocks.getAuthStatus,
    getSnapshot: mocks.getSnapshot,
    getUiConfig: mocks.getUiConfig,
    getQueue: mocks.getQueue,
    getLogs: mocks.getLogs,
    setScheduleEnabled: mocks.setScheduleEnabled,
    screenshotUrl: (deviceId: string) => `/api/devices/${deviceId}/screenshot`,
  },
  connectConsoleWs: (...args: unknown[]) => mocks.connect(...args),
}));

import App from '../App';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';

const DEVICE: Device = {
  id: 'd1',
  name: '主机',
  serial: '127.0.0.1:16384',
  adb_path: 'adb',
  config_file: 'config.toml',
  identity: 'id-d1',
  enabled: true,
  safe_mode: false,
  last_error: '',
  queue_length: 0,
  pending_count: 0,
  next_schedule_at: '',
  worker: {
    device_id: 'd1',
    state: 'idle',
    last_error: '',
    current_item: null,
    has_screenshot: false,
    last_screenshot_at: '',
  },
} as Device;

const SCHEDULES: SchedulesState = {
  rules: [],
  missed: [],
  foster: {
    auto_refoster: false,
    device_id: 'd1',
    auto_start: true,
    last_triggered_due: '',
    missed_due_at: '',
    exists: false,
    path: '',
    next_due_epoch: 0,
    next_due_at: '',
    reason: '',
  },
};

describe('Home schedules section', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.getAuthStatus.mockResolvedValue({ lan: false, remote: false, paired: true, can_admin: true });
    mocks.getUiConfig.mockResolvedValue(DEFAULT_UI_CONFIG);
    mocks.connect.mockReturnValue(() => {});
    mocks.getQueue.mockResolvedValue({ items: [] });
    mocks.getLogs.mockResolvedValue({ entries: [] });
    mocks.getSnapshot.mockResolvedValue({ devices: [DEVICE], tasks: [], presets: [], schedules: SCHEDULES, queues: { d1: [] } });
  });

  afterEach(() => cleanup());

  it('定时计划 is a section of the home page with the rule list only', async () => {
    render(<App />);

    const workspace = await screen.findByTestId('home-device-workspace');
    const section = await screen.findByTestId('schedules-view');
    expect(workspace).toContainElement(section);
    expect(within(section).getByRole('button', { name: '新建计划' })).toBeInTheDocument();
    expect(within(section).getByText('我的计划')).toBeInTheDocument();
    // Removed pages and cards stay removed.
    for (const name of ['计划', '记录', '时间轴', '查看完整时间轴']) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument();
    }
    expect(screen.queryByTestId('next-up-card')).not.toBeInTheDocument();
  });

  it('keeps the saved toggle when a snapshot started earlier finishes late', async () => {
    const rule: SchedulesState['rules'][number] = {
      id: 'morning', name: '早间邮箱', device_id: 'd1', enabled: true,
      kind: 'daily', time_hhmm: '08:00', weekdays: [0], interval_minutes: 1, run_at: '',
      target_type: 'task', target_key: 'mail', times: 1, options: {}, auto_start: true,
      next_run_at: '2026-11-23T08:00:00+08:00', last_run_at: '', missed_at: '', missed_reason: '', last_error: '',
    };
    const oldSnapshot = { devices: [DEVICE], tasks: [], presets: [], schedules: { ...SCHEDULES, rules: [rule] }, queues: { d1: [] } };
    mocks.getSnapshot.mockResolvedValue(oldSnapshot);
    mocks.setScheduleEnabled.mockResolvedValue({ ...rule, enabled: false, next_run_at: '' });
    render(<App />);
    const toggle = await screen.findByRole('switch', { name: '启用 早间邮箱' });
    expect(toggle).toBeChecked();

    let finishSnapshot!: (snapshot: typeof oldSnapshot) => void;
    mocks.getSnapshot.mockImplementationOnce(() => new Promise((resolve) => { finishSnapshot = resolve; }));
    act(() => mocks.connect.mock.calls.at(-1)?.[0].onEvent({ type: 'devices_updated' }));
    expect(finishSnapshot).toBeTypeOf('function');

    fireEvent.click(toggle);
    await waitFor(() => expect(screen.getByText('已暂停')).toBeInTheDocument());
    expect(mocks.setScheduleEnabled).toHaveBeenCalledExactlyOnceWith('morning', false);
    await act(async () => finishSnapshot(oldSnapshot));
    expect(toggle).not.toBeChecked();
  });
});
