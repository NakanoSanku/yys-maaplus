import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Theme } from '@astryxdesign/core/theme';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { ConfigView, Device, QueueItem } from '../api/types';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';
import { ConfigEditorView } from '../views/ConfigEditorView';
import { HomeView, type HomeViewProps } from '../views/HomeView';

const mocks = vi.hoisted(() => ({ capture: vi.fn(), getConfig: vi.fn(), saveConfig: vi.fn(), createConfig: vi.fn() }));
vi.mock('../api/client', () => ({
  consoleApi: {
    captureScreenshot: mocks.capture,
    screenshotUrl: () => 'preview.png',
    logsDownloadUrl: () => '',
    getConfig: mocks.getConfig,
    saveConfig: mocks.saveConfig,
    createConfigFromExample: mocks.createConfig,
  },
}));
vi.mock('@astryxdesign/core/Selector', () => ({
  Selector: ({ label, value, options, onChange }: {
    label: string; value: string; options: Array<{ value: string; label: string }>; onChange: (value: string) => void;
  }) => (
    <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value)}>
      {options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>
  ),
}));

const device: Device = {
  id: 'd1', name: 'Test', serial: 'fake', identity: 'fake', adb_path: 'adb', config_file: 'device.toml',
  enabled: true, safe_mode: false, last_error: '', queue_length: 0, pending_count: 0, next_schedule_at: '',
  worker: { device_id: 'd1', state: 'running', current_item: null, last_error: '',
    has_screenshot: false, last_screenshot_at: '', connection: 'connected' },
};
const view = (raw: string): ConfigView => ({
  path: 'config.toml', exists: true, raw_toml: raw, settings: {}, validation_error: '', has_backup: false,
});
const wrap = (children: React.ReactNode) => (
  <Theme theme={themes[defaultThemeSlug]} mode="light">{children}</Theme>
);

const homeViewProps = (): HomeViewProps => ({
  devices: [device],
  selectedDevice: device,
  tasks: [],
  presets: [],
  queuesByDevice: { d1: [] },
  logsByDevice: { d1: [] },
  uiConfig: DEFAULT_UI_CONFIG,
  dismissedTips: new Set(),
  onDismissTip: vi.fn(),
  logsOpen: false,
  onLogsOpenChange: vi.fn(),
  screenshotVersions: {},
  capturingId: null,
  busyDeviceId: null,
  onSelectDevice: vi.fn(),
  onOpenGuideDeviceStep: vi.fn(),
  onGlobalControl: vi.fn(),
  onDeviceControl: vi.fn(),
  onToggleSafeMode: vi.fn(),
  onEnqueue: vi.fn(),
  onReorderQueue: vi.fn(),
  onRemoveQueueItem: vi.fn(),
  onRetryQueueItem: vi.fn(),
  onClearQueue: vi.fn(),
  onApplyPreset: vi.fn(),
  onSavePreset: vi.fn(),
  onDeletePreset: vi.fn(),
  onCaptureScreenshot: vi.fn(),
  onClearLogs: vi.fn(),
});

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); vi.clearAllMocks(); });

