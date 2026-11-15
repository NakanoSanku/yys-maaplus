import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { ConsoleSnapshot, Device, DiscoveredAliasGroup, TaskCatalogEntry, UiConfig } from '../api/types';
import { App } from '../App';
import { QuickActionsGrid } from '../components/QuickActionsGrid';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';
import { resetMemoryStorageForTests } from '../guide/storage';
import { GuideSettingsTab } from '../views/GuideSettingsTab';
import { FirstRunGuide } from '../guide/FirstRunGuide';

const mocks = vi.hoisted(() => ({
  snapshot: vi.fn(),
  uiConfig: vi.fn(),
  saveUiConfig: vi.fn(),
  discover: vi.fn(),
  addDevice: vi.fn(),
  updateDevice: vi.fn(),
  getConfig: vi.fn(),
  createConfigFromExample: vi.fn(),
  enqueue: vi.fn(),
  controlDevice: vi.fn(),
  controlGlobal: vi.fn(),
  getQueue: vi.fn(),
  getLogs: vi.fn(),
  listSchedules: vi.fn(),
  connect: vi.fn(),
  toast: vi.fn(),
  capture: vi.fn(),
}));

vi.mock('../api/client', () => ({
  consoleApi: {
    getSnapshot: mocks.snapshot,
    getUiConfig: mocks.uiConfig,
    saveUiConfig: mocks.saveUiConfig,
    discoverDevices: mocks.discover,
    addDevice: mocks.addDevice,
    updateDevice: mocks.updateDevice,
    getConfig: mocks.getConfig,
    createConfigFromExample: mocks.createConfigFromExample,
    enqueue: mocks.enqueue,
    controlDevice: mocks.controlDevice,
    controlGlobal: mocks.controlGlobal,
    getQueue: mocks.getQueue,
    getLogs: mocks.getLogs,
    listSchedules: mocks.listSchedules,
    screenshotUrl: () => '',
    captureScreenshot: mocks.capture,
    logsDownloadUrl: () => '',
  },
  connectConsoleWs: mocks.connect,
}));

vi.mock('@astryxdesign/core/Toast', () => ({
  useToast: () => mocks.toast,
  ToastViewport: () => null,
}));

const SAMPLE_TASKS: TaskCatalogEntry[] = [
  {
    key: 'daily',
    name: '一键每日',
    scene: '庭院',
    start_hint: '庭院',
    enabled_by_default: true,
    takes_times: false,
    category: 'routine',
  },
  {
    key: 'mail',
    name: '领取邮箱',
    scene: '邮箱',
    start_hint: '庭院',
    enabled_by_default: true,
    takes_times: false,
    category: 'routine',
  },
  {
    key: 'exploration',
    name: '探索',
    scene: '探索章节',
    start_hint: '探索章节',
    enabled_by_default: true,
    takes_times: true,
    category: 'battle',
  },
  {
    key: 'awakening',
    name: '单人觉醒',
    scene: '觉醒挑战',
    start_hint: '觉醒挑战',
    enabled_by_default: true,
    takes_times: true,
    category: 'battle',
  },
];

function makeDevice(id: string, name: string, safeMode = true): Device {
  return {
    id,
    name,
    serial: id === 'd1' ? '127.0.0.1:16384' : '127.0.0.1:16416',
    adb_path: 'adb',
    config_file: safeMode ? 'config.live.toml' : 'config.toml',
    enabled: true,
    safe_mode: safeMode,
    identity: `id-${id}`,
    last_error: '',
    queue_length: 0,
    pending_count: 0,
    next_schedule_at: '',
    worker: {
      device_id: id,
      state: 'idle',
      last_error: '',
      current_item: null,
      has_screenshot: false,
      last_screenshot_at: '',
    },
  };
}

