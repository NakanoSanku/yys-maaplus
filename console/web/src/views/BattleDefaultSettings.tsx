import { useId, useMemo } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { CheckboxList, CheckboxListItem } from '@astryxdesign/core/CheckboxList';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Section } from '@astryxdesign/core/Section';
import { Selector, type SelectorOptionType } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import { ToggleButton } from '@astryxdesign/core/ToggleButton';
import { RotateCcw } from 'lucide-react';
import type { ChallengeField, TaskCatalogEntry } from '../api/types';
import { PanelHeader } from '../components/Panel';
import { TaskChallengeFields } from '../components/TaskChallengeFields';
import { TASK_GROUP_LABELS, taskProgressUnit } from '../utils/labels';

export function battleDefaultTasks(tasks: TaskCatalogEntry[]): TaskCatalogEntry[] {
  return tasks.filter((task) => !task.internal && (task.category === 'battle' || task.category === 'activity'))
    .map((task) => {
      const times: ChallengeField = {
        kind: 'number',
        label: task.times_label ? `默认${task.times_label}` : '默认运行次数',
        min_value: 1,
        unit: taskProgressUnit(task.key),
        visible_when: task.key === 'bounty' ? task.challenge_options?.route?.visible_when : undefined,
      };
      return {
        ...task,
        challenge_options: {
          ...(task.takes_times ? { times } : {}),
          ...(task.device_options ?? task.challenge_options),
        },
      };
    });
}

export function battleDefaultsPatch(task: string, values: Record<string, unknown>, stored: Record<string, unknown> | undefined) {
  const next = { ...values };
  if (task === 'team' && next.role === 'member' && next.create_room === true) next.create_room = false;
  if (task === 'qiling' && (next.mode === 'leader' || next.mode === 'member') && next.target_policy !== undefined) {
    next.target_policy = 'search';
  }
  return Object.fromEntries(Object.entries(next).filter(([key, value]) => JSON.stringify(value) !== JSON.stringify(stored?.[key])));
}

export interface BattleDefaultSettingsProps {
  task: TaskCatalogEntry;
  tasks: TaskCatalogEntry[];
  values: Record<string, unknown>;
  dirtyKeys?: Set<string>;
  errorKeys?: Set<string>;
  isPhone: boolean;
  disabled: boolean;
  onSelect: (task: string) => void;
  onChange: (values: Record<string, unknown>) => void;
  onResetTask?: (task: string) => void;
}

