import { useEffect, useId, useMemo, useRef, useState, type DragEvent, type KeyboardEvent } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Heading } from '@astryxdesign/core/Heading';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader, LayoutPanel } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Section } from '@astryxdesign/core/Section';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextArea } from '@astryxdesign/core/TextArea';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Token } from '@astryxdesign/core/Token';
import { Tooltip } from '@astryxdesign/core/Tooltip';
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  BookmarkPlus,
  CalendarClock,
  ChevronRight,
  Coffee,
  Copy,
  GripVertical,
  Layers,
  ListChecks,
  ListOrdered,
  Pencil,
  Plus,
  Repeat,
  Search,
  Trash2,
} from 'lucide-react';
import type {
  Device,
  PresetItemSpec,
  QueueItem,
  QueuePreset,
  SavePresetRequest,
  ScheduleRule,
  TaskCatalogEntry,
} from '../api/types';
import { cardTypesFromOptions } from '../components/BarrierCardPriorityField';
import { TaskPickerModal } from '../components/TaskPickerModal';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { describeChallengeOptions, hasTaskCustomization, usesTaskTimes } from '../components/TaskChallengeFields';
import { TaskCustomizeModal } from '../components/TaskCustomizeModal';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { formatActionableError, taskProgressUnit } from '../utils/labels';
import { formatScheduleRuleName, presetItemsFromQueue, type PlanQueueSource } from '../utils/queuePlans';

interface TaskPlansViewProps {
  device: Device | null;
  queue: QueueItem[];
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  rules: ScheduleRule[];
  queueSource?: PlanQueueSource;
  isPhone: boolean;
  deviceBusy: boolean;
  onSave: (draft: SavePresetRequest) => Promise<QueuePreset | void>;
  onDelete: (presetId: string) => Promise<void>;
  onApply: (deviceId: string, presetId: string) => Promise<boolean | void>;
  onEditSchedule?: (ruleId: string) => void;
  onQueueSourceConsumed?: () => void;
  onNotify: (message: string, isError?: boolean) => void;
}

interface PlanDraft extends SavePresetRequest {
  sourceName?: string;
  isCopy?: boolean;
}

interface DraftStep {
  id: number;
  item: PresetItemSpec;
}

function cloneItems(items: PresetItemSpec[]): PresetItemSpec[] {
  return items.map((item) => ({
    task: item.task,
    times: item.times ?? null,
    options: item.options ? (JSON.parse(JSON.stringify(item.options)) as Record<string, unknown>) : {},
  }));
}

function draftFromQueue(source: PlanQueueSource): PlanDraft {
  return { name: '', items: cloneItems(source.items), sourceName: source.deviceName };
}

function draftFromPresetCopy(preset: QueuePreset): PlanDraft {
  return {
    name: `${preset.name} 副本`,
    description: preset.description ?? '',
    rounds: preset.rounds ?? 1,
    rest: Boolean(preset.rest),
    items: cloneItems(preset.items),
    isCopy: true,
  };
}

function describePlanSummary(preset: QueuePreset): string {
  const rounds = preset.rounds ?? 1;
  const parts = [`${preset.items.length} 项任务`, rounds > 1 ? `${rounds} 轮` : '1 轮'];
  if (rounds > 1 && preset.rest) parts.push('轮间休息');
  return parts.join(' · ');
}

function describeStepDetails(item: PresetItemSpec, task?: TaskCatalogEntry): string[] {
  const details = describeChallengeOptions(task, item.options);
  const cards = cardTypesFromOptions(item.options);
  if (cards?.length) details.push(cards.join(' → '));
  if (usesTaskTimes(task, item.options)) {
    details.unshift(item.times != null ? `${item.times} ${taskProgressUnit(item.task)}` : '按设备配置');
  }
  return details;
}

function stepSecondaryText(item: PresetItemSpec, task?: TaskCatalogEntry): string | undefined {
  const details = describeStepDetails(item, task);
  if (details.length > 0) return details.join(' · ');
  if (!task) return '任务已不可用（运行时将跳过）';
  if (hasTaskCustomization(task)) return '按设备默认配置';
  return undefined;
}

function reorderSteps(steps: DraftStep[], dragId: number, targetId: number, after: boolean): DraftStep[] | null {
  if (dragId === targetId) return null;
  const dragged = steps.find((step) => step.id === dragId);
  if (!dragged || !steps.some((step) => step.id === targetId)) return null;
  const rest = steps.filter((step) => step.id !== dragId);
  const index = rest.findIndex((step) => step.id === targetId) + (after ? 1 : 0);
  const next = [...rest.slice(0, index), dragged, ...rest.slice(index)];
  return next.every((step, i) => step.id === steps[i].id) ? null : next;
}

function normalizeComparableItem(item: PresetItemSpec) {
  return {
    task: item.task,
    times: item.times ?? null,
    options: item.options ?? {},
  };
}

