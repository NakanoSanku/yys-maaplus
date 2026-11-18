import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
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

const BARRIER_TASK: TaskCatalogEntry = {
  key: 'barrier_card', name: '放置结界卡', scene: '结界卡配置', start_hint: '结界卡配置',
  enabled_by_default: true, takes_times: false, category: 'routine',
  card_types: ['太鼓', '斗鱼', '伞室内', '太阴符咒', '特殊变异'],
};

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
  it('adds an ordered subset of barrier card types to the queue payload', async () => {
    const enqueue = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1"
      items={[]} tasks={[BARRIER_TASK]} presets={[]} onEnqueue={enqueue} onReorder={vi.fn()} onRemove={vi.fn()}
      onRetry={vi.fn()} onClearFinished={vi.fn()} onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);
    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    fireEvent.click(await screen.findByRole('switch', { name: '使用设备默认优先级' }));
    fireEvent.click(screen.getByRole('combobox', { name: '添加卡种' }));
    fireEvent.click(await screen.findByRole('option', { name: '斗鱼' }));
    fireEvent.click(screen.getByRole('button', { name: '上移 斗鱼' }));
    fireEvent.click(screen.getByRole('button', { name: '加入队列' }));
    await waitFor(() => expect(enqueue).toHaveBeenCalledWith('barrier_card', 1, { card_types: ['斗鱼', '太鼓'] }));
  });

  it('brings recently added manual tasks to the top of the phone catalog', async () => {
    const enqueue = vi.fn();
    const recentCard: QueueItem = {
      ...SAMPLE_ITEMS[1], id: 'recent-card', task: BARRIER_TASK.key, task_name: BARRIER_TASK.name,
      created_at: '2026-11-14T10:04:00+08:00', options: { card_types: ['斗鱼'] },
    };
    const scheduled: QueueItem = {
      ...recentCard, id: 'scheduled', task: 'golden', task_name: '黄金之河',
      created_at: '2026-11-14T10:05:00+08:00', schedule_id: 'scheduled',
    };
    const items = [recentCard, ...SAMPLE_ITEMS, scheduled];
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={items} tasks={[...SAMPLE_TASKS, BARRIER_TASK]} presets={[]} onEnqueue={enqueue}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);
    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    const dialog = within(await screen.findByTestId('add-task-dialog'));
    const recent = within(await dialog.findByRole('group', { name: '最近添加' })).getAllByRole('button');
    expect(recent).toHaveLength(3);
    expect(recent[0]).toHaveTextContent(BARRIER_TASK.name);
    expect(recent[1]).toHaveTextContent('单人副本');
    expect(recent[2]).toHaveTextContent('一键日常');
    expect(dialog.getAllByRole('button', { name: /^放置结界卡/ })).toHaveLength(1);
    expect(dialog.queryByRole('button', { name: '加入队列' })).not.toBeInTheDocument();

    fireEvent.click(dialog.getByRole('radio', { name: '战斗' }));
    expect(dialog.queryByRole('group', { name: '最近添加' })).not.toBeInTheDocument();
    fireEvent.click(dialog.getByRole('radio', { name: '全部' }));
    fireEvent.click(dialog.getByRole('button', { name: /^放置结界卡/ }));
    expect(dialog.getByRole('heading', { name: '放置结界卡' })).toBeInTheDocument();
    expect(dialog.getByRole('switch', { name: '使用设备默认优先级' })).toBeChecked();
    fireEvent.click(dialog.getByRole('button', { name: '加入队列' }));
    await waitFor(() => expect(enqueue).toHaveBeenCalledExactlyOnceWith('barrier_card', 1, {}));
  });

  it('finds card types across phone task groups and preserves the card priorities', async () => {
    const enqueue = vi.fn();
    const anotherBattle = { ...SAMPLE_TASKS[1], key: 'spirit', name: '御灵副本' };
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[]} tasks={[...SAMPLE_TASKS, anotherBattle, BARRIER_TASK]} presets={[]} onEnqueue={enqueue}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);
    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    fireEvent.click(await screen.findByRole('radio', { name: '战斗' }));
    expect(screen.queryByRole('button', { name: /^放置结界卡/ })).not.toBeInTheDocument();
    const initialSearch = screen.getByRole('textbox', { name: '搜索任务' });
    fireEvent.change(initialSearch, { target: { value: '副本' } });
    expect(fireEvent.keyDown(initialSearch, { key: 'Enter' })).toBe(false);
    expect(initialSearch).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^单人副本/ })).toHaveFocus();
    fireEvent.change(initialSearch, { target: { value: '太鼓' } });
    expect(screen.getByText('全部分类 · 1 项任务')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^放置结界卡/ })).toBeInTheDocument();
    expect(screen.queryByRole('switch', { name: '使用设备默认优先级' })).not.toBeInTheDocument();
    fireEvent.keyDown(initialSearch, { key: 'Enter', isComposing: true });
    expect(initialSearch).toBeInTheDocument();
    fireEvent.keyDown(initialSearch, { key: 'Enter' });
    expect(screen.getByRole('heading', { name: '放置结界卡' })).toBeInTheDocument();
    expect(enqueue).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('switch', { name: '使用设备默认优先级' }));
    const candidates = screen.getByRole('group', { name: '添加卡种' });
    fireEvent.click(within(candidates).getByRole('button', { name: '添加 斗鱼' }));
    expect(within(candidates).queryByRole('button', { name: '添加 斗鱼' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '上移 斗鱼' }));

    fireEvent.click(screen.getByRole('button', { name: '返回任务列表' }));
    const search = screen.getByRole('textbox', { name: '搜索任务' });
    expect(search).toHaveValue('太鼓');
    fireEvent.change(search, { target: { value: '' } });
    expect(screen.getByRole('radio', { name: '战斗' })).toHaveAttribute('aria-checked', 'true');
    expect(screen.queryByRole('button', { name: /^放置结界卡/ })).not.toBeInTheDocument();
    fireEvent.change(search, { target: { value: '太鼓' } });
    fireEvent.click(screen.getByRole('button', { name: /^放置结界卡/ }));
    fireEvent.click(screen.getByRole('button', { name: '加入队列' }));
    await waitFor(() => expect(enqueue).toHaveBeenCalledWith('barrier_card', 1, { card_types: ['斗鱼', '太鼓'] }));
  });

  it('continues adding from the same phone search after a confirmed enqueue', async () => {
    const enqueue = vi.fn().mockRejectedValueOnce(new Error('暂时无法入队')).mockResolvedValue(undefined);
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[]} tasks={[...SAMPLE_TASKS, BARRIER_TASK]} presets={[]} onEnqueue={enqueue}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);
    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    fireEvent.click(await screen.findByRole('radio', { name: '战斗' }));
    fireEvent.change(screen.getByRole('textbox', { name: '搜索任务' }), { target: { value: '太鼓' } });
    fireEvent.click(screen.getByRole('button', { name: '设置任务' }));
    fireEvent.click(screen.getByRole('switch', { name: '使用设备默认优先级' }));
    fireEvent.click(screen.getByRole('button', { name: '加入并继续' }));
    expect(await screen.findByText('暂时无法入队')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: '放置结界卡' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '加入并继续' }));

    expect((await screen.findByText('已加入队列')).parentElement).toHaveTextContent('放置结界卡');
    expect(enqueue).toHaveBeenNthCalledWith(2, 'barrier_card', 1, { card_types: ['太鼓'] }, true);
    const search = screen.getByRole('textbox', { name: '搜索任务' });
    expect(search).toHaveValue('太鼓');
    expect(screen.queryByRole('button', { name: '加入队列' })).not.toBeInTheDocument();
    fireEvent.change(search, { target: { value: '' } });
    expect(screen.getByRole('radio', { name: '战斗' })).toHaveAttribute('aria-checked', 'true');
    fireEvent.click(screen.getByRole('button', { name: /^单人副本/ }));
    fireEvent.click(screen.getByRole('button', { name: '加入并继续' }));
    await waitFor(() => expect(enqueue).toHaveBeenNthCalledWith(3, 'solo', 1, {}, true));
    fireEvent.click(await screen.findByRole('button', { name: '查看队列' }));
    await waitFor(() => expect(screen.queryByTestId('add-task-dialog')).not.toBeInTheDocument());
    expect(enqueue).toHaveBeenCalledTimes(3);
  });

  it('restores an existing card order and keeps the remaining subset on save', async () => {
    const update = vi.fn();
    const card: QueueItem = {
      ...SAMPLE_ITEMS[1], task: BARRIER_TASK.key, task_name: BARRIER_TASK.name, times: 1,
      options: { card_types: ['太阴符咒', '斗鱼'] },
    };
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1"
      items={[card]} tasks={[BARRIER_TASK]} presets={[]} onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={vi.fn()}
      onRetry={vi.fn()} onUpdate={update} onClearFinished={vi.fn()} onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);
    expect(screen.getByText('太阴符咒 → 斗鱼')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '修改 放置结界卡' }));
    fireEvent.click(screen.getByRole('button', { name: '移除 太阴符咒' }));
    expect(screen.getByRole('button', { name: '移除 斗鱼' })).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(screen.getByRole('button', { name: '保存修改' }));
    await waitFor(() => expect(update).toHaveBeenCalledWith(card.id,
      { task: 'barrier_card', times: 1, options: { card_types: ['斗鱼'] } }));
  });

  it.each([false, true])('preserves card order when switching default priority on a phone (save default %s)', async (saveDefault) => {
    const matchMedia = window.matchMedia.bind(window);
    vi.stubGlobal('matchMedia', (media: string) => ({
      ...matchMedia(media), matches: media === '(max-width: 767px)' || media === '(max-width: 1023px)',
    }));
    try {
      const update = vi.fn().mockResolvedValue(undefined);
      const card: QueueItem = { ...SAMPLE_ITEMS[1], task: BARRIER_TASK.key, task_name: BARRIER_TASK.name,
        times: 1, options: { card_types: ['太鼓', '斗鱼', '伞室内'] } };
      render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
        items={[card]} tasks={[BARRIER_TASK]} presets={[]} onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={vi.fn()}
        onRetry={vi.fn()} onClearFinished={vi.fn()} onApplyPreset={vi.fn()} onSavePreset={vi.fn()}
        onDeletePreset={vi.fn()} onUpdate={update} /></Theme>);
      fireEvent.click(screen.getByRole('button', { name: '操作 放置结界卡' }));
      fireEvent.click(await screen.findByRole('button', { name: '修改设置' }));
      fireEvent.click(await screen.findByRole('button', { name: '卡种操作 伞室内' }));
      const sheet = await screen.findByRole('dialog', { name: '卡种操作 伞室内' });
      fireEvent.click(await within(sheet).findByRole('button', { name: '移到首位' }));
      const defaults = await screen.findByRole('switch', { name: '使用设备默认优先级' });
      fireEvent.click(defaults);
      expect(screen.getByText('保留的自选顺序 伞室内 → 太鼓 → 斗鱼')).toBeInTheDocument();
      fireEvent.click(defaults);
      const order = screen.getByRole('list', { name: '结界卡优先级' });
      expect(within(order).getAllByRole('listitem').map((row) => row.querySelector('span')?.textContent)).toEqual(['伞室内', '太鼓', '斗鱼']);
      fireEvent.click(screen.getByRole('button', { name: '添加其余 2 种' }));
      const allCards = ['伞室内', '太鼓', '斗鱼', '太阴符咒', '特殊变异'];
      expect(within(order).getAllByRole('listitem').map((row) => row.querySelector('span')?.textContent)).toEqual(allCards);
      if (saveDefault) fireEvent.click(defaults);
      fireEvent.click(await screen.findByRole('button', { name: '保存修改' }));
      await waitFor(() => expect(update).toHaveBeenCalledWith(card.id, {
        task: 'barrier_card', times: 1, options: saveDefault ? {} : { card_types: allCards },
      }));
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it('shows the reason for a task skip and distinguishes a manual skip in the same plan', () => {
    const row: QueueItem = {
      ...SAMPLE_ITEMS[0], status: 'skipped', error: '', group_name: '一键日常',
      result: { status: 'skipped', reason: '没有可祝福的好友' },
    };
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1"
      items={[row, { ...row, id: 'manual', error: 'skipped by user' }, { ...SAMPLE_ITEMS[0], id: 'failed' }]}
      tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={vi.fn()}
      onRetry={vi.fn()} onClearFinished={vi.fn()} onApplyPreset={vi.fn()} onSavePreset={vi.fn()}
      onDeletePreset={vi.fn()} /></Theme>);
    const automatic = within(screen.getByTestId('queue-item-q1'));
    expect(automatic.getByText('已跳过')).toBeInTheDocument();
    expect(automatic.getByText('没有可祝福的好友')).toHaveClass('console-muted');
    const manual = within(screen.getByTestId('queue-item-manual'));
    expect(manual.getByText('手动跳过')).toBeInTheDocument();
    expect(manual.queryByText('没有可祝福的好友')).not.toBeInTheDocument();
    expect(screen.queryByText('skipped by user')).not.toBeInTheDocument();
    expect(screen.getByText('模板未找到')).toHaveClass('queue-row-error');
  });
  it('prevents removal of a paused task and supports searching the grouped catalog', async () => {
    const remove = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1"
      items={[{ ...SAMPLE_ITEMS[0], status: 'paused', times: 9, completed: 1, progress_target: 2 }]}
      tasks={SAMPLE_TASKS} presets={[]}
      onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={remove} onRetry={vi.fn()}
      onClearFinished={vi.fn()} onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);
    const button = screen.getByRole('button', { name: /移除/ });
    expect(screen.getByText('1/2 次')).toBeInTheDocument();
    expect(button).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(button);
    expect(remove).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    fireEvent.change(await screen.findByRole('textbox', { name: '搜索任务' }), { target: { value: '黄金' } });
    expect(screen.getByRole('button', { name: /黄金之河/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /单人副本/ })).not.toBeInTheDocument();
    expect(screen.getByText('默认未启用')).toBeInTheDocument();
  });
  it('renders rows and visible preset and task actions', async () => {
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

    expect(screen.getByText('2 项等待 · 1 项结束')).toBeInTheDocument();
    expect(screen.getByText('模板未找到')).toBeInTheDocument();
    expect(screen.getByText('配置 10 次')).toBeInTheDocument();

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

    fireEvent.click(screen.getByRole('button', { name: '应用方案' }));
    fireEvent.click(await screen.findByRole('button', { name: '应用' }));
    expect(onApplyPreset).toHaveBeenCalledWith('preset-daily-oneclick');

    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    expect(await screen.findByText('黄金之河')).toBeInTheDocument();
    expect(screen.getByText('默认未启用')).toBeInTheDocument();

    const picker = screen.getByTestId('add-task-dialog');
    fireEvent.click(within(picker).getByRole('button', { name: /一键日常/ }));
    fireEvent.click(screen.getByRole('button', { name: '加入队列' }));
    expect(onEnqueue).toHaveBeenCalledWith('daily', 1, {});
  });
  it.each([['下移', 0], ['上移', 1], ['移到队首', 1], ['删除', -1]] as const)(
    'phone overflow %s dispatches the correct row operation', async (label, pendingIndex) => {
      const reorder = vi.fn(), prioritize = vi.fn(), remove = vi.fn();
      render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
        items={SAMPLE_ITEMS} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()}
        onReorder={reorder} onPrioritize={prioritize} onRemove={remove} onRetry={vi.fn()} onClearFinished={vi.fn()}
        onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} /></Theme>);
      if (pendingIndex < 0) fireEvent.click(screen.getByRole('radio', { name: '已结束 1' }));
      const name = pendingIndex < 0 ? '操作 一键日常' : '操作 单人副本';
      fireEvent.click(screen.getAllByRole('button', { name })[Math.max(0, pendingIndex)]);
      const sheet = await screen.findByRole('dialog', { name });
      fireEvent.click(await within(sheet).findByRole('button', { name: label }));
      if (label === '移到队首') {
        expect(prioritize).toHaveBeenCalledExactlyOnceWith('q3');
        expect(reorder).not.toHaveBeenCalled();
      } else if (pendingIndex >= 0) {
        expect(reorder).toHaveBeenCalledWith(['q1', 'q3', 'q2']);
      }
      if (label === '删除') expect(remove).toHaveBeenCalledWith('q1');
    });

  it('opens the specific failed run and retries it directly from the phone result card', () => {
    const retry = vi.fn(), openLogs = vi.fn();
    const failed = { ...SAMPLE_ITEMS[0], started_at: '2026-11-18T12:00:00Z', run_id: 'failed-run' };
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[failed]} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={retry} onOpenLogs={openLogs} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} /></Theme>);
    const row = within(screen.getByTestId(`queue-item-${failed.id}`));
    fireEvent.click(row.getByRole('button', { name: '任务日志' }));
    expect(openLogs).toHaveBeenCalledWith(failed.task_name, true, 'failed-run');
    fireEvent.click(row.getByRole('button', { name: '重试' }));
    expect(retry).toHaveBeenCalledWith(failed.id);
  });

  it('shows the actual card receipt and its settings in a phone result dialog', async () => {
    const openLogs = vi.fn();
    const card: QueueItem = { ...SAMPLE_ITEMS[0], task: BARRIER_TASK.key, task_name: BARRIER_TASK.name,
      status: 'done', options: { card_types: ['太鼓', '斗鱼'] }, error: '', completed: 1, run_id: 'card-run',
      started_at: '2026-11-19T08:00:00Z', finished_at: '2026-11-19T08:00:04Z',
      result: { reason: '已公开激活太鼓 13 小时，勾玉 +9/小时' } };
    const view = (item: QueueItem) => <Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[item]} tasks={[BARRIER_TASK]} presets={[]} onEnqueue={vi.fn()}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onOpenLogs={openLogs} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} /></Theme>;
    const { rerender } = render(view(card));

    const open = screen.getByRole('button', { name: /查看 放置结界卡 运行结果/ });
    expect(open).toHaveTextContent('已公开激活太鼓');
    fireEvent.click(open);
    const detail = within(await screen.findByRole('dialog', { name: '放置结界卡运行结果' }));
    expect(detail.getByText('已公开激活太鼓 13 小时，勾玉 +9/小时')).toBeInTheDocument();
    expect(detail.getByText('太鼓 → 斗鱼')).toBeInTheDocument();
    expect(detail.getByText('4 秒')).toBeInTheDocument();
    rerender(view({ ...card, run_id: 'later-run', result: { reason: '已公开激活斗鱼' } }));
    expect(detail.getByText('已公开激活太鼓 13 小时，勾玉 +9/小时')).toBeInTheDocument();
    fireEvent.click(detail.getByRole('button', { name: '查看本次日志' }));
    expect(openLogs).toHaveBeenCalledExactlyOnceWith('放置结界卡', false, 'card-run');
    expect(screen.queryByRole('dialog', { name: '放置结界卡运行结果' })).not.toBeInTheDocument();
  });

  it('opens the full message of a failed phone result with its confirmed progress', async () => {
    const openLogs = vi.fn();
    const failed = { ...SAMPLE_ITEMS[0], task: 'solo', task_name: '单人副本', completed: 3, progress_target: 8,
      error: '返回挑战页后未见结算。请核对最后一张画面。', run_id: 'isolated-run', started_at: '2026-11-19T08:00:00Z',
      report_path: 'runs/previous-run/failures/结算超时/summary.md' };
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[failed]} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onOpenLogs={openLogs} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} /></Theme>);
    fireEvent.click(screen.getByRole('button', { name: /查看 单人副本 运行结果/ }));
    const detail = within(await screen.findByRole('dialog', { name: '单人副本运行结果' }));
    expect(detail.getByText(failed.error)).toBeInTheDocument();
    expect(detail.getByText('3 / 8 次')).toBeInTheDocument();
    expect(detail.queryByText('结束时间')).not.toBeInTheDocument();
    expect(detail.queryByRole('button', { name: '查看故障截图' })).not.toBeInTheDocument();
    fireEvent.click(detail.getByRole('button', { name: '查看本次日志' }));
    expect(openLogs).toHaveBeenCalledWith('单人副本', true, 'isolated-run');
  });

  it('opens the screenshot from the failed phone result and returns to that result', async () => {
    const failed: QueueItem = { ...SAMPLE_ITEMS[0], status: 'failed', error: '结算超时', run_id: 'failed-run',
      report_path: 'runs/failed-run/failures/结算未确认/summary.md' };
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[failed]} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} /></Theme>);
    fireEvent.click(screen.getByRole('button', { name: `查看 ${failed.task_name} 运行结果，失败` }));
    const resultName = `${failed.task_name}运行结果`;
    const detail = await screen.findByRole('dialog', { name: resultName });
    expect(screen.queryByRole('img', { name: '故障截图' })).not.toBeInTheDocument();
    fireEvent.click(within(detail).getByRole('button', { name: '查看故障截图' }));

    const viewer = within(await screen.findByRole('dialog', { name: '故障截图' }));
    const url = new URL(viewer.getByRole('img', { name: '故障截图' }).getAttribute('src')!, 'http://localhost');
    expect(url.pathname).toBe('/api/devices/dev1/logs/failure-image');
    expect(url.searchParams.get('run_id')).toBe('failed-run');
    expect(url.searchParams.get('report_id')).toBe('结算未确认');
    fireEvent.click(viewer.getByRole('button', { name: '返回结果' }));
    expect(screen.queryByRole('dialog', { name: '故障截图' })).not.toBeInTheDocument();
    expect(screen.getByRole('dialog', { name: resultName })).toBe(detail);
    expect(within(detail).getByText(failed.error)).toBeInTheDocument();
  });

  it('retries from the phone result, keeping the detail open when queueing fails', async () => {
    const failed: QueueItem = {
      ...SAMPLE_ITEMS[0], status: 'failed', run_id: 'failed-run', error: '未确认结算', group_name: '练级方案',
    };
    const done = Array.from({ length: 20 }, (_, index): QueueItem => ({
      ...SAMPLE_ITEMS[1], status: 'done', id: `finished-${index}`,
    }));
    const waiting = Array.from({ length: 30 }, (_, index): QueueItem => ({
      ...SAMPLE_ITEMS[1], status: 'pending', id: `waiting-${index}`,
    }));
    const retry = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
    const panel = (item: QueueItem) => (
      <Theme theme={themes[defaultThemeSlug]} mode="light">
        <QueuePanel deviceId="dev1" isPhone items={[...waiting, ...done, item]} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()}
          onReorder={vi.fn()} onRemove={vi.fn()} onRetry={retry} onClearFinished={vi.fn()}
          onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
      </Theme>
    );
    const { rerender } = render(panel(failed));
    fireEvent.click(screen.getByRole('radio', { name: '已结束 21' }));
    fireEvent.change(screen.getByRole('textbox', { name: '搜索队列' }), { target: { value: '练级方案' } });
    fireEvent.click(screen.getByRole('button', { name: `查看 ${failed.task_name} 运行结果，失败` }));
    const sheet = await screen.findByRole('dialog', { name: `${failed.task_name}运行结果` });
    const submit = within(sheet).getByRole('button', { name: '重试并运行' });
    fireEvent.click(submit);
    expect(await within(sheet).findByRole('alert')).toHaveTextContent('未能重新排队');
    expect(retry).toHaveBeenCalledExactlyOnceWith(failed.id);
    fireEvent.click(submit);
    rerender(panel({ ...failed, status: 'pending', error: '', run_id: '', group_name: '' }));
    await waitFor(() => expect(sheet).not.toBeInTheDocument());
    expect(retry).toHaveBeenNthCalledWith(2, failed.id);
    expect(screen.getByRole('radio', { name: '当前任务 31' })).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByRole('textbox', { name: '搜索队列' })).toHaveValue('');
    const requeued = screen.getByTestId(`queue-item-${failed.id}`);
    expect(requeued).toHaveAttribute('data-status', 'pending');
    expect(requeued).toHaveTextContent('队列第 31 项');
    expect(screen.getByTestId('queue-list').children).toHaveLength(21);
    await waitFor(() => expect(requeued).toHaveFocus());
  });

  it('shows elapsed time on phone results with a valid start and finish', () => {
    const result = { ...SAMPLE_ITEMS[0], started_at: '2026-11-19T08:00:00+08:00' };
    const items: QueueItem[] = [
      { ...result, id: 'timed', finished_at: '2026-11-19T09:02:03+08:00' },
      { ...result, id: 'quick', finished_at: '2026-11-19T08:00:00.500+08:00' },
      { ...result, id: 'no-start', started_at: '', status: 'skipped', finished_at: '2026-11-19T10:00:00+08:00' },
      { ...result, id: 'inverted', finished_at: '2026-11-19T07:59:00+08:00' },
    ];
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={items} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} /></Theme>);

    expect(within(screen.getByTestId('queue-item-timed')).getByText('耗时 1 小时 2 分 3 秒')).toBeInTheDocument();
    expect(within(screen.getByTestId('queue-item-quick')).getByText('耗时 < 1 秒')).toBeInTheDocument();
    expect(within(screen.getByTestId('queue-item-no-start')).queryByText(/^耗时/)).not.toBeInTheDocument();
    expect(within(screen.getByTestId('queue-item-inverted')).queryByText(/^耗时/)).not.toBeInTheDocument();
  });

  it('sorts phone results by completion or duration before paginating and filtering failures', async () => {
    const results: QueueItem[] = Array.from({ length: 26 }, (_, index) => ({
      ...SAMPLE_ITEMS[0],
      id: `finished-${index}`,
      status: index === 2 || index === 25 ? 'failed' : 'done',
      error: index === 2 ? '等待确认窗口超时' : '',
      started_at: index === 2 || index === 18 ? new Date(Date.UTC(2026, 10, 18, 10, index)).toISOString()
        : index === 25 ? '2026-11-18T12:24:30Z' : '',
      finished_at: new Date(Date.UTC(2026, 10, 18, 12, index)).toISOString(),
    }));
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[...results.slice(12), ...results.slice(0, 12), SAMPLE_ITEMS[1]]} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={vi.fn()}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);

    expect(screen.getByTestId('queue-item-q2')).toBeInTheDocument();
    expect(screen.queryByTestId('queue-item-finished-25')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: '已结束 26' }));
    expect(screen.getByTestId('queue-list').firstElementChild).toBe(screen.getByTestId('queue-item-finished-25'));
    expect(screen.getByTestId('queue-list').children.length).toBe(20);
    expect(screen.queryByTestId('queue-item-finished-0')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '查看更早结果' }));
    expect(screen.getByTestId('queue-item-finished-0')).toBeInTheDocument();
    expect(within(screen.getByTestId('queue-item-finished-5')).getByRole('button', { name: /运行结果/ })).toHaveFocus();
    fireEvent.click(screen.getByRole('button', { name: '返回筛选' }));
    expect(screen.getByRole('region', { name: '队列筛选' })).toHaveFocus();

    const sort = screen.getByRole('combobox', { name: '结果排序' });
    expect(sort).toHaveTextContent('最近完成');
    fireEvent.click(sort);
    const options = within(await screen.findByRole('listbox', { name: '结果排序' }));
    fireEvent.click(options.getByRole('option', { name: '耗时最长' }));
    expect(sort).toHaveTextContent('耗时最长');
    const list = screen.getByTestId('queue-list');
    expect(Array.from(list.children).slice(0, 4)).toEqual([18, 2, 25, 24].map((id) => screen.getByTestId(`queue-item-finished-${id}`)));
    expect(list.children.length).toBe(20);
    const lastVisible = list.children[19];
    fireEvent.click(screen.getByRole('button', { name: '查看更多结果' }));
    expect(list.children.length).toBe(26);
    expect(list.children[19]).toBe(lastVisible);
    expect(within(list.children[20] as HTMLElement).getByRole('button', { name: /运行结果/ })).toHaveFocus();
    fireEvent.click(screen.getByRole('switch', { name: '仅失败' }));
    expect(list.children.length).toBe(2);
    expect(list.firstElementChild).toBe(screen.getByTestId('queue-item-finished-2'));
    const parse = vi.spyOn(Date, 'parse');
    try {
      fireEvent.change(screen.getByRole('textbox', { name: '搜索队列' }), { target: { value: '确认窗口' } });
      expect(list.children.length).toBe(1);
      expect(list.firstElementChild).toBe(screen.getByTestId('queue-item-finished-2'));
      expect(parse).not.toHaveBeenCalledWith(results[2].finished_at);
    } finally {
      parse.mockRestore();
    }
  });

  it('limits the phone queue, keeps the running item visible, and searches beyond either page', async () => {
    const pending = Array.from({ length: 27 }, (_, index) => ({ ...SAMPLE_ITEMS[1], id: `pending-${index}` }));
    const card = { ...SAMPLE_ITEMS[1], id: 'hidden-card', task: BARRIER_TASK.key,
      task_name: BARRIER_TASK.name, options: { card_types: ['太鼓', '斗鱼'] } };
    const running = { ...SAMPLE_ITEMS[1], id: 'running', status: 'running' as const };
    const oldCard = { ...card, id: 'older-card', status: 'done' as const, finished_at: '2026-11-10T00:00:00Z' };
    const recent = Array.from({ length: 20 }, (_, index) => ({ ...SAMPLE_ITEMS[0], id: `recent-${index}`,
      finished_at: '2026-11-18T00:00:00Z' }));
    const onUpdate = vi.fn().mockResolvedValue(undefined);
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[...pending, card, running, oldCard, ...recent]} tasks={[...SAMPLE_TASKS, BARRIER_TASK]}
      presets={[]} onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()}
      onUpdate={onUpdate} onClearFinished={vi.fn()} onApplyPreset={vi.fn()}
      onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);

    expect(screen.getByTestId('queue-list').children).toHaveLength(21);
    expect(screen.getByTestId('queue-item-running')).toBeInTheDocument();
    expect(screen.queryByTestId('queue-item-hidden-card')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '显示更多任务' }));
    expect(screen.getByTestId('queue-item-hidden-card')).toBeInTheDocument();

    const search = screen.getByRole('textbox', { name: '搜索队列' });
    fireEvent.change(search, { target: { value: '太鼓' } });
    expect(screen.getByTestId('queue-list').children).toHaveLength(1);
    expect(screen.getByText('队列第 28 项')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '操作 放置结界卡' }));
    const actions = await screen.findByRole('dialog', { name: '操作 放置结界卡' });
    fireEvent.click(await within(actions).findByRole('button', { name: '修改设置' }));
    fireEvent.click(await screen.findByRole('button', { name: '上移 斗鱼' }));
    fireEvent.click(screen.getByRole('button', { name: '保存修改' }));
    await waitFor(() => expect(onUpdate).toHaveBeenCalledWith('hidden-card', {
      task: 'barrier_card', times: 1, options: { card_types: ['斗鱼', '太鼓'] },
    }));
    await waitFor(() => expect(screen.queryByText('修改队列任务')).not.toBeInTheDocument());

    fireEvent.click(screen.getByRole('radio', { name: '已结束 21' }));
    expect(search).toHaveValue('');
    expect(screen.queryByTestId('queue-item-older-card')).not.toBeInTheDocument();
    fireEvent.change(search, { target: { value: '斗鱼' } });
    expect(screen.getByTestId('queue-item-older-card')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('switch', { name: '仅失败' }));
    expect(screen.getByText('没有匹配的任务')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('radio', { name: '当前任务 29' }));
    expect(search).toHaveValue('太鼓');
    expect(screen.getByTestId('queue-item-hidden-card')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: '已结束 21' }));
    expect(search).toHaveValue('斗鱼');
    expect(screen.getByRole('switch', { name: '仅失败' })).toBeChecked();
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

    fireEvent.click(screen.getByRole('button', { name: '应用方案' }));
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

  it('searches collapsed phone presets and keeps the selection when application fails', async () => {
    const plan: QueuePreset = {
      id: 'night-card', name: '深夜结界补给', created_at: '', rounds: 2,
      items: [{ task: 'barrier_card', times: 1, options: { card_types: ['太鼓', '斗鱼'] } }],
    };
    const apply = vi.fn().mockRejectedValueOnce(new Error('设备暂时不可用')).mockResolvedValueOnce(undefined);
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1" isPhone
      items={[]} tasks={[...SAMPLE_TASKS, BARRIER_TASK]} presets={[...SAMPLE_PRESETS, plan]}
      onEnqueue={vi.fn()} onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()}
      onClearFinished={vi.fn()} onApplyPreset={apply} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} />
    </Theme>);

    fireEvent.click(screen.getByRole('button', { name: '应用方案' }));
    const dialog = await screen.findByTestId('apply-preset-dialog');
    const search = within(dialog).getByRole('textbox', { name: '搜索方案' });
    expect(within(dialog).queryByTestId('plan-items-night-card')).not.toBeInTheDocument();
    fireEvent.change(search, { target: { value: '太鼓' } });
    expect(within(dialog).getByText('找到 1 / 2 个方案')).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole('button', { name: '查看方案 深夜结界补给' }));
    expect(within(dialog).getByTestId('plan-items-night-card')).toHaveTextContent('放置结界卡 · 太鼓 → 斗鱼');

    const applyButton = within(dialog).getByRole('button', { name: '应用 深夜结界补给' });
    fireEvent.click(applyButton);
    expect(await within(dialog).findByText('设备暂时不可用')).toBeInTheDocument();
    expect(search).toHaveValue('太鼓');
    expect(within(dialog).getByTestId('plan-items-night-card')).toBeInTheDocument();
    expect(apply).toHaveBeenCalledExactlyOnceWith('night-card');

    fireEvent.click(applyButton);
    await waitFor(() => expect(screen.queryByTestId('apply-preset-dialog')).not.toBeInTheDocument());
    expect(apply).toHaveBeenCalledTimes(2);
  });

  it('only adds a visible search result and can request the configured count', async () => {
    const onEnqueue = vi.fn();
    render(<Theme theme={themes[defaultThemeSlug]} mode="light"><QueuePanel deviceId="dev1"
      items={[]} tasks={SAMPLE_TASKS} presets={[]} onEnqueue={onEnqueue}
      onReorder={vi.fn()} onRemove={vi.fn()} onRetry={vi.fn()} onClearFinished={vi.fn()}
      onApplyPreset={vi.fn()} onSavePreset={vi.fn()} onDeletePreset={vi.fn()} /></Theme>);
    fireEvent.click(screen.getByRole('button', { name: '添加任务' }));
    const search = await screen.findByRole('textbox', { name: '搜索任务' });
    fireEvent.change(search, { target: { value: '无匹配结果' } });
    const add = screen.getByRole('button', { name: '加入队列' });
    expect(add).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(add);
    expect(onEnqueue).not.toHaveBeenCalled();
    fireEvent.change(search, { target: { value: 'solo' } });
    expect(screen.getByRole('button', { name: /单人副本/ })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(screen.getByRole('switch', { name: '使用配置中的默认次数' }));
    fireEvent.click(add);
    expect(onEnqueue).toHaveBeenCalledWith('solo', null, {});
  });
});
