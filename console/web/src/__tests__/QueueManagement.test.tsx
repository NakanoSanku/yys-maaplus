import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { QueueItem, TaskCatalogEntry } from '../api/types';
import { QueuePanel, type QueuePanelProps } from '../components/QueuePanel';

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