function isDraftModified(
  draft: PlanDraft,
  current: { name: string; description: string; rounds: number; rest: boolean; items: PresetItemSpec[] },
): boolean {
  if (draft.sourceName || draft.isCopy) return true;
  if (current.name.trim() !== draft.name.trim()) return true;
  if (current.description.trim() !== (draft.description ?? '').trim()) return true;
  if (current.rounds !== (draft.rounds ?? 1)) return true;
  const initialRest = (draft.rounds ?? 1) > 1 && Boolean(draft.rest);
  const currentRest = current.rounds > 1 && current.rest;
  if (currentRest !== initialRest) return true;
  return JSON.stringify(current.items.map(normalizeComparableItem))
    !== JSON.stringify(draft.items.map(normalizeComparableItem));
}

function PlanEditorPane({
  draft,
  deviceId,
  tasks,
  presets,
  isPhone,
  isDesktop,
  onDirtyChange,
  onSave,
  onRequestClose,
}: {
  draft: PlanDraft;
  deviceId: string;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  isPhone: boolean;
  isDesktop: boolean;
  onDirtyChange: (dirty: boolean) => void;
  onSave: (payload: SavePresetRequest) => Promise<void>;
  onRequestClose: () => void;
}) {
  const formId = useId();
  const [name, setName] = useState(draft.name);
  const [description, setDescription] = useState(draft.description ?? '');
  const [rounds, setRounds] = useState(draft.rounds ?? 1);
  const [rest, setRest] = useState(Boolean(draft.rest));
  const [steps, setSteps] = useState<DraftStep[]>(() => draft.items.map((item, id) => ({ id, item })));
  const nextStepId = useRef(draft.items.length);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [editing, setEditing] = useState<{ task: TaskCatalogEntry; step?: DraftStep }>();
  const [dragId, setDragId] = useState<number | null>(null);
  const [dropTarget, setDropTarget] = useState<{ id: number; after: boolean } | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const tasksByKey = useMemo(() => new Map(tasks.map((task) => [task.key, task])), [tasks]);
  const hasSelectableTasks = useMemo(() => tasks.some((task) => !task.internal), [tasks]);
  const addedCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const step of steps) {
      counts.set(step.item.task, (counts.get(step.item.task) ?? 0) + 1);
    }
    return counts;
  }, [steps]);

  const descriptionLength = Array.from(description.trim()).length;
  const descriptionTooLong = descriptionLength > 300;
  const validRounds = Number.isSafeInteger(rounds) && rounds >= 1;
  const canSave = Boolean(name.trim()) && !descriptionTooLong && steps.length > 0 && validRounds;

  const dirty = useMemo(
    () => isDraftModified(draft, { name, description, rounds, rest, items: steps.map((step) => step.item) }),
    [draft, name, description, rounds, rest, steps],
  );

  useEffect(() => {
    onDirtyChange(dirty);
  }, [dirty, onDirtyChange]);

  const appendStep = (item: PresetItemSpec) => {
    const step = { id: nextStepId.current++, item };
    setSteps((current) => [...current, step]);
  };

  const appendPresetSteps = (preset: QueuePreset): number => {
    const validKeys = new Set(tasks.filter((task) => !task.internal).map((task) => task.key));
    const imported = cloneItems(preset.items.filter((item) => validKeys.has(item.task)));
    if (imported.length === 0) return 0;
    setSteps((current) => [
      ...current,
      ...imported.map((item) => ({ id: nextStepId.current++, item })),
    ]);
    return imported.length;
  };

  const removeStep = (id: number) => {
    setSteps((current) => current.filter((step) => step.id !== id));
  };

  const moveStep = (id: number, direction: -1 | 1) => {
    setSteps((current) => {
      const index = current.findIndex((step) => step.id === id);
      const destination = index + direction;
      if (index < 0 || destination < 0 || destination >= current.length) return current;
      const next = [...current];
      [next[index], next[destination]] = [next[destination], next[index]];
      return next;
    });
  };

  const moveStepToTop = (id: number) => {
    setSteps((current) => {
      const index = current.findIndex((step) => step.id === id);
      if (index <= 0) return current;
      const next = [...current];
      const [moved] = next.splice(index, 1);
      next.unshift(moved);
      return next;
    });
  };

  const endDrag = () => {
    setDragId(null);
    setDropTarget(null);
  };

  const handleDragOver = (event: DragEvent<HTMLLIElement>, targetId: number) => {
    if (dragId === null || dragId === targetId) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
    const rect = event.currentTarget.getBoundingClientRect();
    const after = event.clientY > rect.top + rect.height / 2;
    setDropTarget((cur) => (cur?.id === targetId && cur.after === after ? cur : { id: targetId, after }));
  };

  const handleDrop = (event: DragEvent<HTMLLIElement>, targetId: number) => {
    event.preventDefault();
    const raw = dragId ?? Number(event.dataTransfer.getData('text/plain'));
    const after = dropTarget?.id === targetId ? dropTarget.after : false;
    endDrag();
    if (!Number.isFinite(raw)) return;
    setSteps((current) => reorderSteps(current, raw, targetId, after) ?? current);
  };

  const handleHandleKey = (event: KeyboardEvent<HTMLButtonElement>, id: number) => {
    if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
    event.preventDefault();
    moveStep(id, event.key === 'ArrowUp' ? -1 : 1);
  };

  const save = async () => {
    if (saving || !canSave || editing) return;
    setSaving(true);
    setError('');
    try {
      await onSave({
        ...(draft.id ? { id: draft.id } : {}),
        name: name.trim(),
        description: description.trim(),
        rounds,
        rest: rounds > 1 && rest,
        items: steps.map((step) => step.item),
      });
    } catch (err) {
      setError(formatActionableError(err, '保存方案失败'));
    } finally {
      setSaving(false);
    }
  };

  const editorTitle = draft.id
    ? '编辑方案'
    : draft.sourceName
      ? '从队列创建方案'
      : draft.isCopy
        ? '复制为新方案'
        : '新建方案';
  const canReorder = !isPhone && steps.length > 1 && !saving;

  const footerHint = !name.trim()
    ? '请填写方案名称'
    : steps.length === 0
      ? '请至少添加 1 项任务'
      : descriptionTooLong
        ? '方案说明超出 300 个字符'
        : `${steps.length} 项任务 · ${rounds > 1 ? `循环 ${rounds} 轮${rest ? ' · 轮间随机休息' : ''}` : '单轮执行'}`;

  return (
    <>
      <form
        id={formId}
        className="yys-plan-editor-form"
        onSubmit={(event) => {
          event.preventDefault();
          void save();
        }}
      >
        <Layout
          height={isDesktop ? 'fill' : 'auto'}
          defaultHasDividers
          header={
            <LayoutHeader padding={4}>
              <HStack justify="between" align="center" gap={3} wrap="wrap">
                <VStack gap={0.5}>
                  <Heading level={2}>{editorTitle}</Heading>
                  {draft.sourceName && (
                    <Text type="supporting">已从「{draft.sourceName}」带入 {draft.items.length} 项任务</Text>
                  )}
                </VStack>
                {!isDesktop && (
                  <Button
                    label="返回"
                    variant="ghost"
                    size="sm"
                    icon={<ArrowLeft size={15} />}
                    isDisabled={saving}
                    onClick={onRequestClose}
                  />
                )}
              </HStack>
            </LayoutHeader>
          }
          content={
            <LayoutContent padding={0} isScrollable={isDesktop} label="方案编辑区">
              <VStack>
                {error && (
                  <Section variant="transparent" padding={4} paddingBlockEnd={0}>
                    <Banner status="error" title="无法保存方案" description={error} role="alert" />
                  </Section>
                )}

                <Section variant="transparent" padding={4} dividers={['bottom']} aria-label="方案设置">
                  <VStack gap={3}>
                    <Heading level={3}>方案设置</Heading>
                    <FormLayout direction="vertical">
                      <div className="yys-plan-meta-grid">
                        <TextInput
                          label="方案名称"
                          placeholder="例如：一键日常、绘卷 5 轮"
                          value={name}
                          onChange={setName}
                          width="100%"
                          isDisabled={saving}
                        />
                        <NumberInput
                          label="循环轮数"
                          value={rounds}
                          onChange={setRounds}
                          min={1}
                          width="100%"
                          isIntegerOnly
                          isDisabled={saving}
                        />
                      </div>

                      <TextArea
                        label="方案说明（选填）"
                        placeholder="备注适用场景或注意事项"
                        value={description}
                        onChange={setDescription}
                        rows={2}
                        width="100%"
                        isDisabled={saving}
                        description={descriptionLength > 240 && !descriptionTooLong ? `${descriptionLength} / 300` : undefined}
                        status={descriptionTooLong ? { type: 'error', message: '方案说明最多 300 个字符' } : undefined}
                      />

                      <div className="yys-plan-rest-row">
                        <CheckboxInput
                          label="多轮之间随机休息"
                          description={
                            rounds > 1
                              ? `共执行 ${rounds} 轮，轮次间隔插入随机停顿，降低连续挂机风险`
                              : '循环轮数设为 2 轮及以上时生效'
                          }
                          value={rounds > 1 && rest}
                          onChange={setRest}
                          isDisabled={saving || rounds <= 1}
                          disabledMessage="循环轮数不少于 2 轮时可开启"
                        />
                      </div>
                    </FormLayout>
                  </VStack>
                </Section>

                <Section variant="transparent" padding={4} aria-labelledby="plan-steps-title">
                  <VStack gap={3}>
                    <HStack justify="between" align="center" gap={2} wrap="wrap">
                      <HStack gap={2} align="center" wrap="wrap">
                        <Heading level={3} id="plan-steps-title">每轮任务</Heading>
                        <Text type="supporting">
                          {steps.length > 0
                            ? `共 ${steps.length} 项${canReorder ? ' · 拖动或方向键调序' : ''}`
                            : '至少添加 1 项'}
                        </Text>
                      </HStack>
                      {steps.length > 0 && (
                        <Button
                          label="添加任务"
                          variant="secondary"
                          size="sm"
                          icon={<Plus size={14} />}
                          isDisabled={saving || !hasSelectableTasks}
                          onClick={() => setPickerOpen(true)}
                        />
                      )}
                    </HStack>

                    {steps.length === 0 ? (
                      <Card variant="muted" padding={4}>
                        <EmptyState
                          title="还没有添加任务"
                          description="从任务库选择按顺序执行的任务，可重复添加并分别配置参数。"
                          icon={<ListChecks size={20} aria-hidden="true" />}
                          isCompact
                          actions={
                            <Button
                              label="添加任务"
                              variant="primary"
                              size="sm"
                              icon={<Plus size={14} />}
                              isDisabled={saving || !hasSelectableTasks}
                              onClick={() => setPickerOpen(true)}
                            />
                          }
                        />
                      </Card>
                    ) : (
                      <List
                        edge="flush"
                        hasDividers
                        data-testid="plan-editor-steps"
                        aria-label="每轮任务"
                      >
                        {steps.map((step, index) => {
                          const task = tasksByKey.get(step.item.task);
                          const label = task?.name ?? step.item.task;
                          const secondary = stepSecondaryText(step.item, task);
                          const dropClass = dropTarget?.id === step.id && dragId !== step.id
                            ? (dropTarget.after ? ' is-drop-after' : ' is-drop-before')
                            : '';

                          return (
                            <ListItem
                              key={step.id}
                              className={`yys-plan-step-row${dragId === step.id ? ' is-dragging' : ''}${dropClass}`}
                              data-testid={`plan-step-${step.id}`}
                              draggable={canReorder}
                              onDragStart={(event) => {
                                if (!canReorder) return;
                                event.dataTransfer.effectAllowed = 'move';
                                event.dataTransfer.setData('text/plain', String(step.id));
                                setDragId(step.id);
                              }}
                              onDragOver={(event) => handleDragOver(event, step.id)}
                              onDragLeave={() => setDropTarget((cur) => (cur?.id === step.id ? null : cur))}
                              onDrop={(event) => handleDrop(event, step.id)}
                              onDragEnd={endDrag}
                              startContent={
                                <HStack gap={1} align="center">
                                  {!isPhone && (
                                    canReorder ? (
                                      <button
                                        type="button"
                                        className="yys-drag-handle"
                                        aria-label={`拖动调整 ${label} 的顺序，或按上下方向键移动`}
                                        title="拖动调整顺序，或按上下方向键移动"
                                        onKeyDown={(event) => handleHandleKey(event, step.id)}
                                      >
                                        <GripVertical size={14} aria-hidden="true" />
                                      </button>
                                    ) : (
                                      <span className="yys-drag-handle is-disabled" aria-hidden="true">
                                        <GripVertical size={14} />
                                      </span>
                                    )
                                  )}
                                  <span className="yys-plan-step-index" aria-hidden="true">{index + 1}.</span>
                                </HStack>
                              }
                              label={label}
                              description={secondary}
                              endContent={
                                <HStack gap={0.5} align="center">
                                  {task && hasTaskCustomization(task) && (
                                    <IconButton
                                      label={`编辑 ${label}`}
                                      tooltip="编辑任务参数"
                                      icon={<Pencil size={15} />}
                                      size="sm"
                                      variant="ghost"
                                      className={isPhone ? 'touch-target-btn' : undefined}
                                      isDisabled={saving}
                                      onClick={() => setEditing({ task, step })}
                                    />
                                  )}
                                  {isPhone ? (
                                    <MoreMenu
                                      label={`步骤操作 ${label}`}
                                      size="sm"
                                      variant="ghost"
                                      className="touch-target-btn"
                                      presentation="bottom-sheet"
                                      isDisabled={saving}
                                      items={[
                                        {
                                          label: '上移',
                                          icon: <ArrowUp size={15} />,
                                          isDisabled: index === 0,
                                          onClick: () => moveStep(step.id, -1),
                                        },
                                        {
                                          label: '下移',
                                          icon: <ArrowDown size={15} />,
                                          isDisabled: index === steps.length - 1,
                                          onClick: () => moveStep(step.id, 1),
                                        },
                                        {
                                          label: '移至首位',
                                          isDisabled: index === 0,
                                          onClick: () => moveStepToTop(step.id),
                                        },
                                        { type: 'divider' },
                                        {
                                          label: '移除任务',
                                          icon: <Trash2 size={15} />,
                                          variant: 'destructive',
                                          onClick: () => removeStep(step.id),
                                        },
                                      ]}
                                    />
                                  ) : (
                                    <IconButton
                                      label={`移除 ${label}`}
                                      tooltip="移除任务"
                                      icon={<Trash2 size={15} />}
                                      size="sm"
                                      variant="ghost"
                                      isDisabled={saving}
                                      onClick={() => removeStep(step.id)}
                                    />
                                  )}
                                </HStack>
                              }
                            />
                          );
                        })}
                      </List>
                    )}
                  </VStack>
                </Section>
              </VStack>
            </LayoutContent>
          }
          footer={
            <LayoutFooter padding={4} className={!isDesktop ? 'yys-plan-editor-footer' : undefined}>
              <HStack justify="between" align="center" gap={2} wrap="wrap">
                <Text type="supporting">{footerHint}</Text>
                <HStack gap={2} align="center" className="yys-plan-footer-actions">
                  <Button label="取消" variant="ghost" size="sm" isDisabled={saving} onClick={onRequestClose} />
                  <Button
                    label="保存方案"
                    type="submit"
                    variant="primary"
                    size="sm"
                    isLoading={saving}
                    isDisabled={!canSave}
                  />
                </HStack>
              </HStack>
            </LayoutFooter>
          }
        />
      </form>

      {pickerOpen && (
        <TaskPickerModal
          destination="plan"
          tasks={tasks}
          presets={presets}
          addedCounts={addedCounts}
          excludePresetId={draft.id}
          isPhone={isPhone}
          onClose={() => setPickerOpen(false)}
          onAddTask={(task) => {
            if (hasTaskCustomization(task)) {
              setEditing({ task });
              return;
            }
            appendStep({ task: task.key, times: 1, options: {} });
          }}
          onAddPreset={appendPresetSteps}
        />
      )}

      {editing && (
        <TaskCustomizeModal
          task={editing.task}
          deviceId={deviceId}
          isPhone={isPhone}
          destination="plan"
          initialItem={editing.step?.item}
          onClose={() => setEditing(undefined)}
          onSave={(times, options) => {
            const item: PresetItemSpec = { task: editing.task.key, times, options: options ?? {} };
            if (editing.step) {
              setSteps((current) => current.map((step) => (step.id === editing.step?.id ? { ...step, item } : step)));
            } else {
              appendStep(item);
            }
          }}
        />
      )}
    </>
  );
}

