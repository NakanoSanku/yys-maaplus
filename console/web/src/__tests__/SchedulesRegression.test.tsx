import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { Theme } from '@astryxdesign/core/theme';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import { SchedulesView } from '../views/SchedulesView';
import type { Device, SchedulesState, TaskCatalogEntry } from '../api/types';

const mocks = vi.hoisted(() => ({ save: vi.fn(), setEnabled: vi.fn(), foster: vi.fn() }));
vi.mock('../api/client', () => ({ consoleApi: {
  upsertSchedule: mocks.save, setScheduleEnabled: mocks.setEnabled, updateFosterSchedule: mocks.foster,
} }));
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
const props = { devices: [device], tasks, presets: [], schedules, onRuleEnabled: vi.fn(),
  onRefresh: vi.fn().mockResolvedValue(undefined), onNotify: vi.fn() };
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

it('pages long phone schedules and searches all plans in the selected scope', () => {
  const matchMedia = window.matchMedia.bind(window);
  vi.stubGlobal('matchMedia', (media: string) => ({
    ...matchMedia(media),
    matches: media === '(max-width: 767px)' || media === '(max-width: 1023px)',
  }));
  const second = { ...device, id: 'd2', name: '备用机', worker: { ...device.worker, device_id: 'd2' } };
  const mailRule: SchedulesState['rules'][number] = {
    id: 'mail', name: '主机邮箱', device_id: 'd1', enabled: true,
    kind: 'daily', time_hhmm: '08:00', weekdays: [0], interval_minutes: 1, run_at: '',
    target_type: 'task', target_key: 'mail', times: 1, options: {}, auto_start: true,
    next_run_at: '', last_run_at: '', missed_at: '', missed_reason: '', last_error: '',
  };
  const rules = [
    ...Array.from({ length: 25 }, (_, i) => ({ ...mailRule, id: `mail-${i}`, name: `主机邮箱 ${i + 1}` })),
    { ...mailRule, id: 'card', device_id: 'd2', name: '晚间放卡', target_key: 'barrier_card', options: { card_types: ['太鼓'] } },
  ];
  render(wrap(<SchedulesView {...props} devices={[device, second]} selectedDeviceId="d1"
    schedules={{ ...schedules, rules }} />));

  expect(screen.getByText('已显示 20 / 25 条')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: '编辑 主机邮箱 25' })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: '显示更多计划' }));
  expect(screen.getByRole('button', { name: '编辑 主机邮箱 25' })).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: '返回筛选' }));
  expect(screen.getByRole('region', { name: '计划筛选' })).toHaveFocus();

  const search = screen.getByRole('textbox', { name: '搜索计划' });
  fireEvent.change(search, { target: { value: '太鼓' } });
  expect(screen.getByText('没有匹配的计划')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('radio', { name: '全部设备 26' }));
  expect(screen.getByRole('button', { name: '编辑 晚间放卡' })).toBeInTheDocument();
  expect(screen.getByText('找到 1 条')).toBeInTheDocument();
  fireEvent.change(search, { target: { value: '' } });
  expect(screen.getByText('已显示 20 / 26 条')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: '编辑 晚间放卡' })).not.toBeInTheDocument();
});