const emptySnapshot: ConsoleSnapshot = {
  tasks: SAMPLE_TASKS,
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

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  resetMemoryStorageForTests();
  mocks.snapshot.mockResolvedValue(emptySnapshot);
  mocks.uiConfig.mockResolvedValue(DEFAULT_UI_CONFIG);
  mocks.saveUiConfig.mockImplementation(async (cfg: UiConfig) => cfg);
  mocks.discover.mockResolvedValue({ groups: [] });
  mocks.getConfig.mockResolvedValue({
    path: 'config.toml',
    exists: false,
    raw_toml: '',
    settings: {},
    validation_error: '',
    has_backup: false,
  });
  mocks.createConfigFromExample.mockResolvedValue({
    created: true,
    already_exists: false,
    path: 'config.toml',
  });
  mocks.getQueue.mockResolvedValue({ items: [] });
  mocks.getLogs.mockResolvedValue({ entries: [] });
  mocks.listSchedules.mockResolvedValue(emptySnapshot.schedules);
  mocks.enqueue.mockResolvedValue({ item: { id: 'q1' } });
  mocks.controlDevice.mockResolvedValue({});
  mocks.controlGlobal.mockResolvedValue({});
  mocks.connect.mockReturnValue(() => {});
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('First-run guide, adaptive Home, tips & ui-config', () => {
  it('auto-opens guide on first run, walks through all 5 steps, and does not re-open once completed', async () => {
    const group: DiscoveredAliasGroup = {
      identity: 'mumu-1',
      addresses: ['127.0.0.1:16384', 'emulator-5554'],
      adb_path: 'adb',
      selected_address: '127.0.0.1:16384',
      model: 'MuMu模拟器',
    };
    const addedDevice = makeDevice('d1', 'MuMu模拟器', true);

    mocks.discover.mockResolvedValue({ groups: [group] });
    mocks.addDevice.mockImplementation(async () => {
      mocks.snapshot.mockResolvedValue({ ...emptySnapshot, devices: [addedDevice] });
      return addedDevice;
    });
    mocks.updateDevice.mockResolvedValue({ ...addedDevice, safe_mode: false, config_file: 'config.toml' });

    const { unmount } = render(<App />);

    // Step 1: Welcome
    expect(await screen.findByTestId('guide-step-welcome')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '开始' }));

    // Step 2: Connect discovered device
    expect(await screen.findByTestId('guide-step-connect')).toBeInTheDocument();
    expect(await screen.findByText('MuMu模拟器')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '使用这台' }));

    await waitFor(() =>
      expect(mocks.addDevice).toHaveBeenCalledWith(
        expect.objectContaining({ serial: '127.0.0.1:16384', safe_mode: true }),
      ),
    );

    // Step 3: Mode selection + create config from example
    expect(await screen.findByTestId('guide-step-mode')).toBeInTheDocument();
    fireEvent.click(screen.getByText('我的配置'));
    fireEvent.click(await screen.findByRole('button', { name: '从示例创建 config.toml' }));
    await waitFor(() =>
      expect(mocks.createConfigFromExample).toHaveBeenCalledWith('config.toml'),
    );
    fireEvent.click(screen.getByRole('button', { name: '继续' }));

    // Step 4: Try a verified task
    expect(await screen.findByTestId('guide-step-try')).toBeInTheDocument();
    expect(screen.getByText(/请先把游戏停在庭院/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '现在运行' }));
    await waitFor(() =>
      expect(mocks.enqueue).toHaveBeenCalledWith('d1', { task: 'mail', times: 1 }),
    );
    expect(mocks.controlDevice).toHaveBeenCalledWith('d1', 'start');

    // Step 5: Finish
    expect(await screen.findByTestId('guide-step-finish')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '知道了' }));
    await waitFor(() =>
      expect(screen.queryByTestId('first-run-guide-dialog')).not.toBeInTheDocument(),
    );

    // Fresh mount with 0 devices again should NOT auto-open guide because it is completed.
    unmount();
    mocks.snapshot.mockResolvedValue(emptySnapshot);
    render(<App />);
    await screen.findByText('还没有连接模拟器');
    expect(screen.queryByTestId('first-run-guide-dialog')).not.toBeInTheDocument();

    // Clicking empty state CTA opens guide directly at device step.
    fireEvent.click(screen.getByRole('button', { name: '连接模拟器' }));
    expect(await screen.findByTestId('guide-step-connect')).toBeInTheDocument();
  });

  it('supports skip & resume from header ?, plus resilient fallback when localStorage throws', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('SecurityError');
    });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('SecurityError');
    });

    render(<App />);
    expect(await screen.findByTestId('guide-step-welcome')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '开始' }));
    expect(await screen.findByTestId('guide-step-connect')).toBeInTheDocument();
    expect(await screen.findByTestId('guide-no-devices-found')).toBeInTheDocument();

    // Skip on Step 2 -> hides guide
    fireEvent.click(screen.getByRole('button', { name: '跳过' }));
    await waitFor(() =>
      expect(screen.queryByTestId('first-run-guide-dialog')).not.toBeInTheDocument(),
    );

    // Resume via header ? button returns to saved Step 2
    fireEvent.click(screen.getByRole('button', { name: '打开新手引导' }));
    expect(await screen.findByTestId('guide-step-connect')).toBeInTheDocument();
  });

  it('adapts Home layout: single device hides switcher; multiple devices shows overview and global actions', async () => {
    const dev1 = makeDevice('d1', '主机', true);
    const dev2 = makeDevice('d2', '小号', false);

    mocks.snapshot.mockResolvedValue({ ...emptySnapshot, devices: [dev1] });
    const { unmount } = render(<App />);
    await screen.findByTestId('home-device-workspace');
    expect(screen.queryByTestId('multi-device-overview')).not.toBeInTheDocument();
    unmount();

    mocks.snapshot.mockResolvedValue({ ...emptySnapshot, devices: [dev1, dev2] });
    render(<App />);
    expect(await screen.findByTestId('multi-device-overview')).toBeInTheDocument();
    expect(screen.getByText('全部设备')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '全部设备操作' }));
    fireEvent.click(await screen.findByText('全部开始'));
    expect(mocks.controlGlobal).toHaveBeenCalledWith('start');
  });

  it('quick-action cards enqueue configured count & auto-start when idle, and tips can be dismissed and reset', async () => {
    const onQuickRun = vi.fn();
    const { unmount } = render(
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <QuickActionsGrid
          actions={[
            { task_key: 'daily', label: '一键日常', default_count: 1 },
            { task_key: 'exploration', label: '探索', default_count: 1 },
          ]}
          tasks={SAMPLE_TASKS}
          workerState="idle"
          onQuickRun={onQuickRun}
        />
      </Theme>,
    );

    // Increment exploration count from 1 -> 2, then click card
    fireEvent.click(screen.getByRole('button', { name: '增加 探索 次数' }));
    expect(screen.getByTestId('quick-count-1')).toHaveTextContent('2');
    fireEvent.click(screen.getByRole('button', { name: /探索.*点击直接开始/ }));
    expect(onQuickRun).toHaveBeenCalledWith(
      { task_key: 'exploration', label: '探索', default_count: 1 },
      2,
    );
    unmount();

    // Dismissing tip in single-device App hides it; resetting restores it
    const dev1 = makeDevice('d1', '主机', true);
    mocks.snapshot.mockResolvedValue({ ...emptySnapshot, devices: [dev1] });
    render(<App />);
    const safeTip = await screen.findByTestId('contextual-tip-safe_mode');
    expect(safeTip).toBeInTheDocument();
    fireEvent.click(within(safeTip).getByRole('button', { name: /不再提示/ }));
    await waitFor(() =>
      expect(screen.queryByTestId('contextual-tip-safe_mode')).not.toBeInTheDocument(),
    );

    // Clicking quick action inside Home with an idle device enqueues and auto-starts.
    fireEvent.click(screen.getByRole('button', { name: /探索.*点击直接开始/ }));
    await waitFor(() =>
      expect(mocks.enqueue).toHaveBeenCalledWith('d1', { task: 'exploration', times: 1 }),
    );
    expect(mocks.controlDevice).toHaveBeenCalledWith('d1', 'start');

    // Navigating to Settings -> 引导与提示 allows resetting dismissed tips & toggling global tips.
    fireEvent.click(screen.getByRole('button', { name: '设置' }));
    fireEvent.click(await screen.findByRole('button', { name: '引导与提示' }, { timeout: 4000 }));
    fireEvent.click(await screen.findByRole('button', { name: '重置所有提示' }));
    fireEvent.click(screen.getByRole('button', { name: '首页' }));
    expect(await screen.findByTestId('contextual-tip-safe_mode')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '设置' }));
    fireEvent.click(await screen.findByRole('button', { name: '引导与提示' }, { timeout: 4000 }));
    fireEvent.click(await screen.findByRole('switch', { name: '显示操作提示' }));
    fireEvent.click(screen.getByRole('button', { name: '保存设置' }));
    await waitFor(() =>
      expect(mocks.saveUiConfig).toHaveBeenCalledWith(
        expect.objectContaining({ tips_enabled: false }),
      ),
    );
    fireEvent.click(screen.getByRole('button', { name: '首页' }));
    await screen.findByTestId('home-device-workspace');
    expect(screen.queryByTestId('contextual-tip-safe_mode')).not.toBeInTheDocument();
  });

  it('edits and saves ui-config in Settings -> 引导与提示 and surfaces backend validation errors', async () => {
    const onSaved = vi.fn();
    const onNotify = vi.fn();

    render(
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <GuideSettingsTab
          uiConfig={DEFAULT_UI_CONFIG}
          tasks={SAMPLE_TASKS}
          onUiConfigSaved={onSaved}
          onReopenGuide={vi.fn()}
          onResetTips={vi.fn()}
          onNotify={onNotify}
        />
      </Theme>,
    );

    fireEvent.change(screen.getAllByLabelText('显示名称')[0], { target: { value: '每天收菜' } });
    fireEvent.click(screen.getByRole('button', { name: '保存设置' }));
    await waitFor(() =>
      expect(mocks.saveUiConfig).toHaveBeenCalledWith(
        expect.objectContaining({
          quick_actions: expect.arrayContaining([
            expect.objectContaining({ task_key: 'daily', label: '每天收菜', default_count: 1 }),
          ]),
        }),
      ),
    );
    expect(onSaved).toHaveBeenCalled();

    // Validation rejection surfaced clearly
    mocks.saveUiConfig.mockRejectedValueOnce(new Error('Unknown task key in quick_actions[0]: bad'));
    fireEvent.click(screen.getByRole('button', { name: '保存设置' }));
    expect(await screen.findByText('配置检验未通过')).toBeInTheDocument();
  });
});