describe('view request races', () => {
  it('keeps mobile edits across config categories and saves them together', async () => {
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({
      matches: true,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
    mocks.getConfig.mockResolvedValue({
      ...view('TOML'),
      settings: { foster: { strategy: 'all_cards', max_pages: 8 }, guards: { auto_login: true },
        solo: { times: 3 }, qiling: { times: 2 } },
    });
    mocks.saveConfig.mockResolvedValue({ saved: true, requires_confirmation: false, warnings: [] });
    render(wrap(<ConfigEditorView devices={[device]} selectedDeviceId={device.id} onNotify={vi.fn()} />));

    fireEvent.change(await screen.findByRole('combobox', { name: '选卡策略' }), {
      target: { value: 'taiko_only' },
    });
    expect(mocks.getConfig).toHaveBeenCalledExactlyOnceWith({ device_id: 'd1' });
    fireEvent.click(screen.getByRole('button', { name: '战斗与悬赏' }));
    fireEvent.change(screen.getByRole('combobox', { name: '个人突破策略' }), {
      target: { value: 'off' },
    });
    const task = screen.getByRole('combobox', { name: '战斗任务' });
    const count = () => screen.getByRole('spinbutton', { name: '默认次数' });
    fireEvent.focus(count());
    fireEvent.change(count(), { target: { value: '5' } });
    fireEvent.blur(count());
    fireEvent.change(task, { target: { value: 'qiling' } });
    expect(count()).toHaveValue('2');
    fireEvent.focus(count());
    fireEvent.change(count(), { target: { value: '6' } });
    fireEvent.blur(count());
    fireEvent.change(task, { target: { value: 'solo' } });
    expect(count()).toHaveValue('5');
    fireEvent.click(screen.getByRole('button', { name: 'TOML' }));
    expect(screen.getByRole('textbox', { name: '原始 TOML' })).toHaveValue('TOML');
    fireEvent.click(screen.getByRole('button', { name: '寄养与结界' }));
    expect(screen.getByRole('combobox', { name: '选卡策略' })).toHaveValue('taiko_only');

    fireEvent.click(screen.getByRole('button', { name: '保存配置' }));
    await waitFor(() => expect(mocks.saveConfig).toHaveBeenCalledWith({
      device_id: 'd1',
      patch: { foster: { strategy: 'taiko_only' }, personal: { strategy: 'off' },
        solo: { times: 5 }, qiling: { times: 6 } },
      confirmed: false,
    }));
  });

  it.each([false, true])('ignores an old save response after changing config targets (confirmation=%s)', async (confirmation) => {
    let finish!: (value: unknown) => void;
    mocks.getConfig.mockImplementation(({ device_id }) => Promise.resolve({
      ...view(device_id ? 'NEW' : 'OLD'), path: device_id ? 'device.toml' : 'config.toml',
    }));
    mocks.saveConfig.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    render(wrap(<ConfigEditorView devices={[device]} onNotify={vi.fn()} />));
    fireEvent.click(screen.getByRole('switch', { name: '高级：编辑原始 TOML' }));
    await waitFor(() => expect(screen.getByRole('textbox')).toHaveValue('OLD'));
    fireEvent.click(screen.getByRole('button', { name: '校验并保存 TOML（自动备份 .bak）' }));
    fireEvent.change(screen.getByLabelText('目标配置文件'), { target: { value: 'dev:d1' } });
    await waitFor(() => expect(screen.getByRole('textbox')).toHaveValue('NEW'));
    await act(async () => finish({ saved: !confirmation, requires_confirmation: confirmation, path: 'config.toml',
      raw_toml: 'OLD', warnings: [{ key: 'shop.enabled', label: 'Old risk', reason: 'cost' }] }));
    expect(screen.getByRole('textbox')).toHaveValue('NEW');
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
  });

  it('restores each mobile configuration draft after switching files', async () => {
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({
      matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn(),
    }));
    const config = (path: string, strategy: string) => ({
      ...view(path), path, settings: { foster: { strategy } },
    });
    mocks.getConfig.mockImplementation(({ device_id }) => Promise.resolve(device_id
      ? config('device.toml', 'taiko_only') : config('config.toml', 'all_cards')));
    mocks.saveConfig.mockResolvedValue({
      saved: true, requires_confirmation: false, warnings: [], ...config('device.toml', 'douyu_only'),
    });
    render(wrap(<ConfigEditorView devices={[device]} onNotify={vi.fn()} />));
    const target = screen.getByRole('combobox', { name: '目标配置文件' });
    const strategy = () => screen.findByRole('combobox', { name: '选卡策略' });
    const edit = async (value: string) => fireEvent.change(await strategy(), { target: { value } });

    await edit('taiko_only');
    fireEvent.change(target, { target: { value: 'dev:d1' } });
    expect(await strategy()).toHaveValue('taiko_only');
    expect(screen.queryByText('未保存修改')).not.toBeInTheDocument();
    await edit('douyu_only');
    fireEvent.change(target, { target: { value: 'default' } });
    expect(await strategy()).toHaveValue('taiko_only');
    expect(screen.getByText('未保存修改')).toHaveAttribute('role', 'status');
    fireEvent.change(target, { target: { value: 'dev:d1' } });
    expect(await strategy()).toHaveValue('douyu_only');
    fireEvent.click(screen.getByRole('button', { name: '保存配置' }));
    await waitFor(() => expect(screen.queryByText('未保存修改')).not.toBeInTheDocument());
    expect(mocks.saveConfig).toHaveBeenCalledExactlyOnceWith({
      device_id: 'd1', patch: { foster: { strategy: 'douyu_only' } }, confirmed: false,
    });

    fireEvent.change(target, { target: { value: 'default' } });
    expect(await strategy()).toHaveValue('taiko_only');
    fireEvent.click(screen.getByRole('button', { name: '放弃修改' }));
    expect(await strategy()).toHaveValue('all_cards');
    expect(screen.queryByText('未保存修改')).not.toBeInTheDocument();
  });

  it('applies a successful save over an older read of the same configuration file', async () => {
    let finishSave!: (value: unknown) => void;
    let finishRead!: (value: ConfigView) => void;
    mocks.getConfig.mockImplementation(({ device_id }) => device_id
      ? new Promise((resolve) => { finishRead = resolve; }) : Promise.resolve(view('ON DISK')));
    mocks.saveConfig.mockReturnValue(new Promise((resolve) => { finishSave = resolve; }));
    render(wrap(<ConfigEditorView devices={[{ ...device, config_file: 'config.toml' }]} onNotify={vi.fn()} />));
    fireEvent.click(screen.getByRole('switch', { name: '高级：编辑原始 TOML' }));
    const raw = await screen.findByRole('textbox', { name: '原始 TOML' });
    fireEvent.change(raw, { target: { value: 'SAVED' } });
    fireEvent.click(screen.getByRole('button', { name: '校验并保存 TOML（自动备份 .bak）' }));
    fireEvent.change(screen.getByLabelText('目标配置文件'), { target: { value: 'dev:d1' } });
    await act(async () => finishSave({ ...view('SAVED'), saved: true, requires_confirmation: false, warnings: [] }));
    await act(async () => finishRead(view('ON DISK')));
    expect(screen.getByRole('textbox', { name: '原始 TOML' })).toHaveValue('SAVED');
    expect(screen.queryByText('未保存修改')).not.toBeInTheDocument();
  });

  it('does not reload the previous target after a delayed create-from-example response', async () => {
    let finish!: (value: unknown) => void;
    mocks.getConfig.mockImplementation(({ device_id }) => Promise.resolve({ ...view(device_id ? 'NEW' : 'OLD'), exists: !!device_id }));
    mocks.createConfig.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    render(wrap(<ConfigEditorView devices={[device]} onNotify={vi.fn()} />));
    fireEvent.click(await screen.findByRole('button', { name: '从示例创建配置文件' }));
    fireEvent.change(screen.getByLabelText('目标配置文件'), { target: { value: 'dev:d1' } });
    fireEvent.click(screen.getByRole('switch', { name: '高级：编辑原始 TOML' }));
    await waitFor(() => expect(screen.getByRole('textbox')).toHaveValue('NEW'));
    await act(async () => finish({ created: true }));
    expect(screen.getByRole('textbox')).toHaveValue('NEW');
    expect(mocks.getConfig).toHaveBeenCalledTimes(2);
  });
  it('keeps the preview cadence through progress updates and pauses capture while hidden', async () => {
    vi.useFakeTimers();
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
    const capture = vi.fn().mockResolvedValue(undefined);
    const props = { ...homeViewProps(), onCaptureScreenshot: capture };
    const { rerender } = render(wrap(<HomeView {...props} />));
    fireEvent.click(screen.getByRole('button', { name: '画面选项' }));
    const autoItem = screen.getByText('开启自动刷新（5 秒）');
    fireEvent.click(autoItem);
    expect(capture).toHaveBeenCalledTimes(1);

    await act(() => vi.advanceTimersByTimeAsync(4000));
    rerender(wrap(<HomeView {...props} selectedDevice={{ ...device, pending_count: 1 }} devices={[{ ...device, pending_count: 1 }]} />));
    await act(() => vi.advanceTimersByTimeAsync(1000));
    expect(capture).toHaveBeenCalledTimes(2);
    expect(capture).toHaveBeenCalledWith('d1');

    hidden.mockReturnValue(true);
    fireEvent(document, new Event('visibilitychange'));
    await act(() => vi.advanceTimersByTimeAsync(20000));
    expect(capture).toHaveBeenCalledTimes(2);

    hidden.mockReturnValue(false);
    fireEvent(document, new Event('visibilitychange'));
    expect(capture).toHaveBeenCalledTimes(3);
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(capture).toHaveBeenCalledTimes(4);
  });

  it('restores each device’s mobile queue view, filters, and expanded list', () => {
    const backup = { ...device, id: 'd2', name: '备用设备', worker: { ...device.worker, device_id: 'd2' } };
    const waiting: QueueItem = {
      id: 'waiting', task: 'daily', task_name: '一键日常', status: 'pending', completed: 0,
      times: 1, options: {}, result: null, error: '', report_path: '', created_at: '',
      started_at: '', finished_at: '', schedule_id: '',
    };
    const failed: QueueItem = { ...waiting, id: 'failed-spirit', task: 'spirit', task_name: '御灵', status: 'failed' };
    const props = {
      ...homeViewProps(), isPhone: true, devices: [device, backup],
      queuesByDevice: {
        d1: [...Array.from({ length: 22 }, (_, i) => ({ ...waiting, id: `daily-${i}` })),
          failed, { ...failed, id: 'done-spirit', status: 'done' as const }],
        d2: Array.from({ length: 23 }, (_, i) => ({ ...waiting, id: `foster-${i}`, task: 'foster', task_name: '结界寄养' })),
      },
    };
    const { rerender } = render(wrap(<HomeView {...props} />));
    const selectDevice = (selectedDevice: Device) => rerender(wrap(<HomeView {...props} selectedDevice={selectedDevice} />));
    const queue = () => within(screen.getByTestId('queue-panel'));
    const search = () => queue().getByRole('textbox', { name: '搜索队列' });

    fireEvent.click(queue().getByRole('radio', { name: '已结束 2' }));
    fireEvent.click(queue().getByRole('switch', { name: '仅失败' }));
    fireEvent.change(search(), { target: { value: '御灵' } });
    fireEvent.change(queue().getByRole('combobox', { name: '结果排序' }), { target: { value: 'duration' } });

    selectDevice(backup);
    expect(search()).toHaveValue('');
    fireEvent.change(search(), { target: { value: '寄养' } });
    expect(queue().queryByTestId('queue-item-foster-22')).not.toBeInTheDocument();
    fireEvent.click(queue().getByRole('button', { name: '显示更多任务' }));
    expect(queue().getByTestId('queue-item-foster-22')).toBeInTheDocument();

    selectDevice(device);
    expect(search()).toHaveValue('御灵');
    expect(queue().getByRole('radio', { name: '已结束 2' })).toBeChecked();
    expect(queue().getByRole('switch', { name: '仅失败' })).toBeChecked();
    expect(queue().getByRole('combobox', { name: '结果排序' })).toHaveValue('duration');
    expect(queue().getByTestId('queue-item-failed-spirit')).toBeInTheDocument();
    expect(queue().queryByTestId('queue-item-done-spirit')).not.toBeInTheDocument();

    selectDevice(backup);
    expect(search()).toHaveValue('寄养');
    expect(queue().getByTestId('queue-item-foster-22')).toBeInTheDocument();
  });

  it('updates the mobile scroll inset as pinned controls resize and clears it on desktop', () => {
    let dockHeight = 148;
    let resizeDock: (() => void) | undefined;
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('mobile-control-dock') ? dockHeight : 0;
    });
    vi.stubGlobal('ResizeObserver', class {
      constructor(readonly onResize: () => void) {}
      observe(node: Element) {
        if (node.classList.contains('mobile-control-dock')) resizeDock = this.onResize;
      }
      unobserve() {}
      disconnect() {}
    });

    const props = homeViewProps();
    const workspace = (isPhone: boolean) => wrap(
      <div id="astryx-app-shell-main" data-testid="home-scroll-area">
        <HomeView {...props} isPhone={isPhone} />
      </div>,
    );
    const { rerender } = render(workspace(true));
    const inset = () => screen.getByTestId('home-scroll-area').style.getPropertyValue('--console-phone-dock-height');
    expect(inset()).toBe('148px');
    act(() => {
      dockHeight = 83;
      resizeDock?.();
    });
    expect(inset()).toBe('83px');

    rerender(workspace(false));
    expect(inset()).toBe('');
  });

  it('ignores a stale config load after switching devices', async () => {
    let resolveOld!: (value: ConfigView) => void;
    mocks.getConfig.mockImplementation(({ device_id }) => device_id ? Promise.resolve(view('NEW'))
      : new Promise<ConfigView>((resolve) => { resolveOld = resolve; }));
    render(wrap(<ConfigEditorView devices={[device]} onNotify={vi.fn()} />));
    fireEvent.change(screen.getByLabelText('目标配置文件'), { target: { value: 'dev:d1' } });
    fireEvent.click(screen.getByRole('switch', { name: '高级：编辑原始 TOML' }));
    await waitFor(() => expect(screen.getByRole('textbox')).toHaveValue('NEW'));
    await act(async () => resolveOld(view('OLD')));
    expect(screen.getByRole('textbox')).toHaveValue('NEW');
  });

  it('confirms exactly the config payload that produced the warning', async () => {
    mocks.getConfig.mockResolvedValue(view('FIRST'));
    mocks.saveConfig.mockResolvedValueOnce({ saved: false, requires_confirmation: true,
      warnings: [{ key: 'ultra.auto_summon', label: 'Summon', reason: 'cost', old_value: false, new_value: true }] })
      .mockResolvedValueOnce({ saved: true, requires_confirmation: false, warnings: [], raw_toml: 'FIRST' });
    render(wrap(<ConfigEditorView devices={[device]} onNotify={vi.fn()} />));
    fireEvent.click(screen.getByRole('switch', { name: '高级：编辑原始 TOML' }));
    await waitFor(() => expect(screen.getByRole('textbox')).toHaveValue('FIRST'));
    fireEvent.click(screen.getByRole('button', { name: '校验并保存 TOML（自动备份 .bak）' }));
    await screen.findByRole('alertdialog');
    fireEvent.change(screen.getByRole('textbox', { hidden: true }), { target: { value: 'UNREVIEWED' } });
    fireEvent.click(screen.getByRole('button', { name: '确认仍然保存' }));
    await waitFor(() => expect(mocks.saveConfig).toHaveBeenLastCalledWith({
      config_file: 'config.toml', raw_toml: 'FIRST', confirmed: true,
    }));
  });
});
