import { useEffect, useMemo, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { Tab, TabList } from '@astryxdesign/core/TabList';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Plus, Trash2 } from 'lucide-react';
import { consoleApi } from '../api/client';
import type {
  Device,
  QueueItem,
  QueuePreset,
  ScheduleKind,
  ScheduleRule,
  SchedulesState,
  TaskCatalogEntry,
  UiConfig,
} from '../api/types';
import { TimelineView } from '../components/TimelineView';
import { ContextualTip } from '../guide/ContextualTip';
import type { TipId } from '../guide/defaults';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { formatActionableError } from '../utils/labels';

export interface SchedulesViewProps {
  devices: Device[];
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  schedules: SchedulesState;
  queuesByDevice?: Record<string, QueueItem[]>;
  initialTab?: 'timeline' | 'list';
  tabResetKey?: number;
  timelineRevision?: number;
  uiConfig?: UiConfig;
  dismissedTips?: Set<TipId>;
  onDismissTip?: (id: TipId) => void;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
  onReorderQueue?: (deviceId: string, orderedIds: string[]) => Promise<void>;
  onRemoveQueueItem?: (deviceId: string, itemId: string) => Promise<void>;
}

const WEEKDAY_NAMES = ['一', '二', '三', '四', '五', '六', '日'];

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

