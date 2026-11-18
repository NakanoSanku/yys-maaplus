import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Theme } from '@astryxdesign/core/theme';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { ConfigView, Device } from '../api/types';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';
import { ConfigEditorView } from '../views/ConfigEditorView';
import { HomeView } from '../views/HomeView';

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
    mocks.getConfig.mockImplementation(({ device_id }) => Promise.resolve(view(device_id ? 'NEW' : 'OLD')));
    mocks.saveConfig.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    render(wrap(<ConfigEditorView devices={[device]} onNotify={vi.fn()} />));
    fireEvent.click(screen.getByRole('switch', { name: '高级：编辑原始 TOML' }));
    await waitFor(() => expect(screen.getByRole('textbox')).toHaveValue('OLD'));
    fireEvent.click(screen.getByRole('button', { name: '校验并保存 TOML（自动备份 .bak）' }));
    fireEvent.change(screen.getByLabelText('目标配置文件'), { target: { value: 'dev:d1' } });
    await waitFor(() => expect(screen.getByRole('textbox')).toHaveValue('NEW'));
    await act(async () => finish({ saved: !confirmation, requires_confirmation: confirmation,
      raw_toml: 'OLD', warnings: [{ key: 'shop.enabled', label: 'Old risk', reason: 'cost' }] }));
    expect(screen.getByRole('textbox')).toHaveValue('NEW');
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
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
    const props = {
      devices: [device],
      selectedDevice: device,
      tasks: [],
      presets: [],
      queuesByDevice: { d1: [] },
      logsByDevice: { d1: [] },
      uiConfig: DEFAULT_UI_CONFIG,
      dismissedTips: new Set<'quick_actions'>(),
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
      onQuickRun: vi.fn(),
      onEnqueue: vi.fn(),
      onReorderQueue: vi.fn(),
      onRemoveQueueItem: vi.fn(),
      onRetryQueueItem: vi.fn(),
      onClearQueue: vi.fn(),
      onApplyPreset: vi.fn(),
      onSavePreset: vi.fn(),
      onDeletePreset: vi.fn(),
      onCaptureScreenshot: capture,
      onClearLogs: vi.fn(),
    };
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
