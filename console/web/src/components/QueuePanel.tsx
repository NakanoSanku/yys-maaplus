import { Banner } from '@astryxdesign/core/Banner';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Selector } from '@astryxdesign/core/Selector';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Suspense, lazy, useImperativeHandle, useLayoutEffect, useMemo, useRef, useState, type Ref } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { useToast } from '@astryxdesign/core/Toast';
import { ArrowDown, ArrowUp, ChevronRight, Layers, ListFilter, Pencil, Plus, Repeat, RotateCcw, Trash2 } from 'lucide-react';
import type { PresetItemSpec, QueueEdit, QueueItem, QueuePreset, TaskCatalogEntry } from '../api/types';
import { QUEUE_STATUS_META, formatActionableError } from '../utils/labels';
import { BarrierCardPriorityField, barrierCardOptions, cardTypesFromOptions, readBarrierCardPriority } from './BarrierCardPriorityField';
import { FailureScreenshotButton, failureScreenshotUrl } from './FailureScreenshotButton';


const LazyQueueDialogs = lazy(() => import('./QueueDialogs'));
const LazyQueueSheet = lazy(() => import('@astryxdesign/core/BottomSheet')
  .then(({ BottomSheet }) => ({ default: BottomSheet })));
const PHONE_QUEUE_BATCH = 20;
const terminalStatuses = new Set<QueueItem['status']>(['done', 'failed', 'cancelled', 'skipped']);
const resultTimeFormat = new Intl.DateTimeFormat('zh-CN', {
  month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});
const resultDetailTimeFormat = new Intl.DateTimeFormat('zh-CN', {
  dateStyle: 'medium', timeStyle: 'medium', hourCycle: 'h23',
});
const resultReasonLabels = new Map([
  ['no usable friend barriers', '未找到可寄养的好友结界'],
  ['existing foster countdown read', '已读取当前寄养的剩余时间'],
  ['placement confirmed', '已确认寄养成功'],
]);
const resultSortOptions = [
  { value: 'recent', label: '最近完成' },
  { value: 'duration', label: '耗时最长' },
];

function queueElapsedMs(startedAt: string, finishedAt: number): number {
  const elapsed = finishedAt - Date.parse(startedAt);
  return Number.isFinite(elapsed) && elapsed >= 0 ? elapsed : -1;
}

function formatQueueDuration(elapsed: number): string {
  if (elapsed < 0) return '';
  const seconds = Math.floor(elapsed / 1000);
  if (seconds === 0) return '< 1 秒';
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  const remainder = seconds % 60;
  return [hours && `${hours} 小时`, minutes && `${minutes} 分`, remainder && `${remainder} 秒`]
    .filter(Boolean).join(' ');
}

function queueSearchLabels(item: QueueItem): string[] {
  const cardTypes = cardTypesFromOptions(item.options) ?? [];
  const labels = [item.task_name, item.task, item.group_name ?? '', ...cardTypes];
  if (terminalStatuses.has(item.status)) labels.push(item.error || '', queueResultMessage(item));
  return labels.map((label) => label.toLowerCase());
}

function queueResultMessage(item: QueueItem): string {
  if (item.status === 'skipped' && item.error === 'skipped by user') return '';
  const reason = typeof item.result?.reason === 'string' ? item.result.reason.trim() : '';
  const error = item.error?.trim() ?? '';
  const message = item.status === 'skipped' ? reason || error : error || reason;
  return resultReasonLabels.get(message) ?? (message && item.status === 'failed' ? formatActionableError(message) : message);
}

function queueResultStatus(item: QueueItem) {
  const meta = QUEUE_STATUS_META[item.status] ?? QUEUE_STATUS_META.pending;
  return item.status === 'skipped' && item.error === 'skipped by user' ? { ...meta, label: '手动跳过' } : meta;
}

function QueueResultDialog({ deviceId, item, counted, onClose, onOpenLogs, onRetry, retryDisabled }: {
  deviceId: string;
  item: QueueItem;
  counted: boolean;
  onClose: () => void;
  onOpenLogs?: QueuePanelProps['onOpenLogs'];
  onRetry?: () => Promise<boolean>;
  retryDisabled: boolean;
}) {
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState('');
  const meta = queueResultStatus(item);
  const message = queueResultMessage(item);
  const started = Date.parse(item.started_at);
  const finished = Date.parse(item.finished_at);
  const duration = formatQueueDuration(queueElapsedMs(item.started_at, finished));
  const dates = [{ label: '开始时间', raw: item.started_at, ms: started },
    { label: '结束时间', raw: item.finished_at, ms: finished }].filter((time) => Number.isFinite(time.ms));
  const cardTypes = cardTypesFromOptions(item.options);
  const target = item.progress_target;
  const progress = target != null && target > 0 ? `${item.completed} / ${target} 次` : `${item.completed} 次`;
  const showLogs = onOpenLogs && Boolean(item.started_at);
  const screenshot = item.status === 'failed' ? failureScreenshotUrl(deviceId, item.run_id, item.report_path) : '';
  const handleOpenChange = (open: boolean) => {
    if (!open && !retrying) onClose();
  };
  const retry = async () => {
    if (!onRetry || retrying || retryDisabled) return;
    setRetrying(true);
    setRetryError('');
    try {
      if (await onRetry()) onClose();
      else setRetryError('未能重新排队，请再试一次。');
    } catch (err) {
      setRetryError(formatActionableError(err));
    } finally {
      setRetrying(false);
    }
  };
  return (
    <LazyQueueSheet isOpen onOpenChange={handleOpenChange}
      height="hug" label={`${item.task_name}运行结果`}>
      <Layout className="queue-result-layout"
        header={<DialogHeader title={item.task_name} hasDivider onOpenChange={handleOpenChange} />}
        content={<LayoutContent label="运行详情">
          <div className="queue-result-detail">
            <Badge label={meta.label} variant={meta.badgeVariant} />
            {message && <p className="queue-result-message">{message}</p>}
            {(dates.length > 0 || duration || counted || item.group_name || cardTypes?.length) && (
              <dl className="queue-result-facts">
                {counted && <div><dt>完成进度</dt><dd>{progress}</dd></div>}
                {dates.map(({ label, raw, ms }) => (
                  <div key={label}><dt>{label}</dt><dd><time dateTime={raw}>{resultDetailTimeFormat.format(ms)}</time></dd></div>
                ))}
                {duration && <div><dt>耗时</dt><dd>{duration}</dd></div>}
                {item.group_name && <div><dt>组合方案</dt><dd>{item.group_name}
                  {item.rounds === 0 ? ` · 第 ${item.round} 轮` : (item.rounds ?? 0) > 1 ? ` · 第 ${item.round}/${item.rounds} 轮` : ''}
                </dd></div>}
                {Boolean(cardTypes?.length) && <div><dt>卡种优先级</dt><dd>{cardTypes?.join(' → ')}</dd></div>}
              </dl>
            )}
          </div>
        </LayoutContent>}
        footer={(screenshot || showLogs || onRetry) && <LayoutFooter hasDivider>
          {retryError && <p className="queue-row-error" role="alert">{retryError}</p>}
          <div className="queue-result-actions">
            {screenshot && <FailureScreenshotButton src={screenshot} closeLabel="返回结果" isDisabled={retrying} />}
            {showLogs && <Button label={item.run_id ? '查看本次日志' : '查看任务日志'}
              variant="secondary" isDisabled={retrying}
              onClick={() => {
                onClose();
                onOpenLogs(item.task_name, item.status === 'failed', item.run_id);
              }} />}
            {onRetry && <Button label="重试并运行" variant="primary" icon={<RotateCcw size={16} />}
              isDisabled={retryDisabled || retrying} isLoading={retrying} onClick={() => void retry()} />}
          </div>
        </LayoutFooter>}
      />
    </LazyQueueSheet>
  );
}

