import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Grid } from '@astryxdesign/core/Grid';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Selector } from '@astryxdesign/core/Selector';
import { TextInput } from '@astryxdesign/core/TextInput';
import { VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { ToggleButton } from '@astryxdesign/core/ToggleButton';
import type { Device, PresetItemSpec, TaskCatalogEntry } from '../api/types';
import { AccountSelector } from './AccountSelector';
import { accountResource } from '../hooks/useDeviceResource';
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
export const STEP_CONDITIONS = { tickets_full: '探索突破券已满', previous_success: '上一步成功', previous_failed: '上一步失败' };
type StepPolicy = Pick<PresetItemSpec, 'account_id' | 'only_if' | 'stamina_cost'>;

export interface TaskCustomizeModalProps {
  task: TaskCatalogEntry;
  deviceId: string;
  isPhone: boolean;
  onClose: () => void;
  onSave: (times: number | null, options?: Record<string, unknown>, policy?: StepPolicy) => Promise<void> | void;
  initialItem?: Pick<PresetItemSpec, 'times' | 'options'> & StepPolicy;
  accounts?: Device['accounts'];
  defaultAccountId?: string;
  destination?: 'queue' | 'plan';
}

export function TaskCustomizeModal({
  task,
  deviceId,
  isPhone,
  onClose,
  onSave,
  initialItem,
  accounts,
  defaultAccountId = '',
  destination = 'queue',
}: TaskCustomizeModalProps) {
  const isEdit = Boolean(initialItem);
  const submitLabel = isEdit ? '保存修改' : destination === 'plan' ? '添加到方案' : '加入队列';
  const [accountId, setAccountId] = useState(initialItem?.account_id ?? defaultAccountId);
  const [condition, setCondition] = useState<PresetItemSpec['only_if']>(initialItem?.only_if);
  const [cost, setCost] = useState(initialItem?.stamina_cost?.toString() ?? '');
  const costInvalid = cost !== '' && (!/^\d+$/.test(cost) || Number(cost) < 1 || Number(cost) > 999);
  const resource = accountResource(deviceId, accountId);
  const deviceDefaults = useDeviceTaskDefaults(resource);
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
    if (submitting || !validTimes || settingsError || costInvalid) return;
    setSubmitting(true);
    setError('');
    try {
      const planInheritsCount = destination === 'plan' && usesTaskTimes(task, challengeOptions);
      const times = needsCount ? (timesMode === 'default' ? null : customTimes)
        : planInheritsCount ? initialItem?.times ?? null : 1;
      const options = readTaskRunOptions(task, challengeOptions, cardPriority,
        destination === 'plan' ? undefined : taskDefaults, initialItem?.options);
      const finalOptions = Object.keys(options).length > 0 ? options : undefined;
      const policy: StepPolicy = {
        ...(accountId ? { account_id: accountId } : {}),
        ...(destination === 'plan' && condition ? { only_if: condition } : {}),
        ...(destination === 'plan' && cost ? { stamina_cost: Number(cost) } : {}),
      };
      if (Object.keys(policy).length) await onSave(times, finalOptions, policy);
      else await onSave(times, finalOptions);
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
              <AccountSelector accounts={accounts} value={accountId} onChange={setAccountId} isPhone={isPhone}
                disabled={submitting} inherited={destination === 'plan' ? '沿用方案运行账号' : '沿用设备账号'} />
              {destination === 'plan' && <>
                <Selector label="执行条件" value={condition ?? ''} width="100%"
                  options={[{ value: '', label: '每次执行' }, ...Object.entries(STEP_CONDITIONS).map(([value, label]) => ({ value, label }))]}
                  presentation={isPhone ? 'bottom-sheet' : undefined} isDisabled={submitting}
                  onChange={(value) => setCondition(value ? value as PresetItemSpec['only_if'] : undefined)} />
                {task.accepts_stamina_cost && <TextInput label="每场体力" placeholder={task.default_stamina_cost != null ? `默认 ${task.default_stamina_cost} 体力` : '按关卡识别'} value={cost}
                  onChange={setCost} isDisabled={submitting} inputMode="numeric" width="100%"
                  status={costInvalid ? { type: 'error', message: '请输入 1 至 999 的整数' } : undefined} />}
              </>}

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
                deviceId={resource}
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
                isDisabled={!validTimes || Boolean(settingsError) || costInvalid}
                onClick={() => void handleSubmit()}
              />
            </div>
          </LayoutFooter>
        }
      />
    </Dialog>
  );
}
