import { useEffect, useMemo, useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Heading } from '@astryxdesign/core/Heading';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Token } from '@astryxdesign/core/Token';
import { ToggleButton } from '@astryxdesign/core/ToggleButton';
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
  const footerIdleHint = '可连续添加任务。带参数的任务会先打开设置。';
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
      maxHeight={isPhone ? undefined : '86dvh'}
      purpose="info"
      data-testid={destination === 'plan' ? 'plan-task-picker-modal' : 'all-tasks-modal'}
    >
      <Layout
        header={
          <VStack>
            <DialogHeader title={dialogTitle} hasDivider={false} />
            <div className="yys-task-picker-toolbar">
              <TextInput
                label="搜索任务或方案"
                isLabelHidden
                placeholder="输入关键词，如 御魂、探索、寄养…"
                startIcon={<Search size={16} aria-hidden="true" />}
                value={search}
                hasClear
                onChange={setSearch}
              />

              {showCategoryChips && (
                <HStack gap={1.5} wrap="wrap" role="group" aria-label="任务分类">
                  <ToggleButton label="全部" size="sm" isPressed={effectiveGroup === 'all'}
                    onPressedChange={() => setGroup('all')} />
                  {visiblePresets.length > 0 && (
                    <ToggleButton label="任务方案" size="sm" isPressed={effectiveGroup === 'presets'}
                      onPressedChange={() => setGroup('presets')} />
                  )}
                  {availableGroups.map((key) => (
                    <ToggleButton key={key} label={TASK_GROUP_LABELS[key]} size="sm" isPressed={effectiveGroup === key}
                      onPressedChange={() => setGroup(key)} />
                  ))}
                </HStack>
              )}
            </div>
          </VStack>
        }
        content={
          <LayoutContent padding={4} label="可选任务与方案">
            <VStack gap={4}>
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
                    <VStack gap={1}>
                      <Heading level={4} color="secondary">任务方案</Heading>
                      <List edge="flush" hasDividers aria-label="可选任务方案">
                        {filteredPresets.map(({ preset, validCount }) => {
                          const rowKey = `preset:${preset.id}`;
                          const presetAddedCount = sessionPresetCounts[preset.id] ?? 0;
                          return (
                            <ListItem key={preset.id} align="center"
                              startContent={<Layers size={16} aria-hidden="true" />}
                              label={<HStack gap={1.5} align="center" wrap="wrap">
                                <Text weight="semibold">{preset.name}</Text>
                                {presetAddedCount > 0 && (
                                  <Token size="sm" color="green" label={`已添加 ${presetAddedCount} 次`} />
                                )}
                              </HStack>}
                              description={<Text type="supporting" maxLines={2} textWrap="balance">
                                {describePresetOption(preset, validCount, destination)}
                              </Text>}
                              endContent={
                                <Button
                                  label={`添加 ${preset.name}`}
                                  size="sm"
                                  variant="secondary"
                                  icon={<Plus size={16} />}
                                  isLoading={pendingKey === rowKey}
                                  isDisabled={actionDisabled}
                                  onClick={() => handlePresetAdd(preset, validCount)}
                                >
                                  添加
                                </Button>
                              }
                            />
                          );
                        })}
                      </List>
                    </VStack>
                  )}

                  {groupedTasks.map((section) => (
                    <VStack key={section.key} gap={1}>
                      <Heading level={4} color="secondary">{section.label}</Heading>
                      <List edge="flush" hasDividers aria-label={section.label}>
                        {section.items.map((task) => {
                          const rowKey = `task:${task.key}`;
                          const count = addedCounts.get(task.key) ?? 0;
                          const badgeLabel = destination === 'plan' ? `已选 ${count} 次` : `队列中 ${count}`;
                          return (
                            <ListItem key={task.key} align="center"
                              label={<HStack gap={1.5} align="center" wrap="wrap">
                                <Text weight="semibold">{task.name}</Text>
                                {count > 0 && <Token size="sm" color="green" label={badgeLabel} />}
                              </HStack>}
                              description={task.summary && <Text type="supporting" maxLines={2} textWrap="balance">{task.summary}</Text>}
                              endContent={
                                <Button
                                  label={`添加 ${task.name}`}
                                  size="sm"
                                  variant="secondary"
                                  icon={<Plus size={16} />}
                                  isLoading={pendingKey === rowKey}
                                  isDisabled={actionDisabled}
                                  onClick={() => handleTaskAdd(task)}
                                >
                                  添加
                                </Button>
                              }
                            />
                          );
                        })}
                      </List>
                    </VStack>
                  ))}
                </>
              )}
            </VStack>
          </LayoutContent>
        }
        footer={
          <LayoutFooter padding={4} hasDivider>
            <HStack justify="between" align="center" gap={2} wrap="wrap">
              <Text type="supporting" textWrap="pretty">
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
