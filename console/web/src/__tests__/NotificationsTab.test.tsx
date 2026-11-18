import { fireEvent, render, screen } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { NotificationSettings } from '../api/types';
import NotificationsTab from '../views/NotificationsTab';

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
});
