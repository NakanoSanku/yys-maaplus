import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { accountResource } from '../hooks/useDeviceResource';
import { type ISOTimeString } from '@astryxdesign/core/TimeInput';
import { consoleApi } from '../api/client';
import type { QueuePreset, ScheduleKind, ScheduleRule, TaskCatalogEntry } from '../api/types';
import { readBarrierCardPriority } from '../components/BarrierCardPriorityField';
import {
  challengeValidationError,
  defaultMultiChoiceOptions,
  hasChallengeDefaults,
  usesTaskTimes,
} from '../components/TaskChallengeFields';
import { readTaskRunOptions } from '../components/TaskRunOptionsFields';
import { useDeviceTaskDefaultsState } from '../hooks/useDeviceTaskDefaults';
import { formatActionableError } from '../utils/labels';
import {
  EVERY_DAY,
  DEFAULT_TIME,
  DEFAULT_RETRY_LIMIT,
  DEFAULT_RETRY_DELAY,
  MAX_RETRY_LIMIT,
  MAX_RETRY_DELAY,
  defaultOnceDatetime,
  normalizeTime,
  splitOnceDatetime,
  parseBoundedInteger,
} from './scheduleTiming';
import { type ScheduleIntent, type SchedulesViewProps } from './SchedulesView';

type ScheduleEditorOptions = Pick<SchedulesViewProps,
  'tasks' | 'presets' | 'schedules' | 'intent' | 'onIntentHandled' | 'onNavigationDirty' | 'onNotify' | 'onRuleCreated' | 'onRefresh'
> & {
  activeDeviceId: string;
  deviceNameById: Map<string, string>;
  taskByKey: Map<string, TaskCatalogEntry>;
  presetById: Map<string, QueuePreset>;
  isDefaultCutIn: (key: string) => boolean;
};

