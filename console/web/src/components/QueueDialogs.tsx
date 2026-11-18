import { useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ArrowLeft, Check, ChevronDown, Trash2 } from 'lucide-react';
import type { PresetItemSpec, QueueItem, QueuePreset, TaskCatalogEntry } from '../api/types';
import { BarrierCardPriorityField, barrierCardOptions, cardTypesFromOptions, readBarrierCardPriority } from './BarrierCardPriorityField';
import {
  TASK_GROUP_LABELS,
  TASK_GROUP_ORDER,
  classifyTaskGroup,
  formatActionableError,
  getTaskStartHint,
  type TaskGroupKey,
} from '../utils/labels';

const DISABLED_REASON = '请在「设置 → 配置」中确认该任务已启用。';

function hasTaskSettings(task: TaskCatalogEntry | null) {
  return Boolean(task?.takes_times || task?.card_types?.length);
}

function recentManualTasks(items: QueueItem[], taskNames: ReadonlyMap<string, string>): string[] {
  const latest = new Map<string, { time: number; index: number }>();
  items.forEach((item, index) => {
    if (item.schedule_id || item.group_id || !taskNames.has(item.task)) return;
    const time = Date.parse(item.created_at);
    if (Number.isFinite(time) && time >= (latest.get(item.task)?.time ?? -Infinity)) {
      latest.set(item.task, { time, index });
    }
  });
  return [...latest.entries()]
    .sort(([, left], [, right]) => right.time - left.time || right.index - left.index)
    .slice(0, 3)
    .map(([key]) => key);
}

function describePresetItems(preset: QueuePreset, taskNames: ReadonlyMap<string, string>) {
  return preset.items.map((item) => {
    const name = taskNames.get(item.task) ?? item.task;
    const priorities = cardTypesFromOptions(item.options)?.join(' → ');
    return `${name}${priorities ? ` · ${priorities}` : ''}${item.times && item.times > 1 ? ` ×${item.times}` : ''}`;
  });
}

export interface QueueDialogsProps {
  addOpen: boolean;
  onAddOpenChange: (open: boolean) => void;
  presetModal: 'apply' | 'save' | null;
  onPresetModalChange: (modal: 'apply' | 'save' | null) => void;
  tasks: TaskCatalogEntry[];
  queueItems: QueueItem[];
  presets: QueuePreset[];
  savablePresetItems: PresetItemSpec[];
  isPhone: boolean;
  onEnqueue: (
    task: string,
    times: number | null,
    options?: Record<string, unknown>,
    inlineFeedback?: boolean,
  ) => Promise<void> | void;
  onApplyPreset: (presetId: string) => Promise<void> | void;
  onSavePreset: (name: string, items: PresetItemSpec[], rounds?: number) => Promise<void> | void;
  onDeletePreset: (presetId: string) => Promise<void> | void;
}

