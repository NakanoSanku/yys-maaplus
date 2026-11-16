import { useEffect, useMemo, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Trash2 } from 'lucide-react';
import type { PresetItemSpec, QueuePreset, TaskCatalogEntry } from '../api/types';
import {
  TASK_GROUP_LABELS,
  TASK_GROUP_ORDER,
  classifyTaskGroup,
  getTaskStartHint,
  type TaskGroupKey,
} from '../utils/labels';

const DISABLED_REASON = '默认未启用：活动或特殊模式需确认「设置 → 配置」后使用。';

export interface QueueDialogsProps {
  addOpen: boolean;
  onAddOpenChange: (open: boolean) => void;
  presetModal: 'apply' | 'save' | null;
  onPresetModalChange: (modal: 'apply' | 'save' | null) => void;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  savablePresetItems: PresetItemSpec[];
  isPhone: boolean;
  onEnqueue: (
    task: string,
    times: number | null,
    options?: Record<string, unknown>,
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
  presets,
  savablePresetItems,
  isPhone,
  onEnqueue,
  onApplyPreset,
  onSavePreset,
  onDeletePreset,
}: QueueDialogsProps) {
  const [search, setSearch] = useState('');
  const [groupFilter, setGroupFilter] = useState<'all' | TaskGroupKey>('all');
  const [selectedKey, setSelectedKey] = useState<string>(tasks[0]?.key ?? 'daily');
  const [times, setTimes] = useState<number>(1);
  const [submitting, setSubmitting] = useState(false);
  const [presetName, setPresetName] = useState('');
  const [presetRounds, setPresetRounds] = useState(1);
  const taskName = (key: string) => tasks.find((t) => t.key === key)?.name ?? key;
  const describeItems = (preset: QueuePreset) =>
    preset.items.map((item) => `${taskName(item.task)}${item.times && item.times > 1 ? ` ×${item.times}` : ''}`);
  const selectedPlan = presets.find((p) => p.id === (tasks.find((t) => t.key === selectedKey)?.plan_id || ''));

  useEffect(() => {
    if (!addOpen) return;
    setSearch('');
    setGroupFilter('all');
    const firstEnabled = tasks.find((t) => t.enabled_by_default) ?? tasks[0];
    if (firstEnabled) {
      setSelectedKey(firstEnabled.key);
    }
    setTimes(1);
  }, [addOpen, tasks]);

  useEffect(() => {
    if (presetModal === 'save') {
      setPresetName('');
    }
  }, [presetModal]);

  const groupedTasks = useMemo(() => {
    const q = search.trim().toLowerCase();
    const filtered = tasks.filter((task) => {
      if (groupFilter !== 'all' && classifyTaskGroup(task) !== groupFilter) {
        return false;
      }
      if (!q) return true;
      return (
        task.name.toLowerCase().includes(q) ||
        task.key.toLowerCase().includes(q) ||
        task.start_hint.toLowerCase().includes(q) ||
        task.scene.toLowerCase().includes(q)
      );
    });

    const buckets: Record<TaskGroupKey, TaskCatalogEntry[]> = {
      routine: [],
      battle: [],
      activity: [],
      other: [],
    };
    for (const task of filtered) {
      buckets[classifyTaskGroup(task)].push(task);
    }
    return TASK_GROUP_ORDER.map((groupKey) => ({
      groupKey,
      label: TASK_GROUP_LABELS[groupKey],
      items: buckets[groupKey].sort((a, b) => Number(b.enabled_by_default) - Number(a.enabled_by_default)),
    })).filter((section) => section.items.length > 0);
  }, [tasks, search, groupFilter]);

  const selectedTask = useMemo(
    () => tasks.find((t) => t.key === selectedKey) ?? tasks[0] ?? null,
    [tasks, selectedKey],
  );

  const handleConfirmAdd = async () => {
    if (!selectedTask) return;
    setSubmitting(true);
    try {
      const targetTimes = selectedTask.takes_times ? Math.max(1, Math.trunc(times || 1)) : 1;
      await onEnqueue(selectedTask.key, targetTimes, {});
      onAddOpenChange(false);
    } finally {
      setSubmitting(false);
    }
  };

  const handleSavePresetSubmit = async () => {
    const trimmed = presetName.trim();
    if (!trimmed || savablePresetItems.length === 0) return;
    setSubmitting(true);
    try {
      await onSavePreset(trimmed, savablePresetItems, Math.min(9999, Math.max(1, Math.trunc(presetRounds || 1))));
      setPresetName('');
      onPresetModalChange(null);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <Dialog
        isOpen={addOpen}
        onOpenChange={onAddOpenChange}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : '640px'}
        maxHeight={isPhone ? undefined : '85vh'}
        purpose="form"
        data-testid="add-task-dialog"
      >
        <Layout
          header={<DialogHeader title="添加任务" onOpenChange={onAddOpenChange} hasDivider />}
          content={
            <LayoutContent>
              <div className="dialog-stack dialog-stack-fill">
                <div className="task-picker-controls">
                  <TextInput
                    label="搜索任务"
                    placeholder="输入任务名或场景关键词…"
                    value={search}
                    onChange={setSearch}
                  />
                  <SegmentedControl
                    label="任务分组"
                    value={groupFilter}
                    size="sm"
                    onChange={(val) => setGroupFilter(val as 'all' | TaskGroupKey)}
                  >
                    <SegmentedControlItem value="all" label="全部" />
                    <SegmentedControlItem value="routine" label="日常" />
                    <SegmentedControlItem value="battle" label="战斗" />
                    <SegmentedControlItem value="activity" label="活动" />
                    <SegmentedControlItem value="other" label="其他" />
                  </SegmentedControl>
                </div>

                <div className="task-picker-groups" data-testid="task-picker-groups">
                  {groupedTasks.length === 0 ? (
                    <div className="console-muted">没有匹配的任务，请换个关键词试试。</div>
                  ) : (
                    groupedTasks.map((section) => (
                      <div key={section.groupKey} className="task-group-section">
                        <div className="task-group-heading">{section.label}</div>
                        <div className="task-group-grid">
                          {section.items.map((task) => {
                            const active = selectedTask?.key === task.key;
                            return (
                              <button
                                key={task.key}
                                type="button"
                                className={`task-pick-item${active ? ' is-active' : ''}${
                                  task.enabled_by_default ? '' : ' is-disabled-default'
                                }`}
                                onClick={() => {
                                  setSelectedKey(task.key);
                                  if (!task.takes_times) setTimes(1);
                                }}
                              >
                                <div className="task-pick-top">
                                  <span className="task-pick-name">{task.name}</span>
                                  {!task.enabled_by_default && <Badge label="默认未启用" variant="warning" />}
                                </div>
                                <span className="console-muted task-pick-hint">
                                  {task.enabled_by_default
                                    ? getTaskStartHint(task)
                                    : `${DISABLED_REASON}`}
                                </span>
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    ))
                  )}
                </div>

                {selectedPlan && (
                  <div className="console-muted" data-testid="plan-expansion-hint">
                    「{selectedPlan.name}」是组合方案，加入后会展开成队列里的 {selectedPlan.items.length} 项：
                    {describeItems(selectedPlan).join('、')}
                    {(selectedPlan.rounds ?? 1) > 1 ? `；循环多轮，一轮跑完自动排入下一轮。` : '。'}
                  </div>
                )}
                {selectedTask && (
                  <div className="task-picker-selected-box">
                    <Banner
                      status={selectedTask.enabled_by_default ? 'info' : 'warning'}
                      container="card"
                      collapsible={false}
                      title={`已选择：${selectedTask.name}`}
                      description={
                        selectedTask.enabled_by_default
                          ? getTaskStartHint(selectedTask)
                          : `${getTaskStartHint(selectedTask)} · ${DISABLED_REASON}`
                      }
                    />

                    {selectedTask.takes_times ? (
                      <NumberInput
                        label="执行次数"
                        min={1}
                        max={9999}
                        isIntegerOnly
                        hasNumberSteppers
                        value={times}
                        onChange={(val) => setTimes(Math.max(1, val))}
                      />
                    ) : (
                      <div className="console-muted">此日常任务每次固定执行 1 次。</div>
                    )}
                  </div>
                )}
              </div>
            </LayoutContent>
          }
          footer={
            <LayoutFooter hasDivider>
              <div className="dialog-footer-actions">
                <Button label="取消" variant="ghost" onClick={() => onAddOpenChange(false)} />
                <Button
                  label={submitting ? '加入中…' : '加入队列'}
                  variant="primary"
                  isDisabled={submitting || !selectedTask}
                  onClick={() => void handleConfirmAdd()}
                />
              </div>
            </LayoutFooter>
          }
        />
      </Dialog>

      <Dialog
        isOpen={presetModal === 'apply'}
        onOpenChange={(open) => !open && onPresetModalChange(null)}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : '520px'}
        purpose="info"
      >
        <Layout
          header={
            <DialogHeader
              title="应用组合方案"
              onOpenChange={(open) => !open && onPresetModalChange(null)}
              hasDivider
            />
          }
          content={
            <LayoutContent>
              <div className="dialog-stack">
                {presets.length === 0 ? (
                  <EmptyState
                    isCompact
                    title="还没有方案"
                    description="先往队列加好几个任务，再从右上菜单选「存为方案」即可。"
                  />
                ) : (
                  <div className="preset-list">
                    {presets.map((preset) => (
                      <div key={preset.id} className="preset-row">
                        <div>
                          <div className="queue-row-name">
                            {preset.name}
                            {(preset.rounds ?? 1) > 1 && (
                              <span className="console-muted"> · 循环 {preset.rounds} 轮</span>
                            )}
                          </div>
                          {preset.description && <div className="console-muted">{preset.description}</div>}
                          <ol className="plan-items" data-testid={`plan-items-${preset.id}`}>
                            {describeItems(preset).map((label, index) => (
                              <li key={index}>{label}</li>
                            ))}
                          </ol>
                          {preset.rest && <div className="console-muted">每隔几轮随机休息几分钟</div>}
                        </div>
                        <div className="console-inline-gap">
                          <Button
                            label="应用"
                            variant="primary"
                            size="sm"
                            onClick={() => {
                              void onApplyPreset(preset.id);
                              onPresetModalChange(null);
                            }}
                          />
                          <IconButton
                            label={`删除方案 ${preset.name}`}
                            icon={<Trash2 size={14} />}
                            variant="ghost"
                            size="sm"
                            onClick={() => void onDeletePreset(preset.id)}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </LayoutContent>
          }
          footer={
            isPhone ? (
              <LayoutFooter hasDivider>
                <div className="dialog-footer-actions">
                  <Button label="关闭" variant="secondary" onClick={() => onPresetModalChange(null)} />
                </div>
              </LayoutFooter>
            ) : undefined
          }
        />
      </Dialog>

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
                    max={9999}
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

export default QueueDialogs;