function PlanDetailPane({
  preset,
  device,
  deviceBusy,
  tasksByKey,
  references,
  isDesktop,
  onBack,
  onApply,
  onEdit,
  onDuplicate,
  onDelete,
  onEditSchedule,
}: {
  preset: QueuePreset;
  device: Device | null;
  deviceBusy: boolean;
  tasksByKey: Map<string, TaskCatalogEntry>;
  references: ScheduleRule[];
  isDesktop: boolean;
  onBack?: () => void;
  onApply: () => void;
  onEdit: () => void;
  onDuplicate: () => void;
  onDelete: () => void;
  onEditSchedule?: (ruleId: string) => void;
}) {
  const rounds = preset.rounds ?? 1;
  const refNames = references.map((rule) => formatScheduleRuleName(rule, preset.name)).join('、');

  return (
    <Layout
      height={isDesktop ? 'fill' : 'auto'}
      defaultHasDividers
      header={
        <LayoutHeader padding={4}>
          <VStack gap={3}>
            {!isDesktop && onBack && (
              <HStack justify="start">
                <Button label="返回方案列表" variant="ghost" size="sm" icon={<ArrowLeft size={15} />} onClick={onBack} />
              </HStack>
            )}

            <HStack justify="between" align="start" gap={3} wrap="wrap">
              <VStack gap={1} className="yys-plan-detail-title">
                <Heading level={2}>{preset.name}</Heading>
                {preset.description && <Text color="secondary">{preset.description}</Text>}
              </VStack>

              <HStack gap={1.5} align="center" wrap="wrap">
                <Button
                  label="加入队列"
                  variant="primary"
                  size="sm"
                  icon={<Plus size={14} />}
                  isDisabled={!device || deviceBusy}
                  tooltip={!device ? '请先连接模拟器' : `加入到「${device.name}」的队列`}
                  onClick={onApply}
                />
                <Button
                  label={`编辑方案 ${preset.name}`}
                  variant="secondary"
                  size="sm"
                  icon={<Pencil size={14} />}
                  onClick={onEdit}
                >
                  编辑
                </Button>
                <MoreMenu
                  label={`更多操作 ${preset.name}`}
                  size="sm"
                  variant="ghost"
                  alignment="end"
                  items={[
                    {
                      label: '复制方案',
                      icon: <Copy size={15} />,
                      onClick: onDuplicate,
                    },
                    { type: 'divider' },
                    {
                      label: '删除方案',
                      icon: <Trash2 size={15} />,
                      variant: 'destructive',
                      isDisabled: references.length > 0,
                      description: references.length > 0 ? `定时「${refNames}」正在引用` : undefined,
                      onClick: onDelete,
                    },
                  ]}
                />
              </HStack>
            </HStack>

            <HStack gap={1.5} wrap="wrap" align="center">
              <Token size="sm" icon={<ListOrdered size={12} />} label={`${preset.items.length} 项任务`} />
              <Token size="sm" icon={<Repeat size={12} />} label={rounds > 1 ? `循环 ${rounds} 轮` : '单轮执行'} />
              {rounds > 1 && preset.rest && (
                <Token size="sm" color="green" icon={<Coffee size={12} />} label="轮间随机休息" />
              )}
              {references.map((rule) => (
                <Token
                  key={rule.id}
                  size="sm"
                  color="blue"
                  icon={<CalendarClock size={12} />}
                  label={`定时 · ${formatScheduleRuleName(rule, preset.name)}`}
                  onClick={onEditSchedule ? () => onEditSchedule(rule.id) : undefined}
                />
              ))}
            </HStack>
          </VStack>
        </LayoutHeader>
      }
      content={
        <LayoutContent padding={4} isScrollable={isDesktop} label="方案步骤">
          <VStack gap={3}>
            <HStack justify="between" align="center" gap={2} wrap="wrap">
              <Heading level={3}>每轮执行步骤</Heading>
              <Text type="supporting">
                {rounds > 1 ? '按顺序依次入队，每轮完成后自动进入下一轮' : '按顺序依次加入模拟器队列'}
              </Text>
            </HStack>

            <List listStyle="decimal" edge="flush" hasDividers aria-label="方案步骤" data-testid="plan-detail-steps">
              {preset.items.map((item, index) => {
                const task = tasksByKey.get(item.task);
                const details = describeStepDetails(item, task);
                const secondary = details.length > 0
                  ? details.join(' · ')
                  : task && hasTaskCustomization(task)
                    ? '按设备默认配置'
                    : undefined;
                return (
                  <ListItem
                    key={`${item.task}-${index}`}
                    label={task?.name ?? item.task}
                    description={secondary}
                    endContent={
                      !task ? <Token size="sm" color="orange" label="任务已移除" /> : undefined
                    }
                  />
                );
              })}
            </List>
          </VStack>
        </LayoutContent>
      }
    />
  );
}

