import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { readThemePreference } from '../guide/storage';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';

const mocks = vi.hoisted(() => ({
  getAuthStatus: vi.fn(),
  pair: vi.fn(),
  getLanInfo: vi.fn(),
  revokeAllSessions: vi.fn(),
  snapshot: vi.fn(),
  getUiConfig: vi.fn(),
  saveUiConfig: vi.fn(),
  getQueue: vi.fn(),
  getLogs: vi.fn(),
  connect: vi.fn(),
  controlDevice: vi.fn(),
  globalControl: vi.fn(),
  updateDevice: vi.fn(),
  enqueue: vi.fn(),
  reorderQueue: vi.fn(),
  removeQueueItem: vi.fn(),
  retryQueueItem: vi.fn(),
  clearQueue: vi.fn(),
  listPresets: vi.fn(),
  applyPreset: vi.fn(),
  savePreset: vi.fn(),
  deletePreset: vi.fn(),
  capture: vi.fn(),
  clearLogs: vi.fn(),
  getConfig: vi.fn(),
  discoverDevices: vi.fn(),
  toast: vi.fn(),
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
    pair: mocks.pair,
    getLanInfo: mocks.getLanInfo,
    revokeAllSessions: mocks.revokeAllSessions,
    getSnapshot: mocks.snapshot,
    getUiConfig: mocks.getUiConfig,
    saveUiConfig: mocks.saveUiConfig,
    getQueue: mocks.getQueue,
    getLogs: mocks.getLogs,
    controlDevice: mocks.controlDevice,
    globalControl: mocks.globalControl,
    updateDevice: mocks.updateDevice,
    enqueue: mocks.enqueue,
    reorderQueue: mocks.reorderQueue,
    removeQueueItem: mocks.removeQueueItem,
    retryQueueItem: mocks.retryQueueItem,
    clearQueue: mocks.clearQueue,
    listPresets: mocks.listPresets,
    applyPreset: mocks.applyPreset,
    savePreset: mocks.savePreset,
    deletePreset: mocks.deletePreset,
    captureScreenshot: mocks.capture,
    clearLogs: mocks.clearLogs,
    getConfig: mocks.getConfig,
    discoverDevices: mocks.discoverDevices,
    screenshotUrl: (id: string, v?: string | number, preview = false) =>
      `/api/devices/${id}/screenshot?v=${v ?? ''}${preview ? '&preview=true' : ''}`,
    logsDownloadUrl: (id: string) => `/api/devices/${id}/logs/download`,
    failureImageUrl: (id: string, runId: string, reportId: string) =>
      `/api/devices/${id}/logs/failure-image?run_id=${runId}&report_id=${reportId}`,
  },
  connectConsoleWs: (...args: unknown[]) => mocks.connect(...args),
}));

vi.mock('@astryxdesign/core/Toast', async () => {
  const actual = await vi.importActual<typeof import('@astryxdesign/core/Toast')>('@astryxdesign/core/Toast');
  return { ...actual, useToast: () => mocks.toast };
});

import App from '../App';
import type { QueueItem, WorkerSnapshot } from '../api/types';
import { ControlsBar } from '../components/ControlsBar';
import { MobileDeviceSelector } from '../components/MobileDeviceSelector';
import { QueuePanel } from '../components/QueuePanel';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { encodeQrMatrix, renderQrPathD } from '../utils/qrSvg';
import { DevicesDiscoveryView } from '../views/DevicesDiscoveryView';
import { StrictMode } from 'react';

function makeDevice(id: string, name: string, safeMode = false) {
  return {
    id,
    name,
    serial: '127.0.0.1:16384',
    adb_path: 'adb',
    config_file: safeMode ? 'config.live.toml' : 'config.toml',
    identity: `id-${id}`,
    enabled: true,
    safe_mode: safeMode,
    queue_length: 0,
    pending_count: 0,
    next_schedule_at: '',
    last_error: '',
    worker: {
      device_id: id,
      state: 'idle' as const,
      last_error: '',
      current_item: null,
      has_screenshot: true,
      last_screenshot_at: '2026-11-14T12:00:00+08:00',
    },
  };
}

const SAMPLE_TASKS = [
  {
    key: 'daily',
    name: '一键日常',
    category: 'routine' as const,
    scene: '日常总管',
    takes_times: false,
    enabled_by_default: true,
    start_hint: '从庭院开始',
    supports_options: false,
  },
  {
    key: 'solo',
    name: '单人御魂',
    category: 'battle' as const,
    scene: '御魂',
    takes_times: true,
    enabled_by_default: true,
    start_hint: '组队或挑战界面',
    supports_options: true,
  },
];

const EMPTY_SCHEDULES = {
  rules: [],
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
  missed: [],
};

const originalMatchMedia = window.matchMedia;
let mockViewportWidth = 1280;
const mediaListeners = new Set<() => void>();

function installViewportMock(width: number) {
  mockViewportWidth = width;
  Object.defineProperty(window, 'innerWidth', {
    configurable: true,
    writable: true,
    value: width,
  });
  Object.defineProperty(window, 'matchMedia', {
    configurable: true,
    writable: true,
    value: (query: string): MediaQueryList => {
      const computeMatches = () => {
        const maxMatch = query.match(/\(max-width:\s*(\d+)px\)/);
        const minMatch = query.match(/\(min-width:\s*(\d+)px\)/);
        const ltMatch = query.match(/\(width\s*<\s*(\d+)px\)/);
        const lteMatch = query.match(/\(width\s*<=\s*(\d+)px\)/);
        const gtMatch = query.match(/\(width\s*>\s*(\d+)px\)/);
        const gteMatch = query.match(/\(width\s*>=\s*(\d+)px\)/);
        let matches = true;
        if (maxMatch) matches = matches && mockViewportWidth <= Number(maxMatch[1]);
        if (minMatch) matches = matches && mockViewportWidth >= Number(minMatch[1]);
        if (ltMatch) matches = matches && mockViewportWidth < Number(ltMatch[1]);
        if (lteMatch) matches = matches && mockViewportWidth <= Number(lteMatch[1]);
        if (gtMatch) matches = matches && mockViewportWidth > Number(gtMatch[1]);
        if (gteMatch) matches = matches && mockViewportWidth >= Number(gteMatch[1]);
        return matches;
      };
      const mql: MediaQueryList = {
        get matches() {
          return computeMatches();
        },
        media: query,
        onchange: null,
        addListener: (cb: ((this: MediaQueryList, ev: MediaQueryListEvent) => unknown) | null) => {
          if (cb) mediaListeners.add(cb as () => void);
        },
        removeListener: (cb: ((this: MediaQueryList, ev: MediaQueryListEvent) => unknown) | null) => {
          if (cb) mediaListeners.delete(cb as () => void);
        },
        addEventListener: (_type: string, cb: EventListenerOrEventListenerObject) => {
          if (typeof cb === 'function') mediaListeners.add(cb as () => void);
        },
        removeEventListener: (_type: string, cb: EventListenerOrEventListenerObject) => {
          if (typeof cb === 'function') mediaListeners.delete(cb as () => void);
        },
        dispatchEvent: () => true,
      };
      return mql;
    },
  });
}

function setViewportAndNotify(width: number) {
  mockViewportWidth = width;
  Object.defineProperty(window, 'innerWidth', {
    configurable: true,
    writable: true,
    value: width,
  });
  mediaListeners.forEach((cb) => cb());
}

