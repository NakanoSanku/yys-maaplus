import { useMemo, useState, type DragEvent, type KeyboardEvent } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { HStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { ArrowRight, BookmarkPlus, Clock, GripVertical, ListChecks, Pencil, Plus, Trash2 } from 'lucide-react';
import type { QueueItem, ScheduleRule, TaskCatalogEntry } from '../api/types';
import { cardTypesFromOptions } from './BarrierCardPriorityField';
import { PanelHeader } from './Panel';
import { ResponsiveConfirm } from './ResponsiveConfirm';
import { describeChallengeOptions, describeConfirmedChallenge, describeRunOptions, hasTaskCustomization } from './TaskChallengeFields';
import { QUEUE_STATUS_META, queueProgressText, taskProgressUnit } from '../utils/labels';

export function remainingCount(item: QueueItem, spec?: TaskCatalogEntry) {
  if (!spec?.supports_queue_remaining || !['failed', 'cancelled', 'skipped'].includes(item.status)) return 0;
  if (item.status === 'skipped' && item.error !== 'skipped by user') return 0;
  if ((item.result?.details as { goal_met?: boolean } | undefined)?.goal_met) return 0;
  const target = item.progress_target ?? item.run_parameters?.times ?? item.times ?? 0;
  return item.completed > 0 ? Math.max(0, target - item.completed) : 0;
}

const TERMINAL_STATUSES = new Set<QueueItem['status']>(['done', 'failed', 'cancelled', 'skipped']);

function summarizeItem(item: QueueItem, spec?: TaskCatalogEntry): string {
  const parts: string[] = [];
  const confirmed = describeConfirmedChallenge(spec, item);
  if (confirmed.length > 0) {
    parts.push(...confirmed);
  } else if (item.status !== 'pending' && item.run_parameters) {
    parts.push(...describeRunOptions(spec, item));
  } else {
    parts.push(...describeChallengeOptions(spec, item.options));
  }

  const cards = cardTypesFromOptions(item.options);
  if (cards?.length) parts.push(cards.join('→'));

  if (item.status === 'pending') {
    if (item.times != null && (item.times > 1 || spec?.takes_times)) parts.push(`${item.times}${taskProgressUnit(item.task)}`);
  } else {
    const progress = queueProgressText(item);
    if (progress) parts.push(progress);
  }

  if (item.group_name && (item.rounds ?? 0) > 1) {
    parts.push(`${item.round}/${item.rounds}轮`);
  }
  return parts.join(' · ');
}

/** New pending order after moving `dragId` before or after `targetId`. */
export function reorderPending(pendingIds: string[], dragId: string, targetId: string, after: boolean): string[] | null {
  if (dragId === targetId || !pendingIds.includes(dragId) || !pendingIds.includes(targetId)) return null;
  const rest = pendingIds.filter((id) => id !== dragId);
  const index = rest.indexOf(targetId) + (after ? 1 : 0);
  const next = [...rest.slice(0, index), dragId, ...rest.slice(index)];
  return next.every((id, i) => id === pendingIds[i]) ? null : next;
}

/** A schedule that will fire soon, shown under the queue. */
export interface UpcomingEntry {
  id: string;
  ruleId: string;
  label: string;
  at: Date;
  cutIn: boolean;
}

function formatCountdown(at: Date, now: number): string {
  const minutes = Math.round((at.getTime() - now) / 60000);
  if (minutes <= 0) return '即将开始';
  if (minutes < 60) return `还有 ${minutes} 分`;
  if (minutes < 24 * 60) {
    const h = Math.floor(minutes / 60);
    const m = minutes % 60;
    return m ? `还有 ${h} 时 ${m} 分` : `还有 ${h} 时`;
  }
  return `${at.getMonth() + 1}月${at.getDate()}日`;
}

function formatClock(at: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(at.getHours())}:${pad(at.getMinutes())}`;
}

export interface QueueCardProps {
  accountNames?: Record<string, string>;
  items: QueueItem[];
  currentItem: QueueItem | null;
  tasks: TaskCatalogEntry[];
  busy: boolean;
  /** New order of the pending items. */
  onReorder: (orderedPendingIds: string[]) => void;
  onMove?: (itemId: string, target: number | 'first') => void;
  isPhone?: boolean;
  onRemove: (itemId: string) => void;
  onEdit: (item: QueueItem) => void;
  onClearAll: () => void;
  onClearFinished?: () => void;
  onCreateSchedule?: (item: QueueItem) => void;
  onRounds?: (ids: string[], rounds: number) => void;
  onEndLoops?: () => void;
  onRemaining?: (item: QueueItem) => void;
  looping: boolean;
  onLoopChange: (enabled: boolean) => void;
  onAddTask: () => void;
  onSaveAsPlan: () => void;
  schedulesById: Map<string, ScheduleRule>;
  upcoming: UpcomingEntry[];
  upcomingNow: number;
  onOpenUpcoming: (entry: UpcomingEntry) => void;
  onOpenAllSchedules: () => void;
}

export function QueueCard({
  accountNames = {},
  items,
  currentItem,
  tasks,
  busy,
  onReorder,
  onMove,
  isPhone,
  onRemove,
  onEdit,
  onClearAll, onClearFinished, onCreateSchedule, onRounds, onEndLoops, onRemaining,
  looping,
  onLoopChange,
  onAddTask,
  onSaveAsPlan,
  schedulesById,
  upcoming,
  upcomingNow,
  onOpenUpcoming,
  onOpenAllSchedules,
}: QueueCardProps) {
  const taskByKey = useMemo(() => new Map(tasks.map((t) => [t.key, t])), [tasks]);
  const [dragId, setDragId] = useState('');
  const [confirmClear, setConfirmClear] = useState<'all' | 'finished'>();
  const [rounds, setRounds] = useState<number | undefined>(2);
  const ended = items.filter((item) => TERMINAL_STATUSES.has(item.status) && !taskByKey.get(item.task)?.internal);
  const [dropTarget, setDropTarget] = useState<{ id: string; after: boolean } | null>(null);

  // Device maintenance (读取队伍预设) runs through the queue but is not shown as a queue task.
  const activeItems = useMemo(
    () => items.filter((item) => !TERMINAL_STATUSES.has(item.status) && !taskByKey.get(item.task)?.internal),
    [items, taskByKey],
  );
  const pendingIds = useMemo(
    () => activeItems.filter((item) => item.status === 'pending').map((item) => item.id),
    [activeItems],
  );
  const canReorder = pendingIds.length > 1 && !busy;
  const pendingPositions = useMemo(() => new Map(items.filter((item) => item.status === 'pending')
    .map((item, index) => [item.id, index + 1])), [items]);

  const endDrag = () => {
    setDragId('');
    setDropTarget(null);
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>, targetId: string) => {
    if (!dragId || !pendingIds.includes(targetId)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
    const rect = event.currentTarget.getBoundingClientRect();
    const after = event.clientY > rect.top + rect.height / 2;
    setDropTarget((cur) => (cur?.id === targetId && cur.after === after ? cur : { id: targetId, after }));
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>, targetId: string) => {
    event.preventDefault();
    const sourceId = dragId || event.dataTransfer.getData('text/plain');
    const after = dropTarget?.id === targetId ? dropTarget.after : false;
    endDrag();
    const next = reorderPending(pendingIds, sourceId, targetId, after);
    if (next) onReorder(next);
  };

  const handleHandleKey = (event: KeyboardEvent<HTMLButtonElement>, itemId: string) => {
    if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
    event.preventDefault();
    const index = pendingIds.indexOf(itemId);
    const target = pendingIds[index + (event.key === 'ArrowUp' ? -1 : 1)];
    if (!target) return;
    const next = reorderPending(pendingIds, itemId, target, event.key === 'ArrowDown');
    if (next) onReorder(next);
  };

  return (
    <section className="yys-card yys-queue-card" data-testid="queue-card" aria-label="任务队列">
      <PanelHeader
        title="队列"
        meta={activeItems.length > 0 && <Badge label={activeItems.length} variant="neutral" />}
        actions={<>
          <Switch
            label="循环"
            labelTooltip="开启后，每个任务做完会重新排到队尾；定时加入的任务只跑一次。任务失败会自动关闭循环。"
            size="sm"
            value={looping}
            onChange={onLoopChange}
          />
          {pendingIds.length > 0 && (
            <Button label="清空" size="sm" variant="ghost" isDisabled={busy} onClick={() => setConfirmClear('all')} />
          )}
          {activeItems.some((item) => taskByKey.has(item.task)) && (
            <IconButton label="存为方案" tooltip="将当前队列存为方案" size="sm" variant="ghost"
              icon={<BookmarkPlus size={16} />} onClick={onSaveAsPlan} />
          )}
          <Button
            label="添加任务"
            size="sm"
            variant="primary"
            icon={<Plus size={16} />}
            data-testid="open-all-tasks"
            onClick={onAddTask}
          />
        </>}
      />

      <div className="yys-queue-scroll">
        {activeItems.length === 0 ? (
          <EmptyState
            className="yys-queue-empty"
            title="队列为空"
            icon={<ListChecks size={20} aria-hidden="true" />}
            headingLevel={2}
            isCompact
          />
        ) : (
          <div className="yys-queue-list" data-testid="queue-list">
            {activeItems.map((raw) => {
              const isLive = currentItem && raw.id === currentItem.id && raw.attempt_id === currentItem.attempt_id
                && (raw.status === 'running' || raw.status === 'paused');
              const item = isLive ? currentItem : raw;
              const meta = QUEUE_STATUS_META[item.status] ?? QUEUE_STATUS_META.pending;
              const spec = taskByKey.get(item.task);
              const summary = summarizeItem(item, spec);
              const pending = item.status === 'pending';
              const running = item.status === 'running' || item.status === 'paused';
              const draggable = pending && canReorder;
              const visibleIndex = pendingIds.indexOf(item.id);
              const rule = item.schedule_id ? schedulesById.get(item.schedule_id) : undefined;
              const scheduledCutIn = item.cut_in || rule?.cut_in;
              const scheduleTag = item.schedule_id ? (scheduledCutIn ? '定时插队' : '定时加入') : '';
              const dropClass = dropTarget?.id === item.id && dragId !== item.id
                ? (dropTarget.after ? ' is-drop-after' : ' is-drop-before')
                : '';

              return (
                <div
                  key={item.id}
                  className={`yys-queue-row${dragId === item.id ? ' is-dragging' : ''}${dropClass}`}
                  data-status={item.status}
                  data-testid={`queue-item-${item.id}`}
                  draggable={draggable}
                  onDragStart={(event) => {
                    if (!draggable) return;
                    event.dataTransfer.effectAllowed = 'move';
                    event.dataTransfer.setData('text/plain', item.id);
                    setDragId(item.id);
                  }}
                  onDragOver={(event) => handleDragOver(event, item.id)}
                  onDragLeave={() => setDropTarget((cur) => (cur?.id === item.id ? null : cur))}
                  onDrop={(event) => handleDrop(event, item.id)}
                  onDragEnd={endDrag}
                >
                  {draggable ? (
                    <button
                      type="button"
                      className="yys-drag-handle"
                      aria-label={`拖动调整 ${item.task_name} 的顺序，或按上下方向键移动`}
                      title="拖动调整顺序"
                      onKeyDown={(event) => handleHandleKey(event, item.id)}
                    >
                      <GripVertical size={14} aria-hidden="true" />
                    </button>
                  ) : (
                    // Same grip on every row so names line up; it only drags when there is something to reorder.
                    <span className="yys-drag-handle is-disabled" aria-hidden="true">
                      <GripVertical size={14} />
                    </span>
                  )}

                  <div className="yys-queue-row-body">
                    <div className="yys-queue-row-head">
                      <strong>{item.task_name}</strong>
                      {item.account_id && <span className="yys-muted">{accountNames[item.account_id] ?? item.account_id}</span>}
                      {scheduleTag && (
                        <span
                          className="yys-schedule-mark"
                          title={`${rule ? `${scheduleTag}：${rule.name}` : scheduleTag}${looping ? '。只跑一次，不参与循环' : ''}`}
                        >
                          <Clock size={12} aria-hidden="true" />
                          <span>{scheduleTag}</span>
                        </span>
                      )}
                      <Badge label={meta.label} variant={meta.badgeVariant} />
                      {summary && <span className="yys-muted yys-queue-inline-meta">{summary}</span>}
                    </div>
                  </div>

                  <div className="yys-queue-row-actions">
                    {pending && onMove && pendingIds.length > 1 && (
                      <MoreMenu label={`调整 ${item.task_name} 顺序`} size="sm"
                        presentation={isPhone ? 'bottom-sheet' : 'adaptive'} items={[
                          { label: '置顶', isDisabled: busy || visibleIndex === 0, onClick: () => onMove(item.id, 'first') },
                          { label: '上移', isDisabled: busy || visibleIndex === 0,
                            onClick: () => onMove(item.id, pendingPositions.get(pendingIds[visibleIndex - 1])!) },
                          { label: '下移', isDisabled: busy || visibleIndex === pendingIds.length - 1,
                            onClick: () => onMove(item.id, pendingPositions.get(pendingIds[visibleIndex + 1])!) },
                        ]} />
                    )}
                    {onCreateSchedule && <IconButton label={`将 ${item.task_name} 设为定时`} tooltip="设为定时" size="sm" variant="ghost"
                      icon={<Clock size={14} />} onClick={() => onCreateSchedule(item)} />}
                    {pending && (hasTaskCustomization(spec) || Boolean(Object.keys(accountNames).length)) && (
                      <IconButton
                        label={`编辑 ${item.task_name}`}
                        tooltip="编辑"
                        icon={<Pencil size={13} />}
                        size="sm"
                        variant="ghost"
                        isDisabled={busy}
                        onClick={() => onEdit(item)}
                      />
                    )}
                    {!running && (
                      <IconButton
                        label={`移除 ${item.task_name}`}
                        tooltip="移除"
                        icon={<Trash2 size={13} />}
                        size="sm"
                        variant="ghost"
                        isDisabled={busy}
                        onClick={() => onRemove(item.id)}
                      />
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {(onRounds || ended.length > 0) && items.length > 0 && <details className="yys-queue-management">
        <summary>轮次与已结束任务</summary>
        <HStack align="end" wrap="wrap" gap={2}>
          {onRounds && pendingIds.length > 0 && <>
            <NumberInput label="队列轮数（0 表示持续循环）" isIntegerOnly min={0} value={rounds} onChange={setRounds} />
            <Button label="按轮次重新排队" size="sm" variant="secondary" isDisabled={busy || rounds == null || activeItems.some((row) => row.status !== 'pending')}
              onClick={() => rounds != null && onRounds(pendingIds, rounds)} />
          </>}
          {onEndLoops && activeItems.some((row) => row.group_id && (row.rounds === 0 || (row.rounds ?? 0) > (row.round ?? 0))) &&
            <Button label="跑完本轮后停止" size="sm" variant="secondary" isDisabled={busy} onClick={onEndLoops} />}
          {ended.length > 0 && onClearFinished && <Button label="清除已结束条目" size="sm" variant="secondary"
            onClick={() => setConfirmClear('finished')} isDisabled={busy} />}
        </HStack>
        {ended.slice().reverse().map((row) => {
          const left = remainingCount(row, taskByKey.get(row.task));
          return <HStack key={row.id} gap={2} align="center" wrap="wrap">
            <span>{row.task_name}</span><Badge label={QUEUE_STATUS_META[row.status].label} variant={QUEUE_STATUS_META[row.status].badgeVariant} />
            {left > 0 && onRemaining && <Button label={`续刷剩余 ${left} ${taskProgressUnit(row.task)}`} size="sm" variant="secondary" isDisabled={busy} onClick={() => onRemaining(row)} />}
          </HStack>;
        })}
      </details>}
      <ResponsiveConfirm isOpen={Boolean(confirmClear)} onOpenChange={(open) => { if (!open) setConfirmClear(undefined); }} title={confirmClear === 'finished' ? '清除已结束条目？' : '清空队列？'}
        description={confirmClear === 'finished' ? '归档执行记录仍可在执行记录页查看。' : '将移除所有等待中的任务及已结束的队列记录。当前正在执行的任务会继续运行。'}
        actionLabel={confirmClear === 'finished' ? '清除已结束条目' : '清空队列'} cancelLabel="取消" actionVariant="destructive"
        onAction={() => { if (confirmClear === 'finished') onClearFinished?.(); else onClearAll(); setConfirmClear(undefined); }} />
      {upcoming.length > 0 && (
        <div className="yys-upcoming" data-testid="upcoming-schedules" aria-label="即将到点">
          <div className="yys-upcoming-head">
            <span>即将到点</span>
            <Button label="全部计划" variant="ghost" size="sm" endContent={<ArrowRight size={16} />}
              onClick={onOpenAllSchedules} />
          </div>
          {upcoming.map((entry) => (
            <button
              key={entry.id}
              type="button"
              className="yys-upcoming-row"
              onClick={() => onOpenUpcoming(entry)}
            >
              <Clock size={13} aria-hidden="true" />
              <span className="yys-mono">{formatClock(entry.at)}</span>
              <span className="yys-upcoming-name">
                {entry.label}
                {entry.cutIn ? ' · 插队' : ''}
              </span>
              <span className="yys-upcoming-eta">{formatCountdown(entry.at, upcomingNow)}</span>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
