import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { DateInput } from '@astryxdesign/core/DateInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Field } from '@astryxdesign/core/Field';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Grid } from '@astryxdesign/core/Grid';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { Selector } from '@astryxdesign/core/Selector';
import { AccountSelector } from '../components/AccountSelector';
import { accountResource } from '../hooks/useDeviceResource';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { TextInput } from '@astryxdesign/core/TextInput';
import { TimeInput } from '@astryxdesign/core/TimeInput';
import { ToggleButton } from '@astryxdesign/core/ToggleButton';
import type { Device, QueuePreset, ScheduleKind, TaskCatalogEntry } from '../api/types';
import { InlineError, LoadingState } from '../components/Panel';
import { TaskRunOptionsFields } from '../components/TaskRunOptionsFields';
import {
  WEEKDAY_NAMES,
  EVERY_DAY,
  WEEKDAY_SHORTCUTS,
  normalizeTime,
  splitOnceDatetime,
  joinOnceDatetime,
} from './scheduleTiming';
import { type useScheduleEditor } from './useScheduleEditor';

interface ScheduleRuleDialogProps {
  editor: ReturnType<typeof useScheduleEditor>;
  devices: Device[];
  presets: QueuePreset[];
  isPhone: boolean;
  taskByKey: Map<string, TaskCatalogEntry>;
  isDefaultCutIn: (key: string) => boolean;
}
export function ScheduleRuleDialog({editor, devices, presets, isPhone, taskByKey, isDefaultCutIn}: ScheduleRuleDialogProps) {
  const {
    ruleName, setRuleName, autoStart, setAutoStart, modalOpen, setModalOpen, modalSession, editingId,
    targetType, setTargetType, targetKey, setTargetKey, deviceId, setDeviceId, accountId, setAccountId,
    kind, setKind, timeHhmm, setTimeHhmm, weekdays, setWeekdays, intervalMinutes, setIntervalMinutes,
    setRunAt, times, setTimes, cutIn, setCutIn, priority, setPriority, deadline, setDeadline, retryLimit,
    setRetryLimit, retryDelay, setRetryDelay, showRetryErrors, taskOptions, setTaskOptions, cardPriority,
    setCardPriority, setOptionsEdited, saving, formError, setFormError, invalidTime, setInvalidTime,
    invalidInterval, setInvalidInterval, invalidDate, setInvalidDate, invalidOnceTime,
    setInvalidOnceTime, kindControlId, kindLabelId, weekdaysGroupId, weekdaysLabelId, retryGroupId,
    retryLabelId, retryDescriptionId, retryGroupRef, loadTaskOptions, selectedTask, canInterrupt,
    canCutIn, selectedDeviceExists, inheritsShopProducts, taskDefaults, defaultsUnavailable,
    loadingDefaults, takesTimes, optionsError, parsedRetryLimit, parsedRetryDelay, handleSaveRule,
    targetOptions, toggleWeekday, endTime, setEndTime, drain, setDrain, jitter, setJitter, onceDate, onceTime,
  } = editor;
  return (
    <Dialog
      isOpen={modalOpen}
      onOpenChange={(open) => {
        if (!open && !saving) setModalOpen(false);
      }}
      variant={isPhone ? 'fullscreen' : 'standard'}
      width={isPhone ? undefined : '480px'}
      maxHeight={isPhone ? undefined : '86dvh'}
      purpose="form"
      data-testid="schedule-modal"
    >
      <Layout
        height="fill"
        defaultHasDividers
        header={
          <DialogHeader
            title={editingId ? '编辑定时' : '新建定时'}
          />
        }
        content={
          <LayoutContent padding={4} isScrollable label="定时规则表单">
            <FormLayout key={modalSession} direction="vertical">
              {(formError || optionsError) && <InlineError title={formError || optionsError} />}
              {!editingId && <details className="yys-settings-disclosure"><summary>常用定时模板</summary>
                <HStack gap={2} wrap="wrap">
                  {([['每日一条龙', 'preset', presets.find((preset) => preset.id === 'daily-collection')?.id, '08:00', EVERY_DAY],
                    ['晚间 21:00 寮突', 'task', 'guild', '21:00', EVERY_DAY], ['周末阴界', 'task', 'yinjie', '19:00', [4, 5, 6]],
                    ['每日逢魔', 'task', 'demon_encounter', '17:05', EVERY_DAY], ['鬼王麒麟', 'task', 'kirin', '19:00', [0, 1, 2, 3]],
                    ['周六首领退治', 'task', 'guild_boss', '10:00', [5]], ['周一商店', 'task', 'weekly_shop', '08:00', [0]]] as const)
                    .map(([label, type, key, time, days]) => <Button key={label} size="sm" label={label}
                      variant="secondary" isDisabled={!key || (type === 'task' && !taskByKey.has(key))} onClick={() => {
                        if (!key) return;
                        setRuleName(label); setTargetType(type); setTargetKey(key); setKind('daily'); setWeekdays([...days]); setTimeHhmm(normalizeTime(time));
                        setCutIn(type === 'task' && isDefaultCutIn(key)); setTimes(''); setAutoStart(true);
                        loadTaskOptions(type === 'task' ? key : '');
                      }} />)}
                </HStack>
              </details>}
              <TextInput label="规则名称（可选）" value={ruleName} onChange={setRuleName}
                placeholder="留空按时间和任务命名" isDisabled={saving} />
              <CheckboxInput label="入队后自动开始" value={autoStart} isDisabled={saving} onChange={setAutoStart} />
              {modalOpen && !selectedDeviceExists && (
                <Banner status="warning" title="原模拟器已不可用，请重新选择运行模拟器。" />
              )}

              <Selector
                label="要运行的任务"
                options={targetOptions}
                value={`${targetType}:${targetKey}`}
                hasSearch
                placeholder="请选择任务"
                searchPlaceholder="搜索任务"
                emptyText="暂无可选任务"
                emptySearchText="没有匹配的任务"
                width="100%"
                presentation={isPhone ? 'bottom-sheet' : undefined}
                isDisabled={saving}
                onChange={(val) => {
                  if (val === `${targetType}:${targetKey}`) return;
                  const idx = val.indexOf(':');
                  const type = val.slice(0, idx) as 'task' | 'preset';
                  const key = val.slice(idx + 1);
                  setTargetType(type);
                  setTargetKey(key);
                  setTimes('');
                  setCutIn(type === 'task' && isDefaultCutIn(key));
                  loadTaskOptions(type === 'task' ? key : '');
                  setFormError('');
                }}
              />

              {(devices.length > 1 || (!selectedDeviceExists && devices.length > 0)) && (
                <Selector
                  label="运行模拟器"
                  options={devices.map((d) => ({ value: d.id, label: d.name }))}
                  value={selectedDeviceExists ? deviceId : undefined}
                  placeholder="请选择模拟器"
                  emptyText="暂无可用模拟器"
                  emptySearchText="没有匹配的模拟器"
                  width="100%"
                  presentation={isPhone ? 'bottom-sheet' : undefined}
                  isDisabled={saving}
                  onChange={(id) => { setDeviceId(id); setAccountId(''); }}
                />
              )}

              <AccountSelector accounts={devices.find((device) => device.id === deviceId)?.accounts}
                value={accountId} onChange={setAccountId} isPhone={isPhone} disabled={saving}
                label={targetType === 'preset' ? '方案运行账号' : '运行账号'} />
              {takesTimes && (
                <TextInput
                  label={`${selectedTask?.times_label || '运行次数'}（留空按默认）`}
                  inputMode="numeric"
                  placeholder="默认"
                  width="min(100%, 12rem)"
                  value={times}
                  isDisabled={saving}
                  onChange={setTimes}
                />
              )}

              {loadingDefaults && (
                <LoadingState>
                  {inheritsShopProducts ? '正在读取设备商品清单…' : '正在读取设备默认参数…'}
                </LoadingState>
              )}
              {defaultsUnavailable && (
                <Banner status="warning" title={inheritsShopProducts ? '设备商品清单暂不可用' : '设备默认参数暂不可用'} />
              )}
              {selectedTask && !(inheritsShopProducts && loadingDefaults) && (
                <TaskRunOptionsFields
                  key={selectedTask.key}
                  task={selectedTask}
                  deviceId={selectedDeviceExists ? accountResource(deviceId, accountId) : undefined}
                  options={inheritsShopProducts && defaultsUnavailable ? { selected_products: [] } : taskOptions}
                  defaults={taskDefaults}
                  cardPriority={cardPriority}
                  onOptionsChange={(options) => {
                    setTaskOptions(options);
                    setOptionsEdited(true);
                  }}
                  onCardPriorityChange={(priority) => {
                    setCardPriority(priority);
                    setOptionsEdited(true);
                  }}
                  isPhone={isPhone}
                  inFormLayout
                  disabled={saving}
                />
              )}

              <Field
                label="触发频率"
                isGroupLabel
                labelID={kindLabelId}
                inputID={kindControlId}
                width="100%"
              >
                <SegmentedControl
                  id={kindControlId}
                  aria-labelledby={kindLabelId}
                  label="触发频率"
                  value={kind}
                  size="sm"
                  layout={isPhone ? 'fill' : 'hug'}
                  isDisabled={saving}
                  onChange={(value) => {
                    setKind(value as ScheduleKind);
                    setInvalidTime(false);
                    setInvalidInterval(false);
                    setInvalidDate(false);
                    setInvalidOnceTime(false);
                    setFormError('');
                  }}
                >
                  <SegmentedControlItem value="daily" label="每天定时" />
                  <SegmentedControlItem value="interval" label="每隔多久" />
                  <SegmentedControlItem value="once" label="单次执行" />
                </SegmentedControl>
              </Field>

              {kind === 'daily' && (
                <>
                  <TimeInput
                    label="时间"
                    hourFormat="24h"
                    placeholder="选择时间"
                    presentation={isPhone ? 'bottom-sheet' : undefined}
                    width="min(100%, 12rem)"
                    value={timeHhmm}
                    isDisabled={saving}
                    onChange={setTimeHhmm}
                    onEntryErrorChange={(error) => setInvalidTime(Boolean(error))}
                    status={invalidTime ? { type: 'error', message: '请输入有效的时间（例如 08:00）' } : undefined}
                  />
                  <Field
                    label="重复日期"
                    isGroupLabel
                    labelID={weekdaysLabelId}
                    inputID={weekdaysGroupId}
                    width="100%"
                  >
                    <VStack id={weekdaysGroupId} role="group" aria-labelledby={weekdaysLabelId} gap={2}>
                      <HStack gap={1.5} wrap="wrap">
                        {WEEKDAY_SHORTCUTS.map((s) => {
                          const active = weekdays.length === s.days.length && s.days.every((day) => weekdays.includes(day));
                          return (
                            <ToggleButton
                              key={s.label}
                              label={s.label}
                              size="sm"
                              isPressed={active}
                              isDisabled={saving}
                              onPressedChange={() => setWeekdays(s.days)}
                            />
                          );
                        })}
                      </HStack>
                      <Grid columns={7} gap={1} className="yys-weekday-grid">
                        {WEEKDAY_NAMES.map((label, day) => {
                          const active = weekdays.includes(day);
                          return (
                            <ToggleButton
                              key={day}
                              label={`周${label}`}
                              size="sm"
                              isPressed={active}
                              isDisabled={saving}
                              onPressedChange={() => toggleWeekday(day)}
                            >
                              {label}
                            </ToggleButton>
                          );
                        })}
                      </Grid>
                    </VStack>
                  </Field>
                </>
              )}

              {kind === 'interval' && (
                <NumberInput
                  label="每隔多少分钟运行一次"
                  min={1}
                  isIntegerOnly
                  width="min(100%, 12rem)"
                  value={intervalMinutes}
                  isDisabled={saving}
                  onChange={(val) => setIntervalMinutes(Math.max(1, val))}
                  onEntryErrorChange={(error) => setInvalidInterval(Boolean(error))}
                  status={invalidInterval ? { type: 'error', message: '间隔分钟数须为正整数' } : undefined}
                />
              )}

              {kind === 'once' && (
                <div className="yys-form-columns">
                  <DateInput
                    label="执行日期"
                    placeholder="选择日期"
                    presentation={isPhone ? 'bottom-sheet' : undefined}
                    width="100%"
                    value={onceDate}
                    isDisabled={saving}
                    onChange={(value) => setRunAt((prev) => joinOnceDatetime(value, splitOnceDatetime(prev).time))}
                    onEntryErrorChange={(error) => setInvalidDate(Boolean(error))}
                    status={invalidDate ? { type: 'error', message: '请选择有效的执行日期' } : undefined}
                  />
                  <TimeInput
                    label="执行时间"
                    hourFormat="24h"
                    placeholder="选择时间"
                    presentation={isPhone ? 'bottom-sheet' : undefined}
                    width="100%"
                    value={onceTime}
                    isDisabled={saving}
                    onChange={(value) => setRunAt((prev) => joinOnceDatetime(splitOnceDatetime(prev).date, value))}
                    onEntryErrorChange={(error) => setInvalidOnceTime(Boolean(error))}
                    status={invalidOnceTime ? { type: 'error', message: '请输入有效的时间（例如 08:00）' } : undefined}
                  />
                </div>
              )}

              {canCutIn && (
                <CheckboxInput
                  label={canInterrupt ? '到点时允许插队' : '到点时排到队首'}
                  description={canInterrupt ? '在轮次间隙执行，完成后恢复原任务。' : '当前任务结束后优先运行。'}
                  value={cutIn}
                  isDisabled={saving}
                  onChange={setCutIn}
                />
              )}

              <details className="yys-settings-disclosure"><summary>调度时间窗与优先级</summary><div className="yys-form-columns">
                <Selector label="执行优先级" value={priority} options={[{value:'auto',label:'按任务选择'},...[1,2,3,4].map(n=>({value:String(n),label:'优先级 '+n}))]} onChange={setPriority} presentation={isPhone?'bottom-sheet':undefined}/>
                <TextInput label="窗口截止（HH:MM）" value={endTime} onChange={setEndTime} placeholder="例如 21:30"/>
                <TextInput label="相对截止（分钟）" value={deadline} inputMode="numeric" onChange={setDeadline} placeholder="1 至 1440"/>
                <TextInput label="窗前缓冲（分钟）" value={drain} inputMode="numeric" onChange={setDrain}/>
                {kind !== 'once' && <TextInput label="随机推迟（分钟）" value={jitter} inputMode="numeric" onChange={setJitter}
                  description="到点后随机推迟，不越过截止时间。"/>}
              </div></details>
              <Field
                label="失败后重试"
                description="间隔逐次加倍，最长 120 分钟。"
                isGroupLabel
                labelID={retryLabelId}
                descriptionID={retryDescriptionId}
                inputID={retryGroupId}
                width="100%"
              >
                <div
                  ref={retryGroupRef}
                  id={retryGroupId}
                  role="group"
                  aria-labelledby={retryLabelId}
                  aria-describedby={retryDescriptionId}
                >
                  <FormLayout direction={isPhone ? 'vertical' : 'horizontal'}>
                    <TextInput
                      label="次数（0 为不重试）"
                      htmlName="retry_limit"
                      inputMode="numeric"
                      value={retryLimit}
                      isDisabled={saving}
                      onChange={setRetryLimit}
                      status={showRetryErrors && parsedRetryLimit === undefined
                        ? { type: 'error', message: '请输入 0 到 5 的整数' } : undefined}
                      statusVariant="detached"
                    />
                    <TextInput
                      label="首次间隔（分钟）"
                      htmlName="retry_delay_minutes"
                      inputMode="numeric"
                      value={retryDelay}
                      isDisabled={saving}
                      onChange={setRetryDelay}
                      status={showRetryErrors && parsedRetryDelay === undefined
                        ? { type: 'error', message: '请输入 1 到 120 的整数' } : undefined}
                      statusVariant="detached"
                    />
                  </FormLayout>
                </div>
              </Field>
            </FormLayout>
          </LayoutContent>
        }
        footer={
          <LayoutFooter padding={4}>
            <div className="yys-footer-actions">
              <Button label="取消" variant="ghost" isDisabled={saving} onClick={() => setModalOpen(false)} />
              <Button
                label="保存"
                variant="primary"
                isDisabled={!selectedDeviceExists || Boolean(optionsError)}
                isLoading={saving}
                onClick={() => void handleSaveRule()}
              />
            </div>
          </LayoutFooter>
        }
      />
    </Dialog>
  );
}
