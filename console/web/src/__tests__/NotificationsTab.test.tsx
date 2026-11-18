import { fireEvent, render, screen } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { NotificationSettings } from '../api/types';
import { DEFAULT_UI_CONFIG } from '../guide/defaults';
import NotificationsTab from '../views/NotificationsTab';
import SettingsView from '../views/SettingsView';

const api = vi.hoisted(() => ({
  getNotificationSettings: vi.fn(),
  saveNotificationSettings: vi.fn(),
  testNotification: vi.fn(),
}));
vi.mock('../api/client', () => ({ consoleApi: api }));

const DEFAULT: NotificationSettings = {
  enabled: false, provider: 'wxpusher', on_success: true, on_failure: true, uid: '', has_token: false,
};

function renderTab() {
  render(<Theme theme={themes[defaultThemeSlug]} mode="light"><NotificationsTab /></Theme>);
}

describe('设置 → 消息推送', () => {
  beforeEach(() => vi.resetAllMocks());

  it('requires saved credentials before sending a manual test', async () => {
    api.getNotificationSettings.mockResolvedValue(DEFAULT);
    api.saveNotificationSettings.mockResolvedValue({ ...DEFAULT, enabled: true, uid: 'UID_fixture', has_token: true });
    api.testNotification.mockResolvedValue({ accepted: true });
    renderTab();
    const token = await screen.findByLabelText('WxPusher AppToken');
    expect(token).toHaveAttribute('type', 'password');
    const save = screen.getByRole('button', { name: '保存设置' });
    const test = screen.getByRole('button', { name: '发送测试消息' });
    expect(test).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(screen.getByRole('switch', { name: '启用自动推送' }));
    expect(save).toHaveAttribute('aria-disabled', 'true');
    fireEvent.change(token, { target: { value: 'fixture-token' } });
    fireEvent.change(screen.getByLabelText('接收人 UID'), { target: { value: 'UID_fixture' } });
    fireEvent.click(save);
    await screen.findByText('推送设置已保存');
    expect(api.saveNotificationSettings).toHaveBeenCalledWith({
      enabled: true, provider: 'wxpusher', token: 'fixture-token', uid: 'UID_fixture', on_success: true, on_failure: true,
    });
    expect(token).toHaveValue('');
    expect(api.testNotification).not.toHaveBeenCalled();
    fireEvent.click(test);
    await screen.findByText('推送服务已受理测试消息，请在微信查收。');
    expect(api.testNotification).toHaveBeenCalledOnce();
  });

  it('allows a manual pushplus test with saved credentials while automatic pushes are off', async () => {
    api.getNotificationSettings.mockResolvedValue({ ...DEFAULT, provider: 'pushplus', has_token: true });
    api.testNotification.mockRejectedValue(new Error('推送服务未受理（状态码 429）'));
    renderTab();
    await screen.findByLabelText('pushplus Token');
    expect(screen.queryByLabelText('接收人 UID')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '发送测试消息' }));
    await screen.findByText('推送服务未受理（状态码 429）');
    expect(api.saveNotificationSettings).not.toHaveBeenCalled();
  });

  it('preserves each provider draft while switching and saves the active credentials', async () => {
    api.getNotificationSettings.mockResolvedValue(DEFAULT);
    api.saveNotificationSettings.mockResolvedValue({ ...DEFAULT, provider: 'pushplus', has_token: true });
    renderTab();
    fireEvent.change(await screen.findByLabelText('WxPusher AppToken'), { target: { value: 'fixture-wx' } });
    fireEvent.change(screen.getByLabelText('接收人 UID'), { target: { value: 'UID_fixture' } });

    async function choose(name: string) {
      fireEvent.click(screen.getByRole('combobox', { name: '推送服务' }));
      fireEvent.click(await screen.findByRole('option', { name }));
    }

    await choose('pushplus（推送加）');
    expect(screen.getByLabelText('pushplus Token')).toHaveValue('');
    fireEvent.change(screen.getByLabelText('pushplus Token'), { target: { value: 'fixture-plus' } });
    await choose('WxPusher');
    expect(screen.getByLabelText('WxPusher AppToken')).toHaveValue('fixture-wx');
    expect(screen.getByLabelText('接收人 UID')).toHaveValue('UID_fixture');

    await choose('pushplus（推送加）');
    expect(screen.getByLabelText('pushplus Token')).toHaveValue('fixture-plus');
    fireEvent.click(screen.getByRole('button', { name: '保存设置' }));
    await screen.findByText('推送设置已保存');
    expect(api.saveNotificationSettings).toHaveBeenCalledExactlyOnceWith({
      enabled: false, provider: 'pushplus', token: 'fixture-plus', uid: '', on_success: true, on_failure: true,
    });
    expect(screen.getByLabelText('pushplus Token')).toHaveValue('');
  });

  it('keeps an inactive provider draft when switching settings categories', async () => {
    api.getNotificationSettings.mockResolvedValue({ ...DEFAULT, has_token: true, uid: 'UID_saved' });
    render(<Theme theme={themes[defaultThemeSlug]} mode="light">
      <SettingsView initialTab="notifications" devices={[]} tasks={[]} uiConfig={DEFAULT_UI_CONFIG} wsConnected
        onRefresh={vi.fn()} onOpenDeviceOnHome={vi.fn()} onUiConfigSaved={vi.fn()}
        onReopenGuide={vi.fn()} onResetTips={vi.fn()} onNotify={vi.fn()} />
    </Theme>);
    await screen.findByLabelText('WxPusher AppToken');

    async function choose(name: string) {
      fireEvent.click(screen.getByRole('combobox', { name: '推送服务' }));
      fireEvent.click(await screen.findByRole('option', { name }));
    }

    await choose('pushplus（推送加）');
    fireEvent.change(screen.getByLabelText('pushplus Token'), { target: { value: 'fixture-draft' } });
    await choose('WxPusher');
    fireEvent.click(screen.getByRole('button', { name: '关于' }));
    expect(screen.queryByLabelText('WxPusher AppToken')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '消息推送' }));

    await choose('pushplus（推送加）');
    expect(screen.getByLabelText('pushplus Token')).toHaveValue('fixture-draft');
    expect(api.getNotificationSettings).toHaveBeenCalledOnce();
  });

  it('allows saving again after replacing a pasted list of UIDs with one UID', async () => {
    api.getNotificationSettings.mockResolvedValue({ ...DEFAULT, has_token: true });
    api.saveNotificationSettings.mockResolvedValue({ ...DEFAULT, has_token: true, uid: 'UID_first' });
    renderTab();
    const uid = await screen.findByLabelText('接收人 UID');
    const save = screen.getByRole('button', { name: '保存设置' });
    fireEvent.change(uid, { target: { value: 'UID_first，UID_second' } });
    expect(screen.getByText('请填写单个接收人 UID')).toBeInTheDocument();
    expect(save).toHaveAttribute('aria-disabled', 'true');
    expect(api.saveNotificationSettings).not.toHaveBeenCalled();

    fireEvent.change(uid, { target: { value: 'UID_first' } });
    fireEvent.click(save);
    await screen.findByText('推送设置已保存');
    expect(api.saveNotificationSettings).toHaveBeenCalledExactlyOnceWith({
      enabled: false, provider: 'wxpusher', uid: 'UID_first', on_success: true, on_failure: true,
    });
  });
});
