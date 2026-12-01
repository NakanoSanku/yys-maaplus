import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import type { ISODateString } from '@astryxdesign/core/Calendar';
import { Card } from '@astryxdesign/core/Card';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { DateInput } from '@astryxdesign/core/DateInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Field } from '@astryxdesign/core/Field';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Grid } from '@astryxdesign/core/Grid';
import { Heading } from '@astryxdesign/core/Heading';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { TimeInput, type ISOTimeString } from '@astryxdesign/core/TimeInput';
import { ToggleButton } from '@astryxdesign/core/ToggleButton';
import { Token } from '@astryxdesign/core/Token';
import { CalendarClock, Pencil, Plus, Trash2 } from 'lucide-react';
import { consoleApi } from '../api/client';
import type {
  Device,
  QueuePreset,
  ScheduleKind,
  ScheduleRule,
  SchedulesState,
  TaskCatalogEntry,
} from '../api/types';
import { cardTypesFromOptions } from '../components/BarrierCardPriorityField';
import {
  TaskChallengeFields,
  challengeValidationError,
  defaultMultiChoiceOptions,
  describeChallengeOptions,
} from '../components/TaskChallengeFields';
import { useDeviceTaskDefaultsState } from '../hooks/useDeviceTaskDefaults';
import { AstryxZhCnProvider } from '../i18n/zhCn';
import { formatActionableError, taskProgressUnit } from '../utils/labels';
import { formatScheduleRuleName } from '../utils/queuePlans';

// Tasks that can run in the middle of another task. Must match CUT_IN_KEYS in yys/tasks.py
// (tests/test_console_form_options.py compares the two).
export const CUT_IN_TASK_KEYS = new Set([
  'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration',
  'agency', 'mail', 'share', 'bond', 'shop', 'weekly_shop',
  'foster', 'bounty',
]);

const WEEKDAY_NAMES = ['一', '二', '三', '四', '五', '六', '日'];
const EVERY_DAY = [0, 1, 2, 3, 4, 5, 6];
const DEFAULT_TIME = '08:00' as ISOTimeString;
const WEEKDAY_SHORTCUTS = [
  { label: '每天', days: EVERY_DAY },
  { label: '工作日', days: [0, 1, 2, 3, 4] },
  { label: '周末', days: [5, 6] },
];