export interface QueuePanelHandle {
  locateCurrent(item: QueueItem): void;
}

export interface PhoneQueueFilters {
  phoneView: 'current' | 'finished' | null;
  failuresOnly: boolean;
  resultSort: 'recent' | 'duration';
  currentSearch: string;
  resultSearch: string;
  currentLimit: number;
  resultLimit: number;
}

export const DEFAULT_PHONE_QUEUE_FILTERS: PhoneQueueFilters = {
  phoneView: null,
  failuresOnly: false,
  resultSort: 'recent',
  currentSearch: '',
  resultSearch: '',
  currentLimit: PHONE_QUEUE_BATCH,
  resultLimit: PHONE_QUEUE_BATCH,
};

function focusQueueTarget(node: HTMLElement | null) {
  node?.focus({ preventScroll: true });
  node?.scrollIntoView?.({ block: 'center' });
}

export interface QueuePanelProps {
  ref?: Ref<QueuePanelHandle>;
  deviceId: string;
  items: QueueItem[];
  currentItem?: QueueItem | null;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  busy?: boolean;
  isPhone?: boolean;
  phoneFilters?: {
    value: PhoneQueueFilters;
    update: (change: (current: PhoneQueueFilters) => PhoneQueueFilters) => void;
  };
  taskPicker?: { open: boolean; onOpenChange: (open: boolean) => void; inControls: boolean };
  onEnqueue: (
    task: string,
    times: number | null,
    options?: Record<string, unknown>,
    inlineFeedback?: boolean,
  ) => Promise<QueueItem | void> | void;
  onReorder: (orderedIds: string[]) => Promise<void> | void;
  onMove?: (itemId: string, position: number) => Promise<void> | void;
  onPrioritize?: (itemId: string) => Promise<void> | void;
  onRemove: (itemId: string) => Promise<void> | void;
  onRetry: (itemId: string) => Promise<boolean | void> | void;
  onOpenLogs?: (task: string, problemsOnly: boolean, runId?: string) => void;
  onUpdate?: (itemId: string, patch: QueueEdit) => Promise<QueueItem | void> | void;
  onRepeat?: (itemIds: string[], rounds: number) => Promise<void> | void;
  onEndLoops?: () => Promise<void> | void;
  onClearFinished: () => Promise<void> | void;
  onClearAll?: () => Promise<void> | void;
  onApplyPreset: (presetId: string) => Promise<QueueItem | void> | void;
  onSavePreset: (name: string, items: PresetItemSpec[], rounds?: number) => Promise<void> | void;
  onDeletePreset: (presetId: string) => Promise<void> | void;
}

