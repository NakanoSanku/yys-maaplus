import { useEffect, useId, useMemo, useRef, useState, type DragEvent, type KeyboardEvent } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Heading } from '@astryxdesign/core/Heading';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextArea } from '@astryxdesign/core/TextArea';
import { TextInput } from '@astryxdesign/core/TextInput';
import { InlineError, PanelHeader } from '../components/Panel';
import { ArrowDown, ArrowUp, GripVertical, ListChecks, Pencil, Plus, Trash2 } from 'lucide-react';
import type { Device, PresetItemSpec, QueuePreset, SavePresetRequest, TaskCatalogEntry } from '../api/types';
import { TaskPickerModal } from '../components/TaskPickerModal';
import { hasTaskCustomization } from '../components/TaskChallengeFields';
import { TaskCustomizeModal } from '../components/TaskCustomizeModal';
import { PlanFlow } from './PlanFlow';
import { formatActionableError } from '../utils/labels';
import {
  type PlanDraft,
  type DraftStep,
  cloneItems,
  stepSecondaryText,
  reorderSteps,
  isDraftModified,
} from './planDraft';

export function PlanEditorPane({
  draft,
  deviceId,
  accounts,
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
  accounts?: Device['accounts'];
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
  const [budget, setBudget] = useState(draft.max_stamina_budget?.toString() ?? '');
  const [staminaPolicy, setStaminaPolicy] = useState<NonNullable<QueuePreset['on_no_stamina']> | ''>(draft.on_no_stamina ?? '');
  const [failurePolicy, setFailurePolicy] = useState<NonNullable<QueuePreset['on_task_failed']> | ''>(draft.on_task_failed ?? '');
  const budgetInvalid = budget !== '' && (!/^\d+$/.test(budget) || Number(budget) > 10_000_000);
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
  const canSave = Boolean(name.trim()) && !descriptionTooLong && steps.length > 0 && validRounds && !budgetInvalid;

  const dirty = useMemo(
    () => budget !== (draft.max_stamina_budget?.toString() ?? '') || staminaPolicy !== (draft.on_no_stamina ?? '')
      || failurePolicy !== (draft.on_task_failed ?? '') || isDraftModified(draft, { name, description, rounds, rest, items: steps.map((step) => step.item) }),
    [draft, name, description, rounds, rest, steps, budget, staminaPolicy, failurePolicy],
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
        ...(budget ? { max_stamina_budget: Number(budget) } : {}),
        ...(staminaPolicy ? { on_no_stamina: staminaPolicy } : {}),
        ...(failurePolicy ? { on_task_failed: failurePolicy } : {}),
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
      : budgetInvalid ? '体力预算须为 0 至 10000000 的整数'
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
              <PanelHeader title={editorTitle} level={1}
                description={draft.sourceName && `已从「${draft.sourceName}」带入 ${draft.items.length} 项任务`} />
            </LayoutHeader>
          }
          content={
            <LayoutContent padding={0} isScrollable={isDesktop} label="方案编辑区">
              <VStack>
                {error && (
                  <Section variant="transparent" padding={4} paddingBlockEnd={0}>
                    <InlineError title="无法保存方案" description={error} />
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
                          width="min(100%, 12rem)"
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

                      <Card variant="muted" padding={3}>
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
                      </Card>
                    </FormLayout>
                  </VStack>
                </Section>

                <Section variant="transparent" padding={4} dividers={['bottom']}>
                  <details className="yys-settings-disclosure">
                    <summary>体力预算与执行策略</summary>
                    <FormLayout direction="vertical">
                      <TextInput label="方案体力预算" placeholder="不限" inputMode="numeric" value={budget}
                        onChange={setBudget} isDisabled={saving} width="100%"
                        status={budgetInvalid ? { type: 'error', message: '请输入 0 至 10000000 的整数' } : undefined} />
                      <div className="yys-form-columns">
                        <Selector label="体力耗尽时" value={staminaPolicy} width="100%"
                          options={[{ value: '', label: '沿用设备配置' }, { value: 'stop', label: '停止执行' },
                            { value: 'skip_stamina_tasks', label: '继续零体力任务' }, { value: 'refill_from_stamina_box', label: '领取食盒再继续' }]}
                          isDisabled={saving} presentation={isPhone ? 'bottom-sheet' : undefined}
                          onChange={(v) => setStaminaPolicy(v as typeof staminaPolicy)} />
                        <Selector label="任务失败时" value={failurePolicy} width="100%"
                          options={[{ value: '', label: '沿用默认策略' }, { value: 'stop', label: '停止方案' }, { value: 'continue', label: '继续下一步' }]}
                          isDisabled={saving} presentation={isPhone ? 'bottom-sheet' : undefined}
                          onChange={(v) => setFailurePolicy(v as typeof failurePolicy)} />
                      </div>
                    </FormLayout>
                  </details>
                </Section>
                <Section variant="transparent" padding={4} aria-labelledby="plan-steps-title">
                  {steps.length > 0 && <PlanFlow items={steps.map(s=>s.item)} tasks={tasks} accounts={accounts} rounds={rounds} budget={budget===''?undefined:Number(budget)} stamina={staminaPolicy} failure={failurePolicy}/>}
                  <VStack gap={3}>
                    <PanelHeader title="每轮任务" id="plan-steps-title"
                      description={steps.length > 0 ? `共 ${steps.length} 项${canReorder && !isPhone ? ' · 拖动或用方向键调序' : ''}` : undefined}
                      actions={steps.length > 0 && (
                        <Button
                          label="添加任务"
                          variant="secondary"
                          size="sm"
                          icon={<Plus size={16} />}
                          isDisabled={saving || !hasSelectableTasks}
                          onClick={() => setPickerOpen(true)}
                        />
                      )}
                    />

                    {steps.length === 0 ? (
                      <Card variant="muted" padding={4}>
                        <EmptyState
                          title="还没有添加任务"
                          description="至少添加一项任务。"
                          icon={<ListChecks size={20} aria-hidden="true" />}
                          isCompact
                          actions={
                            <Button
                              label="添加任务"
                              variant="secondary"
                              size="sm"
                              icon={<Plus size={16} />}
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
                          const secondary = stepSecondaryText(step.item, task, accounts);
                          const dropClass = dropTarget?.id === step.id && dragId !== step.id
                            ? (dropTarget.after ? ' is-drop-after' : ' is-drop-before')
                            : '';

                          return (
                            <ListItem
                              key={step.id}
                              align="center"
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
                                  {task && (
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
          <LayoutFooter padding={4} className={!isDesktop ? 'yys-sticky-footer' : undefined}>
              <HStack justify="between" align="center" gap={2} wrap="wrap">
                <Text type="supporting">{footerHint}</Text>
                <div className="yys-footer-actions">
                  <Button label="取消" variant="ghost" size="sm" isDisabled={saving} onClick={onRequestClose} />
                  <Button
                    label="保存方案"
                    type="submit"
                    variant="primary"
                    size="sm"
                    isLoading={saving}
                    isDisabled={!canSave}
                  />
                </div>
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
            if (hasTaskCustomization(task) || Object.keys(accounts ?? {}).length) {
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
          accounts={accounts}
          isPhone={isPhone}
          destination="plan"
          initialItem={editing.step?.item}
          onClose={() => setEditing(undefined)}
          onSave={(times, options, policy) => {
            const item: PresetItemSpec = { task: editing.task.key, times, options: options ?? {}, ...policy };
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