export function SchedulesView({
  devices,
  tasks,
  presets,
  schedules,
  queuesByDevice = {},
  initialTab = 'timeline',
  tabResetKey,
  timelineRevision = 0,
  uiConfig,
  dismissedTips,
  onDismissTip,
  onRefresh,
  onNotify,
  onReorderQueue,
  onRemoveQueueItem,
}: SchedulesViewProps) {
  const { isPhone } = useBreakpoint();
  const [tab, setTab] = useState<'timeline' | 'list'>(initialTab);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string>('');
  const [name, setName] = useState('');
  const [deviceId, setDeviceId] = useState(devices[0]?.id ?? '');
  const [kind, setKind] = useState<ScheduleKind>('daily');
  const [timeHhmm, setTimeHhmm] = useState('08:00');
  const [weekdays, setWeekdays] = useState([0, 1, 2, 3, 4, 5, 6]);
  const [enabled, setEnabled] = useState(true);
  const [intervalMinutes, setIntervalMinutes] = useState(120);
  const [runAt, setRunAt] = useState(defaultOnceDatetime());
  const [targetType, setTargetType] = useState<'task' | 'preset'>('task');
  const [targetKey, setTargetKey] = useState(tasks[0]?.key ?? 'daily');
  const [times, setTimes] = useState(1);
  const [autoStart, setAutoStart] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (tabResetKey != null) {
      setTab(initialTab);
    }
  }, [tabResetKey, initialTab]);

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

  const deviceOptions = devices.map((d) => ({ value: d.id, label: d.name }));
  const taskOptions = tasks.map((t) => ({ value: t.key, label: t.name }));
  const presetOptions = presets.map((p) => ({ value: p.id, label: p.name }));

  const openCreateModal = () => {
    setEditingId('');
    setName('');
    setDeviceId(devices[0]?.id ?? '');
    setKind('daily');
    setTimeHhmm('08:00');
    setWeekdays([0, 1, 2, 3, 4, 5, 6]);
    setEnabled(true);
    setIntervalMinutes(120);
    setRunAt(defaultOnceDatetime());
    setTargetType('task');
    setTargetKey(tasks[0]?.key ?? 'daily');
    setTimes(1);
    setAutoStart(true);
    setModalOpen(true);
  };

  const openEditModal = (rule: ScheduleRule) => {
    setEditingId(rule.id);
    setName(rule.name);
    setDeviceId(rule.device_id);
    setKind(rule.kind);
    setTimeHhmm(rule.time_hhmm || '08:00');
    setWeekdays(rule.weekdays);
    setEnabled(rule.enabled);
    setIntervalMinutes(rule.interval_minutes || 120);
    setRunAt(rule.run_at || defaultOnceDatetime());
    setTargetType(rule.target_type);
    setTargetKey(rule.target_key);
    setTimes(rule.times ?? 1);
    setAutoStart(rule.auto_start);
    setModalOpen(true);
  };

  const handleSaveRule = async () => {
    if (!deviceId) {
      onNotify('请先在首页或设置中连接一台设备。', true);
      return;
    }
    const chosenTask = taskByKey.get(targetKey);
    const ruleLabel =
      name.trim() ||
      (targetType === 'task'
        ? chosenTask?.name ?? '定时任务'
        : presetById.get(targetKey)?.name ?? '定时预设');

    setSaving(true);
    try {
      await consoleApi.upsertSchedule({
        id: editingId || undefined,
        name: ruleLabel,
        device_id: deviceId,
        kind,
        time_hhmm: timeHhmm,
        weekdays,
        interval_minutes: intervalMinutes,
        run_at: kind === 'once' ? runAt : '',
        target_type: targetType,
        target_key: targetKey,
        times:
          targetType === 'task'
            ? chosenTask?.takes_times
              ? Math.max(1, times)
              : 1
            : null,
        auto_start: autoStart,
        enabled,
      });
      await onRefresh();
      setModalOpen(false);
      onNotify(editingId ? '计划已更新' : '新建计划成功');
    } catch (err) {
      onNotify(formatActionableError(err, '保存计划失败'), true);
    } finally {
      setSaving(false);
    }
  };

  const handleToggleRule = async (rule: ScheduleRule, enabled: boolean) => {
    try {
      await consoleApi.upsertSchedule({ ...rule, enabled });
      await onRefresh();
    } catch (err) {
      onNotify(formatActionableError(err, '切换状态失败'), true);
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

  return (
    <div className="console-page" data-testid="schedules-view">
      <div className="console-section-header">
        <div>
          <h2 className="console-title">定时计划</h2>
          <p className="console-subtitle">到点自动加入队列并运行，适合每天定闹钟收菜或每隔几小时挂机</p>
        </div>
        <Button
          label="新建计划"
          variant="primary"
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

      <TabList
        value={tab}
        onChange={(next) => setTab(next as 'timeline' | 'list')}
        overflow="scroll"
        hasDivider
      >
        <Tab value="timeline" label="时间轴" />
        <Tab value="list" label="计划列表" />
      </TabList>

      {tab === 'timeline' ? (
        <TimelineView
          devices={devices}
          tasks={tasks}
          schedules={schedules}
          queuesByDevice={queuesByDevice}
          timelineRevision={timelineRevision}
          onRefresh={onRefresh}
          onNotify={onNotify}
          onReorderQueue={onReorderQueue}
          onRemoveQueueItem={onRemoveQueueItem}
          onEditSchedule={openEditModal}
          onToggleSchedule={handleToggleRule}
          onOpenScheduleList={() => setTab('list')}
        />
      ) : (
        <>
          {/* 寄养自动重挂 */}
          <Card padding={4}>
        <div className="panel-header-row">
          <div>
            <h3 className="panel-title">寄养到期自动续签</h3>
            <span className="console-muted">
              {schedules.foster.next_due_at
                ? `下次预计到期：${schedules.foster.next_due_at.replace('T', ' ').slice(0, 16)}`
                : '记录到结界寄养剩余时间后，到期自动派单重挂'}
            </span>
          </div>
          <Button
            label="保存寄养设置"
            variant="secondary"
            size="sm"
            isDisabled={saving}
            onClick={() => void handleSaveFoster()}
          />
        </div>
        <div className="schedule-foster-grid">
          <Switch
            label="开启到期自动续签"
            value={fosterEnabled}
            onChange={setFosterEnabled}
          />
          <Switch
            label="到期后立即自动运行"
            value={fosterAutoStart}
            onChange={setFosterAutoStart}
          />
          <div style={{ minWidth: 200 }}>
            <Selector
              label="执行设备"
              size="sm"
              options={deviceOptions}
              value={fosterDeviceId}
              onChange={setFosterDeviceId}
            />
          </div>
        </div>
      </Card>

      {/* 定时列表 */}
      <Card padding={4}>
        <div className="panel-header-row">
          <h3 className="panel-title">我的计划</h3>
          <span className="console-muted">{schedules.rules.length} 条规则</span>
        </div>

        {schedules.rules.length === 0 ? (
          <EmptyState
            isCompact
            title="还没有定时计划"
            description="点右上角「新建计划」，可设置每天几点、每隔多久或单次执行。"
          />
        ) : (
          <div className="queue-list">
            {schedules.rules.map((rule) => {
              const targetLabel =
                rule.target_type === 'task'
                  ? `${taskByKey.get(rule.target_key)?.name ?? rule.target_key} × ${rule.times ?? 1}`
                  : `预设：${presetById.get(rule.target_key)?.name ?? rule.target_key}`;

              return (
                <div key={rule.id} className="queue-row">
                  <div className="queue-row-main">
                    <div className="queue-row-title-line">
                      <span className="queue-row-name">{rule.name}</span>
                      <Badge label={KIND_LABELS[rule.kind]} variant="info" />
                      <Badge
                        label={rule.enabled ? '已启用' : '已暂停'}
                        variant={rule.enabled ? 'success' : 'neutral'}
                      />
                    </div>
                    <div className="console-muted">
                      {describeScheduleTiming(rule)} · {deviceNameById.get(rule.device_id) ?? '默认设备'} ·{' '}
                      {targetLabel}
                      {rule.next_run_at
                        ? ` · 下次：${rule.next_run_at.replace('T', ' ').slice(0, 16)}`
                        : ''}
                    </div>
                  </div>
                  <div className="queue-row-actions">
                    <Switch
                      label={`启用 ${rule.name}`}
                      isLabelHidden
                      size="sm"
                      value={rule.enabled}
                      onChange={(next) => void handleToggleRule(rule, next)}
                    />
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
      </Card>
        </>
      )}

      <Dialog
        isOpen={modalOpen}
        onOpenChange={setModalOpen}
        variant={isPhone ? 'fullscreen' : 'standard'}
        width={isPhone ? undefined : '540px'}
        purpose="form"
        data-testid="schedule-dialog"
      >
        <Layout
          header={
            <DialogHeader
              title={editingId ? '编辑计划' : '新建计划'}
              onOpenChange={setModalOpen}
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
                />

                <Selector
                  label="执行设备"
                  options={deviceOptions}
                  value={deviceId}
                  onChange={setDeviceId}
                />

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
                    <TextInput
                      label="每天执行时间（24 小时制 HH:MM）"
                      placeholder="08:00"
                      value={timeHhmm}
                      onChange={setTimeHhmm}
                    />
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
                    hasNumberSteppers
                    value={intervalMinutes}
                    onChange={(v) => setIntervalMinutes(Math.max(1, v))}
                  />
                )}

                {kind === 'once' && (
                  <TextInput
                    label="指定时间（YYYY-MM-DDTHH:MM）"
                    placeholder="2026-11-15T09:30"
                    value={runAt}
                    onChange={setRunAt}
                  />
                )}

                <div className="console-col" style={{ gap: 8 }}>
                  <span className="field-label">执行内容</span>
                  <SegmentedControl
                    label="计划内容类型"
                    value={targetType}
                    size="sm"
                    onChange={(val) => {
                      const nextType = val as 'task' | 'preset';
                      setTargetType(nextType);
                      if (nextType === 'task' && tasks[0]) setTargetKey(tasks[0].key);
                      if (nextType === 'preset' && presets[0]) setTargetKey(presets[0].id);
                    }}
                  >
                    <SegmentedControlItem value="task" label="单个任务" />
                    <SegmentedControlItem
                      value="preset"
                      label="任务预设"
                      isDisabled={presets.length === 0}
                    />
                  </SegmentedControl>
                </div>

                {targetType === 'task' ? (
                  <>
                    <Selector
                      label="选择任务"
                      options={taskOptions}
                      value={targetKey}
                      onChange={setTargetKey}
                    />
                    {selectedTask?.takes_times && (
                      <NumberInput
                        label="执行次数"
                        min={1}
                        max={9999}
                        isIntegerOnly
                        hasNumberSteppers
                        value={times}
                        onChange={(v) => setTimes(Math.max(1, v))}
                      />
                    )}
                  </>
                ) : (
                  <Selector
                    label="选择预设"
                    options={presetOptions}
                    value={targetKey}
                    onChange={setTargetKey}
                  />
                )}

                <Switch
                  label="到点自动开始执行（否则仅加入排队）"
                  value={autoStart}
                  onChange={setAutoStart}
                />
              </div>
            </LayoutContent>
          }
          footer={
            <LayoutFooter hasDivider>
              <div className="dialog-footer-actions">
                <Button label="取消" variant="ghost" onClick={() => setModalOpen(false)} />
                <Button
                  label={saving ? '保存中…' : '保存计划'}
                  variant="primary"
                  isDisabled={saving || !targetKey || !deviceId || weekdays.length === 0}
                  onClick={() => void handleSaveRule()}
                />
              </div>
            </LayoutFooter>
          }
        />
      </Dialog>
    </div>
  );
}

export default SchedulesView;