export function QueueDialogs({
  addOpen,
  onAddOpenChange,
  presetModal,
  onPresetModalChange,
  tasks,
  queueItems,
  presets,
  savablePresetItems,
  isPhone,
  onEnqueue,
  onApplyPreset,
  onSavePreset,
  onDeletePreset,
}: QueueDialogsProps) {
  const [search, setSearch] = useState('');
  const [recentKeys, setRecentKeys] = useState<string[]>([]);
  const [groupFilter, setGroupFilter] = useState<'all' | TaskGroupKey>('all');
  const [selectedKey, setSelectedKey] = useState('');
  const [cardPriority, setCardPriority] = useState(readBarrierCardPriority);
  const [countOptions, setCountOptions] = useState<{ task: string; value: number; byConfig: boolean; invalid: boolean } | null>(null);
  const [showTaskSettings, setShowTaskSettings] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [addError, setAddError] = useState('');
  const [addedTaskName, setAddedTaskName] = useState('');
  const [presetName, setPresetName] = useState('');
  const [presetRounds, setPresetRounds] = useState(1);
  const pickerContent = useRef<HTMLDivElement>(null);
  const pickerHeader = useRef<HTMLDivElement>(null);
  const browseScroll = useRef<number | null>(null);
  const taskNames = useMemo(() => new Map(tasks.map((task) => [task.key, task.name])), [tasks]);

  useEffect(() => {
    if (!addOpen) return;
    // Keep shortcuts in place while this picker is open, even as the queue updates.
    setRecentKeys(isPhone ? recentManualTasks(queueItems, taskNames) : []);
    setSearch('');
    setGroupFilter('all');
    setSelectedKey('');
    setCardPriority(readBarrierCardPriority());
    setCountOptions(null);
    setShowTaskSettings(false);
    setAddError('');
    setAddedTaskName('');
    browseScroll.current = null;
  }, [addOpen]);

  useEffect(() => {
    if (presetModal === 'save') {
      setPresetName('');
    }
  }, [presetModal]);

  const query = search.trim().toLowerCase();
  const searchAllGroups = isPhone && query !== '';
  const visibleGroup = searchAllGroups ? 'all' : groupFilter;
  const groupedTasks = useMemo(() => {
    const recent = isPhone && visibleGroup === 'all' && !query
      ? recentKeys.flatMap((key) => tasks.find((task) => task.key === key) ?? [])
      : [];
    const recentTasks = new Set(recent.map((task) => task.key));
    const buckets: Record<TaskGroupKey, TaskCatalogEntry[]> = {
      routine: [],
      battle: [],
      activity: [],
      other: [],
    };
    for (const task of tasks) {
      if (recentTasks.has(task.key)) continue;
      const group = classifyTaskGroup(task);
      if (visibleGroup !== 'all' && group !== visibleGroup) continue;
      if (query && ![task.name, task.key, task.start_hint, task.scene, ...(task.card_types ?? [])]
        .some((label) => label.toLowerCase().includes(query))) continue;
      buckets[group].push(task);
    }
    const sections = TASK_GROUP_ORDER.map((groupKey) => ({
      groupKey,
      label: TASK_GROUP_LABELS[groupKey],
      items: buckets[groupKey].sort((a, b) => Number(b.enabled_by_default) - Number(a.enabled_by_default)),
    })).filter((section) => section.items.length > 0);
    return recent.length ? [{ groupKey: 'recent', label: '最近添加', items: recent }, ...sections] : sections;
  }, [tasks, query, visibleGroup, recentKeys, isPhone]);

  const visibleTasks = groupedTasks.flatMap((section) => section.items);
  const selectedTask = visibleTasks.find((task) => task.key === selectedKey)
    ?? (!addedTaskName && visibleTasks.length === 1 ? visibleTasks[0] : null);
  const selectedPlan = presets.find((preset) => preset.id === selectedTask?.plan_id);
  const needsCount = Boolean(selectedTask?.takes_times);
  const count = countOptions && countOptions.task === selectedTask?.key
    ? countOptions
    : { task: selectedTask?.key ?? '', value: 1, byConfig: false, invalid: false };
  const planRounds = needsCount && !count.byConfig ? count.value : selectedPlan?.rounds ?? 1;
  const validCount = !needsCount || count.byConfig || (!count.invalid && Number.isSafeInteger(count.value) && count.value >= 1);
  const configuringTask = isPhone && showTaskSettings && hasTaskSettings(selectedTask);
  const opensSettings = isPhone && !configuringTask && hasTaskSettings(selectedTask);

  useLayoutEffect(() => {
    if (isPhone && pickerContent.current) pickerContent.current.scrollTop = 0;
  }, [groupFilter, isPhone, search]);

  useLayoutEffect(() => {
    if (!addOpen || !isPhone || !pickerContent.current) return;
    const priorScroll = browseScroll.current;
    if (priorScroll === null && !addedTaskName) return;
    if (configuringTask) {
      pickerContent.current.scrollTop = 0;
      pickerHeader.current?.querySelector('h2')?.focus({ preventScroll: true });
    } else {
      if (priorScroll !== null) pickerContent.current.scrollTop = priorScroll;
      const selectedButton = pickerContent.current.querySelector<HTMLButtonElement>('.task-pick-item[aria-pressed="true"]');
      (selectedButton ?? pickerHeader.current?.querySelector('h2'))?.focus({ preventScroll: true });
      browseScroll.current = null;
    }
  }, [addOpen, isPhone, configuringTask, addedTaskName]);

  const openTaskSettings = () => {
    browseScroll.current = pickerContent.current?.scrollTop ?? 0;
    setShowTaskSettings(true);
  };

  const pickTask = (task: TaskCatalogEntry) => {
    setAddError('');
    setAddedTaskName('');
    setSelectedKey(task.key);
    if (isPhone && hasTaskSettings(task)) openTaskSettings();
  };

  const submitSearch = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key !== 'Enter' || event.nativeEvent.isComposing || event.keyCode === 229 || !query) return;
    event.preventDefault();
    const [task] = visibleTasks;
    if (visibleTasks.length === 1 && hasTaskSettings(task)) {
      pickTask(task);
      return;
    }
    pickerContent.current?.querySelector<HTMLButtonElement>('.task-pick-item')?.focus();
  };

  const handleConfirmAdd = async (keepPicking = false) => {
    if (!selectedTask || !validCount || submitting) return;
    setAddError('');
    setSubmitting(true);
    try {
      const targetTimes = needsCount ? (count.byConfig ? null : count.value) : 1;
      const options = barrierCardOptions(selectedTask.card_types, cardPriority);
      if (keepPicking) {
        await onEnqueue(selectedTask.key, targetTimes, options, true);
        setAddedTaskName(selectedTask.name);
        setSelectedKey('');
        setShowTaskSettings(false);
        setCardPriority(readBarrierCardPriority());
        setCountOptions(null);
      } else {
        await onEnqueue(selectedTask.key, targetTimes, options);
        onAddOpenChange(false);
      }
    } catch (error) {
      setAddError(formatActionableError(error, '请检查任务队列后重试。'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleSavePresetSubmit = async () => {
    const trimmed = presetName.trim();
    if (!trimmed || savablePresetItems.length === 0) return;
    setSubmitting(true);
    try {
      await onSavePreset(trimmed, savablePresetItems, Math.max(1, Math.trunc(presetRounds || 1)));
      setPresetName('');
      onPresetModalChange(null);
    } finally {
      setSubmitting(false);
    }
  };

  const countFields = needsCount && (
    <div className="task-picker-count">
      <Switch label={selectedPlan ? '使用方案默认轮数' : '使用配置中的默认次数'} value={count.byConfig}
        isDisabled={submitting}
        onChange={(byConfig) => setCountOptions({ ...count, byConfig, invalid: false })} />
      {!count.byConfig && <NumberInput key={count.task} label={selectedPlan ? '循环轮数' : '执行次数'} min={1} isIntegerOnly
        hasNumberSteppers={!isPhone} size={isPhone ? 'lg' : undefined} width={isPhone ? '100%' : undefined}
        controlClassName={isPhone ? 'queue-phone-number-control' : undefined}
        value={count.value} isDisabled={submitting}
        onChange={(value) => setCountOptions((prev) => ({ ...(prev?.task === count.task ? prev : count), value }))}
        onEntryErrorChange={(error) => setCountOptions((prev) => ({ ...(prev?.task === count.task ? prev : count), invalid: error != null }))} />}
    </div>
  );
  const cardFields = <BarrierCardPriorityField isPhone={isPhone} types={selectedTask?.card_types} value={cardPriority}
    onChange={setCardPriority} disabled={submitting} />;
  const planHint = selectedPlan && (
    <small data-testid="plan-expansion-hint">
      {describePresetItems(selectedPlan, taskNames).join('、')}
      {planRounds > 1 && ` · 循环 ${planRounds} 轮`}
    </small>
  );
  const confirmAdd = (
    <Button label={submitting ? '加入中…' : opensSettings ? '设置任务' : addError ? '重试加入' : '加入队列'} variant="primary"
      isDisabled={submitting || !selectedTask || (!opensSettings && !validCount)}
      onClick={opensSettings ? openTaskSettings : () => void handleConfirmAdd()} />
  );
  const errorNotice = addError && (
    <Banner status="error" role="alert" title="无法确认入队" description={addError} />
  );
  const changeAddOpen = (open: boolean) => {
    if (!submitting) onAddOpenChange(open);
  };

  return (
    <>
      <Dialog
        isOpen={addOpen}
        onOpenChange={changeAddOpen}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : '640px'}
        maxHeight={isPhone ? undefined : '85vh'}
        purpose="form"
        className={isPhone ? 'queue-dialog-phone' : undefined}
        data-testid="add-task-dialog"
      >
        <Layout
          header={<DialogHeader
            ref={pickerHeader}
            title={configuringTask && selectedTask ? selectedTask.name : '添加任务'}
            startContent={configuringTask && (
              <IconButton
                label="返回任务列表"
                icon={<ArrowLeft size={20} />}
                variant="ghost"
                isDisabled={submitting}
                onClick={() => setShowTaskSettings(false)}
              />
            )}
            onOpenChange={changeAddOpen}
            hasDivider
          />}
          content={
            <LayoutContent
              ref={pickerContent}
              padding={isPhone ? 0 : undefined}
              className={isPhone && !configuringTask ? 'task-picker-phone-scroll' : undefined}
            >
              {configuringTask ? (
                <div className="task-picker-phone-form">
                  {selectedTask && !selectedTask.enabled_by_default && <div className="console-muted">{DISABLED_REASON}</div>}
                  {countFields}
                  {cardFields}
                  {planHint}
                </div>
              ) : <div className={isPhone ? 'task-picker-phone-browse' : 'dialog-stack dialog-stack-fill'}>
                <div className="task-picker-controls">
                  <TextInput
                    label="搜索任务"
                    placeholder="任务名 / 场景 / 卡种"
                    size={isPhone ? 'lg' : undefined}
                    enterKeyHint="search"
                    onKeyDown={isPhone ? submitSearch : undefined}
                    controlClassName={isPhone ? 'task-picker-phone-search' : undefined}
                    hasClear
                    isDisabled={submitting}
                    value={search}
                    onChange={(value) => {
                      setSearch(value);
                      setAddedTaskName('');
                      setAddError('');
                    }}
                  />
                  {searchAllGroups ? (
                    <span role="status" className="console-muted">全部分类 · {visibleTasks.length} 项任务</span>
                  ) : (
                    <SegmentedControl label="任务分组" value={groupFilter} size="sm" isDisabled={submitting}
                      onChange={(val) => {
                        setGroupFilter(val as 'all' | TaskGroupKey);
                        setAddedTaskName('');
                        setAddError('');
                      }}>
                      <SegmentedControlItem value="all" label="全部" />
                      <SegmentedControlItem value="routine" label="日常" />
                      <SegmentedControlItem value="battle" label="战斗" />
                      <SegmentedControlItem value="activity" label="活动" />
                      <SegmentedControlItem value="other" label="其他" />
                    </SegmentedControl>
                  )}
                </div>

                <div className="task-picker-groups" data-testid="task-picker-groups">
                  {groupedTasks.length === 0 ? (
                    <div className="console-muted">没有匹配的任务，请换个关键词试试。</div>
                  ) : (
                    groupedTasks.map((section) => (
                      <div key={section.groupKey} role="group" aria-label={section.label}
                        className={`task-group-section${section.groupKey === 'recent' ? ' is-recent' : ''}`}>
                        <div className="task-group-heading">{section.label}</div>
                        <div className="task-group-grid">
                          {section.items.map((task) => {
                            const active = selectedTask?.key === task.key;
                            return (
                              <button
                                key={task.key}
                                type="button"
                                aria-pressed={active}
                                disabled={submitting}
                                className={`task-pick-item${active ? ' is-active' : ''}${
                                  task.enabled_by_default ? '' : ' is-disabled-default'
                                }`}
                                onClick={() => pickTask(task)}
                              >
                                <div className="task-pick-top">
                                  <span className="task-pick-name">{task.name}</span>
                                  {!task.enabled_by_default && <Badge label="默认未启用" variant="warning" />}
                                  {active && <Check size={15} aria-hidden="true" />}
                                </div>
                                <span className="console-muted task-pick-hint">
                                  {section.groupKey === 'recent' ? task.scene : getTaskStartHint(task)}
                                </span>
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    ))
                  )}
                </div>

                {!isPhone && cardFields}
              </div>}
            </LayoutContent>
          }
          footer={(!isPhone || selectedTask || addError || addedTaskName) && (
            <LayoutFooter hasDivider>
              {isPhone ? (
                <div className="task-picker-phone-footer">
                  {errorNotice}
                  {addedTaskName && (
                    <div className="task-picker-added">
                      <div className="task-picker-selection" role="status">
                        <small>已加入队列</small>
                        <strong>{addedTaskName}</strong>
                      </div>
                      <Button label="查看队列" variant="primary" isDisabled={submitting} onClick={() => changeAddOpen(false)} />
                    </div>
                  )}
                  {!configuringTask && selectedTask && <div className="task-picker-selection" aria-live="polite">
                    <strong>{selectedTask.name}</strong>
                    {!opensSettings && !selectedTask.enabled_by_default && <small>{DISABLED_REASON}</small>}
                  </div>}
                  {selectedTask && (
                    <div className="task-picker-phone-actions">
                      {!opensSettings && (
                        <Button label="加入并继续" variant="secondary" isDisabled={submitting || !validCount}
                          onClick={() => void handleConfirmAdd(true)} />
                      )}
                      {confirmAdd}
                    </div>
                  )}
                </div>
              ) : <div className="task-picker-footer">
                {errorNotice}
                {countFields}
                <div className="task-picker-footer-row">
                  <div className="task-picker-selection" aria-live="polite">
                    {selectedTask ? <strong>{selectedTask.name}</strong> : <span className="console-muted">请选择要加入的任务</span>}
                    {selectedTask && !selectedTask.enabled_by_default && <small>{DISABLED_REASON}</small>}
                    {planHint}
                  </div>
                  <div className="task-picker-footer-actions">
                    <Button label="取消" variant="ghost" isDisabled={submitting} onClick={() => onAddOpenChange(false)} />
                    {confirmAdd}
                  </div>
                </div>
              </div>}
            </LayoutFooter>
          )}
        />
      </Dialog>

      {presetModal === 'apply' && (
        <ApplyPresetDialog presets={presets} taskNames={taskNames} isPhone={isPhone}
          onApplyPreset={onApplyPreset} onDeletePreset={onDeletePreset}
          onClose={() => onPresetModalChange(null)} />
      )}

      <Dialog
        isOpen={presetModal === 'save'}
        onOpenChange={(open) => !open && onPresetModalChange(null)}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : '440px'}
        purpose="form"
      >
        <Layout
          header={
            <DialogHeader
              title="存为方案"
              onOpenChange={(open) => !open && onPresetModalChange(null)}
              hasDivider
            />
          }
          content={
            <LayoutContent>
              <div className="dialog-stack">
                <TextInput
                  label="方案名称"
                  placeholder="例如：每日睡前套装"
                  value={presetName}
                  onChange={setPresetName}
                />
                <div className="console-muted">
                  将保存当前队列中的 {savablePresetItems.length} 个待运行/运行中任务。
                </div>
                <label className="console-col" htmlFor="plan-rounds">
                  <span>循环轮数（1 表示只跑一遍）</span>
                  <input
                    id="plan-rounds"
                    className="feedback-textarea"
                    type="number"
                    min={1}
                    value={presetRounds}
                    onChange={(event) => setPresetRounds(Number(event.target.value))}
                  />
                </label>
              </div>
            </LayoutContent>
          }
          footer={
            <LayoutFooter hasDivider>
              <div className="dialog-footer-actions">
                <Button label="取消" variant="ghost" onClick={() => onPresetModalChange(null)} />
                <Button
                  label={submitting ? '保存中…' : '保存方案'}
                  variant="primary"
                  isDisabled={submitting || !presetName.trim() || savablePresetItems.length === 0}
                  onClick={() => void handleSavePresetSubmit()}
                />
              </div>
            </LayoutFooter>
          }
        />
      </Dialog>
    </>
  );
}

type ApplyPresetDialogProps = Pick<QueueDialogsProps, 'presets' | 'isPhone' | 'onApplyPreset' | 'onDeletePreset'> & {
  taskNames: ReadonlyMap<string, string>;
  onClose: () => void;
};

function ApplyPresetDialog({ presets, isPhone, taskNames, onApplyPreset, onDeletePreset, onClose }: ApplyPresetDialogProps) {
  const [search, setSearch] = useState('');
  const [expandedId, setExpandedId] = useState('');
  const [applyingId, setApplyingId] = useState('');
  const [error, setError] = useState('');
  const term = isPhone ? search.trim().toLowerCase() : '';
  const visible = useMemo(() => {
    if (!term) return presets;
    const includesTerm = (label: string) => label.toLowerCase().includes(term);
    return presets.filter((preset) => (
      includesTerm(preset.name) || includesTerm(preset.description ?? '') ||
      preset.items.some((item) => [
        item.task, taskNames.get(item.task) ?? '', ...(cardTypesFromOptions(item.options) ?? []),
      ].some(includesTerm))
    ));
  }, [presets, taskNames, term]);

  const handleApply = async (id: string) => {
    if (applyingId) return;
    setApplyingId(id);
    setError('');
    try {
      await onApplyPreset(id);
      onClose();
    } catch (err) {
      setError(formatActionableError(err, '请检查当前队列后重试。'));
    } finally {
      setApplyingId('');
    }
  };
  const changeOpen = (open: boolean) => { if (!open && !applyingId) onClose(); };

  return (
    <Dialog isOpen onOpenChange={changeOpen} variant={isPhone ? 'fullscreen' : 'standard'}
      width={isPhone ? undefined : '520px'} purpose="info"
      className={isPhone ? 'queue-dialog-phone' : undefined} data-testid="apply-preset-dialog">
      <Layout
        header={<>
          <DialogHeader title="应用组合方案" onOpenChange={changeOpen} hasDivider />
          {isPhone && presets.length > 0 && (
            <div className="preset-phone-search">
              <TextInput label="搜索方案" isLabelHidden placeholder="方案名 / 任务名 / 卡种"
                size="lg" enterKeyHint="search" hasClear value={search} onChange={setSearch} />
              <span className="console-muted" role="status">
                {term ? `找到 ${visible.length} / ${presets.length} 个方案` : `${presets.length} 个方案`}
              </span>
            </div>
          )}
          {error && <div className="preset-apply-error">
            <Banner status="error" role="alert" title="方案应用未完成" description={error} />
          </div>}
        </>}
        content={<LayoutContent>
          {visible.length === 0 ? (
            <EmptyState isCompact title={presets.length ? '没有匹配的方案' : '还没有方案'}
              description={presets.length ? undefined : '先往队列加好几个任务，再从右上菜单选「存为方案」即可。'} />
          ) : (
            <div className="preset-list" data-testid="apply-preset-list">
              {visible.map((preset) => {
                const expanded = expandedId === preset.id;
                const deleteButton = (
                  <IconButton label={`删除方案 ${preset.name}`} icon={<Trash2 size={14} />}
                    variant="ghost" size="sm" isDisabled={Boolean(applyingId)}
                    onClick={() => void onDeletePreset(preset.id)} />
                );
                const details = (!isPhone || expanded) && (
                  <div className={isPhone ? 'preset-phone-details' : undefined}>
                    {preset.description && <div className="console-muted">{preset.description}</div>}
                    <ol className="plan-items" data-testid={`plan-items-${preset.id}`}>
                      {describePresetItems(preset, taskNames).map((label, index) => <li key={index}>{label}</li>)}
                    </ol>
                    {preset.rest && <div className="console-muted">每隔几轮随机休息几分钟</div>}
                    {isPhone && <div className="preset-phone-delete">{deleteButton}</div>}
                  </div>
                );
                return (
                  <div key={preset.id} className={isPhone ? 'preset-row is-phone' : 'preset-row'}>
                    {isPhone ? (
                      <button type="button" className="preset-phone-toggle"
                        aria-label={`查看方案 ${preset.name}`} aria-expanded={expanded}
                        onClick={() => setExpandedId(expanded ? '' : preset.id)}>
                        <span className="preset-phone-summary">
                          <strong>{preset.name}</strong>
                          <span className="console-muted">
                            {preset.items.length} 项任务{(preset.rounds ?? 1) > 1 && ` · 循环 ${preset.rounds} 轮`}
                          </span>
                        </span>
                        <ChevronDown size={16} aria-hidden="true" />
                      </button>
                    ) : (
                      <div>
                        <div className="queue-row-name">
                          {preset.name}{(preset.rounds ?? 1) > 1 &&
                            <span className="console-muted"> · 循环 {preset.rounds} 轮</span>}
                        </div>
                        {details}
                      </div>
                    )}
                    <div className="console-inline-gap">
                      <Button label={applyingId === preset.id ? '应用中…' : '应用'} variant="primary" size="sm"
                        aria-label={isPhone ? `应用 ${preset.name}` : undefined} isDisabled={Boolean(applyingId)}
                        onClick={() => void handleApply(preset.id)} />
                      {!isPhone && deleteButton}
                    </div>
                    {isPhone && details}
                  </div>
                );
              })}
            </div>
          )}
        </LayoutContent>}
      />
    </Dialog>
  );
}

export default QueueDialogs;
