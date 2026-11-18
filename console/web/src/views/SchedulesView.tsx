import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ArrowUp, ChevronDown, Plus, Trash2 } from 'lucide-react';
import { consoleApi } from '../api/client';
import { BarrierCardPriorityField, barrierCardOptions, cardTypesFromOptions, readBarrierCardPriority } from '../components/BarrierCardPriorityField';
import type {
  Device,
  QueuePreset,
  ScheduleKind,
  ScheduleRule,
  SchedulesState,
  TaskCatalogEntry,
  UiConfig,
  UpcomingSchedule,
} from '../api/types';
import { ContextualTip } from '../guide/ContextualTip';
import type { TipId } from '../guide/defaults';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { formatActionableError } from '../utils/labels';

export interface SchedulesViewProps {
  devices: Device[];
  selectedDeviceId?: string;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  schedules: SchedulesState;
  locateSchedule?: UpcomingSchedule;
  onScheduleLocated?: () => void;
  /** Rendered as a section of the home page instead of a page of its own. */
  embedded?: boolean;
  uiConfig?: UiConfig;
  dismissedTips?: Set<TipId>;
  onDismissTip?: (id: TipId) => void;
  onRuleEnabled: (rule: ScheduleRule) => void;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
}

const WEEKDAY_NAMES = ['一', '二', '三', '四', '五', '六', '日'];
const EVERY_DAY = WEEKDAY_NAMES.map((_, index) => index);
const WEEKDAY_SHORTCUTS = [
  { label: '每天', days: EVERY_DAY },
  { label: '工作日', days: EVERY_DAY.slice(0, 5) },
  { label: '周末', days: EVERY_DAY.slice(5) },
];
const DEFAULT_DAILY_TIME = '08:00';
const DEFAULT_INTERVAL = 120;
const PHONE_RULE_BATCH = 20;

const KIND_LABELS: Record<ScheduleKind, string> = {
  daily: '每天几点',
  interval: '每隔多久',
  once: '只一次',
};

function describeScheduleTiming(rule: ScheduleRule): string {
  if (rule.kind === 'daily') {
    const days =
      rule.weekdays.length === 7
        ? '每天'
        : `每周${rule.weekdays.map((d) => WEEKDAY_NAMES[d] ?? d).join('、')}`;
    return `${days} ${rule.time_hhmm}`;
  }
  if (rule.kind === 'interval') {
    return `每隔 ${rule.interval_minutes} 分钟`;
  }
  return rule.run_at ? `单次 ${rule.run_at.replace('T', ' ').slice(0, 16)}` : '单次执行';
}

