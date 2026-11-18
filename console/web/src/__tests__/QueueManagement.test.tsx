import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { QueueItem, TaskCatalogEntry } from '../api/types';
import { QueuePanel, type QueuePanelProps } from '../components/QueuePanel';

const toast = vi.hoisted(() => vi.fn());
vi.mock('@astryxdesign/core/Toast', () => ({ useToast: () => toast }));

const tasks: TaskCatalogEntry[] = [
  { key: 'solo', name: '单人副本', scene: '', start_hint: '', enabled_by_default: true, takes_times: true, category: 'battle' },
  { key: 'mail', name: '领取邮箱', scene: '', start_hint: '', enabled_by_default: true, takes_times: false, category: 'routine' },
];
const item = (id: string, patch: Partial<QueueItem> = {}): QueueItem => ({
  id, task: 'solo', task_name: '单人副本', times: 10, status: 'pending', completed: 0,
  options: {}, result: null, error: '', report_path: '', created_at: '', started_at: '', finished_at: '', schedule_id: '', ...patch,
});
function panel(props: Partial<QueuePanelProps> = {}) {
  return <Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="d1" items={[item('a')]}
    tasks={tasks} presets={[]} onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={vi.fn()}
    onRetry={vi.fn()} onClearFinished={vi.fn()} onApplyPreset={vi.fn()} onSavePreset={vi.fn()}
    onDeletePreset={vi.fn()} onUpdate={vi.fn()} onRepeat={vi.fn()} {...props} /></Theme>;
}

