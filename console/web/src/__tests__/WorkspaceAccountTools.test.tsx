import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { LayerProvider } from '@astryxdesign/core/Layer';
import { Theme } from '@astryxdesign/core/theme';
import type { ReactNode } from 'react';
import { expect, it, vi } from 'vitest';
import { themes } from '../../astryx-themes.js';
import { consoleApi } from '../api/client';
import type { Device, ScheduleRule, UiConfig } from '../api/types';
import { CountdownRadar } from '../components/CountdownRadar';
import { QuickActions } from '../components/QuickActions';
import { DailyDigest } from '../views/DailyDigest';

vi.mock('../api/client', () => ({
  consoleApi: { getDigest: vi.fn(), getUiConfig: vi.fn() },
}));

const device: Device = {
  id: 'demo', name: '离线模拟器', serial: 'offline', adb_path: '', config_file: 'config.toml',
  enabled: true, safe_mode: true, identity: 'demo', queue_length: 0, pending_count: 0,
  next_schedule_at: '', last_error: '',
  worker: { device_id: 'demo', state: 'idle', last_error: '', current_item: null,
    has_screenshot: false, last_screenshot_at: '' },
  accounts: { second: { id: 'second', name: '副号', login_id: 'offline', channel: '测试渠道',
    server: '测试区', role: '小白', config_file: 'second.toml' } },
};

function Providers({ children }: { children: ReactNode }) {
  return <Theme theme={themes.neutral} mode="light"><LayerProvider>{children}</LayerProvider></Theme>;
}

it('requests an account-specific daily report and ignores a superseded report', async () => {
  type Digest = Awaited<ReturnType<typeof consoleApi.getDigest>>;
  const digest: Digest = { day: '2026-12-09', wins: 5, losses: 2, seconds: 120, resources: {},
    purchases: {}, foster_cards: {}, errors: {} };
  let finishFirst: (value: Digest) => void = () => {};
  vi.mocked(consoleApi.getDigest)
    .mockImplementationOnce(() => new Promise<Digest>((resolve) => { finishFirst = resolve; }))
    .mockResolvedValueOnce(digest);
  const user = userEvent.setup();
  render(<DailyDigest device={device} tasks={[]} isPhone={false} />, { wrapper: Providers });
  const firstSignal = vi.mocked(consoleApi.getDigest).mock.calls[0][1];
  await user.click(screen.getByRole('combobox', { name: '战报账号' }));
  await user.click(await screen.findByRole('option', { name: '副号 · 测试区 / 小白' }));
  expect(consoleApi.getDigest).toHaveBeenLastCalledWith('demo', expect.any(AbortSignal), 'second');
  expect(firstSignal?.aborted).toBe(true);
  await act(async () => { finishFirst({ ...digest, wins: 99 }); });
  expect(await screen.findByText('5 胜 · 2 负 · 运行 2 分')).toBeInTheDocument();
  expect(screen.queryByText(/99 胜/)).not.toBeInTheDocument();
});

it('uses the latest quick actions received while the initial request is pending', async () => {
  const old: UiConfig = { tips_enabled: false, guide_enabled: false, guide_steps: [], tips: [],
    guide_try_task: { task_key: 'mail', label: '邮箱', default_count: 1 }, guide_try_secondary: null,
    quick_actions: [{ task_key: 'mail', label: '旧任务', default_count: 1 }] };
  let finishFirst: (value: UiConfig) => void = () => {};
  vi.mocked(consoleApi.getUiConfig).mockImplementationOnce(
    () => new Promise<UiConfig>((resolve) => { finishFirst = resolve; }),
  );
  const run = vi.fn();
  render(<QuickActions tasks={[]} presets={[]} canAdmin={false} busy={false} isPhone={false}
    run={run} apply={vi.fn()} />, { wrapper: Providers });
  act(() => window.dispatchEvent(new CustomEvent('yys-ui-config', { detail: {
    ...old, quick_actions: [{ task_key: 'foster', label: '新任务', default_count: 3 }],
  } })));
  await act(async () => { finishFirst(old); });
  expect(screen.queryByRole('button', { name: '快速开跑 旧任务' })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: '快速开跑 新任务' }));
  expect(run).toHaveBeenCalledExactlyOnceWith('foster', 3);
});

it('orders valid cross-account countdowns and passes their original rules to run', async () => {
  const now = Date.now();
  const second: ScheduleRule = {
    id: 'renewal-foster', device_id: 'demo', account_id: 'second', name: '副号寄养', kind: 'once',
    time_hhmm: '09:00', weekdays: [0], interval_minutes: 30, run_at: '', target_type: 'task', target_key: 'foster',
    times: null, options: {}, auto_start: true, enabled: true, retry_limit: 0, retry_delay_minutes: 5,
    retry: null, last_run_at: '', next_run_at: new Date(now + 60_000).toISOString(), missed_at: '',
    missed_reason: '', last_error: '',
  };
  const later = { ...second, id: 'later', account_id: '', name: '结界卡', target_key: 'barrier_card',
    next_run_at: new Date(now + 100_000).toISOString() };
  const invalid = { ...second, id: 'invalid', name: '坏时钟', next_run_at: 'invalid' };
  const run = vi.fn(async () => {});
  render(<CountdownRadar devices={[device]} rules={[later, invalid, second]} run={run} />, { wrapper: Providers });
  expect(screen.queryByText('坏时钟')).not.toBeInTheDocument();
  expect(screen.getByText(/离线模拟器 · 副号 · 还有/)).toBeInTheDocument();
  await userEvent.click(screen.getAllByRole('button', { name: '立即执行' })[0]);
  expect(run).toHaveBeenCalledExactlyOnceWith(second);
});