function BreakpointProbe() {
  const bp = useBreakpoint();
  return <div data-testid="bp-probe">{`${bp.tier}|${bp.isPhone}|${bp.isTablet}|${bp.isDesktop}`}</div>;
}

describe('Mobile layout and LAN pairing flows', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    localStorage.clear();
    mediaListeners.clear();
    window.history.replaceState(null, '', '/');
    installViewportMock(1280);

    mocks.getAuthStatus.mockResolvedValue({
      lan: false,
      remote: false,
      paired: true,
      can_admin: true,
    });
    mocks.pair.mockResolvedValue({ ok: true, lan: true, remote: true, paired: true, can_admin: false });
    mocks.getLanInfo.mockResolvedValue({
      lan: false,
      urls: [],
      session_count: 0,
    });
    mocks.revokeAllSessions.mockResolvedValue({
      lan: true,
      urls: ['http://192.168.1.50:8765/?pair=newtok'],
      session_count: 0,
    });
    mocks.snapshot.mockResolvedValue({
      tasks: SAMPLE_TASKS,
      devices: [makeDevice('d1', '主机', false)],
      presets: [],
      schedules: EMPTY_SCHEDULES,
      queues: { d1: [] },
    });
    mocks.getUiConfig.mockResolvedValue(DEFAULT_UI_CONFIG);
    mocks.getQueue.mockResolvedValue({ items: [] });
    mocks.getLogs.mockResolvedValue({ entries: [] });
    mocks.connect.mockReturnValue(() => {});
    mocks.capture.mockResolvedValue({ captured: true, skipped: false, captured_at: '2026-11-14T12:05:00+08:00' });
    mocks.getConfig.mockResolvedValue({
      path: 'config.toml',
      exists: true,
      has_backup: false,
      raw_toml: '[device]\nserial = "127.0.0.1:16384"\n',
      settings: { device: { serial: '127.0.0.1:16384' }, guards: {}, shop: {} },
      validation_error: '',
    });
  });

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    Object.defineProperty(window, 'matchMedia', {
      configurable: true,
      writable: true,
      value: originalMatchMedia,
    });
    window.history.replaceState(null, '', '/');
  });

  it('does not reopen the full-screen log sheet on a phone from the remembered desktop preference', async () => {
    localStorage.setItem('yys-console-logs-open', 'true');
    installViewportMock(360);
    render(<App />);
    await screen.findByTestId('mobile-bottom-nav');
    await screen.findByText('查看日志');
    expect(screen.queryByText('实时日志')).not.toBeInTheDocument();
    expect(localStorage.getItem('yys-console-logs-open')).toBe('true');
  });

  it('retains the failure screenshot and selected log when a phone rotates across the breakpoint', async () => {
    installViewportMock(390);
    mocks.getLogs.mockResolvedValue({ entries: [{
      seq: 1, ts: '2026-11-19T10:00:00+08:00', device_id: 'd1', level: 'ERROR',
      task: '探索', logger: 'yys.test', message: '探索结算超时', kind: 'log', run_id: 'run1',
      fields: { report_path: 'runs/run1/failures/failure1/summary.md' },
    }] });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: /^查看日志/ }));
    const drawer = await screen.findByTestId('mobile-log-drawer');
    fireEvent.click(await within(drawer).findByRole('button', { name: /探索结算超时/ }));
    const detail = within(drawer).getByRole('region', { name: '日志详情' });
    fireEvent.click(within(detail).getByRole('button', { name: '查看故障截图' }));
    const viewer = await screen.findByRole('dialog', { name: '故障截图' });
    const screenshot = within(viewer).getByRole('img', { name: '故障截图' });

    act(() => setViewportAndNotify(844));
    expect(screen.queryByTestId('mobile-bottom-nav')).not.toBeInTheDocument();
    expect(within(viewer).getByRole('img', { name: '故障截图' })).toBe(screenshot);
    expect(screen.getByTestId('mobile-log-drawer')).toBe(drawer);

    fireEvent.click(within(viewer).getByRole('button', { name: '返回日志' }));
    expect(within(drawer).getByRole('region', { name: '日志详情' })).toBe(detail);
    act(() => setViewportAndNotify(390));
    expect(within(drawer).getByRole('button', { name: /探索结算超时/ })).toHaveAttribute('aria-pressed', 'true');
  });

  it('shows the requeued task when the subsequent device start fails', async () => {
    installViewportMock(390);
    const failed: QueueItem = {
      id: 'retry', task: 'daily', task_name: '一键日常', times: 1, options: {}, status: 'failed', completed: 0,
      error: '等待结算超时', report_path: '', result: null, created_at: '', started_at: '', finished_at: '', schedule_id: '',
    };
    const pending: QueueItem = { ...failed, status: 'pending', error: '' };
    mocks.snapshot.mockResolvedValue({
      tasks: SAMPLE_TASKS, devices: [makeDevice('d1', '主机', false)], presets: [],
      schedules: EMPTY_SCHEDULES, queues: { d1: [failed] },
    });
    mocks.getQueue.mockResolvedValue({ items: [failed] });
    mocks.retryQueueItem.mockImplementation(async () => {
      mocks.getQueue.mockResolvedValue({ items: [pending] });
      return { items: [pending] };
    });
    mocks.controlDevice.mockRejectedValue(new Error('设备暂未连接'));
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: /查看 一键日常 运行结果/ }));
    const sheet = await screen.findByRole('dialog', { name: '一键日常运行结果' });
    fireEvent.click(within(sheet).getByRole('button', { name: '重试并运行' }));

    await waitFor(() => expect(sheet).not.toBeInTheDocument());
    expect(mocks.retryQueueItem).toHaveBeenCalledExactlyOnceWith('d1', 'retry');
    expect(mocks.controlDevice).toHaveBeenCalledExactlyOnceWith('d1', 'start');
    expect(screen.getByTestId('queue-item-retry')).toHaveAttribute('data-status', 'pending');
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({
      type: 'error', body: '任务已重新排队。启动失败，设备暂未连接',
    }));
  });

  it('adds a first task from the phone controls and then offers Start', async () => {
    installViewportMock(320);
    const pending: QueueItem = {
      id: 'first', task: 'daily', task_name: '一键日常', times: 1, options: {}, status: 'pending', completed: 0,
      result: null, error: '', report_path: '', created_at: '', started_at: '', finished_at: '', schedule_id: '',
    };
    mocks.enqueue.mockImplementation(async () => {
      mocks.getQueue.mockResolvedValue({ items: [pending] });
      return { item: pending };
    });
    render(<App />);
    const controls = within(await screen.findByTestId('controls-bar'));
    fireEvent.click(controls.getByRole('button', { name: '添加任务' }));
    const picker = within(await screen.findByTestId('add-task-dialog'));
    fireEvent.click(picker.getByRole('button', { name: /^一键日常/ }));
    fireEvent.click(picker.getByRole('button', { name: '加入队列' }));
    await waitFor(() => expect(controls.getByRole('button', { name: '开始' })).toBeEnabled());
    expect(mocks.enqueue).toHaveBeenCalledExactlyOnceWith('d1', { task: 'daily', times: 1, options: {} });
    expect(mocks.controlDevice).not.toHaveBeenCalled();
  });

  it('opens the latest matching fault run directly from the phone status card', async () => {
    installViewportMock(320);
    const failed: QueueItem = {
      id: 'failed', task: 'solo', task_name: '单人御魂', times: 1, options: {}, status: 'failed', completed: 0,
      result: null, error: '等待结算超时', report_path: '', created_at: '', started_at: '', finished_at: '', schedule_id: '',
      run_id: 'new-failure',
    };
    const device = { ...makeDevice('d1', '主机'), last_error: failed.error,
      last_error_run_id: 'old-failure', last_error_task: failed.task_name };
    mocks.snapshot.mockResolvedValue({ tasks: SAMPLE_TASKS, devices: [device], presets: [],
      schedules: EMPTY_SCHEDULES, queues: { d1: [] } });
    render(<App />);
    const current = within(await screen.findByTestId('current-task-card'));
    act(() => mocks.connect.mock.calls.at(-1)?.[0].onEvent({
      type: 'task_finished', device_id: device.id, device_name: device.name, item: failed,
    }));
    fireEvent.click(current.getByRole('button', { name: '查看故障日志' }));
    expect(await screen.findByTestId('mobile-log-drawer')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: '单人御魂日志' })).toBeInTheDocument();
    await waitFor(() => expect(mocks.getLogs).toHaveBeenCalledWith(
      device.id, { limit: 20000, run_id: failed.run_id }, expect.any(AbortSignal),
    ));
  });

  it('opens a failed device screenshot from the phone notification and returns to settings', async () => {
    installViewportMock(320);
    const other = makeDevice('d2', '备用模拟器');
    mocks.snapshot.mockResolvedValue({ tasks: SAMPLE_TASKS, devices: [makeDevice('d1', '主机'), other], presets: [],
      schedules: EMPTY_SCHEDULES, queues: { d1: [], d2: [] } });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: '设置' }));
    await screen.findByTestId('settings-view');
    const events = mocks.connect.mock.calls.at(-1)?.[0];
    const item: QueueItem = {
      id: 'fault', task: 'solo', task_name: '单人御魂', times: 1, options: {}, status: 'failed', completed: 0,
      result: null, error: '等待结算超时', report_path: 'previous-run/failures/report/summary.md',
      created_at: '', started_at: '', finished_at: '', schedule_id: '', run_id: 'fault-run',
    };
    const finished = { type: 'task_finished', device_id: other.id, device_name: other.name };
    act(() => events.onEvent({ ...finished, item }));
    expect(mocks.toast.mock.lastCall?.[0].endContent.props.label).toBe('查看日志');

    const dismiss = vi.fn();
    mocks.toast.mockReturnValueOnce(dismiss);
    act(() => events.onEvent({ ...finished, item: { ...item, report_path: 'fault-run/failures/report/summary.md' } }));
    const [screenshot, logs] = mocks.toast.mock.lastCall?.[0].endContent.props.children;
    expect(screenshot.props.label).toBe('查看故障截图');
    expect(logs.props.label).toBe('查看日志');
    act(() => screenshot.props.onClick());

    const viewer = within(await screen.findByRole('dialog', { name: '故障截图' }));
    expect(viewer.getByRole('img', { name: '故障截图' })).toHaveAttribute(
      'src', '/api/devices/d2/logs/failure-image?run_id=fault-run&report_id=report',
    );
    expect(dismiss).toHaveBeenCalledOnce();
    expect(mocks.getLogs).not.toHaveBeenCalled();
    fireEvent.click(viewer.getByRole('button', { name: '关闭截图' }));
    expect(screen.queryByRole('dialog', { name: '故障截图' })).not.toBeInTheDocument();
    expect(screen.getByTestId('settings-view')).toBeInTheDocument();
  });

  it('follows the system colour scheme until the user picks a theme', () => {
    const realMatch = window.matchMedia;
    Object.defineProperty(window, 'matchMedia', {
      configurable: true,
      writable: true,
      value: (q: string) => ({ ...realMatch('(min-width: 0px)'), matches: q.includes('prefers-color-scheme: dark'), media: q }),
    });
    expect(readThemePreference()).toBe('dark');
    localStorage.setItem('yys-console-theme', 'light');
    expect(readThemePreference()).toBe('light');
  });

  it('useBreakpoint distinguishes phone (<768), tablet (768-1023), and desktop (>=1024)', () => {
    installViewportMock(360);
    render(<BreakpointProbe />);
    expect(screen.getByTestId('bp-probe')).toHaveTextContent('phone|true|false|false');

    act(() => setViewportAndNotify(800));
    expect(screen.getByTestId('bp-probe')).toHaveTextContent('tablet|false|true|false');

    act(() => setViewportAndNotify(1200));
    expect(screen.getByTestId('bp-probe')).toHaveTextContent('desktop|false|false|true');
  });

  it('opens the last settings category directly on a phone', async () => {
    installViewportMock(320);
    render(<App />);
    const nav = within(await screen.findByTestId('mobile-bottom-nav'));
    fireEvent.click(nav.getByRole('button', { name: '设置' }));
    const trigger = await screen.findByRole('combobox', { name: '设置分类' });
    expect(trigger).toHaveTextContent('设备');
    const scroller = screen.getByTestId('settings-view').closest<HTMLElement>('#astryx-app-shell-main')!;
    scroller.scrollTop = 420;
    fireEvent.click(trigger);
    const categories = within(await screen.findByRole('listbox', { name: '设置分类' }));
    expect(categories.getByRole('option', { name: '消息推送' })).toBeInTheDocument();
    expect(categories.getByRole('option', { name: '手机访问' })).toBeInTheDocument();
    fireEvent.click(categories.getByRole('option', { name: '关于' }));
    expect(await screen.findByTestId('settings-about-card')).toBeInTheDocument();
    expect(trigger).toHaveTextContent('关于');
    expect(scroller.scrollTop).toBe(0);
  });

  it('shows phone device status and opens scanning from the device list', async () => {
    installViewportMock(320);
    const devices = [
      { ...makeDevice('d1', '主号'), pending_count: 2 },
      { ...makeDevice('d2', '备用'), enabled: false },
    ];
    const props = { devices, onRefresh: vi.fn(), onNotify: vi.fn(), onOpenWorkspace: vi.fn() };
    mocks.discoverDevices.mockResolvedValue({ groups: [] });
    const view = (canAdmin: boolean) => (
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <DevicesDiscoveryView {...props} canAdmin={canAdmin} />
      </Theme>
    );
    const { rerender } = render(view(true));
    expect(screen.getByRole('article', { name: '主号' })).toHaveTextContent('待执行 2 项');
    expect(screen.getByRole('article', { name: '备用' })).toHaveTextContent('已停用');

    fireEvent.click(screen.getByRole('button', { name: '扫描设备' }));
    const scan = within(await screen.findByRole('dialog', { name: '发现设备' }));
    expect(await scan.findByText(/未发现在线设备/)).toBeInTheDocument();
    expect(mocks.discoverDevices).toHaveBeenCalledExactlyOnceWith('adb');

    rerender(view(false));
    expect(screen.queryByRole('dialog', { name: '发现设备' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '扫描设备' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '管理 备用' })).not.toBeInTheDocument();
    fireEvent.click(within(screen.getByRole('article', { name: '备用' })).getByRole('button', { name: '进入工作台' }));
    expect(props.onOpenWorkspace).toHaveBeenCalledExactlyOnceWith('d2');
  });

  it('finds a saved phone device by name, address or config and opens its workspace', async () => {
    installViewportMock(320);
    const devices = Array.from({ length: 7 }, (_, index) => makeDevice(`d${index}`, `设备 ${index}`));
    devices.push({ ...makeDevice('reserve', '备用设备'), serial: '127.0.0.1:5567', config_file: 'farming.toml' });
    const openWorkspace = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <DevicesDiscoveryView devices={devices} canAdmin={false} onRefresh={vi.fn()} onNotify={vi.fn()}
        onOpenWorkspace={openWorkspace} />
    </Theme>);
    const search = screen.getByRole('textbox', { name: '搜索已配置设备' });
    for (const value of ['备用', ' 5567 ', 'FARMING.TOML']) {
      fireEvent.change(search, { target: { value } });
      expect(screen.getAllByRole('article')).toHaveLength(1);
      expect(screen.getByRole('article', { name: '备用设备' })).toBeInTheDocument();
    }
    fireEvent.change(search, { target: { value: '没有这个地址' } });
    expect(screen.getByText('没有匹配的设备')).toBeInTheDocument();
    fireEvent.change(search, { target: { value: '' } });
    expect(screen.getAllByRole('article')).toHaveLength(devices.length);
    fireEvent.change(search, { target: { value: '5567' } });
    fireEvent.click(within(screen.getByRole('article', { name: '备用设备' })).getByRole('button', { name: '进入工作台' }));
    expect(openWorkspace).toHaveBeenCalledExactlyOnceWith('reserve');
  });

  it('describes each mobile device status before selecting a different device', async () => {
    installViewportMock(320);
    const active = makeDevice('d1', '当前设备');
    const review = makeDevice('d2', '待检查设备');
    const choose = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <MobileDeviceSelector value="d1" onChange={choose} devices={[
        { ...active, pending_count: 7, worker: { ...active.worker, state: 'running' } },
        { ...review, last_error: '连接超时' },
        { ...makeDevice('d3', '已配置设备'), enabled: false },
      ]} />
    </Theme>);
    const trigger = screen.getByRole('combobox', { name: '切换设备' });
    expect(trigger).toHaveTextContent('当前设备');
    expect(trigger).not.toHaveTextContent('待执行');
    fireEvent.click(trigger);
    const sheet = within(await screen.findByRole('listbox', { name: '切换设备' }));
    const running = sheet.getByRole('option', { name: /当前设备/ });
    expect(running).toHaveTextContent('运行中');
    expect(running).toHaveTextContent('待执行 7 项');
    const needsReview = sheet.getByRole('option', { name: /待检查设备/ });
    expect(needsReview).toHaveTextContent('上次失败');
    expect(sheet.getByRole('option', { name: /已配置设备/ })).toHaveTextContent('已停用');
    fireEvent.click(needsReview);
    expect(choose).toHaveBeenCalledExactlyOnceWith('d2');
  });

  it('distinguishes same-named devices and updates their progress while the picker is open', async () => {
    installViewportMock(320);
    const name = '每日主队长设备名称';
    const first = makeDevice('d1', name);
    const task: QueueItem = {
      id: 'spirit-live', task: 'spirit', task_name: '御灵', status: 'paused', completed: 5, progress_target: 8,
      times: 8, options: {}, result: null, error: '', report_path: '', created_at: '', started_at: '',
      finished_at: '', schedule_id: '', attempt_id: 'current-attempt',
    };
    const second = {
      ...makeDevice('d2', name), serial: '127.0.0.1:16416', pending_count: 1,
      worker: { ...makeDevice('d2', name).worker, state: 'paused' as const, current_item: task },
    };
    const alias = makeDevice('d3', name);
    mocks.snapshot.mockResolvedValue({ tasks: SAMPLE_TASKS, devices: [first, second, alias], presets: [],
      schedules: EMPTY_SCHEDULES, queues: { d1: [], d2: [task], d3: [] } });
    render(<App />);

    const controls = await screen.findByTestId('controls-bar');
    const trigger = within(controls).getByRole('combobox', { name: '切换设备' });
    expect(trigger).toHaveTextContent('d1 · 每日主队长设备名称');
    const events = mocks.connect.mock.calls.at(-1)?.[0];
    expect(events).toBeDefined();
    act(() => events?.onStatusChange(true));
    fireEvent.click(trigger);
    const picker = within(await screen.findByRole('listbox', { name: '切换设备' }));
    expect(picker.getByRole('option', { name: /d3/ })).toHaveTextContent(name);
    const other = () => picker.getByRole('option', { name: /127\.0\.0\.1:16416/ });
    expect(other()).toHaveTextContent('御灵');
    expect(other()).toHaveTextContent('5 / 8 次');
    expect(other()).toHaveTextContent('待执行 1 项');

    const updated = { ...task, completed: 6 };
    act(() => {
      events?.onEvent({ type: 'device_state', ...second.worker, current_item: updated });
      events?.onEvent({ type: 'queue_updated', device_id: 'd2', items: [updated] });
    });
    expect(other()).toHaveTextContent('6 / 8 次');
    expect(other()).not.toHaveTextContent('待执行');
    fireEvent.click(other());
    expect(trigger).toHaveTextContent('127.0.0.1:16416');
    expect(controls).toHaveTextContent('6 / 8 次');
    expect(within(controls).getByRole('button', { name: '继续' })).toBeInTheDocument();
  });

  it('searches a long phone device list by name, address or id and keeps the selected status', async () => {
    installViewportMock(320);
    const devices = Array.from({ length: 9 }, (_, index) => ({
      ...makeDevice(`phone-${index + 1}`, index === 1 || index === 8 ? '夜间任务机' : `模拟器 ${index + 1}`),
      serial: `127.0.0.1:${16401 + index}`,
      enabled: index !== 8,
    }));
    mocks.snapshot.mockResolvedValue({ tasks: SAMPLE_TASKS, devices, presets: [], schedules: EMPTY_SCHEDULES, queues: {} });
    render(<App />);

    const controls = within(await screen.findByTestId('controls-bar'));
    fireEvent.click(controls.getByRole('button', { name: /切换设备/ }));
    const picker = within(await screen.findByRole('listbox', { name: '切换设备' }));
    const search = screen.getByPlaceholderText('搜索名称、地址或编号');
    fireEvent.change(search, { target: { value: '夜间任务机' } });
    expect(picker.getAllByRole('option')).toHaveLength(2);
    fireEvent.change(search, { target: { value: 'phone-2' } });
    expect(picker.getByRole('option')).toHaveTextContent('127.0.0.1:16402');
    fireEvent.change(search, { target: { value: '不存在的设备' } });
    expect(picker.getByText('没有匹配的设备')).toBeInTheDocument();
    fireEvent.change(search, { target: { value: '16409' } });
    const result = picker.getByRole('option');
    expect(result).toHaveTextContent('已停用');
    fireEvent.click(result);

    expect(controls.getByRole('button', { name: /切换设备/ })).toHaveTextContent('127.0.0.1:16409');
    expect(screen.getByTestId('current-task-card')).toHaveTextContent('已停用');
    expect(controls.getByRole('button', { name: '开始' })).toHaveAttribute('aria-disabled', 'true');
  });

  it('locates the current attempt in a long queue even when results or search hide it', async () => {
    installViewportMock(320);
    const waiting: QueueItem = {
      id: 'waiting', task: 'daily', task_name: '一键日常', status: 'pending', completed: 0,
      times: 1, options: {}, result: null, error: '', report_path: '', created_at: '',
      started_at: '', finished_at: '', schedule_id: '',
    };
    const current: QueueItem = {
      ...waiting, id: 'spirit-live', task: 'spirit', task_name: '御灵', status: 'paused',
      attempt_id: 'active-attempt', run_id: 'active-run', times: 8, progress_target: 8, completed: 3,
    };
    const finished: QueueItem = { ...waiting, id: 'finished', task_name: '已完成的日常', status: 'done' };
    const device = makeDevice('d1', '手机队列');
    const worker = {
      ...device.worker, state: 'paused' as const,
      current_item: { ...current, attempt_id: 'earlier-attempt' },
    };
    const items = [...Array.from({ length: 25 }, (_, i) => ({ ...waiting, id: `waiting-${i}` })), current, finished];
    mocks.snapshot.mockResolvedValue({ tasks: SAMPLE_TASKS, devices: [{ ...device, worker }], presets: [],
      schedules: EMPTY_SCHEDULES, queues: { d1: items } });
    mocks.getQueue.mockResolvedValue({ items });
    render(<App />);

    const controls = within(await screen.findByTestId('controls-bar'));
    expect(controls.queryByRole('button', { name: '定位当前任务' })).not.toBeInTheDocument();
    const events = mocks.connect.mock.calls.at(-1)?.[0];
    act(() => {
      events.onStatusChange(true);
      events.onEvent({ type: 'device_state', ...worker, current_item: current });
    });
    const locate = controls.getByRole('button', { name: '定位当前任务' });
    const panel = within(screen.getByTestId('queue-panel'));
    fireEvent.change(panel.getByRole('textbox', { name: '搜索队列' }), { target: { value: '日常' } });
    expect(panel.queryByTestId('queue-item-spirit-live')).not.toBeInTheDocument();
    fireEvent.click(panel.getByRole('radio', { name: '已结束 1' }));
    fireEvent.change(panel.getByRole('textbox', { name: '搜索队列' }), { target: { value: '已完成' } });
    expect(panel.getByTestId('queue-item-finished')).toBeInTheDocument();

    fireEvent.click(locate);
    expect(panel.getByRole('radio', { name: '当前任务 26' })).toHaveAttribute('aria-checked', 'true');
    expect(panel.getByRole('textbox', { name: '搜索队列' })).toHaveValue('');
    expect(panel.getByTestId('queue-item-spirit-live')).toHaveFocus();
    expect(panel.queryByTestId('queue-item-waiting-24')).not.toBeInTheDocument();

    fireEvent.change(panel.getByRole('textbox', { name: '搜索队列' }), { target: { value: '御灵' } });
    fireEvent.click(panel.getByRole('radio', { name: '已结束 1' }));
    expect(panel.getByRole('textbox', { name: '搜索队列' })).toHaveValue('已完成');
    fireEvent.click(locate);
    expect(panel.getByRole('textbox', { name: '搜索队列' })).toHaveValue('御灵');
    expect(panel.getByTestId('queue-item-spirit-live')).toHaveFocus();
    expect(mocks.controlDevice).not.toHaveBeenCalled();
  });

  it('opens a first-time phone device at the top of its workspace', async () => {
    installViewportMock(320);
    const devices = [makeDevice('d1', '设备一'), makeDevice('d2', '设备二')];
    mocks.snapshot.mockResolvedValue({ tasks: SAMPLE_TASKS, devices, presets: [], schedules: EMPTY_SCHEDULES,
      queues: { d1: [], d2: [] } });
    render(<App />);

    const workspace = await screen.findByTestId('home-device-workspace');
    const main = workspace.closest<HTMLElement>('#astryx-app-shell-main')!;
    const selector = within(workspace).getByRole('combobox', { name: '切换设备' });
    main.scrollTop = 780;
    fireEvent.click(selector);
    const list = within(await screen.findByRole('listbox', { name: '切换设备' }));
    fireEvent.click(list.getByRole('option', { name: /设备二/ }));
    expect(selector).toHaveTextContent('设备二');
    expect(main.scrollTop).toBe(0);
  });

  it('keeps the selected device busy while another device finishes its start request', async () => {
    installViewportMock(320);
    const first = makeDevice('d1', '设备一');
    const second = makeDevice('d2', '设备二');
    const pending: QueueItem = {
      id: 'mail-1', task: 'mail', task_name: '领取邮箱', times: 1, options: {}, status: 'pending', completed: 0,
      result: null, error: '', report_path: '', created_at: '', started_at: '', finished_at: '', schedule_id: '',
    };
    const queues: Record<string, QueueItem[]> = { d1: [pending], d2: [{ ...pending, id: 'mail-2' }] };
    const replies = new Map<string, (snapshot: WorkerSnapshot) => void>();
    mocks.snapshot.mockResolvedValue({ tasks: SAMPLE_TASKS, devices: [first, second], presets: [], schedules: EMPTY_SCHEDULES, queues });
    mocks.getQueue.mockImplementation(async (deviceId: string) => ({ items: queues[deviceId] }));
    mocks.controlDevice.mockImplementation((deviceId: string) => new Promise((resolve) => replies.set(deviceId, resolve)));
    render(<App />);

    const controls = await screen.findByTestId('controls-bar');
    act(() => mocks.connect.mock.calls.at(-1)?.[0].onStatusChange(true));
    fireEvent.click(within(controls).getByRole('button', { name: '开始' }));
    expect(controls.querySelector('button[aria-busy="true"]')).toBeInTheDocument();
    fireEvent.click(within(controls).getByRole('combobox', { name: '切换设备' }));
    const picker = await screen.findByRole('listbox', { name: '切换设备' });
    fireEvent.click(within(picker).getByRole('option', { name: /设备二/ }));
    fireEvent.click(within(controls).getByRole('button', { name: '开始' }));
    expect(replies.has('d2')).toBe(true);

    await act(async () => replies.get('d1')?.({ ...first.worker, state: 'starting' }));
    expect(controls.querySelector('button[aria-busy="true"]')).toBeInTheDocument();
    await act(async () => replies.get('d2')?.({ ...second.worker, state: 'starting' }));
    expect(within(controls).getByRole('button', { name: '启动中…' })).toBeInTheDocument();
    expect(controls.querySelector('button[aria-busy="true"]')).not.toBeInTheDocument();
  });

  it('renders phone bottom tab nav, compact header device selector (>1), card order, fullscreen screenshot viewer, and log drawer', async () => {
    installViewportMock(360);
    mocks.snapshot.mockResolvedValue({
      tasks: SAMPLE_TASKS,
      devices: [makeDevice('d1', '大号', false), makeDevice('d2', '小号', false)],
      presets: [],
      schedules: EMPTY_SCHEDULES,
      queues: { d1: [], d2: [] },
    });
    mocks.getLogs.mockResolvedValue({
      entries: [
        {
          seq: 1,
          ts: '2026-11-14T12:00:01+08:00',
          level: 'INFO',
          logger: 'yys.worker',
          task: 'daily',
          event: 'tick',
          message: '这是一条比较长的测试日志信息用于验证移动端自动换行展示效果',
        },
      ],
    });

    render(<App />);
    const bottomNav = await screen.findByTestId('mobile-bottom-nav');
    expect(bottomNav).toBeInTheDocument();
    expect(screen.queryByRole('complementary')).not.toBeInTheDocument();

    const selector = await screen.findByRole('combobox', { name: '切换设备' });
    const controls = screen.getByTestId('controls-bar');
    expect(controls).toContainElement(selector);
    expect(controls.closest('.mobile-control-dock')?.nextElementSibling).toBe(screen.getByTestId('current-task-card'));

    // The queue has room on screen until the user opens the preview.
    const workspace = screen.getByTestId('home-device-workspace');
    expect(workspace).not.toHaveTextContent('常用任务');
    expect(within(workspace).getByRole('link', { name: '定时计划' })).toHaveAttribute('href', '#home-schedules');
    const preview = screen.getByRole('button', { name: '画面预览' });
    const logsEntry = screen.getByRole('button', { name: /查看日志/ });
    expect(logsEntry.compareDocumentPosition(screen.getByTestId('queue-panel')) &
      Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(preview).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByTestId('screenshot-card')).not.toBeInTheDocument();

    // Explicit fullscreen screenshot button opens fullscreen dialog
    fireEvent.click(preview);
    expect(preview).toHaveAttribute('aria-expanded', 'true');
    const screenshotCard = within(screen.getByTestId('screenshot-card'));
    expect(screenshotCard.getByRole('img', { name: /当前游戏画面/ }).getAttribute('src')).toContain('&preview=true');
    const refreshToggle = screenshotCard.getByRole('switch', { name: '每 5 秒刷新' });
    fireEvent.click(refreshToggle);
    fireEvent.click(screen.getByRole('button', { name: '全屏查看' }));
    const fullscreen = within(await screen.findByRole('dialog', { name: '大号 · 游戏画面' }));
    const fullImage = fullscreen.getByRole('img', { name: /全屏游戏画面/ });
    expect(fullImage.getAttribute('src')).not.toContain('preview=true');
    Object.defineProperties(fullImage, { naturalWidth: { value: 1280 }, naturalHeight: { value: 720 } });
    fireEvent.load(fullImage);
    fireEvent.click(fullscreen.getByRole('button', { name: '原始尺寸' }));
    expect(fullscreen.getByRole('region', { name: '可滚动的原尺寸画面' })).toContainElement(fullImage);
    expect(fullImage).toHaveStyle({ width: '1280px', height: '720px' });
    fireEvent.click(fullscreen.getByRole('button', { name: '适应屏幕' }));
    expect(fullImage.style.width).toBe('');
    expect(screenshotCard.queryByRole('img', { name: /当前游戏画面/, hidden: true })).not.toBeInTheDocument();
    const fullscreenToggle = fullscreen.getByRole('switch', { name: '每 5 秒刷新' });
    expect(fullscreenToggle).toBeChecked();
    fireEvent.click(fullscreenToggle);
    fireEvent.click(screen.getByRole('button', { name: '关闭' }));
    expect(refreshToggle).not.toBeChecked();
    fireEvent.click(preview);
    expect(screen.queryByTestId('screenshot-card')).not.toBeInTheDocument();

    // Log drawer opens and filters are collapsed behind "筛选" button
    fireEvent.click(logsEntry);
    expect(await screen.findByTestId('mobile-log-drawer')).toBeInTheDocument();
    expect(screen.queryByPlaceholderText('筛选关键词或任务名...')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '筛选' }));
    expect(await screen.findByPlaceholderText('筛选关键词或任务名...')).toBeInTheDocument();

    // Local administrator also has the developer workspace; remote sessions do not.
    expect(Array.from(bottomNav.querySelectorAll('button')).map((b) => b.textContent)).toEqual(['首页', '设置', '开发者']);
  });

  it('queues contextual tips strictly one at a time in priority order', async () => {
    installViewportMock(1280);
    mocks.snapshot.mockResolvedValue({
      tasks: SAMPLE_TASKS,
      devices: [makeDevice('d1', '主机', true)],
      presets: [],
      schedules: EMPTY_SCHEDULES,
      queues: { d1: [] },
    });

    render(<App />);
    // Safe trial no longer has a banner of its own: start_button is the first tip, alone.
    expect(await screen.findByTestId('contextual-tip-start_button')).toBeInTheDocument();
    expect(screen.queryByTestId('contextual-tip-safe_mode')).not.toBeInTheDocument();
    expect(screen.queryByTestId('contextual-tip-quick_actions')).not.toBeInTheDocument();

    // Dismiss start_button -> no further home tip (the 常用任务 tip went with its cards)
    fireEvent.click(screen.getByRole('button', { name: /不再提示/ }));
    await waitFor(() => expect(screen.queryByTestId('contextual-tip-start_button')).not.toBeInTheDocument());
    expect(screen.queryByTestId('contextual-tip-quick_actions')).not.toBeInTheDocument();
  });

  it('automatically strips ?pair= from URL, calls pair endpoint, and handles unpaired PairingGate', async () => {
    installViewportMock(360);
    window.history.replaceState(null, '', '/?pair=secret-pair-token-xyz&foo=1');
    mocks.getAuthStatus
      .mockResolvedValue({ lan: true, remote: true, paired: true, can_admin: false });

    render(<App />);
    await waitFor(() => {
      expect(mocks.pair).toHaveBeenCalledWith('secret-pair-token-xyz');
    });
    expect(window.location.search).toBe('?foo=1');
    expect(await screen.findByTestId('home-device-workspace')).toBeInTheDocument();
  });

  it('shows PairingGate when remote session is unpaired and authenticates via manual token submit', async () => {
    installViewportMock(360);
    mocks.getAuthStatus
      .mockResolvedValueOnce({ lan: true, remote: true, paired: false, can_admin: false })
      .mockResolvedValueOnce({ lan: true, remote: true, paired: true, can_admin: false });

    render(<App />);
    expect(await screen.findByTestId('pairing-gate')).toBeInTheDocument();
    expect(mocks.snapshot).not.toHaveBeenCalled();
    expect(mocks.connect).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText('配对链接或令牌'), { target: { value: 'manual-tok' } });
    fireEvent.click(screen.getByRole('button', { name: '立即配对' }));

    await waitFor(() => {
      expect(mocks.pair).toHaveBeenCalledWith('manual-tok');
    });
    expect(await screen.findByTestId('home-device-workspace')).toBeInTheDocument();
  });

  it('uses the token from a pasted pairing link and keeps malformed links in the form', async () => {
    installViewportMock(320);
    mocks.getAuthStatus
      .mockResolvedValueOnce({ lan: true, remote: true, paired: false, can_admin: false })
      .mockResolvedValue({ lan: true, remote: true, paired: true, can_admin: false });

    render(<App />);
    const input = await screen.findByLabelText('配对链接或令牌');
    const submit = screen.getByRole('button', { name: '立即配对' });
    expect(input).toHaveAttribute('type', 'password');
    fireEvent.change(input, { target: { value: 'http://192.0.2.40:8765/?pair=first&pair=second' } });
    expect(screen.getByText('请粘贴包含令牌的配对链接，或输入令牌。')).toBeInTheDocument();
    expect(submit).toHaveAttribute('aria-disabled', 'true');
    fireEvent.submit(input.closest('form')!);
    expect(mocks.pair).not.toHaveBeenCalled();

    fireEvent.change(input, { target: { value: '  http://192.0.2.40:8765/?pair=phone-link_token  ' } });
    fireEvent.click(submit);
    expect(await screen.findByTestId('home-device-workspace')).toBeInTheDocument();
    expect(mocks.pair).toHaveBeenCalledExactlyOnceWith('phone-link_token');
    expect(window.location.search).toBe('');
  });

  it('resumes an unsaved phone config in the same section after visiting home', async () => {
    installViewportMock(320);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: '设置' }));
    fireEvent.click(await screen.findByRole('combobox', { name: '设置分类' }));
    const categories = within(await screen.findByRole('listbox', { name: '设置分类' }));
    await act(async () => { fireEvent.click(categories.getByRole('option', { name: '配置' })); });
    await screen.findByRole('combobox', { name: '选卡策略' });
    fireEvent.click(screen.getByRole('button', { name: '连接与保护' }));
    const address = () => screen.getByRole('textbox', { name: '连接地址 (device.serial)' });
    fireEvent.change(address(), { target: { value: '127.0.0.1:16666' } });
    expect(screen.getByText('未保存修改')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '首页' }));
    expect(await screen.findByTestId('home-device-workspace')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '保存配置' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '设置' }));
    expect(address()).toHaveValue('127.0.0.1:16666');
    expect(mocks.getConfig).toHaveBeenCalledOnce();

    fireEvent.click(screen.getByRole('button', { name: '放弃修改' }));
    expect(address()).toHaveValue('127.0.0.1:16384');
    expect(screen.queryByText('未保存修改')).not.toBeInTheDocument();
  });

  it('limits settings categories and admin controls for paired remote sessions', async () => {
    installViewportMock(360);
    mocks.getAuthStatus.mockResolvedValue({
      lan: true,
      remote: true,
      paired: true,
      can_admin: false,
    });
    mocks.snapshot.mockResolvedValue({
      tasks: SAMPLE_TASKS,
      devices: [makeDevice('d1', '主机', true)],
      presets: [],
      schedules: EMPTY_SCHEDULES,
      queues: { d1: [] },
    });

    render(<App />);
    await screen.findByTestId('home-device-workspace');
    // The safe-trial switch (and its "请在电脑上操作" note) is no longer on the home page.
    expect(screen.queryByText(/安全试运行开关限制/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '设置' }));
    expect(await screen.findByTestId('settings-view')).toBeInTheDocument();
    expect(screen.getByText(/设备管理仅限电脑端操作/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('combobox', { name: '设置分类' }));
    const categories = within(await screen.findByRole('listbox', { name: '设置分类' }));
    expect(categories.queryByRole('option', { name: '手机访问' })).not.toBeInTheDocument();
    expect(categories.queryByRole('option', { name: '消息推送' })).not.toBeInTheDocument();
    fireEvent.click(categories.getByRole('option', { name: '配置' }));
    expect(await screen.findByText(/运行参数配置为只读/)).toBeInTheDocument();
    expect(await screen.findByRole('combobox', { name: '选卡策略' })).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(screen.getByRole('button', { name: '连接与保护' }));
    expect(screen.getByRole('textbox', { name: '连接地址 (device.serial)' })).toHaveAttribute('readonly');
    expect(screen.queryByRole('button', { name: '保存配置' })).toBeNull();
  });

  it('shows desktop LAN pairing QR + URLs and revokes all remote sessions on click', async () => {
    installViewportMock(1280);
    mocks.getLanInfo.mockResolvedValue({
      lan: true,
      urls: ['http://192.168.1.50:8765/?pair=tok123'],
      session_count: 2,
    });

    render(<App />);
    await screen.findByTestId('home-device-workspace');
    fireEvent.click(screen.getByRole('button', { name: '设置' }));
    fireEvent.click(await screen.findByRole('button', { name: '手机访问' }));

    expect(await screen.findByTestId('lan-qr-code')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: '手机扫码配对二维码' })).toBeInTheDocument();
    expect(screen.getByText('http://192.168.1.50:8765/?pair=tok123')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '断开所有手机' }));
    await waitFor(() => {
      expect(mocks.revokeAllSessions).toHaveBeenCalledTimes(1);
    });
    expect(await screen.findByText('http://192.168.1.50:8765/?pair=newtok')).toBeInTheDocument();
  });

  it('renders per-row MoreMenu on QueuePanel in phone mode', async () => {
    installViewportMock(360);

    const onRemove = vi.fn();
    render(
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <ControlsBar
          device={makeDevice('d1', '主机', true)}
          snapshot={{
            device_id: 'd1',
            state: 'idle',
            last_error: '',
            current_item: null,
            has_screenshot: false,
            last_screenshot_at: '',
          }}
          isPhone
          canAdmin={false}
          onStart={vi.fn()}
          onPause={vi.fn()}
          onResume={vi.fn()}
          onStop={vi.fn()}
          onSkip={vi.fn()}
          onToggleSafeMode={vi.fn()}
        />
        <QueuePanel
          deviceId="d1"
          isPhone
          items={[
            {
              id: 'q1',
              task: 'daily',
              task_name: '一键日常',
              times: 1,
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
            },
          ]}
          tasks={SAMPLE_TASKS}
          presets={[]}
          onEnqueue={vi.fn()}
          onReorder={vi.fn()}
          onRemove={onRemove}
          onRetry={vi.fn()}
          onClearFinished={vi.fn()}
          onApplyPreset={vi.fn()}
          onSavePreset={vi.fn()}
          onDeletePreset={vi.fn()}
        />
      </Theme>,
    );

    expect(screen.getByRole('button', { name: '操作 一键日常' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '移除 一键日常' })).not.toBeInTheDocument();
  });

  it('uses collapsed SideNav on tablet (768-1023px) without phone bottom tab bar', async () => {
    installViewportMock(820);
    render(<App />);
    expect(await screen.findByTestId('home-device-workspace')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '首页' })).toBeInTheDocument();
    expect(screen.queryByTestId('mobile-bottom-nav')).not.toBeInTheDocument();
  });

  it('opens fullscreen screenshot viewer after 500ms long-press on preview image', async () => {
    installViewportMock(360);
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: '画面预览' }));
    const shotArea = await screen.findByRole('button', { name: '全屏查看游戏画面' });

    fireEvent.pointerDown(shotArea, { button: 0 });
    await act(async () => {
      await new Promise((r) => setTimeout(r, 560));
    });
    fireEvent.pointerUp(shotArea);

    expect(await screen.findByTestId('screenshot-fullscreen-dialog')).toBeInTheDocument();
  });

  it('requests a missing preview on open and retains the image version when refreshing the same task frame', async () => {
    installViewportMock(320);
    const device = makeDevice('d1', '主机', false);
    mocks.snapshot.mockResolvedValue({
      tasks: SAMPLE_TASKS, presets: [], schedules: EMPTY_SCHEDULES, queues: { d1: [] },
      devices: [{ ...device, worker: { ...device.worker, has_screenshot: false, last_screenshot_at: '' } }],
    });
    mocks.capture.mockResolvedValueOnce({ captured: false, skipped: true, reason: 'task_frame_pending', captured_at: '' });
    render(<App />);
    const preview = await screen.findByRole('button', { name: '画面预览' });
    expect(mocks.capture).not.toHaveBeenCalled();
    fireEvent.click(preview);
    expect(await screen.findByText('任务正在获取第一帧，请稍后刷新。')).toHaveAttribute('role', 'alert');
    expect(mocks.capture).toHaveBeenCalledWith('d1', true);

    fireEvent.click(screen.getByRole('button', { name: '刷新画面' }));
    const area = await screen.findByRole('button', { name: '全屏查看游戏画面' });
    fireEvent.click(area);
    const dialog = await screen.findByTestId('screenshot-fullscreen-dialog');
    const firstUrl = dialog.querySelector('img')?.getAttribute('src');
    expect(firstUrl).toContain('2026-11-14T12:05:00');
    expect(mocks.capture).toHaveBeenCalledTimes(2);
    fireEvent.click(within(dialog).getByRole('button', { name: '刷新画面' }));
    await waitFor(() => expect(mocks.capture).toHaveBeenCalledTimes(3));
    expect(dialog.querySelector('img')?.getAttribute('src')).toBe(firstUrl);
  });

  it('retains the fullscreen frame and zoom across rotation and refresh', async () => {
    installViewportMock(320);
    mocks.capture.mockResolvedValue({ captured: true, captured_at: '2026-11-14T12:06:00+08:00' });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: '画面预览' }));
    fireEvent.click(screen.getByRole('button', { name: '全屏查看' }));
    const dialog = await screen.findByRole('dialog', { name: /游戏画面/ });
    const viewer = within(dialog);
    const first = viewer.getByRole('img', { name: /全屏游戏画面/ });
    const firstTimestamp = viewer.getByText(/^最近更新 /).textContent;
    const dimensions = { naturalWidth: { value: 1280 }, naturalHeight: { value: 720 } };
    Object.defineProperties(first, dimensions);
    fireEvent.load(first);
    fireEvent.click(viewer.getByRole('button', { name: '原始尺寸' }));
    const stage = viewer.getByRole('region', { name: '可滚动的原尺寸画面' });
    stage.scrollLeft = 137;
    stage.scrollTop = 27;
    act(() => setViewportAndNotify(844));
    expect(viewer.getByRole('region', { name: '可滚动的原尺寸画面' })).toBe(stage);
    expect(viewer.getByRole('button', { name: '适应屏幕' })).toBeInTheDocument();

    const refresh = async () => {
      await act(async () => { fireEvent.click(viewer.getByRole('button', { name: '刷新画面' })); });
      const pending = dialog.querySelector('img[hidden]');
      expect(pending).toHaveAttribute('src', expect.stringContaining('12:06:00'));
      return pending!;
    };
    const failed = await refresh();
    expect(viewer.getByRole('img', { name: /全屏游戏画面/ })).toBe(first);
    expect(viewer.getByText(firstTimestamp!)).toBeInTheDocument();
    fireEvent.error(failed);
    expect(viewer.getByRole('alert')).toHaveTextContent('新画面加载失败，正在显示上一帧');
    expect(viewer.getByRole('img', { name: /全屏游戏画面/ })).toBe(first);

    const loaded = await refresh();
    expect(mocks.capture).toHaveBeenCalledTimes(2);
    Object.defineProperties(loaded, dimensions);
    fireEvent.load(loaded);
    expect(viewer.getByRole('img', { name: /全屏游戏画面/ })).toBe(loaded);
    expect(first).not.toBeInTheDocument();
    expect(viewer.getByText('最近更新 12:06:00')).toBeInTheDocument();
    expect(viewer.queryByRole('alert')).not.toBeInTheDocument();
    expect([stage.scrollLeft, stage.scrollTop]).toEqual([137, 27]);
  });

  it('transitions back to PairingGate on WS 1008 unauthorized callback', async () => {
    installViewportMock(360);
    mocks.getAuthStatus.mockResolvedValue({
      lan: true,
      remote: true,
      paired: true,
      can_admin: false,
    });
    render(<App />);
    await screen.findByTestId('home-device-workspace');
    await act(async () => {
      mocks.connect.mock.calls[0][0].onUnauthorized?.();
    });
    expect(await screen.findByTestId('pairing-gate')).toBeInTheDocument();
  });

  it('encodes QR matrix and SVG path for LAN pairing URLs', () => {
    const matrix = encodeQrMatrix('http://192.168.1.50:8765/?pair=AbC123XyZ');
    expect(matrix).not.toBeNull();
    if (!matrix) throw new Error('expected non-null QR matrix');
    expect(matrix.length).toBeGreaterThanOrEqual(21);
    expect(matrix.length).toBe(matrix[0].length);
    const pathD = renderQrPathD(matrix);
    expect(pathD.length).toBeGreaterThan(100);
    expect(pathD.startsWith('M')).toBe(true);
  });
  it('awaits a single URL exchange across StrictMode setup and reconnects after pairing', async () => {
    window.history.replaceState(null, '', '/?pair=slow-token&foo=1#here');
    let finish!: (value: unknown) => void;
    mocks.pair.mockReturnValue(new Promise(resolve => { finish = resolve; }));
    mocks.getAuthStatus.mockResolvedValue({ lan: true, remote: true, paired: false, can_admin: false });
    render(<StrictMode><App /></StrictMode>);
    await waitFor(() => expect(mocks.pair).toHaveBeenCalledTimes(1));
    expect(window.location.search + window.location.hash).toBe('?foo=1#here');
    expect(mocks.getAuthStatus).not.toHaveBeenCalled();
    expect(mocks.connect).not.toHaveBeenCalled();
    await act(async () => finish({ lan: true, remote: true, paired: true, can_admin: false }));
    await screen.findByTestId('home-device-workspace');
    expect(mocks.connect).toHaveBeenCalledTimes(1);
    act(() => window.dispatchEvent(new Event('console-session-expired')));
    await screen.findByTestId('pairing-gate');
    mocks.pair.mockResolvedValue({ ok: true, lan: true, remote: true, paired: true, can_admin: false });
    mocks.getAuthStatus.mockResolvedValue({ lan: true, remote: true, paired: true, can_admin: false });
    fireEvent.change(screen.getByLabelText('配对链接或令牌'), { target: { value: 'new-token' } });
    fireEvent.click(screen.getByRole('button', { name: '立即配对' }));
    await screen.findByTestId('home-device-workspace');
    expect(mocks.connect).toHaveBeenCalledTimes(2);
  });

  it('strips a rejected token and fails closed when auth status cannot be obtained', async () => {
    window.history.replaceState(null, '', '/?pair=bad&pair=also-bad&foo=1');
    mocks.pair.mockRejectedValue({ status: 401, message: 'bad token' });
    render(<App />);
    await screen.findByTestId('pairing-gate');
    expect(window.location.search).toBe('?foo=1');
    expect(mocks.snapshot).not.toHaveBeenCalled();
    cleanup();
    mocks.getAuthStatus.mockRejectedValue(new Error('network failed'));
    render(<App />);
    await screen.findByTestId('pairing-gate');
    expect(mocks.snapshot).not.toHaveBeenCalled();
  });

  it('disables remote desktop device edits and every editable config field', async () => {
    mocks.getAuthStatus.mockResolvedValue({ lan: true, remote: true, paired: true, can_admin: false });
    render(<App />);
    await screen.findByTestId('home-device-workspace');
    fireEvent.click(await screen.findByRole('button', { name: '设置' }));
    expect(await screen.findByRole('button', { name: '编辑' })).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByRole('button', { name: '删除' })).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(screen.getByRole('button', { name: '配置' }));
    await screen.findByText('运行参数配置为只读');
    const risky = screen.getByRole('switch', { name: /断线自动重新登录/ });
    expect(risky).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByRole('textbox', { name: '连接地址 (device.serial)' })).toHaveAttribute('readonly');
    fireEvent.click(risky);
    expect(mocks.updateDevice).not.toHaveBeenCalled();
    expect(mocks.saveUiConfig).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: '引导与提示' }));
    expect(await screen.findByRole('switch', { name: '显示操作提示' })).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByRole('button', { name: '保存设置' })).toHaveAttribute('aria-disabled', 'true');
  });

});