export function useScheduleEditor({tasks, presets, schedules, intent, onIntentHandled, onNavigationDirty,
  onNotify, onRuleCreated, onRefresh, activeDeviceId, deviceNameById, taskByKey, presetById, isDefaultCutIn}: ScheduleEditorOptions) {
  const [ruleName, setRuleName] = useState('');
  const [autoStart, setAutoStart] = useState(true);

  // Modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [modalSession, setModalSession] = useState(0);
  const [editingId, setEditingId] = useState('');
  const [targetType, setTargetType] = useState<'task' | 'preset'>('task');
  const [targetKey, setTargetKey] = useState('mail');
  const [deviceId, setDeviceId] = useState(activeDeviceId);
  const [accountId, setAccountId] = useState('');
  const [kind, setKind] = useState<ScheduleKind>('daily');
  const [timeHhmm, setTimeHhmm] = useState<ISOTimeString | undefined>(DEFAULT_TIME);
  const [weekdays, setWeekdays] = useState<number[]>(EVERY_DAY);
  const [intervalMinutes, setIntervalMinutes] = useState<number>(120);
  const [runAt, setRunAt] = useState(defaultOnceDatetime);
  const [times, setTimes] = useState<string>('');
  const [cutIn, setCutIn] = useState(false);
  const [priority, setPriority] = useState('auto'), [endTime, setEndTime] = useState('');
  const [deadline, setDeadline] = useState(''), [drain, setDrain] = useState('3'), [jitter, setJitter] = useState('0');
  const [retryLimit, setRetryLimit] = useState(String(DEFAULT_RETRY_LIMIT));
  const [retryDelay, setRetryDelay] = useState(String(DEFAULT_RETRY_DELAY));
  const [showRetryErrors, setShowRetryErrors] = useState(false);
  const [taskOptions, setTaskOptions] = useState<Record<string, unknown>>({});
  const [cardPriority, setCardPriority] = useState(() => readBarrierCardPriority());
  const [optionsEdited, setOptionsEdited] = useState(false);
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
  const retryGroupId = useId();
  const retryLabelId = useId();
  const retryDescriptionId = useId();
  const retryGroupRef = useRef<HTMLDivElement>(null);

  const draftSignature = JSON.stringify([ruleName, autoStart, targetType, targetKey, deviceId, accountId, kind, timeHhmm, weekdays, intervalMinutes, runAt, times, cutIn, priority, endTime, deadline, drain, jitter, retryLimit, retryDelay, optionsEdited ? taskOptions : null, cardPriority]);
  const baseline = useRef<{ session: number; value: string }>(undefined);
  useEffect(() => {
    if (modalOpen && baseline.current?.session !== modalSession) baseline.current = { session: modalSession, value: draftSignature };
    onNavigationDirty?.(modalOpen && draftSignature !== baseline.current?.value);
    return () => onNavigationDirty?.(false);
  }, [draftSignature, modalOpen, modalSession, onNavigationDirty]);

  const loadTaskOptions = (key: string, options?: Record<string, unknown>) => {
    const task = taskByKey.get(key);
    setTaskOptions(options ?? (task ? defaultMultiChoiceOptions(task) : {}));
    setCardPriority(readBarrierCardPriority(options));
    setOptionsEdited(false);
  };

  const openCreate = () => {
    const key = taskByKey.has('mail') ? 'mail' : (tasks[0]?.key ?? '');
    setEditingId('');
    setRuleName('');
    setAutoStart(true);
    setTargetType('task');
    setTargetKey(key);
    setDeviceId(activeDeviceId);
    setAccountId('');
    setKind('daily');
    setTimeHhmm(DEFAULT_TIME);
    setWeekdays(EVERY_DAY);
    setIntervalMinutes(120);
    setRunAt(defaultOnceDatetime());
    setTimes('');
    setCutIn(isDefaultCutIn(key));
    setPriority('auto'); setEndTime(''); setDeadline(''); setDrain('3'); setJitter('0');
    setRetryLimit(String(DEFAULT_RETRY_LIMIT));
    setRetryDelay(String(DEFAULT_RETRY_DELAY));
    setShowRetryErrors(false);
    loadTaskOptions(key);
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
    setTargetType(prefill.targetType ?? 'task');
    setTargetKey(prefill.taskKey);
    setCutIn(isDefaultCutIn(prefill.taskKey));
    setDeviceId(prefill.deviceId);
    setAccountId(prefill.accountId ?? '');
    setTimes(prefill.times != null ? String(prefill.times) : '');
    loadTaskOptions(prefill.taskKey, prefill.options ?? {});
  };

  const openEdit = (rule: ScheduleRule) => {
    setEditingId(rule.id);
    setRuleName(rule.name);
    setAutoStart(rule.auto_start);
    setTargetType(rule.target_type);
    setTargetKey(rule.target_key);
    setDeviceId(rule.device_id || activeDeviceId);
    setAccountId(rule.account_id ?? '');
    setKind(rule.kind);
    setTimeHhmm(normalizeTime(rule.time_hhmm) ?? DEFAULT_TIME);
    setWeekdays(rule.weekdays.length ? rule.weekdays : EVERY_DAY);
    setIntervalMinutes(rule.interval_minutes || 120);
    setRunAt(rule.run_at || defaultOnceDatetime());
    setTimes(rule.times != null ? String(rule.times) : '');
    setCutIn(Boolean(rule.cut_in));
    setPriority(rule.priority && !rule.priority_is_default ? String(rule.priority) : 'auto'); setEndTime(rule.window_end_hhmm || '');
    setDeadline(rule.deadline_minutes == null ? '' : String(rule.deadline_minutes)); setDrain(String(rule.drain_minutes ?? 3)); setJitter(String(rule.jitter_minutes ?? 0));
    setRetryLimit(String(rule.retry_limit ?? DEFAULT_RETRY_LIMIT));
    setRetryDelay(String(rule.retry_delay_minutes ?? DEFAULT_RETRY_DELAY));
    setShowRetryErrors(false);
    loadTaskOptions(rule.target_type === 'task' ? rule.target_key : '', rule.options ?? {});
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

  const selectedTask = targetType === 'task' ? taskByKey.get(targetKey) : undefined;
  const canInterrupt = targetType === 'task' && Boolean(taskByKey.get(targetKey)?.supports_cut_in);
  const canCutIn = canInterrupt || targetType === 'preset';
  const selectedDeviceExists = deviceNameById.has(deviceId);
  const inheritsShopProducts = selectedTask?.key === 'weekly_shop' && taskOptions.selected_products === undefined;
  const defaultsState = useDeviceTaskDefaultsState(
    modalOpen && selectedDeviceExists && hasChallengeDefaults(selectedTask)
      && (selectedTask?.key !== 'weekly_shop' || inheritsShopProducts) ? accountResource(deviceId, accountId) : undefined,
  );
  const taskDefaults = selectedTask ? defaultsState.value?.[selectedTask.key] : undefined;
  const defaultsUnavailable = defaultsState.status === 'error' && !taskDefaults;
  const loadingDefaults = defaultsState.status === 'loading' && !taskDefaults;
  const takesTimes = usesTaskTimes(selectedTask, taskOptions, taskDefaults);
  const optionsError = challengeValidationError(selectedTask, taskOptions, true, taskDefaults);

  const { date: onceDate, time: onceTime } = splitOnceDatetime(runAt);
  const parsedRetryLimit = parseBoundedInteger(retryLimit, 0, MAX_RETRY_LIMIT);
  const parsedRetryDelay = parseBoundedInteger(retryDelay, 1, MAX_RETRY_DELAY);

  const handleSaveRule = async () => {
    if (saving || !selectedDeviceExists || !targetKey || optionsError) return;
    const absolute = endTime.trim();
    if ((absolute && !/^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(absolute)) || (deadline && parseBoundedInteger(deadline, 1, 1440) === undefined)
        || parseBoundedInteger(drain, 0, 60) === undefined || parseBoundedInteger(jitter, 0, 60) === undefined) {
      setFormError('请检查截止时间、相对截止（1 至 1440 分钟）、缓冲和随机推迟（0 至 60 分钟）'); return;
    }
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
    if (parsedRetryLimit === undefined || parsedRetryDelay === undefined) {
      setShowRetryErrors(true);
      const name = parsedRetryLimit === undefined ? 'retry_limit' : 'retry_delay_minutes';
      retryGroupRef.current?.querySelector<HTMLInputElement>(`input[name="${name}"]`)?.focus();
      return;
    }
    let parsedTimes: number | null = null;
    if (takesTimes && times.trim()) {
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
    // Editing only the timing should preserve older overrides, including those hidden by current defaults.
    const options = selectedTask && optionsEdited
      ? readTaskRunOptions(selectedTask, taskOptions, cardPriority, taskDefaults)
      : taskOptions;

    setSaving(true);
    setFormError('');
    try {
      const saved = await consoleApi.upsertSchedule({
        id: editingId || undefined,
        name: ruleName.trim() || autoName,
        device_id: deviceId,
        kind,
        time_hhmm: timeHhmm ?? DEFAULT_TIME,
        weekdays: weekdays.length ? weekdays : EVERY_DAY,
        interval_minutes: intervalMinutes,
        run_at: kind === 'once' ? runAt : '',
        target_type: targetType,
        ...(accountId || schedules.rules.some((rule) => rule.id === editingId && rule.account_id) ? { account_id: accountId } : {}),
        target_key: targetKey,
        times: targetType === 'task' ? (takesTimes ? parsedTimes : 1) : null,
        auto_start: autoStart,
        ...(priority !== 'auto' || (editingRule?.priority != null && !editingRule.priority_is_default)
          ? {priority: priority === 'auto' ? null : Number(priority)} : {}),
        ...(absolute || editingRule?.window_end_hhmm ? {window_end_hhmm:absolute} : {}),
        ...(deadline || editingRule?.deadline_minutes != null ? {deadline_minutes:deadline ? Number(deadline) : null} : {}),
        ...(Number(drain) !== 3 || editingRule?.drain_minutes != null ? {drain_minutes:Number(drain)} : {}),
        ...(Number(jitter) !== 0 || editingRule?.jitter_minutes ? {jitter_minutes:Number(jitter)} : {}),
        retry_limit: parsedRetryLimit,
        retry_delay_minutes: parsedRetryDelay,
        cut_in: canCutIn && cutIn,
        ...(targetType === 'task' && Object.keys(options).length ? { options } : {}),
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


  return {
    openCreate, openEdit,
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
  };
}