export default function TaskPlansView({
  device,
  queue,
  tasks,
  presets,
  rules,
  queueSource,
  isPhone,
  deviceBusy,
  onSave,
  onDelete,
  onApply,
  onEditSchedule,
  onQueueSourceConsumed,
  onNotify,
}: TaskPlansViewProps) {
  const { isDesktop } = useBreakpoint();
  const [selectedId, setSelectedId] = useState<string>(() => presets[0]?.id ?? '');
  const [mobileView, setMobileView] = useState<'list' | 'detail'>('list');
  const [search, setSearch] = useState('');
  const [draftState, setDraftState] = useState<{ nonce: number; draft: PlanDraft } | null>(() =>
    queueSource ? { nonce: 1, draft: draftFromQueue(queueSource) } : null,
  );
  const draftNonce = useRef(1);
  const lastConsumedSource = useRef<PlanQueueSource | undefined>(queueSource);
  const [editorDirty, setEditorDirty] = useState(false);
  const [pendingTransition, setPendingTransition] = useState<{ run: () => void } | null>(null);
  const [deleteCandidate, setDeleteCandidate] = useState<QueuePreset>();
  const [deleting, setDeleting] = useState(false);

  const tasksByKey = useMemo(() => new Map(tasks.map((task) => [task.key, task])), [tasks]);
  const queueItems = useMemo(() => presetItemsFromQueue(queue, tasks), [queue, tasks]);

  useEffect(() => {
    if (!queueSource) return;
    if (queueSource !== lastConsumedSource.current) {
      lastConsumedSource.current = queueSource;
      draftNonce.current += 1;
      setDraftState({ nonce: draftNonce.current, draft: draftFromQueue(queueSource) });
      setEditorDirty(false);
    }
    onQueueSourceConsumed?.();
  }, [queueSource, onQueueSourceConsumed]);

  const rulesByPresetId = useMemo(() => {
    const map = new Map<string, ScheduleRule[]>();
    for (const rule of rules) {
      if (rule.target_type !== 'preset') continue;
      const list = map.get(rule.target_key);
      if (list) list.push(rule);
      else map.set(rule.target_key, [rule]);
    }
    return map;
  }, [rules]);

  const activePreset = useMemo(
    () => presets.find((preset) => preset.id === selectedId) ?? presets[0] ?? null,
    [presets, selectedId],
  );

  const normalizedQuery = search.trim().toLowerCase();
  const filteredPresets = useMemo(() => {
    if (!normalizedQuery) return presets;
    return presets.filter((preset) => {
      const taskNames = preset.items.map((item) => tasksByKey.get(item.task)?.name ?? item.task).join(' ');
      return `${preset.name} ${preset.description ?? ''} ${taskNames}`.toLowerCase().includes(normalizedQuery);
    });
  }, [presets, normalizedQuery, tasksByKey]);

  const openDraft = (nextDraft: PlanDraft) => {
    draftNonce.current += 1;
    setEditorDirty(false);
    setDraftState({ nonce: draftNonce.current, draft: nextDraft });
  };

  const closeDraft = () => {
    setEditorDirty(false);
    setDraftState(null);
  };

  const runWithDirtyCheck = (action: () => void) => {
    if (draftState && editorDirty) {
      setPendingTransition({ run: action });
      return;
    }
    action();
  };

  const startNewPlan = () => runWithDirtyCheck(() => openDraft({ name: '', items: [] }));
  const startFromQueue = () => {
    if (!device || !queueItems.length) return;
    runWithDirtyCheck(() => openDraft(draftFromQueue({ deviceName: device.name, items: queueItems })));
  };
  const selectPreset = (presetId: string) => {
    runWithDirtyCheck(() => {
      closeDraft();
      setSelectedId(presetId);
      if (!isDesktop) setMobileView('detail');
    });
  };

  const handleSave = async (payload: SavePresetRequest) => {
    const saved = await onSave(payload);
    if (saved?.id) setSelectedId(saved.id);
    else if (payload.id) setSelectedId(payload.id);
    if (!isDesktop) setMobileView('detail');
    closeDraft();
  };

  const remove = async () => {
    if (!deleteCandidate || deleting) return;
    if ((rulesByPresetId.get(deleteCandidate.id)?.length ?? 0) > 0) {
      onNotify('请先修改或删除引用此方案的定时', true);
      return;
    }
    setDeleting(true);
    try {
      await onDelete(deleteCandidate.id);
      if (selectedId === deleteCandidate.id) {
        const remaining = presets.filter((preset) => preset.id !== deleteCandidate.id);
        setSelectedId(remaining[0]?.id ?? '');
        if (!isDesktop) setMobileView('list');
      }
      setDeleteCandidate(undefined);
    } catch (err) {
      onNotify(formatActionableError(err, '删除方案失败'), true);
    } finally {
      setDeleting(false);
    }
  };

  const queueButtonTooltip = !device
    ? '请先连接模拟器'
    : queueItems.length === 0
      ? `「${device.name}」当前队列暂无可保存的任务`
      : `复制「${device.name}」当前队列中的 ${queueItems.length} 项任务`;

  const renderPlanList = (compactFooter: boolean) => (
    <Layout
      height={isDesktop ? 'fill' : 'auto'}
      defaultHasDividers
      header={
        <LayoutHeader padding={3}>
          <VStack gap={2}>
            <HStack justify="between" align="center" gap={2}>
              <HStack gap={1.5} align="center">
                <Heading level={3} accessibilityLevel={1}>任务方案</Heading>
                <Badge label={presets.length} variant="neutral" />
              </HStack>
              <Button
                label="新建方案"
                variant={isDesktop ? 'secondary' : 'primary'}
                size="sm"
                icon={<Plus size={14} />}
                onClick={startNewPlan}
              />
            </HStack>

            {presets.length >= 4 && (
              <TextInput
                label="搜索方案"
                isLabelHidden
                size="sm"
                placeholder="搜索方案或任务…"
                startIcon={<Search size={14} aria-hidden="true" />}
                value={search}
                hasClear
                onChange={setSearch}
              />
            )}
          </VStack>
        </LayoutHeader>
      }
      content={
        <LayoutContent padding={2} isScrollable={isDesktop} label="方案列表">
          {filteredPresets.length === 0 ? (
            <EmptyState
              title="没有匹配的方案"
              description="换个关键词试试。"
              icon={<Search size={18} aria-hidden="true" />}
              isCompact
            />
          ) : (
            <List density="balanced" edge="padded" aria-label="已保存的任务方案" data-testid="task-plan-list">
              {filteredPresets.map((preset) => {
                const refs = rulesByPresetId.get(preset.id) ?? [];
                const isSelected = isDesktop && !draftState && activePreset?.id === preset.id;
                return (
                  <ListItem
                    key={preset.id}
                    label={preset.name}
                    description={describePlanSummary(preset)}
                    className={`yys-plan-nav-item${isSelected ? ' is-active' : ''}`}
                    aria-current={isSelected ? 'true' : undefined}
                    data-testid="task-plan-card"
                    onClick={() => selectPreset(preset.id)}
                    endContent={
                      (refs.length > 0 || !isDesktop) ? (
                        <HStack gap={1} align="center">
                          {refs.length > 0 && (
                            <Tooltip content={`定时引用：${refs.map((rule) => formatScheduleRuleName(rule, preset.name)).join('、')}`}>
                              <span className="yys-plan-ref-icon" aria-label={`被 ${refs.length} 条定时引用`}>
                                <CalendarClock size={14} aria-hidden="true" />
                              </span>
                            </Tooltip>
                          )}
                          {!isDesktop && <ChevronRight size={15} className="yys-muted" aria-hidden="true" />}
                        </HStack>
                      ) : undefined
                    }
                  />
                );
              })}
            </List>
          )}
        </LayoutContent>
      }
      footer={
        compactFooter ? (
          <LayoutFooter padding={3}>
            <Button
              label="从当前队列创建"
              variant="secondary"
              size="sm"
              width="100%"
              icon={<BookmarkPlus size={14} />}
              endContent={queueItems.length > 0 ? <Badge label={queueItems.length} variant="neutral" /> : undefined}
              isDisabled={!device || !queueItems.length}
              tooltip={queueButtonTooltip}
              onClick={startFromQueue}
            />
          </LayoutFooter>
        ) : undefined
      }
    />
  );

  // Empty state: no plans exist and not creating one.
  if (presets.length === 0 && !draftState) {
    return (
      <div className="yys-plans-empty-wrap" data-testid="task-plans-view">
        <Card padding={6}>
          <EmptyState
            title="还没有任务方案"
            description="将常用的多任务组合保存为可复用方案，支持多轮循环与轮间随机休息，随时一键加入队列或绑定定时任务。"
            icon={<Layers size={28} aria-hidden="true" />}
            headingLevel={2}
            actions={
              <HStack gap={2} wrap="wrap" justify="center">
                <Button
                  label="新建方案"
                  variant="primary"
                  icon={<Plus size={15} />}
                  onClick={startNewPlan}
                />
                <Button
                  label="从当前队列创建"
                  variant="secondary"
                  icon={<BookmarkPlus size={15} />}
                  endContent={queueItems.length > 0 ? <Badge label={queueItems.length} variant="neutral" /> : undefined}
                  isDisabled={!device || !queueItems.length}
                  tooltip={queueButtonTooltip}
                  onClick={startFromQueue}
                />
              </HStack>
            }
          />
        </Card>
      </div>
    );
  }

  // Solo editor when no plans exist yet (avoids an empty left sidebar).
  const isSoloEditor = presets.length === 0 && Boolean(draftState);

  const rightPane = draftState ? (
    <PlanEditorPane
      key={draftState.nonce}
      draft={draftState.draft}
      deviceId={device?.id ?? ''}
      tasks={tasks}
      presets={presets}
      isPhone={isPhone}
      isDesktop={isDesktop}
      onDirtyChange={setEditorDirty}
      onSave={handleSave}
      onRequestClose={() => runWithDirtyCheck(closeDraft)}
    />
  ) : activePreset ? (
    <PlanDetailPane
      preset={activePreset}
      device={device}
      deviceBusy={deviceBusy}
      tasksByKey={tasksByKey}
      references={rulesByPresetId.get(activePreset.id) ?? []}
      isDesktop={isDesktop}
      onBack={!isDesktop ? () => setMobileView('list') : undefined}
      onApply={() => {
        if (device) void onApply(device.id, activePreset.id);
      }}
      onEdit={() => openDraft(activePreset)}
      onDuplicate={() => openDraft(draftFromPresetCopy(activePreset))}
      onDelete={() => setDeleteCandidate(activePreset)}
      onEditSchedule={onEditSchedule}
    />
  ) : (
    <Layout
      height={isDesktop ? 'fill' : 'auto'}
      content={
        <LayoutContent padding={6} isScrollable={false}>
          <EmptyState
            title="选择一个任务方案"
            description="在左侧点击任意方案查看执行步骤，或点击「新建方案」开始编排。"
            icon={<Layers size={24} aria-hidden="true" />}
          />
        </LayoutContent>
      }
    />
  );

  return (
    <div className="yys-plans-workspace" data-testid="task-plans-view">
      <Card
        padding={0}
        height={isDesktop ? '100%' : undefined}
        className={`yys-plans-shell${isSoloEditor ? ' is-solo-editor' : ''}`}
      >
        {isDesktop && !isSoloEditor ? (
          <Layout
            height="fill"
            start={
              <LayoutPanel width={312} hasDivider isScrollable={false} padding={0} label="方案列表">
                {renderPlanList(true)}
              </LayoutPanel>
            }
            content={rightPane}
          />
        ) : draftState || mobileView === 'detail' ? (
          rightPane
        ) : (
          renderPlanList(true)
        )}
      </Card>

      {deleteCandidate && (
        <ResponsiveConfirm
          isOpen
          title={`删除「${deleteCandidate.name}」？`}
          description="删除后不可恢复，已加入队列的任务不受影响。"
          cancelLabel="取消"
          actionLabel="删除方案"
          isActionLoading={deleting}
          onOpenChange={(open) => {
            if (!open && !deleting) setDeleteCandidate(undefined);
          }}
          onAction={() => void remove()}
        />
      )}

      {pendingTransition && (
        <ResponsiveConfirm
          isOpen
          title="放弃未保存的修改？"
          description="当前方案的更改尚未保存，离开后将丢失。"
          cancelLabel="继续编辑"
          actionLabel="放弃修改"
          actionVariant="destructive"
          onOpenChange={(open) => {
            if (!open) setPendingTransition(null);
          }}
          onAction={() => {
            const next = pendingTransition.run;
            setPendingTransition(null);
            next();
          }}
        />
      )}
    </div>
  );
}