describe('queue editing and repeat controls', () => {
  it('edits a pending count and preserves the dialog on save errors', async () => {
    const update = vi.fn().mockRejectedValueOnce(new Error('队列已变化')).mockResolvedValueOnce(undefined);
    render(panel({ onUpdate: update }));
    fireEvent.click(screen.getByRole('button', { name: '修改 单人副本' }));
    fireEvent.change(await screen.findByLabelText('执行次数'), { target: { value: '30' } });
    fireEvent.blur(screen.getByLabelText('执行次数'));
    fireEvent.click(screen.getByRole('button', { name: '保存修改' }));
    expect(await screen.findByText('队列已变化')).toBeInTheDocument();
    expect(update).toHaveBeenCalledWith('a', { task: 'solo', times: 30 });
    fireEvent.click(screen.getByRole('button', { name: '保存修改' }));
    await waitFor(() => expect(screen.queryByRole('button', { name: '保存修改' })).not.toBeInTheDocument());
  });

  it('uses configuration defaults without changing the count to one', async () => {
    const update = vi.fn();
    render(panel({ onUpdate: update }));
    fireEvent.click(screen.getByRole('button', { name: '修改 单人副本' }));
    fireEvent.click(await screen.findByRole('switch', { name: '使用配置中的默认次数' }));
    fireEvent.click(screen.getByRole('button', { name: '保存修改' }));
    await waitFor(() => expect(update).toHaveBeenCalledWith('a', { task: 'solo', times: null }));
  });

  it('does not submit a previous count when the typed count is fractional', async () => {
    const update = vi.fn();
    render(panel({ onUpdate: update }));
    fireEvent.click(screen.getByRole('button', { name: '修改 单人副本' }));
    fireEvent.change(await screen.findByLabelText('执行次数'), { target: { value: '2.5' } });
    fireEvent.blur(screen.getByLabelText('执行次数'));
    await waitFor(() => expect(screen.getByRole('button', { name: '保存修改' })).toHaveAttribute('aria-disabled', 'true'));
    fireEvent.click(screen.getByRole('button', { name: '保存修改' }));
    expect(update).not.toHaveBeenCalled();
  });

  it('locks editing if the worker claims a task while the dialog is open', async () => {
    const update = vi.fn();
    const view = render(panel({ onUpdate: update }));
    fireEvent.click(screen.getByRole('button', { name: '修改 单人副本' }));
    await screen.findByLabelText('执行次数');
    view.rerender(panel({ onUpdate: update, items: [item('a', { status: 'running' })] }));
    expect(await screen.findByText('任务状态已变化')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '保存修改' }));
    expect(update).not.toHaveBeenCalled();
  });

  it('locates an edited phone task beyond the first page after its name changes', async () => {
    const waiting = Array.from({ length: 24 }, (_, index) => item(`mail-${index}`, { task: 'mail', task_name: '领取邮箱', times: 1 }));
    const saved = item('a', { task: 'digui', task_name: '地域鬼王', times: 3 });
    const update = vi.fn().mockResolvedValue(saved);
    const props = { isPhone: true, onUpdate: update, tasks: [...tasks, { ...tasks[0], key: 'digui', name: '地域鬼王' }] };
    const view = render(panel({ ...props, items: [...waiting, item('a', { times: 3 })] }));
    const search = screen.getByRole('textbox', { name: '搜索队列' });
    fireEvent.change(search, { target: { value: '单人副本' } });
    fireEvent.click(screen.getByRole('button', { name: '操作 单人副本' }));
    const menu = within(await screen.findByRole('dialog', { name: '操作 单人副本' }));
    fireEvent.click(menu.getByRole('button', { name: '修改设置' }));
    const dialog = within(await screen.findByRole('dialog', { name: '修改队列任务' }));
    fireEvent.click(dialog.getByRole('button', { name: /任务类型/ }));
    const taskSearch = await screen.findByPlaceholderText('搜索任务名称');
    fireEvent.change(taskSearch, { target: { value: '地域' } });
    fireEvent.click(await screen.findByRole('option', { name: '地域鬼王' }));
    fireEvent.click(dialog.getByRole('button', { name: '保存修改' }));
    await waitFor(() => expect(update).toHaveBeenCalledExactlyOnceWith('a', { task: 'digui', times: 3 }));
    view.rerender(panel({ ...props, items: [...waiting, saved] }));

    const row = screen.getByTestId('queue-item-a');
    await waitFor(() => expect(row).toHaveFocus());
    expect(row).toHaveTextContent('地域鬼王');
    expect(row).toHaveTextContent('队列第 25 项');
    expect(search).toHaveValue('');
    expect(screen.queryByTestId('queue-item-mail-20')).not.toBeInTheDocument();
  });

  it('brings an added phone task into view from a filtered results list', async () => {
    const previous = [item('finished', { status: 'done' }), ...Array.from({ length: 25 }, (_, index) => item(`waiting-${index}`))];
    const added = item('mail-new', { task: 'mail', task_name: '领取邮箱', times: 1 });
    const enqueue = vi.fn().mockResolvedValue(added);
    const props = { isPhone: true, onEnqueue: enqueue };
    const view = render(panel({ ...props, items: previous }));
    fireEvent.click(screen.getByRole('radio', { name: '已结束 1' }));
    const search = screen.getByRole('textbox', { name: '搜索队列' });
    fireEvent.change(search, { target: { value: '单人副本' } });
    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    const picker = within(await screen.findByTestId('add-task-dialog'));
    fireEvent.change(picker.getByRole('textbox', { name: '搜索任务' }), { target: { value: '领取邮箱' } });
    fireEvent.click(picker.getByRole('button', { name: '加入队列' }));
    await waitFor(() => expect(enqueue).toHaveBeenCalledExactlyOnceWith('mail', 1, {}));
    view.rerender(panel({ ...props, items: [...previous, added] }));

    const row = await screen.findByTestId('queue-item-mail-new');
    await waitFor(() => expect(row).toHaveFocus());
    expect(search).toHaveValue('');
    expect(screen.getByRole('radio', { name: '当前任务 26' })).toHaveAttribute('aria-checked', 'true');
    expect(row).toHaveTextContent('队列第 26 项');
    expect(screen.queryByTestId('queue-item-waiting-24')).not.toBeInTheDocument();
  });

  it('moves a filtered phone task by its position in the whole waiting queue', async () => {
    const move = vi.fn().mockRejectedValueOnce(new Error('暂时无法保存队列')).mockResolvedValueOnce(undefined);
    const dismiss = vi.fn();
    toast.mockReturnValueOnce(dismiss);
    const waiting = Array.from({ length: 25 }, (_, index) => item(`row-${index}`, {
      task_name: index === 4 ? '目标任务' : `御灵 ${index}`,
    }));
    render(panel({ isPhone: true, items: [item('running', { status: 'running' }), ...waiting], onMove: move }));
    fireEvent.change(screen.getByRole('textbox', { name: '搜索队列' }), { target: { value: '目标任务' } });
    fireEvent.click(screen.getByRole('button', { name: '操作 目标任务' }));
    const menu = within(await screen.findByRole('dialog', { name: '操作 目标任务' }));
    fireEvent.click(menu.getByRole('button', { name: '移到指定位置' }));
    const dialog = within(await screen.findByRole('dialog', { name: '移到指定位置' }));
    expect(dialog.getByText('当前第 5 位，共 25 项待执行')).toBeInTheDocument();
    const positionInput = () => dialog.getByLabelText('移动到第几位');
    const preview = dialog.getByLabelText('移动后相邻任务');
    expect(positionInput()).toHaveValue('5');
    expect(dialog.getByRole('button', { name: '确认移动' })).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(dialog.getByRole('button', { name: '队尾' }));
    expect(positionInput()).toHaveValue('25');
    expect(preview).toHaveTextContent('前一项御灵 24');
    expect(preview).not.toHaveTextContent('后一项');
    fireEvent.click(dialog.getByRole('button', { name: '队首' }));
    expect(positionInput()).toHaveValue('1');
    expect(preview).toHaveTextContent('后一项御灵 0');
    expect(preview).not.toHaveTextContent('前一项');
    fireEvent.change(positionInput(), { target: { value: '1.5' } });
    fireEvent.blur(positionInput());
    expect(dialog.getByRole('button', { name: '确认移动' })).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(dialog.getByRole('button', { name: '队首' }));
    expect(positionInput()).toHaveValue('1');
    expect(dialog.getByLabelText('移动后相邻任务')).toHaveTextContent('后一项御灵 0');
    expect(move).not.toHaveBeenCalled();
    fireEvent.change(positionInput(), { target: { value: '22' } });
    fireEvent.blur(positionInput());
    expect(dialog.getByLabelText('移动后相邻任务')).toHaveTextContent('前一项御灵 21');
    expect(dialog.getByLabelText('移动后相邻任务')).toHaveTextContent('后一项御灵 22');
    fireEvent.click(dialog.getByRole('button', { name: '确认移动' }));
    expect(await dialog.findByText('暂时无法保存队列')).toBeInTheDocument();
    expect(positionInput()).toHaveValue('22');
    fireEvent.click(dialog.getByRole('button', { name: '确认移动' }));
    await waitFor(() => expect(screen.queryByRole('dialog', { name: '移到指定位置' })).not.toBeInTheDocument());
    expect(move.mock.calls).toEqual([['row-4', 22], ['row-4', 22]]);
    expect(toast).toHaveBeenCalledWith(expect.objectContaining({ body: '已移到待执行第 22 位' }));
    fireEvent.change(screen.getByRole('textbox', { name: '搜索队列' }), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: '操作 御灵 1' }));
    await screen.findByRole('dialog', { name: '操作 御灵 1' });
    expect(dismiss).toHaveBeenCalledOnce();
  });

  it('brings a phone task into view after moving it past the first batch', async () => {
    const target = item('target', { task_name: '待移动任务' });
    const waiting = Array.from({ length: 24 }, (_, index) => item(`waiting-${index}`));
    const move = vi.fn(async () => {
      view.rerender(panel({ ...props, items: [...waiting, target] }));
    });
    const props = { isPhone: true, onMove: move };
    const view = render(panel({ ...props, items: [target, ...waiting] }));
    fireEvent.click(screen.getByRole('button', { name: '操作 待移动任务' }));
    const menu = within(await screen.findByRole('dialog', { name: '操作 待移动任务' }));
    fireEvent.click(menu.getByRole('button', { name: '移到指定位置' }));
    const dialog = within(await screen.findByRole('dialog', { name: '移到指定位置' }));
    fireEvent.click(dialog.getByRole('button', { name: '队尾' }));
    fireEvent.click(dialog.getByRole('button', { name: '确认移动' }));

    await waitFor(() => expect(screen.getByTestId('queue-item-target')).toHaveFocus());
    expect(move).toHaveBeenCalledExactlyOnceWith('target', 25);
    expect(screen.getByTestId('queue-item-target')).toHaveTextContent('队列第 25 项');
    expect(screen.queryByTestId('queue-item-waiting-23')).not.toBeInTheDocument();
  });

  it('prevents moving a task after the worker has taken it from the waiting queue', async () => {
    const move = vi.fn();
    const target = item('a', { task_name: '目标任务' });
    const other = item('b');
    const props = { isPhone: true, onMove: move };
    const view = render(panel({ ...props, items: [target, other] }));
    fireEvent.click(screen.getByRole('button', { name: '操作 目标任务' }));
    const menu = within(await screen.findByRole('dialog', { name: '操作 目标任务' }));
    fireEvent.click(menu.getByRole('button', { name: '移到指定位置' }));
    const dialog = within(await screen.findByRole('dialog', { name: '移到指定位置' }));
    view.rerender(panel({ ...props, items: [{ ...target, status: 'running' }, other] }));
    expect(dialog.getByText('此任务已离开待执行队列')).toBeInTheDocument();
    fireEvent.click(dialog.getByRole('button', { name: '确认移动' }));
    expect(move).not.toHaveBeenCalled();
  });

  it.each([false, true])('offers rerun for completed tasks on phone=%s', async (isPhone) => {
    const retry = vi.fn();
    render(panel({ items: [item('done', { status: 'done', completed: 10 })], onRetry: retry, isPhone }));
    if (isPhone) {
      fireEvent.click(screen.getByRole('button', { name: '操作 单人副本' }));
      fireEvent.click(await screen.findByText('重新运行'));
    } else fireEvent.click(screen.getByRole('button', { name: '重新运行' }));
    expect(retry).toHaveBeenCalledWith('done');
  });

  it('lets a finished task be edited and queued again before starting', async () => {
    const update = vi.fn();
    render(panel({ items: [item('done', { status: 'done', completed: 10 })], onUpdate: update }));
    fireEvent.click(screen.getByRole('button', { name: '修改 单人副本' }));
    fireEvent.change(await screen.findByLabelText('执行次数'), { target: { value: '20' } });
    fireEvent.blur(screen.getByLabelText('执行次数'));
    fireEvent.click(screen.getByRole('button', { name: '保存并重新排队' }));
    await waitFor(() => expect(update).toHaveBeenCalledWith('done', { task: 'solo', times: 20 }));
  });

  it('repeats only the selected tasks in order and omits historical plan rounds', async () => {
    const repeat = vi.fn();
    const items = [item('old', { group_id: 'g', round: 1, rounds: 2, status: 'done' }),
      item('a', { group_id: 'g', round: 2, rounds: 2 }), item('b', { task: 'mail', task_name: '领取邮箱', times: 1 })];
    render(panel({ items, onRepeat: repeat }));
    fireEvent.click(screen.getByRole('button', { name: '循环运行' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getAllByRole('checkbox')).toHaveLength(2);
    fireEvent.click(within(dialog).getByRole('checkbox', { name: /领取邮箱/ }));
    fireEvent.change(screen.getByLabelText('队列运行轮数'), { target: { value: '3' } });
    fireEvent.blur(screen.getByLabelText('队列运行轮数'));
    fireEvent.click(screen.getByRole('button', { name: '开始运行' }));
    await waitFor(() => expect(repeat).toHaveBeenCalledWith(['a'], 3));
  });

  it('clears and restores phone selections while keeping the queue order', async () => {
    const repeat = vi.fn();
    const items = [
      item('old', { group_id: 'g', round: 1, status: 'done' }),
      item('a', { group_id: 'g', round: 2, times: 7 }),
      item('b', { task: 'mail', task_name: '领取邮箱', times: 1 }),
      item('c', { times: 20 }),
    ];
    render(panel({ items, isPhone: true, onRepeat: repeat }));
    fireEvent.click(screen.getByRole('button', { name: '循环运行' }));
    const dialog = within(await screen.findByRole('dialog'));
    const clear = dialog.getByRole('button', { name: '清空选择' });
    const selectAll = dialog.getByRole('button', { name: '全选任务' });
    const start = dialog.getByRole('button', { name: '开始运行' });
    expect(dialog.getByText('已选 3 / 3 项')).toBeInTheDocument();

    fireEvent.click(clear);
    expect(dialog.getByText('已选 0 / 3 项')).toBeInTheDocument();
    expect(start).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(selectAll);
    expect(dialog.getByText('已选 3 / 3 项')).toBeInTheDocument();
    fireEvent.click(clear);
    fireEvent.click(dialog.getByRole('checkbox', { name: /领取邮箱/ }));
    fireEvent.click(dialog.getByRole('checkbox', { name: /单人副本 · 7 次/ }));
    expect(dialog.getByText('已选 2 / 3 项')).toBeInTheDocument();
    fireEvent.click(start);
    await waitFor(() => expect(repeat).toHaveBeenCalledExactlyOnceWith(['a', 'b'], 2));
  });

  it('can rerun just the failed phone tasks in queue order', async () => {
    const repeat = vi.fn();
    const items = [
      item('old-failure', { group_id: 'g', round: 1, status: 'failed' }),
      item('latest-round', { group_id: 'g', round: 2, status: 'done' }),
      item('failed-first', { task_name: '御灵', status: 'failed', times: 3 }),
      item('waiting', { status: 'pending' }),
      item('failed-last', { task_name: '探索', status: 'failed', times: 8 }),
    ];
    render(panel({ items, isPhone: true, onRepeat: repeat }));
    fireEvent.click(screen.getByRole('button', { name: '队列更多操作' }));
    fireEvent.click(await screen.findByRole('button', { name: '重新运行队列' }));
    const dialog = within(await screen.findByRole('dialog', { name: '运行任务队列' }));
    fireEvent.click(dialog.getByRole('button', { name: '仅选失败' }));
    expect(dialog.getByText('已选 2 / 4 项')).toBeInTheDocument();
    expect(dialog.getByRole('checkbox', { name: /御灵.*失败/ })).toBeChecked();
    expect(dialog.getByRole('checkbox', { name: /探索.*失败/ })).toBeChecked();
    expect(dialog.getAllByRole('checkbox', { checked: false })).toHaveLength(2);
    fireEvent.click(dialog.getByRole('button', { name: '开始运行' }));
    await waitFor(() => expect(repeat).toHaveBeenCalledExactlyOnceWith(['failed-first', 'failed-last'], 1));
  });

  it('supports continuous looping and finishing the current round', async () => {
    const repeat = vi.fn(), end = vi.fn();
    const view = render(panel({ onRepeat: repeat }));
    fireEvent.click(screen.getByRole('button', { name: '循环运行' }));
    fireEvent.click(await screen.findByRole('switch', { name: '持续循环，直到手动停止' }));
    expect(screen.queryByLabelText('队列运行轮数')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '开始运行' }));
    await waitFor(() => expect(repeat).toHaveBeenCalledWith(['a'], 0));
    view.rerender(panel({ items: [item('a', { status: 'running', group_id: 'g', group_name: '任务队列循环', round: 4, rounds: 0 })], onEndLoops: end }));
    expect(screen.getByText(/第 4 轮 · 持续循环/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '循环运行' })).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(screen.getByRole('button', { name: '本轮后停止' }));
    expect(end).toHaveBeenCalledOnce();
  });
});
