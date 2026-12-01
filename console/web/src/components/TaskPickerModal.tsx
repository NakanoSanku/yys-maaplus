import { useEffect, useMemo, useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { HStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Token } from '@astryxdesign/core/Token';
import { Layers, Plus, Search } from 'lucide-react';
import type { QueuePreset, TaskCatalogEntry } from '../api/types';
import { hasTaskCustomization } from './TaskChallengeFields';
import { TASK_GROUP_LABELS, TASK_GROUP_ORDER, classifyTaskGroup, type TaskGroupKey } from '../utils/labels';

type FilterGroup = 'all' | 'presets' | TaskGroupKey;

export interface TaskPickerModalProps {
  destination: 'queue' | 'plan';
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  addedCounts: Map<string, number>;
  excludePresetId?: string;
  isPhone: boolean;
  busy?: boolean;
  onClose: () => void;
  onAddTask: (task: TaskCatalogEntry) => Promise<boolean | void> | boolean | void;
  onAddPreset: (preset: QueuePreset) => Promise<number | boolean | void> | number | boolean | void;
}

function isPromiseLike<T>(value: unknown): value is PromiseLike<T> {
  return typeof value === 'object' && value !== null && 'then' in value && typeof (value as PromiseLike<T>).then === 'function';
}

function describePresetOption(preset: QueuePreset, validCount: number, destination: 'queue' | 'plan'): string {
  if (destination === 'plan') {
    const parts = [`导入 ${validCount} 项步骤`];
    if (preset.description) parts.push(preset.description);
    return parts.join(' · ');
  }
  const rounds = preset.rounds ?? 1;
  const parts = [`${preset.items.length} 项任务`];
  if (rounds > 1) {
    parts.push(`循环 ${rounds} 轮`);
    if (preset.rest) parts.push('轮间休息');
  }
  if (preset.description) parts.push(preset.description);
  return parts.join(' · ');
}

export function TaskPickerModal({
  destination,
  tasks,
  presets,
  addedCounts,
  excludePresetId,
  isPhone,
  busy = false,
  onClose,
  onAddTask,
  onAddPreset,
}: TaskPickerModalProps) {
  const [search, setSearch] = useState('');
  const [group, setGroup] = useState<FilterGroup>('all');
  const [sessionAdded, setSessionAdded] = useState(0);
  const [sessionPresetCounts, setSessionPresetCounts] = useState<Record<string, number>>({});
  const [pendingKey, setPendingKey] = useState<string | null>(null);
  const mountedRef = useRef(true);
  const query = search.trim().toLowerCase();

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const selectableTasks = useMemo(
    () => tasks.filter((task) => !task.internal),
    [tasks],
  );

  const selectableTaskKeys = useMemo(
    () => new Set(selectableTasks.map((task) => task.key)),
    [selectableTasks],
  );

  const tasksByKey = useMemo(
    () => new Map(tasks.map((task) => [task.key, task])),
    [tasks],
  );

  const availableGroups = useMemo(() => {
    const present = new Set(selectableTasks.map((task) => classifyTaskGroup(task)));
    return TASK_GROUP_ORDER.filter((key) => present.has(key));
  }, [selectableTasks]);

  const visiblePresets = useMemo(
    () => presets
      .filter((preset) => preset.id !== excludePresetId)
      .map((preset) => ({
        preset,
        validCount: destination === 'plan'
          ? preset.items.filter((item) => selectableTaskKeys.has(item.task)).length
          : preset.items.length,
      }))
      .filter(({ validCount }) => validCount > 0),
    [presets, excludePresetId, destination, selectableTaskKeys],
  );

  const effectiveGroup: FilterGroup =
    group === 'presets' && visiblePresets.length === 0
      ? 'all'
      : group !== 'all' && group !== 'presets' && !availableGroups.includes(group)
        ? 'all'
        : group;

  const filteredPresets = useMemo(() => {
    if (!query && effectiveGroup !== 'all' && effectiveGroup !== 'presets') return [];
    if (!query) return visiblePresets;
    return visiblePresets.filter(({ preset }) => {
      const itemNames = preset.items
        .map((item) => tasksByKey.get(item.task)?.name ?? item.task)
        .join(' ');
      return `${preset.name} ${preset.description ?? ''} ${itemNames}`.toLowerCase().includes(query);
    });
  }, [visiblePresets, effectiveGroup, query, tasksByKey]);

  const groupedTasks = useMemo(() => {
    if (!query && effectiveGroup === 'presets') return [];
    const buckets: Record<TaskGroupKey, TaskCatalogEntry[]> = {
      routine: [],
      battle: [],
      activity: [],
      other: [],
    };
    for (const task of selectableTasks) {
      const g = classifyTaskGroup(task);
      if (effectiveGroup !== 'all' && !query && g !== effectiveGroup) continue;
      if (query && !`${task.name} ${task.key} ${task.summary ?? ''}`.toLowerCase().includes(query)) continue;
      buckets[g].push(task);
    }
    return TASK_GROUP_ORDER
      .map((key) => ({ key, label: TASK_GROUP_LABELS[key], items: buckets[key] }))
      .filter((section) => section.items.length > 0);
  }, [selectableTasks, effectiveGroup, query]);

  const showCategoryChips = !query && (availableGroups.length + (visiblePresets.length > 0 ? 1 : 0)) > 1;
  const actionDisabled = busy || pendingKey !== null;

  const handleTaskAdd = (task: TaskCatalogEntry) => {
    if (actionDisabled) return;
    if (hasTaskCustomization(task)) {
      onClose();
      void onAddTask(task);
      return;
    }
    const rowKey = `task:${task.key}`;
    const result = onAddTask(task);
    if (isPromiseLike<boolean | void>(result)) {
      setPendingKey(rowKey);
      void Promise.resolve(result).then((outcome) => {
        if (!mountedRef.current) return;
        setPendingKey(null);
        if (outcome !== false) setSessionAdded((count) => count + 1);
      }, () => {
        if (!mountedRef.current) return;
        setPendingKey(null);
      });
    } else if (result !== false) {
      setSessionAdded((count) => count + 1);
    }
  };

  const handlePresetAdd = (preset: QueuePreset, fallbackCount: number) => {
    if (actionDisabled) return;
    const rowKey = `preset:${preset.id}`;
    const applyOutcome = (outcome: number | boolean | void) => {
      if (outcome === false || outcome === 0) return;
      const added = typeof outcome === 'number' ? outcome : fallbackCount;
      if (added > 0) setSessionAdded((count) => count + added);
      setSessionPresetCounts((current) => ({ ...current, [preset.id]: (current[preset.id] ?? 0) + 1 }));
    };
    const result = onAddPreset(preset);
    if (isPromiseLike<number | boolean | void>(result)) {
      setPendingKey(rowKey);
      void Promise.resolve(result).then((outcome) => {
        if (!mountedRef.current) return;
        setPendingKey(null);
        applyOutcome(outcome);
      }, () => {
        if (!mountedRef.current) return;
        setPendingKey(null);
      });
    } else {
      applyOutcome(result);
    }
  };

  const dialogTitle = destination === 'plan' ? '添加任务到方案' : '添加任务到队列';
  const dialogSubtitle = destination === 'plan'
    ? '可连续添加任务或导入其他方案步骤，带参数的任务会自动进入参数设置'
    : '可连续添加任务或方案，带参数的任务会自动进入参数设置';
  const footerIdleHint = destination === 'plan'
    ? '可重复添加同一任务并分别设置参数'
    : '可连续添加多项任务，带参数的任务将进入参数设置';
  const emptyTitle = visiblePresets.length > 0 ? '没有找到匹配的任务或方案' : '没有找到匹配的任务';
  const hasResults = filteredPresets.length > 0 || groupedTasks.length > 0;

  return (
    <Dialog
      isOpen
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      variant={isPhone ? 'fullscreen' : 'standard'}
      width={isPhone ? undefined : '620px'}
      maxHeight={isPhone ? undefined : '84vh'}
      purpose="info"
      data-testid={destination === 'plan' ? 'plan-task-picker-modal' : 'all-tasks-modal'}
    >
      <Layout
        header={
          <div className="yys-task-picker-header">
            <DialogHeader
              title={dialogTitle}
              subtitle={dialogSubtitle}
              onOpenChange={(open) => {
                if (!open) onClose();
              }}
              hasDivider
            />
            <div className="yys-task-picker-toolbar">
              <TextInput
                label="搜索任务或方案"
                isLabelHidden
                placeholder="输入关键词，如 御魂、探索、寄养…"
                startIcon={<Search size={15} aria-hidden="true" />}
                value={search}
                hasClear
                onChange={setSearch}
              />

              {showCategoryChips && (
                <div className="yys-chip-row" role="group" aria-label="任务分类">
                  <button
                    type="button"
                    className={`yys-chip${effectiveGroup === 'all' ? ' is-active' : ''}`}
                    aria-pressed={effectiveGroup === 'all'}
                    onClick={() => setGroup('all')}
                  >
                    全部
                  </button>
                  {visiblePresets.length > 0 && (
                    <button
                      type="button"
                      className={`yys-chip${effectiveGroup === 'presets' ? ' is-active' : ''}`}
                      aria-pressed={effectiveGroup === 'presets'}
                      onClick={() => setGroup('presets')}
                    >
                      任务方案
                    </button>
                  )}
                  {availableGroups.map((key) => (
                    <button
                      key={key}
                      type="button"
                      className={`yys-chip${effectiveGroup === key ? ' is-active' : ''}`}
                      aria-pressed={effectiveGroup === key}
                      onClick={() => setGroup(key)}
                    >
                      {TASK_GROUP_LABELS[key]}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        }
        content={
          <LayoutContent>
            <div className="yys-dialog-stack">
              {!hasResults ? (
                <EmptyState
                  title={emptyTitle}
                  description="换个关键词试试，或切换到「全部」分类浏览。"
                  icon={<Search size={20} aria-hidden="true" />}
                  isCompact
                />
              ) : (
                <>
                  {filteredPresets.length > 0 && (
                    <div className="yys-all-group">
                      <div className="yys-all-group-title">任务方案</div>
                      <div className="yys-all-list">
                        {filteredPresets.map(({ preset, validCount }) => {
                          const rowKey = `preset:${preset.id}`;
                          const presetAddedCount = sessionPresetCounts[preset.id] ?? 0;
                          return (
                            <div key={preset.id} className="yys-all-row">
                              <div className="yys-all-row-main">
                                <Layers size={16} aria-hidden="true" />
                                <span className="yys-all-row-text">
                                  <HStack gap={1.5} align="center" wrap="wrap">
                                    <strong>{preset.name}</strong>
                                    {presetAddedCount > 0 && (
                                      <Token size="sm" color="green" label={`已添 ${presetAddedCount} 次`} />
                                    )}
                                  </HStack>
                                  <small className="yys-muted">
                                    {describePresetOption(preset, validCount, destination)}
                                  </small>
                                </span>
                              </div>
                              <div className="yys-all-row-actions">
                                <Button
                                  label={`添加 ${preset.name}`}
                                  size="sm"
                                  variant="secondary"
                                  icon={<Plus size={13} />}
                                  isLoading={pendingKey === rowKey}
                                  isDisabled={actionDisabled}
                                  onClick={() => handlePresetAdd(preset, validCount)}
                                >
                                  添加
                                </Button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {groupedTasks.map((section) => (
                    <div key={section.key} className="yys-all-group">
                      <div className="yys-all-group-title">{section.label}</div>
                      <div className="yys-all-list">
                        {section.items.map((task) => {
                          const rowKey = `task:${task.key}`;
                          const count = addedCounts.get(task.key) ?? 0;
                          const badgeLabel = destination === 'plan' ? `已选 ${count} 次` : `队列中 ${count}`;
                          return (
                            <div key={task.key} className="yys-all-row">
                              <div className="yys-all-row-main">
                                <span className="yys-all-row-text">
                                  <HStack gap={1.5} align="center" wrap="wrap">
                                    <strong>{task.name}</strong>
                                    {count > 0 && (
                                      <Token size="sm" color="green" label={badgeLabel} />
                                    )}
                                  </HStack>
                                  {task.summary && <small className="yys-muted">{task.summary}</small>}
                                </span>
                              </div>
                              <div className="yys-all-row-actions">
                                <Button
                                  label={`添加 ${task.name}`}
                                  size="sm"
                                  variant="secondary"
                                  icon={<Plus size={13} />}
                                  isLoading={pendingKey === rowKey}
                                  isDisabled={actionDisabled}
                                  onClick={() => handleTaskAdd(task)}
                                >
                                  添加
                                </Button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </>
              )}
            </div>
          </LayoutContent>
        }
        footer={
          <LayoutFooter hasDivider>
            <HStack justify="between" align="center" gap={2} wrap="wrap">
              <Text type="supporting">
                {sessionAdded > 0 ? `本次已添加 ${sessionAdded} 项任务` : footerIdleHint}
              </Text>
              <Button
                label={sessionAdded > 0 ? '完成' : '关闭'}
                variant={sessionAdded > 0 ? 'primary' : 'secondary'}
                size="sm"
                onClick={onClose}
              />
            </HStack>
          </LayoutFooter>
        }
      />
    </Dialog>
  );
}