const themed = (children: React.ReactNode) => (
  <Theme theme={themes[defaultThemeSlug]} mode="light">{children}</Theme>
);
function guideProps(step = 2, devices = [makeDevice('d1', '主机')]) {
  return { isOpen: true, activeStep: step, uiConfig: DEFAULT_UI_CONFIG,
    devices, tasks: SAMPLE_TASKS, selectedDeviceId: devices[0]?.id ?? '',
    onSelectDevice: vi.fn(), onStepChange: vi.fn(), onSkip: vi.fn(), onFinish: vi.fn(),
    onRefreshDevices: vi.fn().mockResolvedValue(undefined) };
}

describe('UI simplification regressions', () => {
  it('adds a new guide device without replacing the selected one, and reuses aliases without changing its config', async () => {
    const props = guideProps(1);
    mocks.discover.mockResolvedValue({ groups: [{ identity: 'new', addresses: ['127.0.0.1:16416'],
      selected_address: '127.0.0.1:16416', adb_path: 'adb', model: '新设备' }] });
    mocks.addDevice.mockResolvedValue(makeDevice('d2', '新设备'));
    const { unmount } = render(themed(<FirstRunGuide {...props} />));
    fireEvent.click(await screen.findByRole('button', { name: '使用这台' }));
    await waitFor(() => expect(props.onSelectDevice).toHaveBeenCalledWith('d2'));
    expect(mocks.addDevice).toHaveBeenCalledWith(expect.objectContaining({
      serial: '127.0.0.1:16416', config_file: 'config.live.toml', safe_mode: true,
    }));
    expect(mocks.updateDevice).not.toHaveBeenCalled();
    unmount();
    mocks.addDevice.mockClear();
    mocks.discover.mockResolvedValue({ groups: [{ identity: 'id-d1', addresses: ['emulator-5554'],
      selected_address: 'emulator-5554', adb_path: 'adb', model: '别名' }] });
    render(themed(<FirstRunGuide {...guideProps(1, [makeDevice('d1', '主机', false)])} />));
    fireEvent.click(await screen.findByRole('button', { name: '使用这台' }));
    await waitFor(() => expect(mocks.discover).toHaveBeenCalledTimes(2));
    expect(mocks.addDevice).not.toHaveBeenCalled();
    expect(mocks.updateDevice).not.toHaveBeenCalled();
  });

  it('keeps the chosen run mode across worker updates and saves the actual safe profile', async () => {
    mocks.getConfig.mockResolvedValue({ exists: true });
    mocks.updateDevice.mockResolvedValue(makeDevice('d1', '主机'));
    const props = guideProps(2, [makeDevice('d1', '主机', false)]);
    const { rerender } = render(themed(<FirstRunGuide {...props} />));
    await screen.findByText('已就绪');
    fireEvent.click(screen.getByText('安全试运行（推荐第一次使用）'));
    rerender(themed(<FirstRunGuide {...props} devices={props.devices.map((d) => ({
      ...d, worker: { ...d.worker, last_screenshot_at: 'new' },
    }))} />));
    fireEvent.click(screen.getByRole('button', { name: '继续' }));
    await waitFor(() => expect(props.onStepChange).toHaveBeenCalledWith(3));
    expect(mocks.updateDevice).toHaveBeenCalledWith('d1', { config_file: 'config.live.toml', safe_mode: true });
  });

  it('keeps discovery failure visible after scanning finishes', async () => {
    mocks.discover.mockRejectedValue(new Error('cannot connect'));
    render(themed(<FirstRunGuide {...guideProps(1, [])} />));
    expect(await screen.findByText(/连接模拟器失败，请先确认/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '重试' })).not.toHaveAttribute('aria-disabled', 'true');
  });

  it.each(['running', 'paused', 'pausing', 'starting', 'stopping', 'error'] as const)(
    'quick action only enqueues while %s', async (state) => {
      const device = makeDevice('d1', '主机');
      device.worker.state = state;
      mocks.snapshot.mockResolvedValue({ ...emptySnapshot, devices: [device] });
      render(<App />);
      fireEvent.click(await screen.findByRole('button', { name: /探索.*加入排队/ }));
      await waitFor(() => expect(mocks.enqueue).toHaveBeenCalledWith('d1', { task: 'exploration', times: 1 }));
      expect(mocks.controlDevice).not.toHaveBeenCalled();
    },
  );

  it('does not use an idle closure to start after a pause arrives during enqueue', async () => {
    const device = makeDevice('d1', '主机');
    mocks.snapshot.mockResolvedValue({ ...emptySnapshot, devices: [device] });
    let finish!: (value: unknown) => void;
    mocks.enqueue.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: /探索.*点击直接开始/ }));
    await act(async () => mocks.connect.mock.calls[0][0].onEvent({ type: 'device_state', ...device.worker, state: 'paused' }));
    await act(async () => finish({ item: { id: 'new' } }));
    expect(mocks.controlDevice).not.toHaveBeenCalled();
  });

  it('guide trial adds to a paused queue without starting or resuming it', async () => {
    const props = guideProps(3);
    props.devices[0].worker.state = 'paused';
    render(themed(<FirstRunGuide {...props} />));
    fireEvent.click(screen.getByRole('button', { name: '现在运行' }));
    await waitFor(() => expect(props.onStepChange).toHaveBeenCalledWith(4));
    expect(mocks.enqueue).toHaveBeenCalledWith('d1', { task: 'mail', times: 1 });
    expect(mocks.controlDevice).not.toHaveBeenCalled();
  });

  it('shows setup instructions for disabled-by-default quick tasks and disables unknown tasks', () => {
    const task = { ...SAMPLE_TASKS[2], key: 'event', enabled_by_default: false };
    const onRun = vi.fn();
    render(themed(<QuickActionsGrid tasks={[task]} workerState="idle" onQuickRun={onRun}
      actions={[{ task_key: 'event', label: '活动', default_count: 2 },
        { task_key: 'unknown', label: '未知', default_count: 1 }]} />));
    expect(screen.getByText(/默认未启用，请先/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /未知/ })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: /活动.*点击直接开始/ }));
    expect(onRun).toHaveBeenCalledWith({ task_key: 'event', label: '活动', default_count: 2 }, 2);
  });

  it('renders the start tip and restores all UI defaults through the API', async () => {
    mocks.snapshot.mockResolvedValue({
      ...emptySnapshot,
      devices: [{ ...makeDevice('d1', '主机'), safe_mode: false }],
    });
    render(<App />);
    expect(await screen.findByTestId('contextual-tip-start_button')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '设置' }));
    fireEvent.click(await screen.findByRole('button', { name: '引导与提示' }));
    fireEvent.click(await screen.findByRole('button', { name: '恢复默认' }));
    await waitFor(() => expect(mocks.saveUiConfig).toHaveBeenCalledWith(DEFAULT_UI_CONFIG));
    fireEvent.click(screen.getByRole('button', { name: '重新打开新手引导' }));
    expect(await screen.findByTestId('guide-step-welcome')).toBeInTheDocument();
  });

  it('retains the selected device across WebSocket snapshots', async () => {
    const snapshot = { ...emptySnapshot, devices: [makeDevice('d1', '主机'), makeDevice('d2', '小号')] };
    mocks.snapshot.mockResolvedValue(snapshot);
    render(<App />);
    fireEvent.click(await screen.findByRole('radio', { name: '小号 · 空闲' }));
    await act(async () => mocks.connect.mock.calls[0][0].onEvent({ type: 'snapshot', ...snapshot }));
    expect(screen.getByRole('heading', { name: '小号' })).toBeInTheDocument();
  });

  it('updates idle screenshot time from the capture response and explains skipped captures', async () => {
    mocks.snapshot.mockResolvedValue({
      ...emptySnapshot,
      devices: [{ ...makeDevice('d1', '主机'), safe_mode: false }],
    });
    mocks.capture.mockResolvedValueOnce({ captured: true, skipped: false, captured_at: '2026-11-14T12:34:56+07:00' })
      .mockResolvedValueOnce({ captured: false, skipped: true, reason: 'device_busy' });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: '点击刷新游戏画面' }));
    expect(await screen.findByText('最近更新：12:34:56')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '点击刷新游戏画面' }));
    await waitFor(() => expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ body: expect.stringContaining('设备被其他程序占用') })));
  });
});

