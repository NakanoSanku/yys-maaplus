import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Device, SchedulesState } from '../api/types';

const mocks = vi.hoisted(() => ({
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
    getAuthStatus: mocks.getAuthStatus,
    getSnapshot: mocks.getSnapshot,
    getUiConfig: mocks.getUiConfig,
    getQueue: mocks.getQueue,
    getLogs: mocks.getLogs,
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
});