export function QueuePanel({
  ref,
  deviceId,
  items,
  currentItem,
  tasks,
  presets,
  busy = false,
  isPhone = false,
  phoneFilters,
  taskPicker,
  onEnqueue,
  onReorder,
  onMove,
  onPrioritize,
  onRemove,
  onRetry,
  onOpenLogs,
  onUpdate,
  onRepeat,
  onEndLoops,
  onClearFinished,
  onClearAll,
  onApplyPreset,
  onSavePreset,
  onDeletePreset,
}: QueuePanelProps) {
  const toast = useToast();
  const [management, setManagement] = useState<QueueManagement | null>(null);
  const [selectedResult, setSelectedResult] = useState<QueueItem | null>(null);
  const active = items.some((item) => item.status === 'running' || item.status === 'paused');
  const looping = items.some((item) => item.group_id && ['pending', 'running', 'paused'].includes(item.status) && (item.rounds === 0 || (item.rounds ?? 0) > (item.round ?? 0)));
  const [localAddOpen, setLocalAddOpen] = useState(false);
  const addOpen = taskPicker?.open ?? localAddOpen;
  const setAddOpen = taskPicker?.onOpenChange ?? setLocalAddOpen;
  const [presetModal, setPresetModal] = useState<'apply' | 'save' | null>(null);
  const [localFilters, setLocalFilters] = useState(DEFAULT_PHONE_QUEUE_FILTERS);
  const { phoneView, failuresOnly, resultSort, currentSearch, resultSearch, currentLimit, resultLimit } = phoneFilters?.value ?? localFilters;
  const updatePhoneFilters = phoneFilters?.update ?? setLocalFilters;
  const phoneToolsRef = useRef<HTMLDivElement>(null);
  const queueListRef = useRef<HTMLDivElement>(null);
  const currentRowRef = useRef<HTMLDivElement>(null);
  const revealedRowRef = useRef<HTMLDivElement>(null);
  const revealFocusPending = useRef(false);
  const [revealedId, setRevealedId] = useState<string | null>(null);
  const pendingLocation = useRef<QueueItem | null>(null);
  const nextResultFocus = useRef<string | undefined>(undefined);
  const moveFeedback = useRef<(() => void) | null>(null);
  const selectedQueueItem = selectedResult && items.find((item) => item.id === selectedResult.id);
  const canRetryResult = !busy && selectedQueueItem?.status === 'failed'
    && selectedResult?.attempt_id === selectedQueueItem.attempt_id && selectedResult?.run_id === selectedQueueItem.run_id
    && selectedResult?.finished_at === selectedQueueItem.finished_at;

  const { currentItems, finishedItems, pendingPositions } = useMemo(() => {
    const currentItems: QueueItem[] = [];
    const finishedItems: QueueItem[] = [];
    const pendingPositions = new Map<string, number>();
    for (const item of items) {
      if (item.status === 'pending') pendingPositions.set(item.id, pendingPositions.size);
      if (terminalStatuses.has(item.status)) {
        finishedItems.push(item);
      } else {
        currentItems.push(item);
      }
    }
    return { currentItems, finishedItems, pendingPositions };
  }, [items]);

  const finishedCount = finishedItems.length;
  const pendingCount = pendingPositions.size;
  const activeCount = currentItems.length - pendingCount;
  const showPhoneViews = isPhone && finishedCount > 0;
  const showResults = showPhoneViews && (phoneView ?? (currentItems.length ? 'current' : 'finished')) === 'finished';
  const search = showResults ? resultSearch : currentSearch;
  const term = isPhone ? search.trim().toLowerCase() : '';
  const currentTerm = showResults ? '' : term;
  const resultTerm = showResults ? term : '';
  const orderedResults = useMemo(() => {
    if (!showResults) return [];
    return finishedItems
      .map((item) => {
        const finishedAt = Date.parse(item.finished_at);
        const elapsedMs = resultSort === 'duration' ? queueElapsedMs(item.started_at, finishedAt) : undefined;
        return { item, finishedAt, elapsedMs, labels: queueSearchLabels(item) };
      })
      .reverse()
      .sort((left, right) => (right.elapsedMs ?? -1) - (left.elapsedMs ?? -1)
        || (right.finishedAt || 0) - (left.finishedAt || 0));
  }, [showResults, finishedItems, resultSort]);
  const results = useMemo(
    () => failuresOnly || resultTerm ? orderedResults.filter(({ item, labels }) => (
      (!failuresOnly || item.status === 'failed') && (!resultTerm || labels.some((label) => label.includes(resultTerm)))
    )) : orderedResults,
    [orderedResults, failuresOnly, resultTerm],
  );
  const matchingCurrent = useMemo(
    () => currentTerm ? currentItems.filter((item) => queueSearchLabels(item).some((label) => label.includes(currentTerm))) : currentItems,
    [currentItems, currentTerm],
  );
  useLayoutEffect(() => {
    const id = nextResultFocus.current;
    if (id === undefined) return;
    nextResultFocus.current = undefined;
    const index = results.findIndex(({ item }) => item.id === id);
    const result = queueListRef.current?.querySelectorAll<HTMLButtonElement>('.queue-result-open').item(index);
    focusQueueTarget(result ?? phoneToolsRef.current);
  }, [resultLimit, results]);

  const showMore = () => {
    if (showResults) nextResultFocus.current = results[resultLimit]?.item.id;
    updatePhoneFilters((filters) => showResults
      ? { ...filters, resultLimit: filters.resultLimit + PHONE_QUEUE_BATCH }
      : { ...filters, currentLimit: filters.currentLimit + PHONE_QUEUE_BATCH });
  };
  const clearRevealedTask = () => {
    revealFocusPending.current = false;
    setRevealedId(null);
  };
  const changeSearch = (value: string) => {
    clearRevealedTask();
    updatePhoneFilters((filters) => showResults
      ? { ...filters, resultSearch: value, resultLimit: PHONE_QUEUE_BATCH }
      : { ...filters, currentSearch: value, currentLimit: PHONE_QUEUE_BATCH });
  };
  const revealCurrent = (item: QueueItem) => updatePhoneFilters((filters) => {
    const query = filters.currentSearch.trim().toLowerCase();
    if (query && !queueSearchLabels(item).some((label) => label.includes(query))) {
      return { ...filters, phoneView: 'current', currentSearch: '', currentLimit: PHONE_QUEUE_BATCH };
    }
    return { ...filters, phoneView: 'current' };
  });
  const locateQueuedItem = (item: QueueItem) => {
    revealFocusPending.current = true;
    setRevealedId(item.id);
    revealCurrent(item);
  };
  const revealAddition = (item: QueueItem | void) => {
    if (!isPhone) return;
    if (item?.id) locateQueuedItem(item);
    else updatePhoneFilters((filters) => ({ ...filters, phoneView: null }));
  };
  const retryFromPhone = async (item: QueueItem) => {
    if (await onRetry(item.id) === false) return false;
    locateQueuedItem({ ...item, status: 'pending', group_name: '' });
    return true;
  };
  const updateQueueItem = async (id: string, patch: QueueEdit) => {
    const saved = await onUpdate?.(id, patch);
    if (isPhone && saved) locateQueuedItem(saved);
  };
  useImperativeHandle(ref, () => ({
    locateCurrent(item) {
      if (currentRowRef.current) {
        focusQueueTarget(currentRowRef.current);
        return;
      }
      pendingLocation.current = item;
      revealCurrent(item);
    },
  }));
  useLayoutEffect(() => {
    const requested = pendingLocation.current;
    if (!requested) return;
    pendingLocation.current = null;
    if (currentItem?.id === requested.id && currentItem.attempt_id === requested.attempt_id) {
      focusQueueTarget(currentRowRef.current);
    }
  }, [currentItem, showResults, term]);
  useLayoutEffect(() => {
    if (addOpen || presetModal || management || selectedResult || showResults
        || !revealFocusPending.current || !revealedRowRef.current) return;
    // Let the closing dialog restore focus first.
    const frame = requestAnimationFrame(() => {
      if (!revealedRowRef.current) return;
      revealFocusPending.current = false;
      focusQueueTarget(revealedRowRef.current);
    });
    return () => cancelAnimationFrame(frame);
  }, [addOpen, presetModal, management, revealedId, selectedResult, showResults, matchingCurrent]);

  const availableCount = showResults ? results.length : matchingCurrent.length;
  let visibleItems = items;
  if (isPhone) {
    visibleItems = showResults
      ? results.slice(0, resultLimit).map(({ item }) => item)
      : matchingCurrent.filter((item, index) => index < currentLimit || item.status !== 'pending' || item.id === revealedId);
  }
  const hasMore = isPhone && availableCount > visibleItems.length;
  const showPhoneSearch = isPhone && (items.length > PHONE_QUEUE_BATCH || search !== '');
  const showReturnToFilters = visibleItems.length >= PHONE_QUEUE_BATCH && (showPhoneViews || showPhoneSearch);
  const emptyTitle = term ? '没有匹配的任务'
    : items.length === 0 ? '队列为空'
    : showResults ? '没有失败任务' : '没有待执行的任务';
  const oneTimeTasks = useMemo(() => new Set(tasks.filter((task) => !task.takes_times).map((task) => task.key)), [tasks]);
  const counts = [
    pendingCount ? `${pendingCount} 项等待` : '',
    activeCount ? `${activeCount} 项进行中` : '',
    finishedCount ? `${finishedCount} 项结束` : '',
  ].filter(Boolean).join(' · ');

  const handleMovePending = (itemId: string, direction: -1 | 1) => {
    const nextOrder = computePendingSwapOrder(items, itemId, direction);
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
          {counts && !showPhoneViews && <span className="console-muted">{counts}</span>}
        </div>
        <div className={isPhone ? 'console-inline-gap queue-toolbar-phone' : 'console-inline-gap'}>
          {!taskPicker?.inControls && (
            <Button label="添加任务" variant="primary" size="sm" icon={isPhone ? undefined : <Plus size={15} />}
              isDisabled={busy || tasks.length === 0} onClick={() => setAddOpen(true)} />
          )}
          <Button label="应用方案" variant="secondary" size="sm" icon={isPhone ? undefined : <Layers size={15} />}
            isDisabled={busy} onClick={() => setPresetModal('apply')} />
          {onRepeat && items.length > 0 && !(isPhone && looping && onEndLoops) && (
            <Button label="循环运行" variant="secondary" size="sm" icon={isPhone ? undefined : <Repeat size={15} />}
              isDisabled={busy || active} onClick={() => setManagement({ kind: 'repeat', rounds: 2 })} />
          )}
          {looping && onEndLoops && <Button label="本轮后停止" variant="secondary" size="sm" isDisabled={busy} onClick={() => void onEndLoops()} />}
          <MoreMenu
            label="队列更多操作"
            variant="secondary"
            size="sm"
            presentation={isPhone ? 'bottom-sheet' : undefined}
            className={isPhone ? 'queue-toolbar-overflow' : undefined}
            items={[
              ...(isPhone && looping && onEndLoops && onRepeat ? [{
                label: '循环运行',
                isDisabled: busy || active,
                onClick: () => setManagement({ kind: 'repeat', rounds: 2 }),
              }] : []),
              ...(onRepeat ? [{ label: '重新运行队列', isDisabled: busy || active || items.length === 0, onClick: () => setManagement({ kind: 'repeat', rounds: 1 }) }] : []),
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

      {(showPhoneViews || showPhoneSearch) && (
        <div ref={phoneToolsRef} tabIndex={-1} className="queue-phone-tools" role="region" aria-label="队列筛选">
          {showPhoneViews && (
            <div className="queue-phone-views">
              <SegmentedControl label="队列视图" value={showResults ? 'finished' : 'current'}
                onChange={(value) => {
                  clearRevealedTask();
                  updatePhoneFilters((filters) => ({ ...filters, phoneView: value === 'finished' ? 'finished' : 'current' }));
                }}>
                <SegmentedControlItem value="current" label={`当前任务 ${currentItems.length}`} />
                <SegmentedControlItem value="finished" label={`已结束 ${finishedCount}`} />
              </SegmentedControl>
              {showResults && (
                <div className="queue-result-controls">
                  <Switch label="仅失败" value={failuresOnly} onChange={(value) => updatePhoneFilters((filters) => ({
                    ...filters, failuresOnly: value, resultLimit: PHONE_QUEUE_BATCH,
                  }))} />
                  <Selector label="结果排序" isLabelHidden size="sm" presentation="bottom-sheet"
                    renderOption={(option) => <span className="phone-selector-option-label">{option.label}</span>}
                    options={resultSortOptions} value={resultSort} onChange={(value) => updatePhoneFilters((filters) => ({
                      ...filters, resultSort: value === 'duration' ? 'duration' : 'recent', resultLimit: PHONE_QUEUE_BATCH,
                    }))} />
                </div>
              )}
            </div>
          )}
          {showPhoneSearch && (
            <div className="queue-phone-search">
              <TextInput label="搜索队列" isLabelHidden
                placeholder={showResults ? '任务、方案、卡种或运行结果' : '任务名 / 方案名 / 卡种'} size="lg" hasClear
                enterKeyHint="search" controlClassName="queue-phone-search-control" value={search}
                onChange={changeSearch} />
              {(hasMore || (term && availableCount > 0)) && (
                <span className="console-muted" role="status">
                  {hasMore ? `已显示 ${visibleItems.length} / ${availableCount} 项` : `找到 ${availableCount} 项`}
                </span>
              )}
            </div>
          )}
        </div>
      )}

      {visibleItems.length === 0 ? (
        <div className="queue-empty-wrap" data-testid="queue-empty-state">
          <EmptyState
            isCompact
            title={emptyTitle}
          />
        </div>
      ) : (
        <div ref={queueListRef} className={isPhone ? 'queue-list queue-list-phone' : 'queue-list'} data-testid="queue-list">
          {visibleItems.map((item, idx) => {
            const running = item.status === 'running' || item.status === 'paused';
            const isCurrentAttempt = running && currentItem?.id === item.id && currentItem.attempt_id === item.attempt_id;
            const progress = isCurrentAttempt && item.attempt_id ? currentItem : item;
            const locatable = isPhone && isCurrentAttempt;
            const revealed = isPhone && !showResults && item.id === revealedId;
            const meta = queueResultStatus(item);
            const skipped = item.status === 'skipped';
            const manualSkip = skipped && item.error === 'skipped by user';
            const resultReason = typeof item.result?.reason === 'string' ? item.result.reason.trim() : '';
            const detail = skipped ? (manualSkip ? '' : resultReason || item.error) : item.error;
            const resultMessage = showResults ? queueResultMessage(item) : '';
            const pendingIdx = pendingPositions.get(item.id) ?? -1;
            const canMoveUp = !busy && pendingIdx > 0;
            const canMoveDown = !busy && pendingIdx !== -1 && pendingIdx < pendingCount - 1;
            const canRetry = !busy && terminalStatuses.has(item.status);
            const canRemove = !busy && !running;
            const showLogs = onOpenLogs && item.status !== 'pending' && Boolean(item.started_at);
            const showFailureActions = isPhone && item.status === 'failed';
            const cardOrder = cardTypesFromOptions(item.options)?.join(' → ');
            const result = showResults ? results[idx] : undefined;
            const finishedAt = result?.finishedAt ?? NaN;
            const duration = result
              ? formatQueueDuration(result.elapsedMs ?? queueElapsedMs(item.started_at, finishedAt)) : '';

            const summary = <>
              <span className="queue-row-title-line">
                <span className="queue-row-name">{item.task_name}</span>
                <Badge label={meta.label} variant={meta.badgeVariant} />
                {(term || revealed) && pendingIdx >= 0 && <span className="console-muted">队列第 {pendingIdx + 1} 项</span>}
                {cardOrder && !resultMessage && <span className="console-muted">{cardOrder}</span>}
                {(!oneTimeTasks.has(item.task) || (progress.progress_target ?? 0) > 1) && <span className="console-muted">
                  {item.status === 'pending'
                    ? (item.times == null ? '按配置运行' : `配置 ${item.times} 次`)
                    : progress.progress_target != null && progress.progress_target > 0
                      ? `${progress.completed}/${progress.progress_target} 次` : `已完成 ${progress.completed} 次`}
                </span>}
              </span>
              {item.group_name && (
                <span className="console-muted queue-row-plan" data-testid={`queue-plan-${item.id}`}>
                  方案：{item.group_name}
                  {item.rounds === 0 ? ` · 第 ${item.round} 轮 · 持续循环` : (item.rounds ?? 0) > 1 ? ` · 第 ${item.round}/${item.rounds} 轮` : ''}
                </span>
              )}
              {Number.isFinite(finishedAt) && (
                <span className="console-muted queue-result-meta">
                  <time dateTime={item.finished_at}>{resultTimeFormat.format(finishedAt)}</time>
                  {duration && <span>耗时 {duration}</span>}
                </span>
              )}
              {showResults ? resultMessage && (
                <span className={`queue-result-summary ${item.status === 'failed' ? 'queue-row-error' : 'console-muted'}`}>
                  {resultMessage}
                </span>
              ) : detail && (
                <span className={skipped ? 'console-muted' : 'queue-row-error'}>
                  {skipped ? detail : formatActionableError(detail)}
                </span>
              )}
            </>;
            return (
              <div key={item.id} className="queue-row" data-status={item.status} data-testid={`queue-item-${item.id}`}
                ref={locatable || revealed ? (node) => {
                  if (locatable) currentRowRef.current = node;
                  if (revealed) revealedRowRef.current = node;
                } : undefined}
                tabIndex={locatable || revealed ? -1 : undefined}
                role={locatable || revealed ? 'group' : undefined}
                aria-label={locatable || revealed ? `${item.task_name}，${meta.label}` : undefined}>
                {showResults ? (
                  <button type="button" className="queue-result-open" aria-haspopup="dialog"
                    aria-label={`查看 ${item.task_name} 运行结果，${meta.label}`} onClick={() => setSelectedResult(item)}>
                    <span className="queue-row-main">{summary}</span>
                    <ChevronRight size={16} aria-hidden="true" />
                  </button>
                ) : <div className="queue-row-main">{summary}</div>}

                <div className="queue-row-actions">
                  {isPhone ? (
                    <MoreMenu
                      label={`操作 ${item.task_name}`}
                      variant="ghost"
                      size="md"
                      presentation="bottom-sheet"
                      className="touch-target-btn"
                      onOpenChange={(open) => {
                        if (open) {
                          moveFeedback.current?.();
                          moveFeedback.current = null;
                        }
                      }}
                      items={[
                        ...(showLogs && !showFailureActions ? [{ label: '任务日志', onClick: () => onOpenLogs(item.task_name, item.status === 'failed', item.run_id) }] : []),
                        ...(onUpdate && !['running', 'paused'].includes(item.status) ? [{ label: '修改设置', isDisabled: busy, onClick: () => setManagement({ kind: 'edit', item }) }] : []),
                        ...(item.status === 'pending'
                          ? [
                              ...(onPrioritize ? [{
                                label: '移到队首',
                                isDisabled: !canMoveUp,
                                onClick: () => void onPrioritize(item.id),
                              }] : []),
                              {
                                label: '上移',
                                isDisabled: !canMoveUp,
                                onClick: () => handleMovePending(item.id, -1),
                              },
                              {
                                label: '下移',
                                isDisabled: !canMoveDown,
                                onClick: () => handleMovePending(item.id, 1),
                              },
                              ...(onMove ? [{
                                label: '移到指定位置',
                                isDisabled: busy || pendingCount < 2,
                                onClick: () => setManagement({ kind: 'move', item }),
                              }] : []),
                            ]
                          : []),
                        ...(canRetry && !showFailureActions
                          ? [
                              {
                                label: item.status === 'failed' ? '重试' : '重新运行',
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
                      {showLogs && <IconButton label={`查看 ${item.task_name} 日志`} icon={<ListFilter size={15} />}
                        size="sm" variant="ghost" onClick={() => onOpenLogs(item.task_name, item.status === 'failed', item.run_id)} />}
                      {item.status === 'pending' && (
                        <>
                          <IconButton
                            label={`上移 ${item.task_name}`}
                            icon={<ArrowUp size={15} />}
                            size="sm"
                            variant="ghost"
                            isDisabled={!canMoveUp}
                            onClick={() => handleMovePending(item.id, -1)}
                          />
                          <IconButton
                            label={`下移 ${item.task_name}`}
                            icon={<ArrowDown size={15} />}
                            size="sm"
                            variant="ghost"
                            isDisabled={!canMoveDown}
                            onClick={() => handleMovePending(item.id, 1)}
                          />
                        </>
                      )}
                      {onUpdate && !['running', 'paused'].includes(item.status) && <IconButton label={`修改 ${item.task_name}`} icon={<Pencil size={15} />} size="sm" variant="ghost" isDisabled={busy} onClick={() => setManagement({ kind: 'edit', item })} />}
                      {canRetry && (
                        <Button
                          label={item.status === 'failed' ? '重试' : '重新运行'}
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
                {showFailureActions && (
                  <div className="queue-failure-actions">
                    {showLogs && (
                      <Button label="任务日志" variant="ghost" size="sm" icon={<ListFilter size={15} />}
                        onClick={() => onOpenLogs(item.task_name, true, item.run_id)} />
                    )}
                    <Button label="重试" variant="secondary" size="sm" icon={<RotateCcw size={14} />}
                      isDisabled={!canRetry} onClick={() => void retryFromPhone(item)} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
      {(hasMore || showReturnToFilters) && (
        <div className="queue-phone-footer">
          {hasMore && (
            <Button label={showResults ? (resultSort === 'recent' ? '查看更早结果' : '查看更多结果') : '显示更多任务'}
              variant="secondary" onClick={showMore} />
          )}
          {showReturnToFilters && (
            <Button label="返回筛选" variant="ghost" icon={<ArrowUp size={15} />}
              onClick={() => focusQueueTarget(phoneToolsRef.current)} />
          )}
        </div>
      )}

      {management?.kind === 'move' ? onMove && (
        <Suspense fallback={null}>
          <QueuePositionDialog item={items.find((item) => item.id === management.item.id) ?? management.item}
            pendingIndex={pendingPositions.get(management.item.id)}
            pendingItems={currentItems.filter((item) => item.status === 'pending')} busy={busy} onClose={() => setManagement(null)}
            onMove={async (id, position) => {
              await onMove(id, position);
              if (isPhone) locateQueuedItem(management.item);
              moveFeedback.current = toast({ body: `已移到待执行第 ${position} 位`, autoHideDuration: 3000 });
            }} />
        </Suspense>
      ) : management && <QueueManagementDialog
        mode={management} items={items} tasks={tasks} isPhone={isPhone}
        onClose={() => setManagement(null)} onUpdate={updateQueueItem} onRepeat={onRepeat} />}
      {selectedResult && (
        <Suspense fallback={null}>
          <QueueResultDialog deviceId={deviceId} item={selectedResult} onClose={() => setSelectedResult(null)}
            counted={!oneTimeTasks.has(selectedResult.task) || (selectedResult.progress_target ?? 0) > 1}
            onOpenLogs={onOpenLogs} retryDisabled={!canRetryResult}
            onRetry={selectedResult.status === 'failed' ? () => retryFromPhone(selectedResult) : undefined} />
        </Suspense>
      )}
      {(addOpen || presetModal !== null) && (
        <Suspense fallback={null}>
          <LazyQueueDialogs
            addOpen={addOpen}
            onAddOpenChange={setAddOpen}
            presetModal={presetModal}
            onPresetModalChange={setPresetModal}
            tasks={tasks}
            queueItems={items}
            presets={presets}
            savablePresetItems={savablePresetItems}
            isPhone={isPhone}
            onEnqueue={async (...args) => {
              revealAddition(await onEnqueue(...args));
            }}
            onApplyPreset={async (presetId) => {
              revealAddition(await onApplyPreset(presetId));
            }}
            onSavePreset={onSavePreset}
            onDeletePreset={onDeletePreset}
          />
        </Suspense>
      )}
    </Card>
  );
}

type QueueEditOrRepeat = { kind: 'edit'; item: QueueItem } | { kind: 'repeat'; rounds: number };
export type QueueManagement = QueueEditOrRepeat | { kind: 'move'; item: QueueItem };

function QueuePositionDialog({ item, pendingIndex, pendingItems, busy, onMove, onClose }: {
  item: QueueItem;
  pendingIndex: number | undefined;
  pendingItems: QueueItem[];
  busy: boolean;
  onMove: (itemId: string, position: number) => Promise<void> | void;
  onClose: () => void;
}) {
  const [position, setPosition] = useState((pendingIndex ?? 0) + 1);
  const [invalid, setInvalid] = useState(false);
  const [inputRevision, setInputRevision] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const stale = pendingIndex === undefined;
  const currentPosition = (pendingIndex ?? 0) + 1;
  const pendingCount = pendingItems.length;
  const inRange = !stale && !invalid && Number.isSafeInteger(position) && position >= 1 && position <= pendingCount;
  const valid = inRange && position !== currentPosition;
  const remainingItems = useMemo(() => pendingItems.filter((row) => row.id !== item.id), [pendingItems, item.id]);
  const neighbors = [
    { label: '前一项', item: remainingItems[position - 2] },
    { label: '后一项', item: remainingItems[position - 1] },
  ];
  const choosePosition = (next: number) => {
    setPosition(next);
    setInvalid(false);
    setInputRevision((revision) => revision + 1);
  };
  const close = () => { if (!submitting) onClose(); };
  const handleOpenChange = (open: boolean) => { if (!open) close(); };
  const title = '移到指定位置';

  const save = async () => {
    if (busy || submitting || !valid) return;
    setSubmitting(true);
    setError('');
    try {
      await onMove(item.id, position);
      onClose();
    } catch (err) {
      setError(formatActionableError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return <LazyQueueSheet isOpen label={title} onOpenChange={handleOpenChange} height="hug" className="queue-dialog-phone">
    <Layout
      header={<DialogHeader title={title} hasDivider onOpenChange={handleOpenChange} />}
      content={<LayoutContent><div className="dialog-stack">
        {error && <Banner status="error" role="alert" title="移动失败" description={error} />}
        <div className="queue-position-summary">
          <strong>{item.task_name}</strong>
          {stale ? <span role="status">此任务已离开待执行队列</span>
            : <span className="console-muted">当前第 {currentPosition} 位，共 {pendingCount} 项待执行</span>}
        </div>
        {!stale && (
          <div className="queue-position-controls">
            <NumberInput key={inputRevision} size="lg" width="100%" controlClassName="queue-phone-number-control"
              label="移动到第几位" min={1} max={pendingCount} isIntegerOnly hasNumberSteppers={false}
              value={position} onChange={setPosition} onEntryErrorChange={(value) => setInvalid(value != null)}
              isDisabled={busy || submitting} />
            <div className="queue-position-shortcuts" role="group" aria-label="快捷位置">
              <Button label="队首" size="sm" variant="secondary" isDisabled={busy || submitting}
                onClick={() => choosePosition(1)} />
              <Button label="队尾" size="sm" variant="secondary" isDisabled={busy || submitting}
                onClick={() => choosePosition(pendingCount)} />
            </div>
          </div>
        )}
        {inRange && pendingCount > 1 && (
          <dl className="queue-position-preview" aria-label="移动后相邻任务">
            {neighbors.map(({ label, item }) => item && (
              <div key={label}>
                <dt className="console-muted">{label}</dt>
                <dd>{item.task_name}{item.group_name && <small className="console-muted">{item.group_name}</small>}</dd>
              </div>
            ))}
          </dl>
        )}
      </div></LayoutContent>}
      footer={<LayoutFooter hasDivider><div className="dialog-footer-actions">
        <Button label="取消" variant="secondary" isDisabled={submitting} onClick={close} />
        <Button label={submitting ? '移动中…' : '确认移动'} variant="primary"
          isDisabled={busy || submitting || !valid} onClick={() => void save()} />
      </div></LayoutFooter>}
    />
  </LazyQueueSheet>;
}

function QueueManagementDialog({ mode, items, tasks, isPhone, onClose, onUpdate, onRepeat }: {
  mode: QueueEditOrRepeat;
  items: QueueItem[];
  tasks: TaskCatalogEntry[];
  isPhone: boolean;
  onClose: () => void;
  onUpdate?: (id: string, patch: QueueEdit) => Promise<void> | void;
  onRepeat?: (ids: string[], rounds: number) => Promise<void> | void;
}) {
  const editing = mode.kind === 'edit' ? mode.item : null;
  const [task, setTask] = useState(editing?.task ?? '');
  const [cardPriority, setCardPriority] = useState(() => readBarrierCardPriority(editing?.options));
  const [times, setTimes] = useState(editing?.times ?? 1);
  const [useDefault, setUseDefault] = useState(editing?.times == null);
  const [rounds, setRounds] = useState(mode.kind === 'repeat' ? mode.rounds : 1);
  const [forever, setForever] = useState(false);
  const candidates = useMemo(() => {
    // Keep the latest round's tasks for each group.
    const latest = new Map<string, number>();
    for (const item of items) if (item.group_id) latest.set(item.group_id, Math.max(latest.get(item.group_id) ?? 0, item.round ?? 0));
    return items.filter((item) => !item.group_id || item.round === latest.get(item.group_id));
  }, [items]);
  const [selected, setSelected] = useState(() => new Set(candidates.map((item) => item.id)));
  const selectedItems = candidates.filter((item) => selected.has(item.id));
  const failedItems = isPhone && !editing ? candidates.filter((item) => item.status === 'failed') : [];
  const onlyFailuresSelected = selectedItems.length === failedItems.length && failedItems.every(({ id }) => selected.has(id));
  const repeatList = useRef<HTMLDivElement>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [invalidTimes, setInvalidTimes] = useState(false);
  const [invalidRounds, setInvalidRounds] = useState(false);
  const spec = tasks.find((entry) => entry.key === task);
  const current = editing ? items.find((item) => item.id === editing.id) : null;
  const stale = editing ? !current || ['running', 'paused'].includes(current.status) : items.some((item) => ['running', 'paused'].includes(item.status));
  const countValid = !invalidTimes && Number.isSafeInteger(times) && times >= 1;
  const roundsValid = forever || (!invalidRounds && Number.isSafeInteger(rounds) && rounds >= 1);
  const valid = editing ? !!spec && (!spec.takes_times || useDefault || countValid) : selectedItems.length > 0 && roundsValid;
  const numberInputLayout = isPhone ? { size: 'lg' as const, width: '100%', controlClassName: 'queue-phone-number-control' } : {};
  const close = () => { if (!submitting) onClose(); };
  const selectFailures = () => {
    setSelected(new Set(failedItems.map(({ id }) => id)));
    const list = repeatList.current;
    const row = list?.querySelector('.queue-repeat-option[data-status="failed"]');
    if (!list || !row) return;
    const viewport = list.getBoundingClientRect();
    const target = row.getBoundingClientRect();
    if (target.top < viewport.top || target.bottom > viewport.bottom) {
      list.scrollTop += target.top - viewport.top;
    }
  };

  async function save() {
    if (submitting || stale || !valid) return;
    setSubmitting(true);
    setError('');
    try {
      if (editing) await onUpdate?.(editing.id, {
        task,
        times: spec?.takes_times ? (useDefault ? null : times) : 1,
        ...(spec?.card_types ? { options: barrierCardOptions(spec.card_types, cardPriority) } : {}),
      });
      else await onRepeat?.(selectedItems.map((item) => item.id), forever ? 0 : rounds);
      onClose();
    } catch (err) {
      setError(formatActionableError(err));
    } finally {
      setSubmitting(false);
    }
  }

  return <Dialog isOpen onOpenChange={(open) => { if (!open) close(); }}
    variant={isPhone ? 'fullscreen' : 'standard'} width={isPhone ? undefined : '520px'}
    purpose="form" maxHeight={isPhone ? undefined : '85vh'} className={isPhone ? 'queue-dialog-phone' : undefined}>
    <Layout header={<DialogHeader title={editing ? '修改队列任务' : '运行任务队列'} onOpenChange={(open) => { if (!open) close(); }} hasDivider />}
      content={<LayoutContent><div className="dialog-stack">
        {error && <Banner status="error" title="操作未完成" description={error} />}
        {stale && <Banner status="warning" title="任务状态已变化" description="请关闭窗口，等待任务结束或停止后再操作。" />}
        {editing ? <>
          <Selector label="任务类型" value={task} onChange={setTask}
            options={tasks.filter((entry) => !entry.plan_id).map((entry) => ({ label: entry.name, value: entry.key }))}
            width={isPhone ? '100%' : undefined}
            presentation={isPhone ? 'bottom-sheet' : undefined}
            hasSearch={isPhone}
            searchPlaceholder="搜索任务名称"
            emptySearchText="没有匹配的任务"
            renderOption={isPhone ? (option) => <span className="phone-selector-option-label">{option.label}</span> : undefined} />
          <BarrierCardPriorityField isPhone={isPhone} types={spec?.card_types} value={cardPriority} onChange={setCardPriority} />
          {spec?.takes_times ? <>
            <Switch label="使用配置中的默认次数" value={useDefault} onChange={setUseDefault} />
            {!useDefault && <NumberInput {...numberInputLayout} label="执行次数" min={1} isIntegerOnly value={times} onChange={setTimes} onEntryErrorChange={(value) => setInvalidTimes(value != null)} />}
          </> : !isPhone && <p className="console-muted">领取、寄养等任务每次完整执行一遍。</p>}
          {editing.status !== 'pending' && <p className="console-muted">保存后会清零本次进度，重新加入等待队列；原执行结果保留在历史中。</p>}
          <p className="console-muted">只修改这条队列任务，不改变全局配置。{editing.status === 'pending' && editing.group_id && (editing.plan_index ?? -1) >= 0 ? '后续循环中的同一项也会使用新设置。' : ''}</p>
        </> : <>
          <p className="console-muted">按列表顺序执行勾选的任务。每轮全部结束后才开始下一轮；单项次数保持原设置。</p>
          {isPhone && candidates.length > 1 && (
            <div className="queue-repeat-controls">
              <span className="console-muted" role="status">已选 {selectedItems.length} / {candidates.length} 项</span>
              <Button label="全选" aria-label="全选任务" size="sm" variant="ghost"
                isDisabled={stale || submitting || selectedItems.length === candidates.length}
                onClick={() => setSelected(new Set(candidates.map(({ id }) => id)))} />
              {failedItems.length > 0 && (
                <Button label="仅选失败" size="sm" variant="ghost"
                  isDisabled={stale || submitting || onlyFailuresSelected}
                  onClick={selectFailures} />
              )}
              <Button label="清空选择" size="sm" variant="ghost"
                isDisabled={stale || submitting || selectedItems.length === 0} onClick={() => setSelected(new Set())} />
            </div>
          )}
          <div className="queue-repeat-selection" ref={repeatList}>
            {candidates.map((item) => <label key={item.id} className="queue-repeat-option" data-status={item.status}>
              <input type="checkbox" checked={selected.has(item.id)} disabled={stale || submitting} onChange={(event) => {
                const checked = event.currentTarget.checked;
                setSelected((current) => {
                  const next = new Set(current);
                  if (checked) next.add(item.id); else next.delete(item.id);
                  return next;
                });
              }} />
              <span>{item.task_name} · {item.times == null ? '配置默认次数' : `${item.times} 次`}</span>
              {isPhone && item.status === 'failed' && <Badge label="失败" variant={queueResultStatus(item).badgeVariant} />}
            </label>)}
          </div>
          <Switch label="持续循环，直到手动停止" value={forever} onChange={setForever} />
          {!forever && <NumberInput {...numberInputLayout} label="队列运行轮数" min={1} isIntegerOnly value={rounds} onChange={setRounds} onEntryErrorChange={(value) => setInvalidRounds(value != null)} />}
          <p className="console-muted">选中的等待任务会重新编排，已结束记录保留。任务失败会停止后续循环；可用「本轮后停止」结束循环，或用设备的停止按钮立即中止。</p>
        </>}
      </div></LayoutContent>}
      footer={<LayoutFooter><div className="dialog-footer-actions">
        <Button label="取消" variant="secondary" isDisabled={submitting} onClick={close} />
        <Button label={editing ? (editing.status === 'pending' ? '保存修改' : '保存并重新排队') : '开始运行'}
          variant={isPhone ? 'primary' : undefined} isDisabled={submitting || stale || !valid} onClick={() => void save()} />
      </div></LayoutFooter>} />
  </Dialog>;
}

/** New queue order after moving one waiting item up or down among the waiting items. */
export function computePendingSwapOrder(
  items: QueueItem[],
  itemId: string,
  direction: -1 | 1,
): string[] | null {
  const pendingIndices: number[] = [];
  items.forEach((item, idx) => {
    if (item.status === 'pending') pendingIndices.push(idx);
  });
  const targetIndex = items.findIndex((item) => item.id === itemId);
  const posInPending = pendingIndices.indexOf(targetIndex);
  if (posInPending === -1) return null;
  const swapPos = posInPending + direction;
  if (swapPos < 0 || swapPos >= pendingIndices.length) return null;
  const a = pendingIndices[posInPending];
  const b = pendingIndices[swapPos];
  const next = [...items];
  const tmp = next[a];
  next[a] = next[b];
  next[b] = tmp;
  return next.map((it) => it.id);
}