function defaultOnceDatetime(): string {
  const date = new Date(Date.now() + 30 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function normalizeTime(value: string): ISOTimeString | undefined {
  const m = /^(\d{1,2}):(\d{1,2})$/.exec(value.trim());
  if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) return undefined;
  return `${m[1].padStart(2, '0')}:${m[2].padStart(2, '0')}` as ISOTimeString;
}

function splitOnceDatetime(runAt: string): { date?: ISODateString; time?: ISOTimeString } {
  const normalized = runAt.trim().replace(' ', 'T');
  if (!normalized) return { date: undefined, time: undefined };
  const [datePart = '', timePart = ''] = normalized.split('T');
  const date = /^\d{4}-\d{2}-\d{2}$/.test(datePart) ? (datePart as ISODateString) : undefined;
  const time = normalizeTime(timePart.slice(0, 5));
  return { date, time };
}

function joinOnceDatetime(date?: string, time?: string): string {
  if (!date && !time) return '';
  return `${date ?? ''}T${time ?? ''}`;
}

/** Request from another page to open the schedule editor. */
export type ScheduleIntent =
  | { type: 'edit'; ruleId: string; nonce: number }
  | {
    type: 'create';
    deviceId: string;
    taskKey: string;
    times: number | null;
    options: Record<string, unknown>;
    nonce: number;
  };

interface WeekEntry {
  rule: ScheduleRule;
  time: string;
}

function startOfWeek(now: Date): Date {
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
  return start;
}

/** Daily rules and this week's one-off rules, grouped by weekday (0 = Monday). */
function buildWeek(rules: ScheduleRule[], now: Date): WeekEntry[][] {
  const days: WeekEntry[][] = Array.from({ length: 7 }, () => []);
  const weekStart = startOfWeek(now);
  const weekEnd = new Date(weekStart);
  weekEnd.setDate(weekEnd.getDate() + 7);
  const pad = (n: number) => String(n).padStart(2, '0');
  for (const rule of rules) {
    if (rule.kind === 'daily') {
      for (const day of rule.weekdays) days[day]?.push({ rule, time: rule.time_hhmm });
    } else if (rule.kind === 'once' && rule.run_at) {
      const at = new Date(rule.run_at);
      if (at >= weekStart && at < weekEnd) {
        days[(at.getDay() + 6) % 7].push({ rule, time: `${pad(at.getHours())}:${pad(at.getMinutes())}` });
      }
    }
  }
  for (const day of days) day.sort((a, b) => a.time.localeCompare(b.time));
  return days;
}

function describeTiming(rule: ScheduleRule): string {
  if (rule.kind === 'daily') {
    const days = rule.weekdays.length === 7
      ? '每天'
      : `每周${rule.weekdays.map((d) => WEEKDAY_NAMES[d] ?? d).join('、')}`;
    return `${days} ${rule.time_hhmm}`;
  }
  if (rule.kind === 'interval') {
    return `每隔 ${rule.interval_minutes} 分钟`;
  }
  return rule.run_at ? `单次 ${rule.run_at.replace('T', ' ').slice(0, 16)}` : '单次执行';
}

export interface SchedulesViewProps {
  devices: Device[];
  selectedDeviceId: string;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  schedules: SchedulesState;
  isPhone: boolean;
  intent?: ScheduleIntent;
  onIntentHandled?: () => void;
  onRuleCreated: (rule: ScheduleRule) => void;
  onRuleEnabled: (rule: ScheduleRule) => void;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function SchedulesView({
  devices,
  selectedDeviceId,
  tasks,
  presets,
  schedules,
  isPhone,
  intent,
  onIntentHandled,
  onRuleCreated,
  onRuleEnabled,
  onRefresh,
  onNotify,
}: SchedulesViewProps) {
  const activeDeviceId = devices.some((d) => d.id === selectedDeviceId)
    ? selectedDeviceId
    : (devices[0]?.id ?? '');

  const deviceNameById = useMemo(() => new Map(devices.map((d) => [d.id, d.name])), [devices]);
  const taskByKey = useMemo(() => new Map(tasks.map((t) => [t.key, t])), [tasks]);
  const presetById = useMemo(() => new Map(presets.map((p) => [p.id, p])), [presets]);

  const [clearingMissed, setClearingMissed] = useState(false);
  const [togglingId, setTogglingId] = useState('');
  const [deletingId, setDeletingId] = useState('');

  // Modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [modalSession, setModalSession] = useState(0);
  const [editingId, setEditingId] = useState('');
  const [targetType, setTargetType] = useState<'task' | 'preset'>('task');
  const [targetKey, setTargetKey] = useState('mail');
  const [deviceId, setDeviceId] = useState(activeDeviceId);
  const [kind, setKind] = useState<ScheduleKind>('daily');
  const [timeHhmm, setTimeHhmm] = useState<ISOTimeString | undefined>(DEFAULT_TIME);
  const [weekdays, setWeekdays] = useState<number[]>(EVERY_DAY);
  const [intervalMinutes, setIntervalMinutes] = useState<number>(120);
  const [runAt, setRunAt] = useState(defaultOnceDatetime);
  const [times, setTimes] = useState<string>('');
  const [cutIn, setCutIn] = useState(false);
  // Task options brought into the form or edited there; only sent for that task.
  const [carriedParams, setCarriedParams] = useState<{ key: string; times: number | null; options: Record<string, unknown> }>();
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');
  const [invalidTime, setInvalidTime] = useState(false);
  const [invalidInterval, setInvalidInterval] = useState(false);
  const [invalidDate, setInvalidDate] = useState(false);
  const [invalidOnceTime, setInvalidOnceTime] = useState(false);
  const handledIntent = useRef<number | undefined>(undefined);
  const kindControlId = useId();
  const kindLabelId = useId();
  const weekdaysGroupId = useId();
  const weekdaysLabelId = useId();

  const openCreate = () => {
    setEditingId('');
    setTargetType('task');
    setTargetKey(taskByKey.has('mail') ? 'mail' : (tasks[0]?.key ?? ''));
    setDeviceId(activeDeviceId);
    setKind('daily');
    setTimeHhmm(DEFAULT_TIME);
    setWeekdays(EVERY_DAY);
    setIntervalMinutes(120);
    setRunAt(defaultOnceDatetime());
    setTimes('');
    setCutIn(false);
    setCarriedParams(undefined);
    setFormError('');
    setInvalidTime(false);
    setInvalidInterval(false);
    setInvalidDate(false);
    setInvalidOnceTime(false);
    setModalSession((n) => n + 1);
    setModalOpen(true);
  };

  const openCreateFrom = (prefill: Extract<ScheduleIntent, { type: 'create' }>) => {
    if (!deviceNameById.has(prefill.deviceId)) {
      onNotify('来源模拟器已移除，无法从该队列任务创建定时。', true);
      return;
    }
    openCreate();
    setTargetKey(prefill.taskKey);
    setDeviceId(prefill.deviceId);
    setTimes(prefill.times != null ? String(prefill.times) : '');
    setCarriedParams({ key: prefill.taskKey, times: prefill.times, options: prefill.options ?? {} });
  };

  const openEdit = (rule: ScheduleRule) => {
    setEditingId(rule.id);
    setTargetType(rule.target_type);
    setTargetKey(rule.target_key);
    setDeviceId(rule.device_id || activeDeviceId);
    setKind(rule.kind);
    setTimeHhmm(normalizeTime(rule.time_hhmm) ?? DEFAULT_TIME);
    setWeekdays(rule.weekdays.length ? rule.weekdays : EVERY_DAY);
    setIntervalMinutes(rule.interval_minutes || 120);
    setRunAt(rule.run_at || defaultOnceDatetime());
    setTimes(rule.times != null ? String(rule.times) : '');
    setCutIn(Boolean(rule.cut_in));
    setCarriedParams(rule.target_type === 'task'
      ? { key: rule.target_key, times: rule.times, options: rule.options ?? {} }
      : undefined);
    setFormError('');
    setInvalidTime(false);
    setInvalidInterval(false);
    setInvalidDate(false);
    setInvalidOnceTime(false);
    setModalSession((n) => n + 1);
    setModalOpen(true);
  };

  useEffect(() => {
    if (!intent || handledIntent.current === intent.nonce) return;
    handledIntent.current = intent.nonce;
    if (intent.type === 'edit') {
      const rule = schedules.rules.find((r) => r.id === intent.ruleId);
      if (rule) openEdit(rule);
      else onNotify('该定时规则已不存在。', true);
    } else {
      openCreateFrom(intent);
    }
    onIntentHandled?.();
    // Consume the intent against the rules and devices available when it arrives.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [intent]);

  const week = useMemo(() => buildWeek(schedules.rules, new Date()), [schedules.rules]);
  const hasWeekEntries = week.some((day) => day.length > 0);
  const intervalRules = schedules.rules.filter((r) => r.kind === 'interval');
  const todayIndex = (new Date().getDay() + 6) % 7;
  const targetLabel = (rule: ScheduleRule) => (rule.target_type === 'task'
    ? (taskByKey.get(rule.target_key)?.name ?? rule.target_key)
    : (presetById.get(rule.target_key)?.name ?? rule.target_key));
  const ruleDisplayName = (rule: ScheduleRule) => (
    rule.target_type === 'preset' ? formatScheduleRuleName(rule, targetLabel(rule)) : rule.name
  );
  const ruleDeviceName = (rule: ScheduleRule) => devices.length > 1
    ? (deviceNameById.get(rule.device_id) ?? '未知模拟器')
    : '';

  const selectedTask = targetType === 'task' ? taskByKey.get(targetKey) : undefined;
  const canCutIn = targetType === 'preset' || CUT_IN_TASK_KEYS.has(targetKey);
  const selectedDeviceExists = deviceNameById.has(deviceId);
  const carried = targetType === 'task' && carriedParams?.key === targetKey ? carriedParams : undefined;
  const shopTask = selectedTask?.key === 'weekly_shop' ? selectedTask : undefined;
  const taskOptions = carried?.options ?? (shopTask ? defaultMultiChoiceOptions(shopTask) : undefined);
  const shopDefaultsState = useDeviceTaskDefaultsState(
    modalOpen && shopTask && selectedDeviceExists && taskOptions?.selected_products === undefined ? deviceId : undefined,
  );
  const shopDefaults = shopDefaultsState.value?.weekly_shop;
  const shopDefaultsUnavailable = shopDefaultsState.status === 'error' && !shopDefaults;
  const optionsError = challengeValidationError(shopTask, taskOptions, true, shopDefaults);
  const carriedSummary = describeChallengeOptions(selectedTask, carried?.options);
  const cardTypes = cardTypesFromOptions(carried?.options);
  if (cardTypes?.length) carriedSummary.push(cardTypes.join(' → '));
  const carriedOptionCount = Object.keys(carried?.options ?? {}).length;
  if (carriedOptionCount && !carriedSummary.length) carriedSummary.push(`${carriedOptionCount} 项任务选项`);
  if (selectedTask?.takes_times && carried?.times != null && times === String(carried.times)) {
    carriedSummary.unshift(`${carried.times} ${taskProgressUnit(targetKey)}`);
  }

  const { date: onceDate, time: onceTime } = splitOnceDatetime(runAt);

  const handleSaveRule = async () => {
    if (saving || !selectedDeviceExists || !targetKey || optionsError) return;
    const editingRule = editingId ? schedules.rules.find((rule) => rule.id === editingId) : undefined;
    if (editingId && !editingRule) {
      setFormError('该定时规则已不存在。');
      return;
    }
    if (kind === 'daily' && (!timeHhmm || invalidTime || weekdays.length === 0)) {
      setFormError('请输入有效的时间（例如 08:00）并至少选择一天');
      return;
    }
    if (kind === 'interval' && (invalidInterval || !Number.isSafeInteger(intervalMinutes) || intervalMinutes < 1)) {
      setFormError('间隔分钟数须为正整数');
      return;
    }
    if (kind === 'once' && (!onceDate || !onceTime || invalidDate || invalidOnceTime)) {
      setFormError('请选择有效的执行日期和时间');
      return;
    }
    let parsedTimes: number | null = null;
    if (targetType === 'task' && selectedTask?.takes_times && times.trim()) {
      const n = Number(times.trim());
      if (!/^\d+$/.test(times.trim()) || !Number.isSafeInteger(n) || n < 1) {
        setFormError('次数须为正整数（留空按默认次数）');
        return;
      }
      parsedTimes = n;
    }

    const chosenTargetLabel = targetType === 'task'
      ? (selectedTask?.name ?? targetKey)
      : (presetById.get(targetKey)?.name ?? targetKey);
    const autoName = kind === 'daily'
      ? `${timeHhmm} ${chosenTargetLabel}`
      : kind === 'interval'
        ? `每${intervalMinutes}分 ${chosenTargetLabel}`
        : `单次 ${chosenTargetLabel}`;

    setSaving(true);
    setFormError('');
    try {
      const saved = await consoleApi.upsertSchedule({
        id: editingId || undefined,
        name: autoName,
        device_id: deviceId,
        kind,
        time_hhmm: timeHhmm ?? DEFAULT_TIME,
        weekdays: weekdays.length ? weekdays : EVERY_DAY,
        interval_minutes: intervalMinutes,
        run_at: kind === 'once' ? `${onceDate}T${onceTime}` : '',
        target_type: targetType,
        target_key: targetKey,
        times: targetType === 'task' ? (selectedTask?.takes_times ? parsedTimes : 1) : null,
        auto_start: editingRule?.auto_start ?? true,
        cut_in: canCutIn && cutIn,
        ...(taskOptions && Object.keys(taskOptions).length ? { options: taskOptions } : {}),
        enabled: editingRule?.enabled ?? true,
      });
      if (!editingId && saved.id) onRuleCreated(saved);
      setModalOpen(false);
      await onRefresh();
      onNotify(editingId ? '定时已更新' : '定时已创建');
    } catch (err) {
      setFormError(formatActionableError(err, '保存定时失败'));
    } finally {
      setSaving(false);
    }
  };

  const handleToggleRule = async (rule: ScheduleRule, enabled: boolean) => {
    if (togglingId) return;
    setTogglingId(rule.id);
    try {
      const saved = await consoleApi.setScheduleEnabled(rule.id, enabled);
      onRuleEnabled(saved);
    } catch (err) {
      onNotify(formatActionableError(err, '切换状态失败'), true);
    } finally {
      setTogglingId('');
    }
  };

  const handleDeleteRule = async (ruleId: string) => {
    if (deletingId) return;
    setDeletingId(ruleId);
    try {
      await consoleApi.deleteSchedule(ruleId);
      await onRefresh();
      onNotify('定时已删除');
    } catch (err) {
      onNotify(formatActionableError(err, '删除失败'), true);
    } finally {
      setDeletingId('');
    }
  };

  const handleClearMissed = async () => {
    setClearingMissed(true);
    try {
      await consoleApi.clearMissedSchedules();
      await onRefresh();
    } catch (err) {
      onNotify(formatActionableError(err), true);
    } finally {
      setClearingMissed(false);
    }
  };

  const targetOptions = useMemo(() => {
    const taskOpts = tasks.filter((t) => !t.internal).map((t) => ({ value: `task:${t.key}`, label: t.name }));
    const customPresets = presets
      .map((p) => ({ value: `preset:${p.id}`, label: `方案 · ${p.name}` }));
    return [...taskOpts, ...customPresets];
  }, [tasks, presets]);

  const toggleWeekday = (day: number) => {
    setWeekdays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day].sort((a, b) => a - b),
    );
  };

  const createButton = (
    <Button
      label="新建定时"
      variant="primary"
      size="sm"
      icon={<Plus size={15} />}
      isDisabled={devices.length === 0}
      onClick={openCreate}
    />
  );

  const showWeekBody = hasWeekEntries || intervalRules.length === 0;

  return (
    <AstryxZhCnProvider>
      <VStack gap={3} maxWidth={1040} data-testid="schedules-view">
      {schedules.missed.length > 0 && (
        <Banner
          status="warning"
          container="card"
          collapsible={false}
          title={`有 ${schedules.missed.length} 条定时未能按时执行`}
          description={schedules.missed.map((m) => m.reason ? `${m.name}：${m.reason}` : m.name).join('；')}
          endContent={
            <Button
              label="知道了"
              size="sm"
              variant="ghost"
              isLoading={clearingMissed}
              onClick={() => void handleClearMissed()}
            />
          }
        />
      )}

      {schedules.rules.length > 0 && (
        <Card padding={0} data-testid="schedule-week" role="region" aria-label="本周计划">
          <Layout
            height="auto"
            defaultHasDividers={showWeekBody}
            header={
              <LayoutHeader padding={4}>
                <HStack justify="between" align="center" gap={2} wrap="wrap">
                  <Heading level={2}>本周</Heading>
                  {intervalRules.length > 0 && (
                    <HStack gap={1.5} wrap="wrap" align="center">
                      {intervalRules.map((rule) => (
                        <Token
                          key={rule.id}
                          size="sm"
                          color={rule.enabled ? (rule.cut_in ? 'blue' : 'default') : 'gray'}
                          className={rule.enabled ? undefined : 'yys-schedule-token-paused'}
                          label={[`每 ${rule.interval_minutes} 分`, targetLabel(rule), ruleDeviceName(rule)].filter(Boolean).join(' · ')}
                          onClick={() => openEdit(rule)}
                        />
                      ))}
                    </HStack>
                  )}
                </HStack>
              </LayoutHeader>
            }
            content={
              showWeekBody ? (
                <LayoutContent padding={4} isScrollable={false}>
                  {hasWeekEntries ? (
                    isPhone ? (
                      <VStack gap={2} data-testid="schedule-week-agenda">
                        {week.map((entries, day) => {
                          const isToday = day === todayIndex;
                          if (entries.length === 0 && !isToday) return null;
                          return (
                            <div
                              key={day}
                              className={`yys-schedule-week-day${isToday ? ' is-today' : ''}`}
                            >
                              <div className="yys-schedule-week-day-head">
                                <span className="yys-schedule-week-day-name">周{WEEKDAY_NAMES[day]}</span>
                                {isToday && <Token size="sm" color="blue" label="今天" />}
                              </div>
                              {entries.length === 0 ? (
                                <Text type="supporting">今日暂无定时</Text>
                              ) : (
                                entries.map(({ rule, time }) => (
                                  <button
                                    key={`${rule.id}-${time}`}
                                    type="button"
                                    className={`yys-schedule-week-chip${rule.enabled ? '' : ' is-paused'}${rule.cut_in ? ' is-cut-in' : ''}`}
                                    title={ruleDisplayName(rule)}
                                    onClick={() => openEdit(rule)}
                                  >
                                    <span className="yys-schedule-week-chip-time">{time}</span>
                                    <span>{targetLabel(rule)}</span>
                                    {ruleDeviceName(rule) && (
                                      <span className="yys-schedule-week-chip-meta">{ruleDeviceName(rule)}</span>
                                    )}
                                  </button>
                                ))
                              )}
                            </div>
                          );
                        })}
                      </VStack>
                    ) : (
                      <div className="yys-schedule-week-grid">
                        {week.map((entries, day) => {
                          const isToday = day === todayIndex;
                          return (
                            <div
                              key={day}
                              className={`yys-schedule-week-day${isToday ? ' is-today' : ''}${entries.length === 0 ? ' is-empty' : ''}`}
                            >
                              <div className="yys-schedule-week-day-head">
                                <span className="yys-schedule-week-day-name">周{WEEKDAY_NAMES[day]}</span>
                                {isToday && <Token size="sm" color="blue" label="今天" />}
                              </div>
                              {entries.map(({ rule, time }) => (
                                <button
                                  key={`${rule.id}-${time}`}
                                  type="button"
                                  className={`yys-schedule-week-chip${rule.enabled ? '' : ' is-paused'}${rule.cut_in ? ' is-cut-in' : ''}`}
                                  title={ruleDisplayName(rule)}
                                  onClick={() => openEdit(rule)}
                                >
                                  <span className="yys-schedule-week-chip-time">{time}</span>
                                  <span>{targetLabel(rule)}</span>
                                  {ruleDeviceName(rule) && (
                                    <span className="yys-schedule-week-chip-meta">{ruleDeviceName(rule)}</span>
                                  )}
                                </button>
                              ))}
                            </div>
                          );
                        })}
                      </div>
                    )
                  ) : (
                    <Text type="supporting">本周暂无按日期安排的任务。</Text>
                  )}
                </LayoutContent>
              ) : undefined
            }
          />
        </Card>
      )}

      <Card padding={0}>
        <Layout
          height="auto"
          defaultHasDividers
          header={
            <LayoutHeader padding={4}>
              <HStack justify="between" align="center" gap={2} wrap="wrap">
                <Heading level={2}>定时开跑</Heading>
                {schedules.rules.length > 0 && createButton}
              </HStack>
            </LayoutHeader>
          }
          content={
            <LayoutContent padding={4} isScrollable={false}>
              {schedules.rules.length === 0 ? (
                <EmptyState
                  title="还没有定时任务"
                  description={devices.length === 0 ? '连接模拟器后即可新建定时。' : undefined}
                  icon={<CalendarClock size={24} aria-hidden="true" />}
                  actions={createButton}
                  isCompact
                />
              ) : (
                <List edge="flush" hasDividers aria-label="定时开跑">
                  {schedules.rules.map((rule) => {
                    const devName = ruleDeviceName(rule);
                    const description = [
                      describeTiming(rule),
                      rule.times && rule.times > 1 ? `${rule.times} 次` : '',
                      devName,
                      rule.enabled && rule.next_run_at ? `下次 ${rule.next_run_at.replace('T', ' ').slice(5, 16)}` : '',
                    ].filter(Boolean).join(' · ');
                    return (
                      <ListItem
                        key={rule.id}
                        align="center"
                        label={
                          <HStack gap={1.5} align="center" wrap="wrap">
                            <Text weight="semibold" color={rule.enabled ? 'primary' : 'secondary'}>
                              {targetLabel(rule)}
                            </Text>
                            {!rule.enabled && <Token size="sm" color="gray" label="已暂停" />}
                            {rule.cut_in && <Token size="sm" color="blue" label="插队" />}
                          </HStack>
                        }
                        description={description}
                        endContent={
                          <HStack gap={1} align="center">
                            <Switch
                              label={`开关 ${ruleDisplayName(rule)}`}
                              isLabelHidden
                              value={rule.enabled}
                              isDisabled={togglingId === rule.id}
                              onChange={(val) => void handleToggleRule(rule, val)}
                            />
                            <IconButton
                              label={`编辑 ${ruleDisplayName(rule)}`}
                              tooltip="编辑定时"
                              icon={<Pencil size={14} />}
                              size="sm"
                              variant="ghost"
                              onClick={() => openEdit(rule)}
                            />
                            <IconButton
                              label={`删除 ${ruleDisplayName(rule)}`}
                              tooltip="删除定时"
                              icon={<Trash2 size={14} />}
                              size="sm"
                              variant="ghost"
                              isDisabled={deletingId === rule.id}
                              onClick={() => void handleDeleteRule(rule.id)}
                            />
                          </HStack>
                        }
                      />
                    );
                  })}
                </List>
              )}
            </LayoutContent>
          }
        />
      </Card>

      <Dialog
        isOpen={modalOpen}
        onOpenChange={(open) => {
          if (!open && !saving) setModalOpen(false);
        }}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : '480px'}
        maxHeight={isPhone ? undefined : '86vh'}
        purpose="form"
        data-testid="schedule-modal"
      >
        <Layout
          height="fill"
          defaultHasDividers
          header={
            <DialogHeader
              title={editingId ? '编辑定时' : '新建定时'}
              onOpenChange={(open) => {
                if (!open && !saving) setModalOpen(false);
              }}
            />
          }
          content={
            <LayoutContent padding={4} isScrollable label="定时规则表单">
              <FormLayout key={modalSession} direction="vertical">
                {(formError || optionsError) && <Banner status="error" role="alert" title={formError || optionsError} />}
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
                    setTargetType(val.slice(0, idx) as 'task' | 'preset');
                    setTargetKey(val.slice(idx + 1));
                    setTimes('');
                    setCutIn(false);
                    setCarriedParams(undefined);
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
                    onChange={setDeviceId}
                  />
                )}

                {targetType === 'task' && selectedTask?.takes_times && (
                  <TextInput
                    label={`${selectedTask.times_label || '运行次数'}（留空按默认）`}
                    inputMode="numeric"
                    placeholder="默认"
                    width="100%"
                    value={times}
                    isDisabled={saving}
                    onChange={setTimes}
                  />
                )}

                {shopTask && (
                  shopDefaultsState.status === 'loading' && !shopDefaults
                    ? <Text type="supporting" role="status">正在读取设备商品清单…</Text>
                    : <>
                      {shopDefaultsUnavailable && (
                        <Banner status="warning" title="设备商品清单暂不可用" description="可勾选商品为这条定时任务指定购买清单。" />
                      )}
                      <TaskChallengeFields
                        task={shopTask}
                        options={shopDefaultsUnavailable ? { selected_products: [] } : taskOptions}
                        defaults={shopDefaults}
                        onChange={(options) => setCarriedParams({ key: shopTask.key, times: null, options })}
                        isPhone={isPhone}
                        inFormLayout
                        disabled={saving}
                      />
                    </>
                )}

                {!shopTask && carriedSummary.length > 0 && (
                  <Card variant="muted" padding={3}>
                    <HStack justify="between" align="center" gap={2} wrap="wrap">
                      <VStack gap={0.5}>
                        <Text type="label" weight="semibold">带入的任务参数</Text>
                        <Text type="supporting">{carriedSummary.join(' · ')}</Text>
                      </VStack>
                      {carriedOptionCount > 0 && carried && (
                        <Button
                          label="清除带入选项"
                          variant="ghost"
                          size="sm"
                          isDisabled={saving}
                          onClick={() => setCarriedParams({ ...carried, options: {} })}
                        />
                      )}
                    </HStack>
                  </Card>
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
                      width={isPhone ? '100%' : 160}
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
                    width={isPhone ? '100%' : 160}
                    value={intervalMinutes}
                    isDisabled={saving}
                    onChange={(val) => setIntervalMinutes(Math.max(1, val))}
                    onEntryErrorChange={(error) => setInvalidInterval(Boolean(error))}
                    status={invalidInterval ? { type: 'error', message: '间隔分钟数须为正整数' } : undefined}
                  />
                )}

                {kind === 'once' && (
                  <>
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
                      width={isPhone ? '100%' : 160}
                      value={onceTime}
                      isDisabled={saving}
                      onChange={(value) => setRunAt((prev) => joinOnceDatetime(splitOnceDatetime(prev).date, value))}
                      onEntryErrorChange={(error) => setInvalidOnceTime(Boolean(error))}
                      status={invalidOnceTime ? { type: 'error', message: '请输入有效的时间（例如 08:00）' } : undefined}
                    />
                  </>
                )}

                {canCutIn && (
                  <CheckboxInput
                    label={targetType === 'preset'
                      ? '到点时排到队首（当前任务结束后优先运行）'
                      : '到点时允许插队（轮次间隙执行，结束后恢复）'}
                    value={cutIn}
                    isDisabled={saving}
                    onChange={setCutIn}
                  />
                )}
              </FormLayout>
            </LayoutContent>
          }
          footer={
            <LayoutFooter padding={4}>
              <HStack justify="end" gap={2} width="100%">
                <Button label="取消" variant="ghost" isDisabled={saving} onClick={() => setModalOpen(false)} />
                <Button
                  label="保存"
                  variant="primary"
                  isDisabled={!selectedDeviceExists || Boolean(optionsError)}
                  isLoading={saving}
                  onClick={() => void handleSaveRule()}
                />
              </HStack>
            </LayoutFooter>
          }
        />
      </Dialog>
      </VStack>
    </AstryxZhCnProvider>
  );
}

export default SchedulesView;