it('does not reopen a skipped guide on remount and remembers the collapsed-log preference', async () => {
  const first = render(<App />);
  await screen.findByTestId('guide-step-welcome');
  fireEvent.click(screen.getByRole('button', { name: '跳过' }));
  first.unmount();
  const second = render(<App />);
  await screen.findByTestId('home-empty-state');
  expect(screen.queryByTestId('first-run-guide-dialog')).not.toBeInTheDocument();
  second.unmount();
  mocks.snapshot.mockResolvedValue({ ...emptySnapshot, devices: [makeDevice('d1', '主机')] });
  const third = render(<App />);
  await screen.findByTestId('home-device-workspace');
  expect(document.querySelector('.console-log-viewport')).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: /查看日志/ }));
  await waitFor(() => expect(document.querySelector('.console-log-viewport')).not.toBeNull());
  third.unmount();
  render(<App />);
  await waitFor(() => expect(document.querySelector('.console-log-viewport')).not.toBeNull());
});

it('keeps a guide skip when a previously submitted trial finishes later', async () => {
  localStorage.setItem('yys-console-guide-progress', JSON.stringify({ completed: false, dismissed: true, currentStep: 3 }));
  mocks.snapshot.mockResolvedValue({ ...emptySnapshot, devices: [makeDevice('d1', '主机')] });
  let finish!: (value: unknown) => void;
  mocks.enqueue.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
  const { unmount } = render(<App />);
  await screen.findByTestId('home-device-workspace');
  fireEvent.click(screen.getByRole('button', { name: '打开新手引导' }));
  fireEvent.click(await screen.findByRole('button', { name: '现在运行' }));
  fireEvent.click(screen.getByRole('button', { name: '跳过' }));
  await act(async () => finish({ item: { id: 'trial' } }));
  expect(JSON.parse(localStorage.getItem('yys-console-guide-progress')!).dismissed).toBe(true);
  unmount();
  mocks.snapshot.mockResolvedValue(emptySnapshot);
  render(<App />);
  await screen.findByTestId('home-empty-state');
  expect(screen.queryByTestId('first-run-guide-dialog')).not.toBeInTheDocument();
});
