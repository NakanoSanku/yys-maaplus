import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { Theme } from '@astryxdesign/core/theme';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import { SchedulesView } from '../views/SchedulesView';
import type { Device, SchedulesState, TaskCatalogEntry } from '../api/types';

const mocks = vi.hoisted(() => ({ save: vi.fn(), foster: vi.fn() }));
vi.mock('../api/client', () => ({ consoleApi: { upsertSchedule: mocks.save, updateFosterSchedule: mocks.foster } }));
const device: Device = {
  id: 'd1', name: '主机', serial: 'fake', adb_path: 'adb', config_file: 'config.toml', identity: 'fake',
  enabled: true, safe_mode: false, last_error: '', queue_length: 0, pending_count: 0, next_schedule_at: '',
  worker: { device_id: 'd1', state: 'idle', last_error: '', current_item: null, has_screenshot: false, last_screenshot_at: '' },
};
const tasks: TaskCatalogEntry[] = [{ key: 'mail', name: '领取邮箱', scene: '庭院', start_hint: '庭院',
  enabled_by_default: true, takes_times: false, category: 'routine' }];
const schedules: SchedulesState = {
  rules: [], missed: [], foster: { auto_refoster: false, device_id: 'd1', auto_start: false,
    last_triggered_due: '', missed_due_at: '', exists: false, path: '', next_due_epoch: 0, next_due_at: '', reason: '' },
};
const props = { devices: [device], tasks, presets: [], schedules, onRefresh: vi.fn().mockResolvedValue(undefined), onNotify: vi.fn() };
const wrap = (children: React.ReactNode) => <Theme theme={themes[defaultThemeSlug]} mode="light">{children}</Theme>;
beforeEach(() => { vi.clearAllMocks(); mocks.save.mockResolvedValue({}); mocks.foster.mockResolvedValue({}); });
afterEach(() => vi.unstubAllGlobals());

it.each(['每天几点', '每隔多久', '只一次'])('saves %s with valid zero-based weekdays', async (choice) => {
  render(wrap(<SchedulesView {...props} />));
  fireEvent.click(screen.getByRole('button', { name: '新建计划' }));
  fireEvent.click(screen.getByRole('radio', { name: choice }));
  fireEvent.click(screen.getByRole('button', { name: '保存计划' }));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({
    weekdays: [0, 1, 2, 3, 4, 5, 6], enabled: true, target_key: 'mail', times: 1,
  })));
});

it('saves an interval after clearing the daily dates and closes after the write succeeds', async () => {
  const refresh = vi.fn().mockRejectedValue(new Error('网络暂时中断'));
  render(wrap(<SchedulesView {...props} onRefresh={refresh} />));
  fireEvent.click(screen.getByRole('button', { name: '新建计划' }));
  for (const day of ['一', '二', '三', '四', '五', '六', '日']) {
    fireEvent.click(screen.getByRole('checkbox', { name: `周${day}` }));
  }
  expect(screen.getByRole('button', { name: '保存计划' })).toHaveAttribute('aria-disabled', 'true');
  fireEvent.click(screen.getByRole('radio', { name: '每隔多久' }));
  fireEvent.click(screen.getByRole('button', { name: '保存计划' }));
  await waitFor(() => expect(screen.getByTestId('schedule-dialog')).not.toHaveAttribute('open'));
  expect(mocks.save).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    kind: 'interval', weekdays: [0, 1, 2, 3, 4, 5, 6],
  }));
  expect(refresh).toHaveBeenCalledTimes(1);
});