export function BattleDefaultSettings({
  task,
  tasks,
  values,
  dirtyKeys,
  errorKeys,
  isPhone,
  disabled,
  onSelect,
  onChange,
  onResetTask,
}: BattleDefaultSettingsProps) {
  const headingId = useId();
  const categories = useMemo(
    () => (['battle', 'activity'] as const)
      .map((category) => ({
        category,
        label: TASK_GROUP_LABELS[category],
        items: tasks.filter((entry) => entry.category === category),
      }))
      .filter((group) => group.items.length > 0),
    [tasks],
  );

  const activeCategory = categories.find((group) => group.items.some((entry) => entry.key === task.key)) ?? categories[0];

  const taskOptions = useMemo<SelectorOptionType[]>(
    () => categories.map((group) => ({
      type: 'section',
      title: group.label,
      options: group.items.map(({ key, name }) => ({
        value: key,
        label: dirtyKeys?.has(key) ? `${name}（已修改）` : name,
      })),
    })),
    [categories, dirtyKeys],
  );

  const dirtyTasks = useMemo(
    () => tasks.filter((entry) => dirtyKeys?.has(entry.key)),
    [tasks, dirtyKeys],
  );

  const currentDirty = Boolean(dirtyKeys?.has(task.key));
  const currentError = Boolean(errorKeys?.has(task.key));

  return (
    <Section variant="transparent" padding={4} dividers={['bottom']} role="region" aria-labelledby={headingId}>
      <VStack gap={3}>
        <PanelHeader title="战斗默认选项" id={headingId}
          description="任务选择「按设备配置」时使用这里的值。"
          actions={!isPhone && categories.length > 1 && (
            <HStack gap={1.5} wrap="wrap" role="group" aria-label="战斗任务分类">
              {categories.map((group) => {
                const isActive = activeCategory?.category === group.category;
                const groupDirtyCount = group.items.filter((entry) => dirtyKeys?.has(entry.key)).length;
                const groupHasError = group.items.some((entry) => errorKeys?.has(entry.key));
                return (
                  <ToggleButton
                    key={group.category}
                    label={`${group.label} ${group.items.length}`}
                    size="sm"
                    isPressed={isActive}
                    onPressedChange={() => {
                      if (!isActive && group.items[0]) onSelect(group.items[0].key);
                    }}
                  >
                    <HStack gap={1} align="center">
                      <span>{group.label} {group.items.length}</span>
                      {groupHasError ? (
                        <span className="yys-battle-chip-dot is-error" aria-hidden="true" />
                      ) : groupDirtyCount > 0 ? (
                        <span className="yys-battle-chip-dot is-dirty" aria-hidden="true" />
                      ) : null}
                    </HStack>
                  </ToggleButton>
                );
              })}
            </HStack>
          )}
        />

        {tasks.length > 1 && (
          isPhone ? (
            <VStack gap={2}>
              <Selector
                label="战斗任务"
                value={task.key}
                options={taskOptions}
                hasSearch
                searchPlaceholder="搜索战斗任务"
                emptyText="暂无可配置的任务"
                emptySearchText="没有匹配的任务"
                width="100%"
                presentation="bottom-sheet"
                onChange={onSelect}
              />
              {dirtyTasks.length > 0 && (
                <HStack gap={1.5} align="center" wrap="wrap">
                  <Text type="supporting">已修改：</Text>
                  {dirtyTasks.map((entry) => (
                    <Token
                      key={entry.key}
                      size="sm"
                      color={errorKeys?.has(entry.key) ? 'red' : 'blue'}
                      label={entry.name}
                      onClick={() => onSelect(entry.key)}
                    />
                  ))}
                </HStack>
              )}
            </VStack>
          ) : activeCategory ? (
            <HStack gap={1.5} wrap="wrap" role="group" aria-label="选择战斗任务">
              {activeCategory.items.map((entry) => {
                const isSelected = entry.key === task.key;
                const isDirty = Boolean(dirtyKeys?.has(entry.key));
                const isError = Boolean(errorKeys?.has(entry.key));
                return (
                  <ToggleButton
                    key={entry.key}
                    label={entry.name}
                    size="sm"
                    isPressed={isSelected}
                    tooltip={isError ? `${entry.name}（存在校验错误）` : isDirty ? `${entry.name}（已修改未保存）` : undefined}
                    onPressedChange={() => onSelect(entry.key)}
                  >
                    <HStack gap={1} align="center">
                      <span>{entry.name}</span>
                      {isError ? (
                        <span className="yys-battle-chip-dot is-error" aria-hidden="true" />
                      ) : isDirty ? (
                        <span className="yys-battle-chip-dot is-dirty" aria-hidden="true" />
                      ) : null}
                    </HStack>
                  </ToggleButton>
                );
              })}
            </HStack>
          ) : null
        )}

        <Card variant="muted" padding={3}>
          <VStack gap={3}>
            <HStack justify="between" align="center" gap={2} wrap="wrap">
              <HStack gap={1.5} align="center" wrap="wrap">
                <Text type="label" weight="semibold">{task.name}</Text>
                {currentError ? (
                  <Token size="sm" color="red" label="需修正" />
                ) : currentDirty ? (
                  <Token size="sm" color="blue" label="已修改" />
                ) : null}
              </HStack>
              {!disabled && currentDirty && onResetTask && (
                <Button
                  label="撤销此项"
                  size="sm"
                  variant="ghost"
                  icon={<RotateCcw size={16} />}
                  onClick={() => onResetTask(task.key)}
                />
              )}
            </HStack>

            <FormLayout>
              <div className="yys-form-columns">
                <TaskChallengeFields
                  key={task.key}
                  task={task}
                  options={values}
                  isPhone={isPhone}
                  allowDefault={false}
                  inFormLayout
                  disabled={disabled}
                  onChange={onChange}
                />
              </div>
              {Array.isArray(values.buffs) && <CheckboxList label="本任务加成" density="compact" isDisabled={disabled} value={values.buffs}
                onChange={(buffs) => onChange({ ...values, buffs })}>
                {['觉醒加成', '御魂加成', '经验加成', '金币加成', '金币经验加成', '封魔加成'].map((label) =>
                  <CheckboxListItem key={label} value={label} label={label} />)}
              </CheckboxList>}
            </FormLayout>
          </VStack>
        </Card>
      </VStack>
    </Section>
  );
}
