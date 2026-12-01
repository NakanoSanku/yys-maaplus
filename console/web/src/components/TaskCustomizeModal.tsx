import { useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import type { PresetItemSpec, TaskCatalogEntry } from '../api/types';
import { BarrierCardPriorityField, barrierCardOptions, readBarrierCardPriority } from './BarrierCardPriorityField';
import {
  TaskChallengeFields,
  challengeValidationError,
  defaultMultiChoiceOptions,
  readChallengeOptions,
  useDeviceTaskDefaults,
  usesTaskTimes,
} from './TaskChallengeFields';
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
  const [challengeOptions, setChallengeOptions] = useState<Record<string, unknown>>(() => {
    return initialItem ? { ...initialItem.options } : defaultMultiChoiceOptions(task);
  });
  const [cardPriority, setCardPriority] = useState(() => readBarrierCardPriority(initialItem?.options));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const needsCount = usesTaskTimes(task, challengeOptions, taskDefaults);
  const unit = taskProgressUnit(task.key);
  const settingsError = challengeValidationError(task, challengeOptions, true, taskDefaults);
  const validTimes = !needsCount || timesMode === 'default' || (Number.isSafeInteger(customTimes) && customTimes >= 1);

  const handleSubmit = async () => {
    if (submitting || !validTimes || settingsError) return;
    setSubmitting(true);
    setError('');
    try {
      const planInheritsCount = destination === 'plan' && usesTaskTimes(task, challengeOptions);
      const times = needsCount ? (timesMode === 'default' ? null : customTimes)
        : planInheritsCount ? initialItem?.times ?? null : 1;
      const options: Record<string, unknown> = {
        ...barrierCardOptions(task.card_types, cardPriority),
        ...readChallengeOptions(task, challengeOptions, destination === 'plan' ? undefined : taskDefaults),
      };
      if (task.key === 'weekly_shop' && options.selected_products === undefined) {
        // Keep inherited settings and older scoped selections when the checklist was untouched.
        for (const key of ['shelf', 'products']) {
          const value = initialItem?.options?.[key];
          if (value !== undefined) options[key] = value;
        }
      }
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
      maxHeight={isPhone ? undefined : '84vh'}
      purpose="form"
      data-testid="task-customize-modal"
    >
      <Layout
        header={
          <DialogHeader
            title={isEdit ? `编辑「${task.name}」` : task.name}
            subtitle={task.start_screen || task.start_hint || undefined}
            onOpenChange={(open) => {
              if (!open && !submitting) onClose();
            }}
            hasDivider
          />
        }
        content={
          <LayoutContent>
            <div className="yys-dialog-stack">
              {(error || settingsError) && (
                <Banner status="error" role="alert" title="请检查设置" description={error || settingsError} />
              )}

              {needsCount && (
                <div className="yys-field-block">
                  <span className="yys-field-label">{task.times_label || '运行次数'}</span>
                  <div className="yys-chip-row">
                    <button
                      type="button"
                      className={`yys-chip${timesMode === 'default' ? ' is-active' : ''}`}
                      aria-pressed={timesMode === 'default'}
                      disabled={submitting}
                      onClick={() => setTimesMode('default')}
                    >
                      默认
                    </button>
                    {QUICK_COUNTS.map((n) => (
                      <button
                        key={n}
                        type="button"
                        className={`yys-chip${timesMode === 'custom' && customTimes === n ? ' is-active' : ''}`}
                        aria-pressed={timesMode === 'custom' && customTimes === n}
                        disabled={submitting}
                        onClick={() => {
                          setTimesMode('custom');
                          setCustomTimes(n);
                        }}
                      >
                        {n} {unit}
                      </button>
                    ))}
                  </div>
                  {timesMode === 'custom' && (
                    <NumberInput
                      label={`自定义${task.times_label || '次数'}`}
                      min={1}
                      isIntegerOnly
                      value={customTimes}
                      isDisabled={submitting}
                      onChange={(val) => setCustomTimes(Math.max(1, val))}
                    />
                  )}
                </div>
              )}

              <TaskChallengeFields
                deviceId={deviceId}
                isPhone={isPhone}
                task={task}
                options={challengeOptions}
                defaults={taskDefaults}
                onChange={setChallengeOptions}
                disabled={submitting}
              />

              <BarrierCardPriorityField
                isPhone={isPhone}
                types={task.card_types}
                value={cardPriority}
                onChange={setCardPriority}
                disabled={submitting}
              />
            </div>
          </LayoutContent>
        }
        footer={
          <LayoutFooter hasDivider>
            <div className="yys-dialog-footer">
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
