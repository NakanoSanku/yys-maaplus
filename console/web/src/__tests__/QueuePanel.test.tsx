import { fireEvent, render, screen } from '@testing-library/react';
import { Theme } from '@astryxdesign/core/theme';
import { describe, expect, it, vi } from 'vitest';
import { defaultThemeSlug, themes } from '../../astryx-themes.js';
import type { QueueItem, QueuePreset, TaskCatalogEntry } from '../api/types';
import { QueuePanel } from '../components/QueuePanel';

const SAMPLE_TASKS: TaskCatalogEntry[] = [
  {
    key: 'daily',
    name: '一键日常',
    scene: '庭院',
    start_hint: '庭院',
    enabled_by_default: true,
    takes_times: false,
    category: 'routine',
  },
  {
    key: 'solo',
    name: '单人副本',
    scene: '探索',
    start_hint: '探索',
    enabled_by_default: true,
    takes_times: true,
    category: 'battle',
  },
  {
    key: 'golden',
    name: '黄金之河',
    scene: '活动',
    start_hint: '活动',
    enabled_by_default: false,
    takes_times: true,
    category: 'activity',
  },
];

const SAMPLE_PRESETS: QueuePreset[] = [
  {
    id: 'preset-daily-oneclick',
    name: '一键日常',
    items: [
      { task: 'daily', times: 1 },
      { task: 'foster', times: 1 },
    ],
    created_at: '',
  },
];

const SAMPLE_ITEMS: QueueItem[] = [
  {
    id: 'q1',
    task: 'daily',
    task_name: '一键日常',
    times: null,
    options: {},
    status: 'failed',
    completed: 0,
    result: null,
    error: '模板未找到',
    report_path: '',
    created_at: '2026-11-14T10:00:00+08:00',
    started_at: '',
    finished_at: '',
    schedule_id: '',
  },
  {
    id: 'q2',
    task: 'solo',
    task_name: '单人副本',
    times: 10,
    options: {},
    status: 'pending',
    completed: 0,
    result: null,
    error: '',
    report_path: '',
    created_at: '2026-11-14T10:01:00+08:00',
    started_at: '',
    finished_at: '',
    schedule_id: '',
  },
  {
    id: 'q3',
    task: 'solo',
    task_name: '单人副本',
    times: 5,
    options: {},
    status: 'pending',
    completed: 0,
    result: null,
    error: '',
    report_path: '',
    created_at: '2026-11-14T10:02:00+08:00',
    started_at: '',
    finished_at: '',
    schedule_id: '',
  },
];