it.each(['desktop', 'phone'])('edits a paused rule on %s and preserves the selected weekdays', async (layout) => {
  const rules: SchedulesState['rules'] = [{ id: 'r1', name: '周末邮箱', device_id: 'd1', enabled: false,
    kind: 'daily', time_hhmm: '08:00', weekdays: [5, 6], interval_minutes: 1, run_at: '',
    target_type: 'task', target_key: 'mail', times: 1, options: {}, auto_start: false,
    next_run_at: '', last_run_at: '', missed_at: '', missed_reason: '', last_error: '' }];
  if (layout === 'phone') {
    const matchMedia = window.matchMedia.bind(window);
    vi.stubGlobal('matchMedia', (media: string) => ({
      ...matchMedia(media),
      matches: media === '(max-width: 767px)' || media === '(max-width: 1023px)',
    }));
  }
  render(wrap(<SchedulesView {...props} schedules={{ ...schedules, rules }} />));
  expect(screen.getByText(/每周六、日/)).toBeInTheDocument();
  if (layout === 'phone') {
    expect(screen.getByText('寄养到期自动续签').closest('details')).not.toHaveAttribute('open');
  }
  fireEvent.click(screen.getByRole('button', { name: layout === 'phone' ? '编辑 周末邮箱' : '编辑' }));
  if (layout === 'phone') {
    const shortcuts = within(screen.getByRole('group', { name: '执行日期快捷选择' }));
    const weekend = shortcuts.getByRole('button', { name: '周末' });
    expect(weekend).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(shortcuts.getByRole('button', { name: '每天' }));
    expect(screen.getByRole('checkbox', { name: '周五' })).toBeChecked();
    fireEvent.click(weekend);
    expect(weekend).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('checkbox', { name: '周五' })).not.toBeChecked();
    fireEvent.change(screen.getByLabelText('执行时间'), { target: { value: '19:35' } });
  }
  expect(screen.getByRole('checkbox', { name: '周六' })).toBeChecked();
  fireEvent.click(screen.getByRole('checkbox', { name: '周六' }));
  fireEvent.click(screen.getByRole('button', { name: '保存计划' }));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({
    weekdays: [6], enabled: false, time_hhmm: layout === 'phone' ? '19:35' : '08:00',
  })));
});

it('shows schedules for the current phone device and preselects it for new rules', async () => {
  const matchMedia = window.matchMedia.bind(window);
  vi.stubGlobal('matchMedia', (media: string) => ({
    ...matchMedia(media),
    matches: media === '(max-width: 767px)' || media === '(max-width: 1023px)',
  }));
  const second = { ...device, id: 'd2', name: '备用机', worker: { ...device.worker, device_id: 'd2' } };
  const firstRule: SchedulesState['rules'][number] = {
    id: 'r1', name: '主机邮箱', device_id: 'd1', enabled: true,
    kind: 'daily', time_hhmm: '08:00', weekdays: [0], interval_minutes: 1, run_at: '',
    target_type: 'task', target_key: 'mail', times: 1, options: {}, auto_start: true,
    next_run_at: '', last_run_at: '', missed_at: '', missed_reason: '', last_error: '',
  };
  const rules = [firstRule, { ...firstRule, id: 'r2', name: '备用机邮箱', device_id: 'd2' }];
  render(wrap(<SchedulesView {...props} devices={[device, second]} selectedDeviceId="d2"
    schedules={{ ...schedules, rules }} />));
  expect(screen.getByRole('button', { name: '编辑 备用机邮箱' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: '编辑 主机邮箱' })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('radio', { name: '全部设备 2' }));
  expect(screen.getByRole('button', { name: '编辑 主机邮箱' })).toBeInTheDocument();
  const search = screen.getByRole('textbox', { name: '搜索计划' });
  fireEvent.change(search, { target: { value: '主机' } });
  expect(screen.getByText('找到 1 条')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: '编辑 备用机邮箱' })).not.toBeInTheDocument();
  fireEvent.change(search, { target: { value: '领取邮箱' } });
  expect(screen.getByText('找到 2 条')).toBeInTheDocument();
  fireEvent.change(search, { target: { value: '找不到的计划' } });
  expect(screen.getByText('没有匹配的计划')).toBeInTheDocument();
  fireEvent.change(search, { target: { value: '' } });
  fireEvent.click(screen.getByRole('radio', { name: '当前设备 1' }));
  expect(screen.queryByRole('button', { name: '编辑 主机邮箱' })).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: '新建计划' }));
  const dialog = within(screen.getByTestId('schedule-dialog'));
  expect(dialog.getByRole('combobox', { name: '执行设备' })).toHaveTextContent('备用机');
  fireEvent.click(dialog.getByRole('button', { name: '保存计划' }));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ device_id: 'd2' })));
});

