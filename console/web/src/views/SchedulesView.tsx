import { useMemo, useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import { CalendarClock, Pencil, Plus, Trash2 } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { Device, QueuePreset, ScheduleRule, SchedulesState, TaskCatalogEntry } from '../api/types';
import { InlineError, PanelHeader } from '../components/Panel';
import { GuildWeekDialog } from './GuildWeekDialog';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { AstryxZhCnProvider } from '../i18n/zhCn';
import { formatActionableError, taskProgressUnit } from '../utils/labels';
import { formatScheduleRuleName } from '../utils/queuePlans';
import { WEEKDAY_NAMES, buildWeek, describeTiming } from './scheduleTiming';
import { useScheduleEditor } from './useScheduleEditor';
import { ScheduleRuleDialog } from './ScheduleRuleDialog';

export type ScheduleIntent =
  | { type: 'edit'; ruleId: string; nonce: number }
  | {
    type: 'create';
    deviceId: string;
    accountId?: string;
    targetType?: 'task' | 'preset';
    taskKey: string;
    times: number | null;
    options: Record<string, unknown>;
    nonce: number;
  };

export interface SchedulesViewProps {
  canAdmin?: boolean;
  devices: Device[];
  selectedDeviceId: string;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  schedules: SchedulesState;
  isPhone: boolean;
  radar?: import('react').ReactNode;
  intent?: ScheduleIntent;
  onNavigationDirty?: (dirty: boolean) => void;
  onIntentHandled?: () => void;
  onRuleCreated: (rule: ScheduleRule) => void;
  onRuleEnabled: (rule: ScheduleRule) => void;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function SchedulesView({
  canAdmin = false,
  devices,
  selectedDeviceId,
  tasks,
  presets,
  schedules,
  isPhone,
  intent, radar,
  onIntentHandled, onNavigationDirty,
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
  const [deleteTarget, setDeleteTarget] = useState<ScheduleRule>();
  const isDefaultCutIn = (key: string) => Boolean(taskByKey.get(key)?.default_cut_in);
  const editor = useScheduleEditor({tasks, presets, schedules, intent, onIntentHandled, onNavigationDirty,
    onNotify, onRuleCreated, onRefresh, activeDeviceId, deviceNameById, taskByKey, presetById, isDefaultCutIn});
  const { openCreate, openEdit } = editor;
  // Keyed by the calendar day, so a page left open past midnight moves to the new week.
  const today = new Date().toDateString();
  const week = useMemo(() => buildWeek(schedules.rules, new Date(today)), [schedules.rules, today]);
  const hasWeekEntries = week.some((day) => day.length > 0);
  const intervalRules = schedules.rules.filter((r) => r.kind === 'interval');
  const todayIndex = (new Date().getDay() + 6) % 7;
  const targetLabel = (rule: ScheduleRule) => (rule.target_type === 'task'
    ? (taskByKey.get(rule.target_key)?.name ?? rule.target_key)
    : (presetById.get(rule.target_key)?.name ?? rule.target_key));
  const ruleDisplayName = (rule: ScheduleRule) => (
    rule.target_type === 'preset' ? formatScheduleRuleName(rule, targetLabel(rule)) : rule.name
  );
  const ruleDeviceName = (rule: ScheduleRule) => [
    devices.length > 1 ? deviceNameById.get(rule.device_id) ?? '未知模拟器' : '',
    rule.account_id ? devices.find((d) => d.id === rule.device_id)?.accounts?.[rule.account_id]?.name ?? rule.account_id : '',
  ].filter(Boolean).join(' · ');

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
      setDeleteTarget(undefined);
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
      <VStack gap={4} className="yys-content-column" data-testid="schedules-view">
      {radar}
      {schedules.conflicts?.filter(c=>!activeDeviceId||c.device_id===activeDeviceId).map(c=><InlineError key={c.first_rule_id+'-'+c.second_rule_id+'-'+c.at}
        title="定时窗口冲突" description={c.suggestion} />)}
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
                <PanelHeader title="本周"
                  actions={intervalRules.length > 0 && (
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
                />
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
              <PanelHeader title="定时开跑" level={1} actions={<>{canAdmin && <GuildWeekDialog devices={devices} selectedDeviceId={activeDeviceId} isPhone={isPhone} onRefresh={onRefresh} onNotify={onNotify}/>}
                {schedules.rules.length > 0 && createButton}</>} />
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
                      rule.target_type === 'task' && rule.times != null && (rule.times > 1 || taskByKey.get(rule.target_key)?.takes_times)
                        ? `${rule.times} ${taskProgressUnit(rule.target_key)}` : '',
                      devName,
                      rule.enabled && rule.next_run_at ? `下次 ${rule.next_run_at.replace('T', ' ').slice(5, 16)}` : '',
                      rule.last_run_at ? `上次 ${rule.last_run_at.replace('T', ' ').slice(5, 16)}` : '',
                      rule.last_error ? `上次失败：${rule.last_error}` : '',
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
                            {rule.cut_in && (
                              <Token
                                size="sm"
                                color="blue"
                                label={rule.target_type === 'task' && Boolean(taskByKey.get(rule.target_key)?.supports_cut_in)
                                  ? '插队'
                                  : '队首优先'}
                              />
                            )}
                          </HStack>
                        }
                        description={
                          <VStack gap={0.5}>
                            <Text type="supporting" textWrap="pretty">{description}</Text>
                            {rule.retry && (
                              <Text type="supporting" weight="semibold" textWrap="pretty">
                                将在 {rule.retry.next_at.slice(11, 16)} 重试（第 {rule.retry.attempt}/{rule.retry.limit} 次）
                              </Text>
                            )}
                          </VStack>
                        }
                        endContent={
                          <HStack gap={1} align="center">
                            <Switch
                              label={`开关 ${ruleDisplayName(rule)}`}
                              isLabelHidden
                              size="sm"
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
                              className="touch-target-btn" onClick={() => setDeleteTarget(rule)}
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

      <ResponsiveConfirm isOpen={Boolean(deleteTarget)} onOpenChange={(open) => { if (!open && !deletingId) setDeleteTarget(undefined); }}
        title="删除定时规则？" description={`「${deleteTarget?.name ?? ''}」将停止安排后续任务。`}
        actionLabel="删除规则" cancelLabel="取消" actionVariant="destructive"
        onAction={() => { if (deleteTarget) void handleDeleteRule(deleteTarget.id); }} />
      <ScheduleRuleDialog editor={editor} devices={devices} presets={presets} isPhone={isPhone} taskByKey={taskByKey} isDefaultCutIn={isDefaultCutIn} />
      </VStack>
    </AstryxZhCnProvider>
  );
}

export default SchedulesView;
