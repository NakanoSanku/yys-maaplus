import { Suspense, lazy, useMemo, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { ArrowDown, ArrowUp, Plus, RotateCcw, Trash2 } from 'lucide-react';
import type { PresetItemSpec, QueueItem, QueuePreset, TaskCatalogEntry } from '../api/types';
import { QUEUE_STATUS_META, formatActionableError } from '../utils/labels';
import { computePendingSwapOrder } from '../utils/queueOrder';

const LazyQueueDialogs = lazy(() => import('./QueueDialogs'));

export interface QueuePanelProps {
  deviceId: string;
  items: QueueItem[];
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  busy?: boolean;
  isPhone?: boolean;
  onEnqueue: (
    task: string,
    times: number | null,
    options?: Record<string, unknown>,
  ) => Promise<void> | void;
  onReorder: (orderedIds: string[]) => Promise<void> | void;
  onRemove: (itemId: string) => Promise<void> | void;
  onRetry: (itemId: string) => Promise<void> | void;
  onClearFinished: () => Promise<void> | void;
  onClearAll?: () => Promise<void> | void;
  onApplyPreset: (presetId: string) => Promise<void> | void;
  onSavePreset: (name: string, items: PresetItemSpec[], rounds?: number) => Promise<void> | void;
  onDeletePreset: (presetId: string) => Promise<void> | void;
}

export function QueuePanel({
  items,
  tasks,
  presets,
  busy = false,
  isPhone = false,
  onEnqueue,
  onReorder,
  onRemove,
  onRetry,
  onClearFinished,
  onClearAll,
  onApplyPreset,
  onSavePreset,
  onDeletePreset,
}: QueuePanelProps) {
  const [addOpen, setAddOpen] = useState(false);
  const [presetModal, setPresetModal] = useState<'apply' | 'save' | null>(null);

  const pendingIndices = useMemo(() => {
    const list: number[] = [];
    items.forEach((item, idx) => {
      if (item.status === 'pending') list.push(idx);
    });
    return list;
  }, [items]);

  const finishedCount = useMemo(
    () =>
      items.filter(
        (i) =>
          i.status === 'done' ||
          i.status === 'failed' ||
          i.status === 'cancelled' ||
          i.status === 'skipped',
      ).length,
    [items],
  );

  const handleMovePending = (itemIndex: number, direction: -1 | 1) => {
    const target = items[itemIndex];
    if (!target) return;
    const nextOrder = computePendingSwapOrder(items, target.id, direction);
    if (nextOrder) void onReorder(nextOrder);
  };

  const savablePresetItems: PresetItemSpec[] = useMemo(
    () =>
      items
        .filter((item) => item.status === 'pending' || item.status === 'running' || item.status === 'paused')
        .map((item) => ({
          task: item.task,
          times: item.times,
          // rest_s is the plan's per-round break, chosen anew each run: not part of a saved plan.
          options: Object.fromEntries(Object.entries(item.options ?? {}).filter(([key]) => key !== 'rest_s')),
        })),
    [items],
  );

  return (
    <Card padding={4} variant="default" data-testid="queue-panel">
      <div className="panel-header-row">
        <div>
          <h3 className="panel-title">任务队列</h3>
          <span className="console-muted">
            {items.length === 0 ? '暂无排队任务' : `共 ${items.length} 项`}
          </span>
        </div>
        <div className="console-inline-gap">
          <Button
            label="添加任务"
            variant="secondary"
            size="sm"
            icon={<Plus size={15} />}
            isDisabled={busy || tasks.length === 0}
            onClick={() => setAddOpen(true)}
          />
          <MoreMenu
            label="队列更多操作"
            variant="secondary"
            size="sm"
            items={[
              {
                label: '应用方案',
                isDisabled: busy,
                onClick: () => setPresetModal('apply'),
              },
              {
                label: '存为方案',
                isDisabled: busy || savablePresetItems.length === 0,
                onClick: () => setPresetModal('save'),
              },
              { type: 'divider' },
              {
                label: '清理已结束',
                isDisabled: busy || finishedCount === 0,
                onClick: () => void onClearFinished(),
              },
              ...(onClearAll
                ? [
                    {
                      label: '清空全部',
                      variant: 'destructive' as const,
                      isDisabled: busy || items.length === 0,
                      onClick: () => void onClearAll(),
                    },
                  ]
                : []),
            ]}
          />
        </div>
      </div>

      {items.length === 0 ? (
        <div className="queue-empty-wrap" data-testid="queue-empty-state">
          <EmptyState
            isCompact
            title="队列当前为空"
            description="点右上角「添加任务」或「应用方案」加入要执行的项目。"
          />
        </div>
      ) : (
        <div className="queue-list" data-testid="queue-list">
          {items.map((item, idx) => {
            const meta = QUEUE_STATUS_META[item.status] ?? QUEUE_STATUS_META.pending;
            const pendingIdx = pendingIndices.indexOf(idx);
            const canMoveUp = !busy && pendingIdx > 0;
            const canMoveDown = !busy && pendingIdx !== -1 && pendingIdx < pendingIndices.length - 1;
            const canRetry =
              !busy &&
              (item.status === 'failed' || item.status === 'cancelled' || item.status === 'skipped');
            const canRemove = !busy && item.status !== 'running' && item.status !== 'paused';

            return (
              <div key={item.id} className="queue-row" data-testid={`queue-item-${item.id}`}>
                <div className="queue-row-main">
                  <div className="queue-row-title-line">
                    <span className="queue-row-name">{item.task_name}</span>
                    <Badge label={meta.label} variant={meta.badgeVariant} />
                    <span className="console-muted">
                      {item.times && item.times > 1
                        ? `${item.completed}/${item.times} 次`
                        : `${item.completed > 0 ? item.completed : 0}/${item.times ?? 1} 次`}
                    </span>
                  </div>
                  {item.group_name && (
                    <div className="console-muted queue-row-plan" data-testid={`queue-plan-${item.id}`}>
                      方案：{item.group_name}
                      {(item.rounds ?? 0) > 1 ? ` · 第 ${item.round}/${item.rounds} 轮` : ''}
                    </div>
                  )}
                  {item.error && (
                    <div className="queue-row-error">{formatActionableError(item.error)}</div>
                  )}
                </div>

                <div className="queue-row-actions">
                  {isPhone ? (
                    <MoreMenu
                      label={`操作 ${item.task_name}`}
                      variant="ghost"
                      size="md"
                      className="touch-target-btn"
                      items={[
                        ...(item.status === 'pending'
                          ? [
                              {
                                label: '上移',
                                isDisabled: !canMoveUp,
                                onClick: () => handleMovePending(idx, -1),
                              },
                              {
                                label: '下移',
                                isDisabled: !canMoveDown,
                                onClick: () => handleMovePending(idx, 1),
                              },
                            ]
                          : []),
                        ...(canRetry
                          ? [
                              {
                                label: '重试',
                                onClick: () => void onRetry(item.id),
                              },
                            ]
                          : []),
                        {
                          label: '删除',
                          variant: 'destructive' as const,
                          isDisabled: !canRemove,
                          onClick: () => void onRemove(item.id),
                        },
                      ]}
                    />
                  ) : (
                    <>
                      {item.status === 'pending' && (
                        <>
                          <IconButton
                            label={`上移 ${item.task_name}`}
                            icon={<ArrowUp size={15} />}
                            size="sm"
                            variant="ghost"
                            isDisabled={!canMoveUp}
                            onClick={() => handleMovePending(idx, -1)}
                          />
                          <IconButton
                            label={`下移 ${item.task_name}`}
                            icon={<ArrowDown size={15} />}
                            size="sm"
                            variant="ghost"
                            isDisabled={!canMoveDown}
                            onClick={() => handleMovePending(idx, 1)}
                          />
                        </>
                      )}
                      {canRetry && (
                        <Button
                          label="重试"
                          variant="secondary"
                          size="sm"
                          icon={<RotateCcw size={14} />}
                          onClick={() => void onRetry(item.id)}
                        />
                      )}
                      <IconButton
                        label={`移除 ${item.task_name}`}
                        icon={<Trash2 size={15} />}
                        size="sm"
                        variant="ghost"
                        isDisabled={!canRemove}
                        onClick={() => void onRemove(item.id)}
                      />
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {(addOpen || presetModal !== null) && (
        <Suspense fallback={null}>
          <LazyQueueDialogs
            addOpen={addOpen}
            onAddOpenChange={setAddOpen}
            presetModal={presetModal}
            onPresetModalChange={setPresetModal}
            tasks={tasks}
            presets={presets}
            savablePresetItems={savablePresetItems}
            isPhone={isPhone}
            onEnqueue={onEnqueue}
            onApplyPreset={onApplyPreset}
            onSavePreset={onSavePreset}
            onDeletePreset={onDeletePreset}
          />
        </Suspense>
      )}
    </Card>
  );
}
