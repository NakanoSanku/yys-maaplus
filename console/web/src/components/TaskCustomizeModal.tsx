import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Grid } from '@astryxdesign/core/Grid';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { ToggleButton } from '@astryxdesign/core/ToggleButton';
import type { PresetItemSpec, TaskCatalogEntry } from '../api/types';
import { readBarrierCardPriority } from './BarrierCardPriorityField';
import {
  challengeValidationError,
  defaultMultiChoiceOptions,
  useDeviceTaskDefaults,
  usesTaskTimes,
} from './TaskChallengeFields';
import { TaskRunOptionsFields, readTaskRunOptions } from './TaskRunOptionsFields';
import { InlineError } from './Panel';
import { formatActionableError, taskProgressUnit } from '../utils/labels';

const QUICK_COUNTS = [1, 5, 10, 30, 50];

export interface TaskCustomizeModalProps {
  task: TaskCatalogEntry;
  deviceId: string;
  isPhone: boolean;
  onClose: () => void;
  onSave: (times: number | null, options?: Record<string, unknown>) => Promise<void> | void;
  initialItem?: Pick<PresetItemSpec, 'times' | 'options'>;
  destination?: 'queue' | 'plan';
}

export function TaskCustomizeModal({
  task,
  deviceId,
  isPhone,
  onClose,
  onSave,
  initialItem,
  destination = 'queue',
}: TaskCustomizeModalProps) {
  const isEdit = Boolean(initialItem);
  const submitLabel = isEdit ? '保存修改' : destination === 'plan' ? '添加到方案' : '加入队列';
  const deviceDefaults = useDeviceTaskDefaults(deviceId);
  const taskDefaults = deviceDefaults?.[task.key];
  const [timesMode, setTimesMode] = useState<'default' | 'custom'>(
    () => (initialItem?.times != null ? 'custom' : 'default'),
  );
  const [customTimes, setCustomTimes] = useState<number>(() => initialItem?.times ?? 10);
  const [invalidTimes, setInvalidTimes] = useState(false);
  const [challengeOptions, setChallengeOptions] = useState<Record<string, unknown>>(() => {
    return initialItem ? { ...initialItem.options } : defaultMultiChoiceOptions(task);
  });
  const [cardPriority, setCardPriority] = useState(() => readBarrierCardPriority(initialItem?.options));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const needsCount = usesTaskTimes(task, challengeOptions, taskDefaults);
  const unit = taskProgressUnit(task.key);
  const settingsError = challengeValidationError(task, challengeOptions, true, taskDefaults);
  const timesLabel = task.times_label || '运行次数';
  const validTimes = !needsCount || timesMode === 'default'
    || (!invalidTimes && Number.isSafeInteger(customTimes) && customTimes >= 1);

  const handleSubmit = async () => {
    if (submitting || !validTimes || settingsError) return;
    setSubmitting(true);
    setError('');
    try {
      const planInheritsCount = destination === 'plan' && usesTaskTimes(task, challengeOptions);
      const times = needsCount ? (timesMode === 'default' ? null : customTimes)
        : planInheritsCount ? initialItem?.times ?? null : 1;
      const options = readTaskRunOptions(task, challengeOptions, cardPriority,
        destination === 'plan' ? undefined : taskDefaults, initialItem?.options);
      const finalOptions = Object.keys(options).length > 0 ? options : undefined;
      await onSave(times, finalOptions);
      onClose();
    } catch (err) {
      setError(formatActionableError(err, `${submitLabel}失败`));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      isOpen
      onOpenChange={(open) => {
        if (!open && !submitting) onClose();
      }}
      variant={isPhone ? 'fullscreen' : 'standard'}
      width={isPhone ? undefined : '500px'}
      maxHeight={isPhone ? undefined : '86dvh'}
      purpose="form"
      data-testid="task-customize-modal"
    >
      <Layout
        header={
          <DialogHeader
            title={isEdit ? `编辑「${task.name}」` : task.name}
            subtitle={task.start_screen || task.start_hint || undefined}
            hasDivider
          />
        }
        content={
          <LayoutContent padding={4} label="任务参数">
            <FormLayout>
              {error ? <InlineError title={error} /> : settingsError && <InlineError title="请检查任务参数" description={settingsError} />}

              {needsCount && (
                <VStack gap={2}>
                  <Text type="label">{timesLabel}</Text>
                  <Grid columns={isPhone ? 3 : 6} gap={1.5} role="group" aria-label={timesLabel}>
                    <ToggleButton label="默认" size="sm" isPressed={timesMode === 'default'} isDisabled={submitting}
                      onPressedChange={() => { setTimesMode('default'); setInvalidTimes(false); }} />
                    {QUICK_COUNTS.map((n) => (
                      <ToggleButton
                        key={n}
                        label={`${n} ${unit}`}
                        size="sm"
                        isPressed={timesMode === 'custom' && customTimes === n && !invalidTimes}
                        isDisabled={submitting}
                        onPressedChange={() => {
                          setTimesMode('custom');
                          setCustomTimes(n);
                          setInvalidTimes(false);
                        }}
                      />
                    ))}
                  </Grid>
                  {timesMode === 'custom' && (
                    <NumberInput
                      label={`自定义${task.times_label || '次数'}`}
                      min={1}
                      width="min(100%, 12rem)"
                      isIntegerOnly
                      value={customTimes}
                      isDisabled={submitting}
                      onChange={(val) => setCustomTimes(Math.max(1, val))}
                      onEntryErrorChange={(entryError) => setInvalidTimes(Boolean(entryError))}
                      status={invalidTimes ? { type: 'error', message: '请输入正整数' } : undefined}
                    />
                  )}
                </VStack>
              )}

              <TaskRunOptionsFields
                deviceId={deviceId}
                isPhone={isPhone}
                task={task}
                options={challengeOptions}
                defaults={taskDefaults}
                cardPriority={cardPriority}
                onOptionsChange={setChallengeOptions}
                onCardPriorityChange={setCardPriority}
                disabled={submitting}
                inFormLayout
              />
            </FormLayout>
          </LayoutContent>
        }
        footer={
          <LayoutFooter padding={4} hasDivider>
            <div className="yys-footer-actions">
              <Button label="取消" variant="ghost" isDisabled={submitting} onClick={onClose} />
              <Button
                label={submitLabel}
                variant="primary"
                isLoading={submitting}
                isDisabled={!validTimes || Boolean(settingsError)}
                onClick={() => void handleSubmit()}
              />
            </div>
          </LayoutFooter>
        }
      />
    </Dialog>
  );
}