it('shows each pending phone toggle and rolls back only the request that fails', async () => {
  const matchMedia = window.matchMedia.bind(window);
  vi.stubGlobal('matchMedia', (media: string) => ({
    ...matchMedia(media), matches: media === '(max-width: 767px)' || media === '(max-width: 1023px)',
  }));
  const first: SchedulesState['rules'][number] = {
    id: 'morning', name: '早间邮箱', device_id: 'd1', enabled: true,
    kind: 'daily', time_hhmm: '08:00', weekdays: [0], interval_minutes: 1, run_at: '',
    target_type: 'task', target_key: 'mail', times: 1, options: {}, auto_start: true,
    next_run_at: '2026-11-23T08:00:00+08:00', last_run_at: '', missed_at: '', missed_reason: '', last_error: '',
  };
  const second = { ...first, id: 'evening', name: '晚间邮箱' };
  let complete!: (value: typeof first) => void;
  let fail!: (error: Error) => void;
  mocks.setEnabled.mockImplementationOnce(() => new Promise((resolve) => { complete = resolve; }))
    .mockImplementationOnce(() => new Promise((_, reject) => { fail = reject; }));

  function Workspace() {
    const [rules, setRules] = useState([first, second]);
    return <SchedulesView {...props} schedules={{ ...schedules, rules }} onRuleEnabled={(saved) =>
      setRules((current) => current.map((rule) => rule.id === saved.id ? saved : rule))} />;
  }
  render(wrap(<Workspace />));
  const morning = screen.getByRole('switch', { name: '启用 早间邮箱' });
  const evening = screen.getByRole('switch', { name: '启用 晚间邮箱' });
  const morningRow = within(morning.closest('.schedule-phone-rule') as HTMLElement);
  const eveningRow = within(evening.closest('.schedule-phone-rule') as HTMLElement);

  fireEvent.click(morning);
  expect(morning).not.toBeChecked();
  expect(morning.closest('.schedule-rule-toggle')).toHaveAttribute('aria-busy', 'true');
  expect(morningRow.getByText('正在暂停')).toBeInTheDocument();
  expect(evening).toBeChecked();
  fireEvent.click(evening);
  expect(eveningRow.getByText('正在暂停')).toBeInTheDocument();
  expect(mocks.setEnabled.mock.calls).toEqual([['morning', false], ['evening', false]]);

  await act(async () => complete({ ...first, enabled: false, next_run_at: '' }));
  expect(morning).not.toBeChecked();
  expect(morningRow.getByText('已暂停')).toBeInTheDocument();
  await act(async () => fail(new Error('计划写入失败，请重试。')));
  expect(evening).toBeChecked();
  expect(evening.closest('.schedule-rule-toggle')).not.toHaveAttribute('aria-busy');
  expect(eveningRow.getByRole('alert')).toHaveTextContent('计划写入失败');
  expect(morning).not.toBeChecked();
  expect(props.onRefresh).not.toHaveBeenCalled();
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
  const target = dialog.getByRole('button', { name: new RegExp(`^选择${label}`) });
  expect(target.compareDocumentPosition(dialog.getByLabelText('执行时间')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  fireEvent.click(target);

  const search = await screen.findByPlaceholderText(`搜索${label}名称`);
  fireEvent.change(search, { target: { value: '没有此内容' } });
  expect(screen.getByText(`没有匹配的${label}`)).toBeInTheDocument();
  fireEvent.change(search, { target: { value: query } });
  const list = within(screen.getByRole('listbox', { name: `选择${label}` }));
  expect(list.getAllByRole('option')).toHaveLength(1);
  fireEvent.click(list.getByRole('option', { name }));
  fireEvent.click(dialog.getByRole('button', { name: '保存计划' }));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    name, target_type: type, target_key: key,
  })));
});

it('keeps the phone plan targets and configuration-based count while editing', async () => {
  const matchMedia = window.matchMedia.bind(window);
  vi.stubGlobal('matchMedia', (media: string) => ({
    ...matchMedia(media),
    matches: media === '(max-width: 767px)' || media === '(max-width: 1023px)',
  }));
  const rules: SchedulesState['rules'] = [{ id: 'default-count', name: '定时魂土', device_id: 'd1', enabled: true,
    kind: 'daily', time_hhmm: '08:00', weekdays: [0], interval_minutes: 120, run_at: '',
    target_type: 'task', target_key: 'solo', times: null, options: {}, auto_start: true,
    next_run_at: '', last_run_at: '', missed_at: '', missed_reason: '', last_error: '' }];
  const presets = [
    { id: 'morning', name: '晨间例行', created_at: '', items: [{ task: 'mail' }] },
    { id: 'evening', name: '晚间清理', created_at: '', items: [{ task: 'mail' }] },
  ];
  render(wrap(<SchedulesView {...props} presets={presets} schedules={{ ...schedules, rules }}
    tasks={[...tasks, { ...tasks[0], key: 'solo', name: '单人副本', takes_times: true }]} />));
  expect(screen.getByText(/单人副本 · 按配置次数/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: '编辑 定时魂土' }));
  const dialog = within(screen.getByTestId('schedule-dialog'));
  const inherited = () => dialog.getByRole('switch', { name: '使用配置中的默认次数' });
  expect(inherited()).toBeChecked();
  expect(dialog.queryByLabelText('执行次数')).not.toBeInTheDocument();
  fireEvent.click(dialog.getByRole('radio', { name: '组合方案' }));
  fireEvent.click(dialog.getByRole('button', { name: /^选择方案/ }));
  fireEvent.click(await screen.findByRole('option', { name: '晚间清理' }));
  fireEvent.click(dialog.getByRole('radio', { name: '单个任务' }));
  expect(dialog.getByRole('button', { name: /^选择任务/ })).toHaveTextContent('单人副本');
  expect(inherited()).toBeChecked();
  fireEvent.click(dialog.getByRole('radio', { name: '组合方案' }));
  expect(dialog.getByRole('button', { name: /^选择方案/ })).toHaveTextContent('晚间清理');
  fireEvent.click(dialog.getByRole('radio', { name: '单个任务' }));
  fireEvent.change(dialog.getByRole('textbox', { name: '计划名称' }), { target: { value: '每天魂土' } });
  fireEvent.click(dialog.getByRole('button', { name: '保存计划' }));
  await waitFor(() => expect(mocks.save).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    id: 'default-count', name: '每天魂土', target_type: 'task', target_key: 'solo', times: null,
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