describe('QueuePanel', () => {
  it('prevents removal of a paused task and supports searching the grouped catalog', async () => {
    const remove = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1"
      items={[{ ...SAMPLE_ITEMS[0], status: 'paused' }]} tasks={SAMPLE_TASKS} presets={[]}
      onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={remove} onRetry={vi.fn()}
      onClearFinished={vi.fn()} onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);
    const button = screen.getByRole('button', { name: /移除/ });
    expect(button).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(button);
    expect(remove).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    fireEvent.change(await screen.findByRole('textbox', { name: '搜索任务' }), { target: { value: '黄金' } });
    expect(screen.getByRole('button', { name: /黄金之河/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /单人副本/ })).not.toBeInTheDocument();
    expect(screen.getByText('默认未启用')).toBeInTheDocument();
  });
  it('renders rows, overflow presets, grouped task dialog, and dispatches actions', async () => {
    const onEnqueue = vi.fn();
    const onReorder = vi.fn();
    const onRemove = vi.fn();
    const onRetry = vi.fn();
    const onClearFinished = vi.fn();
    const onClearAll = vi.fn();
    const onApplyPreset = vi.fn();
    const onSavePreset = vi.fn();
    const onDeletePreset = vi.fn();

    render(
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <QueuePanel
          deviceId="dev1"
          items={SAMPLE_ITEMS}
          tasks={SAMPLE_TASKS}
          presets={SAMPLE_PRESETS}
          onEnqueue={onEnqueue}
          onReorder={onReorder}
          onRemove={onRemove}
          onRetry={onRetry}
          onClearFinished={onClearFinished}
          onClearAll={onClearAll}
          onApplyPreset={onApplyPreset}
          onSavePreset={onSavePreset}
          onDeletePreset={onDeletePreset}
        />
      </Theme>,
    );

    expect(screen.getByText('共 3 项')).toBeInTheDocument();
    expect(screen.getByText('模板未找到')).toBeInTheDocument();
    expect(screen.getByText('0/10 次')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '重试' }));
    expect(onRetry).toHaveBeenCalledWith('q1');

    const upButtons = screen.getAllByRole('button', { name: /上移/ });
    expect(upButtons[0]).toHaveAttribute('aria-disabled', 'true');
    expect(upButtons[1]).not.toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(upButtons[1]);
    expect(onReorder).toHaveBeenCalledWith(['q1', 'q3', 'q2']);

    const delButtons = screen.getAllByRole('button', { name: /移除/ });
    fireEvent.click(delButtons[0]);
    expect(onRemove).toHaveBeenCalledWith('q1');

    fireEvent.click(screen.getByRole('button', { name: '队列更多操作' }));
    fireEvent.click(await screen.findByText('应用方案'));
    fireEvent.click(await screen.findByRole('button', { name: '应用' }));
    expect(onApplyPreset).toHaveBeenCalledWith('preset-daily-oneclick');

    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    expect(await screen.findByText('黄金之河')).toBeInTheDocument();
    expect(screen.getByText('默认未启用')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '加入队列' }));
    expect(onEnqueue).toHaveBeenCalledWith('daily', 1, {});
  });
  it.each([['下移', 0], ['上移', 1], ['重试', -1], ['删除', -1]] as const)(
    'phone overflow %s dispatches the correct row operation', async (label, pendingIndex) => {
      const reorder = vi.fn(), retry = vi.fn(), remove = vi.fn();
      render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
        items={SAMPLE_ITEMS} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()}
        onReorder={reorder} onRemove={remove} onRetry={retry} onClearFinished={vi.fn()}
        onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} /></Theme>);
      fireEvent.click(pendingIndex < 0 ? screen.getByRole('button', { name: '操作 一键日常' })
        : screen.getAllByRole('button', { name: '操作 单人副本' })[pendingIndex]);
      const actions = await screen.findAllByText(label);
      // Astryx keeps closed popovers mounted; select the matching row's action.
      fireEvent.click(actions[pendingIndex < 0 ? 0 : pendingIndex]);
      if (pendingIndex >= 0) expect(reorder).toHaveBeenCalledWith(['q1', 'q3', 'q2']);
      if (label === '重试') expect(retry).toHaveBeenCalledWith('q1');
      if (label === '删除') expect(remove).toHaveBeenCalledWith('q1');
    });

  it('shows what a plan contains, its round on each queue item, and saves a round count', async () => {
    const onSavePreset = vi.fn();
    const plan: QueuePreset = {
      id: 'plan-scroll', name: '一键绘卷', created_at: '', rounds: 520, rest: true,
      description: '探索攒突破券，个人突破用掉',
      items: [{ task: 'solo', times: 20, options: { profile: 'scroll' } }, { task: 'golden', times: null }],
    };
    const items: QueueItem[] = [
      { ...SAMPLE_ITEMS[1], id: 'a', group_id: 'g', group_name: '一键绘卷', round: 3, rounds: 520 },
      { ...SAMPLE_ITEMS[1], id: 'b', group_id: 'h', group_name: '一键日常', round: 1, rounds: 1 },
    ];
    const ui = (<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1"
      items={items} tasks={[...SAMPLE_TASKS, { ...SAMPLE_TASKS[0], key: 'scroll', name: '一键绘卷', plan_id: 'plan-scroll' }]}
      presets={[plan]} onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()}
      onClearFinished={vi.fn()} onApplyPreset={vi.fn()} onSavePreset={onSavePreset} onDeletePreset={vi.fn()} />
    </Theme>);
    const first = render(ui);
    expect(screen.getByTestId('queue-plan-a')).toHaveTextContent('方案：一键绘卷 · 第 3/520 轮');
    expect(screen.getByTestId('queue-plan-b')).toHaveTextContent('方案：一键日常');
    expect(screen.getByTestId('queue-plan-b')).not.toHaveTextContent('轮');

    fireEvent.click(screen.getByRole('button', { name: '队列更多操作' }));
    fireEvent.click(await screen.findByText('应用方案'));
    const list = await screen.findByTestId('plan-items-plan-scroll');
    expect(list).toHaveTextContent('单人副本 ×20');
    expect(list).toHaveTextContent('黄金之河');
    expect(screen.getByText(/循环 520 轮/)).toBeInTheDocument();
    expect(screen.getByText('每隔几轮随机休息几分钟')).toBeInTheDocument();
    // A fresh mount for the second dialog: closing the first one with Escape raced the menu.
    first.unmount();
    render(ui);

    fireEvent.click(screen.getByRole('button', { name: '队列更多操作' }));
    fireEvent.click(await screen.findByText('存为方案'));
    fireEvent.change(await screen.findByRole('textbox', { name: '方案名称' }), { target: { value: '我的循环' } });
    fireEvent.change(screen.getByLabelText(/循环轮数/), { target: { value: '4' } });
    fireEvent.click(screen.getByRole('button', { name: '保存方案' }));
    expect(onSavePreset).toHaveBeenCalledWith('我的循环', expect.any(Array), 4);
  });
});