it.each([
  { type: 'task', label: '任务', query: '结界', name: '结界寄养', key: 'foster' },
  { type: 'preset', label: '方案', query: '晚间', name: '晚间清理', key: 'evening' },
])('filters the phone $type picker and saves the selected content', async ({ type, label, query, name, key }) => {
  const matchMedia = window.matchMedia.bind(window);
  vi.stubGlobal('matchMedia', (media: string) => ({
    ...matchMedia(media),
    matches: media === '(max-width: 767px)' || media === '(max-width: 1023px)',
  }));
  const presets = [
    { id: 'morning', name: '晨间例行', created_at: '', items: [{ task: 'mail' }] },
    { id: 'evening', name: '晚间清理', created_at: '', items: [{ task: 'foster' }] },
  ];
  render(wrap(<SchedulesView {...props} presets={presets}
    tasks={[...tasks, { ...tasks[0], key: 'foster', name: '结界寄养' }]} />));
  fireEvent.click(screen.getByRole('button', { name: '新建计划' }));
  const dialog = within(screen.getByTestId('schedule-dialog'));
  if (type === 'preset') fireEvent.click(dialog.getByRole('radio', { name: '组合方案' }));
  fireEvent.click(dialog.getByRole('button', { name: new RegExp(`^选择${label}`) }));

  const search = await screen.findByPlaceholderText(`搜索${label}名称`);
  fireEvent.change(search, { target: { value: '没有此内容' } });
  expect(screen.getByText(`没有匹配的${label}`)).toBeInTheDocument();
  fireEvent.change(search, { target: { value: query } });
  const list = within(screen.getByRole('listbox', { name: `选择${label}` }));
  expect(list.getAllByRole('option')).toHaveLength(1);
  fireEvent.click(list.getByRole('option', { name }));
  fireEvent.click(dialog.getByRole('button', { name: '保存计划' }));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    target_type: type, target_key: key,
  })));
});

it('does not erase unsaved foster choices when device progress or a fresh snapshot arrives', async () => {
  const { rerender } = render(wrap(<SchedulesView {...props} />));
  fireEvent.click(screen.getByRole('switch', { name: '开启到期自动续签' }));
  fireEvent.click(screen.getByRole('switch', { name: '到期后立即自动运行' }));
  rerender(wrap(<SchedulesView {...props} devices={[{ ...device, pending_count: 3 }]}
    schedules={{ ...schedules, foster: { ...schedules.foster } }} />));
  fireEvent.click(screen.getByRole('button', { name: '保存寄养设置' }));
  await waitFor(() => expect(mocks.foster).toHaveBeenCalledWith({ auto_refoster: true, auto_start: true, device_id: 'd1' }));
});

it('saves the cut-in choice, keeps it off by default and shows it on the rule', async () => {
  const rules: SchedulesState['rules'] = [{ id: 'r1', name: '午间邮箱', device_id: 'd1', enabled: true,
    kind: 'daily', time_hhmm: '12:00', weekdays: [0, 1, 2, 3, 4, 5, 6], interval_minutes: 1, run_at: '',
    target_type: 'task', target_key: 'mail', times: 1, options: {}, auto_start: true,
    next_run_at: '', last_run_at: '', missed_at: '', missed_reason: '', last_error: '' }];
  const { rerender } = render(wrap(<SchedulesView {...props} schedules={{ ...schedules, rules }} />));
  expect(screen.queryByText('到点插队')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: '编辑' }));
  expect(screen.queryByTestId('schedule-cut-in-hint')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('switch', { name: /到点插队/ }));
  expect(screen.getByTestId('schedule-cut-in-hint')).toHaveTextContent('次数不重算');
  fireEvent.click(screen.getByRole('button', { name: '保存计划' }));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({ id: 'r1', cut_in: true })));

  rerender(wrap(<SchedulesView {...props} schedules={{ ...schedules, rules: [{ ...rules[0], cut_in: true }] }} />));
  expect(await screen.findByText('到点插队')).toBeInTheDocument();
});