function defaultOnceDatetime(): string {
  const date = new Date(Date.now() + 30 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function scheduleTime(value: string): string {
  const parts = /^(\d{1,2}):(\d{1,2})$/.exec(value.trim());
  if (!parts || Number(parts[1]) > 23 || Number(parts[2]) > 59) return '';
  return parts.slice(1).map((part) => part.padStart(2, '0')).join(':');
}

function scheduleOffset(value: string): string {
  return /(?:Z|[+-]\d{2}:?\d{2})$/i.exec(value.trim())?.[0] ?? '';
}

// Tasks that can run in the middle of another task. Must match CUT_IN_KEYS in yys/tasks.py
// (tests/test_console_form_options.py compares the two).
export const CUT_IN_TASK_KEYS = new Set([
  'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration',
  'signin', 'agency', 'mail', 'share', 'bond', 'flower', 'shop', 'weekly_shop',
  'foster', 'bounty', 'illustration', 'courtyard_bonus',
]);

export function SchedulesView({
  devices,
  selectedDeviceId,
  tasks,
  presets,
  schedules,
  locateSchedule,
  onScheduleLocated,
  embedded = false,
  uiConfig,
  dismissedTips,
  onDismissTip,
  onRuleEnabled,
  onRefresh,
  onNotify,
}: SchedulesViewProps) {
  const { isPhone } = useBreakpoint();
  const defaultDeviceId = selectedDeviceId && devices.some((device) => device.id === selectedDeviceId)
    ? selectedDeviceId : devices[0]?.id ?? '';
  const timeZoneNote = useId();
  const [ruleScope, setRuleScope] = useState<'device' | 'all'>('device');
  const [ruleSearch, setRuleSearch] = useState('');
  const [rulePage, setRulePage] = useState<{ device: string | null; query: string; limit: number }>();
  const ruleFiltersRef = useRef<HTMLDivElement>(null);
  const ruleLocationRef = useRef<HTMLButtonElement>(null);
  const fosterDetailsRef = useRef<HTMLDetailsElement>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string>('');
  const [name, setName] = useState('');
  const [deviceId, setDeviceId] = useState(defaultDeviceId);
  const [kind, setKind] = useState<ScheduleKind>('daily');
  const [timeHhmm, setTimeHhmm] = useState(DEFAULT_DAILY_TIME);
  const [weekdays, setWeekdays] = useState(EVERY_DAY);
  const [enabled, setEnabled] = useState(true);
  const [intervalMinutes, setIntervalMinutes] = useState(DEFAULT_INTERVAL);
  const [runAt, setRunAt] = useState(defaultOnceDatetime);
  const [originalOnceOffset, setOriginalOnceOffset] = useState('');
  const [targetType, setTargetType] = useState<'task' | 'preset'>('task');
  const defaultTargets = { task: tasks[0]?.key ?? 'daily', preset: presets[0]?.id ?? '' };
  const [targetKeys, setTargetKeys] = useState(defaultTargets);
  const targetKey = targetKeys[targetType] || defaultTargets[targetType];
  const [cardPriority, setCardPriority] = useState(readBarrierCardPriority);
  const [times, setTimes] = useState(1);
  const [useDefaultTimes, setUseDefaultTimes] = useState(false);
  const [autoStart, setAutoStart] = useState(true);
  const [cutIn, setCutIn] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [ruleToggles, setRuleToggles] = useState(() => new Map<string, { enabled?: boolean; error?: string }>());
  const togglesInFlight = useRef(new Set<string>());


  const [fosterEnabled, setFosterEnabled] = useState(schedules.foster.auto_refoster);
  const [fosterDeviceId, setFosterDeviceId] = useState(
    schedules.foster.device_id || devices[0]?.id || '',
  );
  const [fosterAutoStart, setFosterAutoStart] = useState(schedules.foster.auto_start);

  useEffect(() => {
    setFosterEnabled(schedules.foster.auto_refoster);
    setFosterDeviceId(schedules.foster.device_id || devices[0]?.id || '');
    setFosterAutoStart(schedules.foster.auto_start);
  }, [schedules.foster.auto_refoster, schedules.foster.device_id, schedules.foster.auto_start, devices[0]?.id]);

  const deviceNameById = useMemo(
    () => new Map(devices.map((d) => [d.id, d.name])),
    [devices],
  );
  const taskByKey = useMemo(() => new Map(tasks.map((t) => [t.key, t])), [tasks]);
  const presetById = useMemo(() => new Map(presets.map((p) => [p.id, p])), [presets]);
  const showRuleScope = isPhone && devices.length > 1 && selectedDeviceId === defaultDeviceId;
  const deviceRules = useMemo(
    () => showRuleScope ? schedules.rules.filter((rule) => rule.device_id === defaultDeviceId) : schedules.rules,
    [showRuleScope, schedules.rules, defaultDeviceId],
  );
  const showDeviceRules = showRuleScope && ruleScope === 'device';
  const ruleDevice = showDeviceRules ? defaultDeviceId : null;
  const scopedRules = showDeviceRules ? deviceRules : schedules.rules;
  const ruleQuery = isPhone ? ruleSearch.trim().toLowerCase() : '';
  const ruleTargetName = (rule: ScheduleRule) => (
    (rule.target_type === 'task' ? taskByKey.get(rule.target_key) : presetById.get(rule.target_key))?.name
    ?? rule.target_key
  );
  const matchingRules = ruleQuery ? scopedRules.filter((rule) => [
    rule.name, ruleTargetName(rule), deviceNameById.get(rule.device_id) ?? '默认设备',
    ...(cardTypesFromOptions(rule.options) ?? []),
  ].some((text) => text.toLowerCase().includes(ruleQuery))) : scopedRules;
  const ruleLimit = rulePage?.device === ruleDevice && rulePage.query === ruleQuery ? rulePage.limit : PHONE_RULE_BATCH;
  const hasMoreRules = isPhone && matchingRules.length > ruleLimit;
  const visibleRules = hasMoreRules ? matchingRules.slice(0, ruleLimit) : matchingRules;

  const locatingRuleId = locateSchedule?.kind === 'rule' ? locateSchedule.ruleId : undefined;
  const locatingIndex = locatingRuleId === undefined ? -1 : matchingRules.findIndex((rule) => rule.id === locatingRuleId);
  const filteredLocation = locatingRuleId !== undefined && locatingIndex < 0 && Boolean(ruleQuery)
    && scopedRules.some((rule) => rule.id === locatingRuleId);
  useLayoutEffect(() => {
    if (!locateSchedule) return;
    if (!isPhone || locateSchedule.deviceId !== defaultDeviceId) {
      onScheduleLocated?.();
      return;
    }
    if (filteredLocation) {
      setRuleSearch('');
      setRulePage(undefined);
      return;
    }
    if (locatingIndex >= ruleLimit) {
      setRulePage({ device: ruleDevice, query: ruleQuery, limit: locatingIndex + 1 });
      return;
    }
    let target: HTMLElement | null | undefined = ruleLocationRef.current;
    if (locateSchedule.kind === 'foster' && fosterDetailsRef.current) {
      fosterDetailsRef.current.open = true;
      target = fosterDetailsRef.current.querySelector('summary');
    }
    target ??= document.getElementById('home-schedules');
    target?.focus({ preventScroll: true });
    target?.scrollIntoView?.({ block: 'center' });
    onScheduleLocated?.();
  }, [locateSchedule, onScheduleLocated, isPhone, defaultDeviceId, filteredLocation, locatingIndex, ruleDevice, ruleQuery, ruleLimit]);

  const deviceOptions = devices.map((d) => ({ value: d.id, label: d.name }));
  const taskOptions = tasks.map((t) => ({ value: t.key, label: t.name }));
  const presetOptions = presets.map((p) => ({ value: p.id, label: p.name }));

  const openCreateModal = () => {
    setEditingId('');
    setName('');
    setDeviceId(defaultDeviceId);
    setKind('daily');
    setTimeHhmm(DEFAULT_DAILY_TIME);
    setWeekdays(EVERY_DAY);
    setEnabled(true);
    setIntervalMinutes(DEFAULT_INTERVAL);
    setRunAt(defaultOnceDatetime());
    setOriginalOnceOffset('');
    setTargetType('task');
    setTargetKeys(defaultTargets);
    setCardPriority(readBarrierCardPriority());
    setTimes(1);
    setUseDefaultTimes(false);
    setAutoStart(true);
    setCutIn(false);
    setSaveError('');
    setModalOpen(true);
  };

  const openEditModal = (rule: ScheduleRule) => {
    setEditingId(rule.id);
    setName(rule.name);
    setDeviceId(rule.device_id);
    setKind(rule.kind);
    setTimeHhmm(rule.time_hhmm || DEFAULT_DAILY_TIME);
    setWeekdays(rule.weekdays);
    setEnabled(rule.enabled);
    setIntervalMinutes(rule.interval_minutes || DEFAULT_INTERVAL);
    setRunAt(rule.run_at || defaultOnceDatetime());
    setOriginalOnceOffset(scheduleOffset(rule.run_at));
    setTargetType(rule.target_type);
    setTargetKeys({ ...defaultTargets, [rule.target_type]: rule.target_key });
    setCardPriority(readBarrierCardPriority(rule.options));
    setTimes(rule.times ?? 1);
    setUseDefaultTimes(rule.target_type === 'task' && rule.times == null);
    setAutoStart(rule.auto_start);
    setCutIn(Boolean(rule.cut_in));
    setSaveError('');
    setModalOpen(true);
  };

  const handleSaveRule = async () => {
    if (!canSave || saving) return;
    const chosenTask = taskByKey.get(targetKey);
    const taskTimes = chosenTask?.takes_times ? (useDefaultTimes ? null : Math.max(1, times)) : 1;
    const ruleLabel =
      name.trim() ||
      (targetType === 'task'
        ? chosenTask?.name ?? '定时任务'
        : presetById.get(targetKey)?.name ?? '定时方案');

    setSaving(true);
    setSaveError('');
    try {
      await consoleApi.upsertSchedule({
        id: editingId || undefined,
        name: ruleLabel,
        device_id: deviceId,
        kind,
        time_hhmm: dailyTime || DEFAULT_DAILY_TIME,
        weekdays: weekdays.length > 0 ? weekdays : EVERY_DAY,
        interval_minutes: validInterval ? intervalMinutes : DEFAULT_INTERVAL,
        run_at: kind === 'once' ? runAt : '',
        target_type: targetType,
        target_key: targetKey,
        times: targetType === 'task' ? taskTimes : null,
        ...(targetType === 'task' && chosenTask?.card_types
          ? { options: barrierCardOptions(chosenTask.card_types, cardPriority) }
          : {}),
        auto_start: autoStart,
        cut_in: cutIn,
        enabled,
      });
    } catch (err) {
      setSaveError(formatActionableError(err, '保存计划失败'));
      return;
    } finally {
      setSaving(false);
    }
    setModalOpen(false);
    try {
      await onRefresh();
      onNotify(editingId ? '计划已更新' : '新建计划成功');
    } catch (err) {
      onNotify('计划已保存。' + formatActionableError(err, '列表更新失败'), true);
    }
  };

  const handleToggleRule = async (rule: ScheduleRule, enabled: boolean) => {
    if (togglesInFlight.current.has(rule.id)) return;
    togglesInFlight.current.add(rule.id);
    setRuleToggles((current) => new Map(current).set(rule.id, { enabled }));
    try {
      const saved = await consoleApi.setScheduleEnabled(rule.id, enabled);
      onRuleEnabled(saved);
      setRuleToggles((current) => {
        const next = new Map(current);
        next.delete(rule.id);
        return next;
      });
    } catch (err) {
      const error = formatActionableError(err, enabled ? '启用计划失败，请重试。' : '暂停计划失败，请重试。');
      setRuleToggles((current) => new Map(current).set(rule.id, { error }));
    } finally {
      togglesInFlight.current.delete(rule.id);
    }
  };

  const handleDeleteRule = async (ruleId: string) => {
    try {
      await consoleApi.deleteSchedule(ruleId);
      await onRefresh();
      onNotify('计划已删除');
    } catch (err) {
      onNotify(formatActionableError(err, '删除失败'), true);
    }
  };

  const handleSaveFoster = async () => {
    if (fosterEnabled && !fosterDeviceId) {
      onNotify('请先选择执行寄养的设备。', true);
      return;
    }
    setSaving(true);
    try {
      await consoleApi.updateFosterSchedule({
        auto_refoster: fosterEnabled,
        device_id: fosterDeviceId,
        auto_start: fosterAutoStart,
      });
      await onRefresh();
      onNotify('寄养自动续签设置已保存');
    } catch (err) {
      onNotify(formatActionableError(err, '保存寄养设置失败'), true);
    } finally {
      setSaving(false);
    }
  };

  const handleClearMissed = async () => {
    try {
      await consoleApi.clearMissedSchedules();
      await onRefresh();
    } catch (err) {
      onNotify(formatActionableError(err, '清理失败'), true);
    }
  };

  const selectedTask = taskByKey.get(targetKey);
  const dailyTime = scheduleTime(timeHhmm);
  const onceOffset = scheduleOffset(runAt) || originalOnceOffset;
  const validInterval = Number.isInteger(intervalMinutes) && intervalMinutes > 0;
  const validTime = kind === 'daily'
    ? Boolean(dailyTime) && weekdays.length > 0
    : kind === 'interval' ? validInterval : Boolean(runAt.trim());
  const canSave = Boolean(targetKey && deviceId) && validTime;
  const changeModalOpen = (open: boolean) => {
    if (!saving) setModalOpen(open);
  };
  const fosterDescription = schedules.foster.next_due_at
    ? `下次预计到期：${schedules.foster.next_due_at.replace('T', ' ').slice(0, 16)}`
    : '记录到结界寄养剩余时间后，到期自动派单重挂';
  const fosterSave = (
    <Button label="保存寄养设置" variant="secondary" size="sm" isDisabled={saving}
      onClick={() => void handleSaveFoster()} />
  );
  const fosterSettings = (
    <div className="schedule-foster-grid">
      <Switch label="开启到期自动续签" value={fosterEnabled} onChange={setFosterEnabled} />
      <Switch label="到期后立即自动运行" value={fosterAutoStart} onChange={setFosterAutoStart} />
      <div className="schedule-foster-device">
        <Selector label="执行设备" size="sm" options={deviceOptions} value={fosterDeviceId}
          onChange={setFosterDeviceId} />
      </div>
    </div>
  );

  return (
    <div
      className="console-page"
      data-testid="schedules-view"
    >
      <div className="console-section-header schedule-section-header">
        <div>
          {embedded ? <h3 className="panel-title">定时计划</h3> : <h2 className="console-title">定时计划</h2>}
          {!isPhone && <p className="console-subtitle">到点自动加入队列并运行，适合每天定闹钟收菜或每隔几小时挂机</p>}
        </div>
        <Button
          label="新建计划"
          variant="primary"
          className={isPhone ? 'schedule-phone-create' : undefined}
          icon={<Plus size={16} />}
          isDisabled={devices.length === 0}
          onClick={openCreateModal}
        />
      </div>

      {uiConfig && dismissedTips && onDismissTip && (
        <ContextualTip
          tipId="schedules"
          uiConfig={uiConfig}
          dismissedTips={dismissedTips}
          onDismiss={onDismissTip}
        />
      )}

      {schedules.missed.length > 0 && (
        <Banner
          status="warning"
          container="card"
          collapsible={false}
          title={`有 ${schedules.missed.length} 条计划没有执行（不会自动补跑）`}
          description={schedules.missed.map((m) => (m.reason ? `${m.name}：${m.reason}` : `${m.name}（${m.missed_at}）`)).join('；')}
          endContent={
            <Button label="知道了" variant="ghost" size="sm" onClick={() => void handleClearMissed()} />
          }
        />
      )}

      {!isPhone && (
        <Card padding={4}>
          <div className="panel-header-row">
            <div>
              <h3 className="panel-title">寄养到期自动续签</h3>
              <span className="console-muted">{fosterDescription}</span>
            </div>
            {fosterSave}
          </div>
          {fosterSettings}
        </Card>
      )}

      {/* 定时列表 */}
      <Card padding={4}>
        <div className="panel-header-row">
          <h3 className="panel-title">我的计划</h3>
          {!showRuleScope && <span className="console-muted">{schedules.rules.length} 条规则</span>}
        </div>
        {isPhone && (showRuleScope || scopedRules.length > 1 || ruleSearch !== '') && (
          <div ref={ruleFiltersRef} tabIndex={-1} className="schedule-phone-filters" role="region" aria-label="计划筛选">
            {showRuleScope && (
              <div className="schedule-phone-scope">
                <SegmentedControl label="计划设备范围" value={ruleScope} size="sm" onChange={(value) => {
                  setRuleScope(value === 'all' ? 'all' : 'device');
                  setRulePage(undefined);
                }}>
                  <SegmentedControlItem value="device" label={`当前设备 ${deviceRules.length}`} />
                  <SegmentedControlItem value="all" label={`全部设备 ${schedules.rules.length}`} />
                </SegmentedControl>
              </div>
            )}
            {(scopedRules.length > 1 || ruleSearch !== '') && (
              <div className="schedule-phone-search">
                <TextInput label="搜索计划" isLabelHidden placeholder="计划名、任务、设备或卡种"
                  value={ruleSearch} onChange={(value) => { setRuleSearch(value); setRulePage(undefined); }}
                  hasClear size="lg" enterKeyHint="search" controlClassName="schedule-phone-input" />
                {(hasMoreRules || (ruleQuery && matchingRules.length > 0)) && (
                  <span className="console-muted" role="status">
                    {hasMoreRules ? `已显示 ${visibleRules.length} / ${matchingRules.length} 条` : `找到 ${matchingRules.length} 条`}
                  </span>
                )}
              </div>
            )}
          </div>
        )}

        {visibleRules.length === 0 ? (
          <EmptyState
            isCompact
            title={ruleQuery && scopedRules.length > 0 ? '没有匹配的计划' : showDeviceRules ? '当前设备暂无计划' : '还没有定时计划'}
            description={ruleQuery ? undefined : '点「新建计划」，可设置每天几点、每隔多久或单次执行。'}
          />
        ) : (
          <div className={isPhone ? 'schedule-phone-list' : 'queue-list'}>
            {visibleRules.map((rule) => {
              const cardOrder = cardTypesFromOptions(rule.options)?.join(' → ');
              const targetName = ruleTargetName(rule);
              const defaultCount = rule.times == null && taskByKey.get(rule.target_key)?.takes_times;
              const targetLabel =
                rule.target_type === 'task'
                  ? `${targetName}${cardOrder ? ` · ${cardOrder}` : ''}${defaultCount ? ' · 按配置次数' : ` × ${rule.times ?? 1}`}`
                  : `方案：${targetName}`;
              const timing = describeScheduleTiming(rule);
              const deviceName = deviceNameById.get(rule.device_id) ?? '默认设备';
              const nextRun = rule.next_run_at?.replace('T', ' ').slice(0, 16);
              const toggleState = ruleToggles.get(rule.id);
              const toggling = toggleState?.enabled !== undefined;
              const toggleStatus = toggling && <span className="console-muted" role="status">
                {toggleState.enabled ? '正在启用' : '正在暂停'}
              </span>;
              const toggleError = toggleState?.error && <span className="queue-row-error" role="alert">{toggleState.error}</span>;
              const toggle = (
                <div className="schedule-rule-toggle" aria-busy={toggling || undefined}>
                  <Switch label={`启用 ${rule.name}`} isLabelHidden size="sm" value={toggleState?.enabled ?? rule.enabled}
                    isDisabled={toggling} onChange={(next) => void handleToggleRule(rule, next)} />
                </div>
              );

              if (isPhone) {
                return (
                  <div key={rule.id} className="schedule-phone-rule">
                    <button ref={rule.id === locatingRuleId ? ruleLocationRef : undefined}
                      type="button" className="schedule-phone-edit" aria-label={`编辑 ${rule.name}`}
                      onClick={() => openEditModal(rule)}>
                      <span className="schedule-phone-rule-name">{rule.name}</span>
                      <span className="console-muted">{timing}</span>
                    </button>
                    <div className="schedule-phone-rule-actions">
                      {toggle}
                      <MoreMenu label={`计划操作 ${rule.name}`} size="sm" variant="ghost" presentation="bottom-sheet"
                        items={[
                          { label: '编辑计划', onClick: () => openEditModal(rule) },
                          { label: '删除计划', variant: 'destructive', onClick: () => void handleDeleteRule(rule.id) },
                        ]} />
                    </div>
                    <div className="schedule-phone-rule-meta">
                      <span className="console-muted">{targetLabel} · {deviceName}</span>
                      <div className="console-row">
                        {nextRun && !(rule.kind === 'once' && timing === `单次 ${nextRun}`) &&
                          <span className="schedule-phone-next">下次 {nextRun}</span>}
                        {rule.cut_in && <Badge label="到点插队" variant="warning" />}
                        {toggleStatus}
                        {!toggling && !rule.enabled && <Badge label="已暂停" variant="neutral" />}
                      </div>
                      {toggleError}
                    </div>
                  </div>
                );
              }

              return (
                <div key={rule.id} className="queue-row">
                  <div className="queue-row-main">
                    <div className="queue-row-title-line">
                      <span className="queue-row-name">{rule.name}</span>
                      <Badge label={KIND_LABELS[rule.kind]} variant="info" />
                      {rule.cut_in && <Badge label="到点插队" variant="warning" />}
                      {toggling ? toggleStatus : <Badge
                        label={rule.enabled ? '已启用' : '已暂停'}
                        variant={rule.enabled ? 'success' : 'neutral'}
                      />}
                    </div>
                    <div className="console-muted">
                      {timing} · {deviceName} ·{' '}
                      {targetLabel}
                      {nextRun ? ` · 下次：${nextRun}` : ''}
                    </div>
                    {toggleError}
                  </div>
                  <div className="queue-row-actions">
                    {toggle}
                    <Button
                      label="编辑"
                      variant="ghost"
                      size="sm"
                      onClick={() => openEditModal(rule)}
                    />
                    <Button
                      label="删除"
                      variant="ghost"
                      size="sm"
                      icon={<Trash2 size={14} />}
                      onClick={() => void handleDeleteRule(rule.id)}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
        {isPhone && visibleRules.length >= PHONE_RULE_BATCH && (
          <div className="schedule-phone-footer">
            {hasMoreRules && <Button label="显示更多计划" variant="secondary"
              onClick={() => setRulePage({ device: ruleDevice, query: ruleQuery, limit: ruleLimit + PHONE_RULE_BATCH })} />}
            <Button label="返回筛选" variant="ghost" icon={<ArrowUp size={15} />} onClick={() => {
              ruleFiltersRef.current?.focus({ preventScroll: true });
              ruleFiltersRef.current?.scrollIntoView?.({ block: 'start' });
            }} />
          </div>
        )}
      </Card>

      {isPhone && (
        <Card padding={4}>
          <details ref={fosterDetailsRef} className="schedule-phone-foster">
            <summary>
              <span className="schedule-phone-foster-title">
                <span className="panel-title">寄养到期自动续签</span>
                {schedules.foster.next_due_at && <span className="console-muted">{fosterDescription}</span>}
              </span>
              <Badge label={schedules.foster.auto_refoster ? '已开启' : '未开启'}
                variant={schedules.foster.auto_refoster ? 'success' : 'neutral'} />
              <ChevronDown size={16} aria-hidden="true" />
            </summary>
            <div className="schedule-phone-foster-body">
              {!schedules.foster.next_due_at && <span className="console-muted">{fosterDescription}</span>}
              {fosterSettings}
              {fosterSave}
            </div>
          </details>
        </Card>
      )}

      <Dialog
        isOpen={modalOpen}
        onOpenChange={changeModalOpen}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : '540px'}
        purpose="form"
        className={isPhone ? 'schedule-dialog-phone' : undefined}
        data-testid="schedule-dialog"
      >
        <Layout
          header={
            <DialogHeader
              title={editingId ? '编辑计划' : '新建计划'}
              onOpenChange={changeModalOpen}
              hasDivider
            />
          }
          content={
            <LayoutContent>
              <div className="dialog-stack">
                <TextInput
                  label="计划名称"
                  placeholder="例如：每日睡前一键日常"
                  value={name}
                  onChange={setName}
                  controlClassName={isPhone ? 'schedule-phone-input' : undefined}
                />

                <Selector
                  label="执行设备"
                  options={deviceOptions}
                  value={deviceId}
                  onChange={setDeviceId}
                />

                <section className="schedule-form-section">
                  <div className="console-col" style={{ gap: 8 }}>
                    <span className="field-label">什么时候执行</span>
                    <SegmentedControl
                      label="触发周期"
                      value={kind}
                      size="sm"
                      onChange={(val) => setKind(val as ScheduleKind)}
                    >
                      <SegmentedControlItem value="daily" label="每天几点" />
                      <SegmentedControlItem value="interval" label="每隔多久" />
                      <SegmentedControlItem value="once" label="只一次" />
                    </SegmentedControl>
                  </div>

                  {kind === 'daily' && (
                    <>
                      {isPhone ? (
                        <label className="schedule-phone-time">
                          <span className="field-label">执行时间</span>
                          <input type="time" aria-label="执行时间" aria-describedby={timeZoneNote}
                            value={dailyTime} onChange={(event) => setTimeHhmm(event.target.value)} />
                          <small id={timeZoneNote} className="console-muted">按控制台本地时间</small>
                        </label>
                      ) : (
                        <TextInput
                          label="每天执行时间（24 小时制 HH:MM）"
                          placeholder={DEFAULT_DAILY_TIME}
                          value={timeHhmm}
                          onChange={setTimeHhmm}
                        />
                      )}
                      {isPhone && (
                        <div className="schedule-day-choices" role="group" aria-label="执行日期快捷选择">
                          {WEEKDAY_SHORTCUTS.map(({ label, days }) => {
                            const selected = weekdays.length === days.length && days.every((day) => weekdays.includes(day));
                            return <Button key={label} label={label} size="sm" variant={selected ? 'secondary' : 'ghost'}
                              aria-pressed={selected} onClick={() => setWeekdays(days)} />;
                          })}
                        </div>
                      )}
                      <div className="weekday-pill-group" role="group" aria-label="每周执行日期">
                        {WEEKDAY_NAMES.map((day, index) => (
                          <label
                            key={day}
                            className={`weekday-pill${weekdays.includes(index) ? ' is-checked' : ''}`}
                          >
                            <input
                              type="checkbox"
                              checked={weekdays.includes(index)}
                              onChange={(event) =>
                                setWeekdays((prev) =>
                                  event.target.checked
                                    ? [...prev, index].sort()
                                    : prev.filter((value) => value !== index),
                                )
                              }
                            />
                            <span>周{day}</span>
                          </label>
                        ))}
                      </div>
                    </>
                  )}

                  {kind === 'interval' && (
                    <NumberInput
                      label="间隔时间（分钟）"
                      min={1}
                      max={10080}
                      isIntegerOnly
                      hasNumberSteppers={!isPhone}
                      width={isPhone ? '100%' : undefined}
                      controlClassName={isPhone ? 'schedule-phone-input' : undefined}
                      value={intervalMinutes}
                      onChange={(v) => setIntervalMinutes(Math.max(1, v))}
                    />
                  )}

                  {kind === 'once' && (isPhone ? (
                    <label className="schedule-phone-time">
                      <span className="field-label">指定时间</span>
                      <input type="datetime-local" aria-label="指定时间" aria-describedby={timeZoneNote}
                        value={runAt.trim().replace(' ', 'T').slice(0, 16)}
                        onChange={(event) => setRunAt(event.target.value ? event.target.value + onceOffset : '')} />
                      <small id={timeZoneNote} className="console-muted">{onceOffset ? `UTC${onceOffset.toUpperCase() === 'Z' ? '' : onceOffset}` : '按控制台本地时间'}</small>
                    </label>
                  ) : (
                    <TextInput
                      label="指定时间（YYYY-MM-DDTHH:MM）"
                      placeholder="2026-11-15T09:30"
                      value={runAt}
                      onChange={setRunAt}
                    />
                  ))}
                </section>

                <section className="schedule-form-section">
                  <div className="console-col" style={{ gap: 8 }}>
                    <span className="field-label">执行内容</span>
                    <SegmentedControl
                      label="计划内容类型"
                      value={targetType}
                      size="sm"
                      onChange={(val) => setTargetType(val as 'task' | 'preset')}
                    >
                      <SegmentedControlItem value="task" label="单个任务" />
                      <SegmentedControlItem
                        value="preset"
                        label="组合方案"
                        isDisabled={presets.length === 0}
                      />
                    </SegmentedControl>
                  </div>

                  <Selector
                    key={targetType}
                    label={targetType === 'task' ? '选择任务' : '选择方案'}
                    options={targetType === 'task' ? taskOptions : presetOptions}
                    value={targetKey}
                    onChange={(key) => setTargetKeys((previous) => ({ ...previous, [targetType]: key }))}
                    width={isPhone ? '100%' : undefined}
                    presentation={isPhone ? 'bottom-sheet' : 'popover'}
                    hasSearch={isPhone}
                    searchPlaceholder={targetType === 'task' ? '搜索任务名称' : '搜索方案名称'}
                    emptySearchText={targetType === 'task' ? '没有匹配的任务' : '没有匹配的方案'}
                    renderOption={isPhone ? (option) => <span className="phone-selector-option-label">{option.label}</span> : undefined}
                  />
                  {targetType === 'task' && (
                    <>
                      <BarrierCardPriorityField isPhone={isPhone} types={selectedTask?.card_types} value={cardPriority} onChange={setCardPriority} />
                      {selectedTask?.takes_times && <>
                        <Switch label="使用配置中的默认次数" value={useDefaultTimes} onChange={setUseDefaultTimes} />
                        {!useDefaultTimes && <NumberInput
                          label="执行次数"
                          min={1}
                          isIntegerOnly
                          hasNumberSteppers={!isPhone}
                          width={isPhone ? '100%' : undefined}
                          controlClassName={isPhone ? 'schedule-phone-input' : undefined}
                          value={times}
                          onChange={(v) => setTimes(Math.max(1, v))}
                        />}
                      </>}
                    </>
                  )}
                </section>

                <section className="schedule-form-section">
                  {isPhone && <span className="field-label">到点后</span>}
                  <Switch
                    label="到点自动开始执行（否则仅加入排队）"
                    value={autoStart}
                    onChange={setAutoStart}
                  />
                  <Switch
                    label="到点插队（不等正在跑的任务结束）"
                    value={cutIn}
                    onChange={setCutIn}
                  />
                  {cutIn && (
                    <p className="console-muted" data-testid="schedule-cut-in-hint">
                      {targetType === 'preset'
                        ? '方案包含多个任务：到点后整体排到等待队列最前面，在当前任务结束后立刻执行。'
                        : !CUT_IN_TASK_KEYS.has(targetKey)
                        ? '这个任务需要手动进入界面或由多个任务组成，无法中途插入：到点后排到等待队列最前面，在当前任务结束后立刻执行。'
                        : '到点后，正在跑的探索、个人突破、寮突、业原火、御灵、觉醒会在这一轮结束时让出画面，本计划执行完再回去继续，次数不重算。其他任务不会被打断，本计划在它结束后立刻执行。'}
                    </p>
                  )}
                </section>
              </div>
            </LayoutContent>
          }
          footer={
            <LayoutFooter hasDivider>
              <div className="schedule-dialog-footer">
                {saveError && <Banner status="error" title="计划未保存" description={saveError} />}
                <div className="dialog-footer-actions">
                  <Button label="取消" variant="ghost" isDisabled={saving} onClick={() => changeModalOpen(false)} />
                  <Button
                    label={saving ? '保存中…' : '保存计划'}
                    variant="primary"
                    isDisabled={saving || !canSave}
                    onClick={() => void handleSaveRule()}
                  />
                </div>
              </div>
            </LayoutFooter>
          }
        />
      </Dialog>
    </div>
  );
}

export default SchedulesView;
