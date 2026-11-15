import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Drawer, DrawerHeader } from '@astryxdesign/core/Drawer';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { consoleApi } from '../api/client';
import type {
  Device,
  HistoryItem,
  QueueItem,
  ScheduleRule,
  SchedulesState,
  TaskCatalogEntry,
  TimelineEntry,
} from '../api/types';
import { useBreakpoint } from '../hooks/useBreakpoint';
import {
  TIMELINE_OUTCOME_META,
  computePendingSwapOrder,
  formatDateTimeShort,
  formatDurationCompact,
  formatTimeRange,
  getEstimateBasisLabel,
  getSourceBadge,
  getTimelineWarnings,
} from '../utils/timeline';
import { FailureReportContent } from './FailureReportContent';
import { ResponsiveConfirm } from './ResponsiveConfirm';

export interface TimelineDetailPanelProps {
  entry: TimelineEntry | null;
  tasks: TaskCatalogEntry[];
  devices: Device[];
  schedules: SchedulesState | null;
  queuesByDevice: Record<string, QueueItem[]>;
  onClose: () => void;
  onRefresh: () => Promise<void> | void;
  onNotify: (msg: string, isError?: boolean) => void;
  onReorderQueue?: (deviceId: string, orderedIds: string[]) => Promise<void>;
  onRemoveQueueItem?: (deviceId: string, itemId: string) => Promise<void>;
  onEditSchedule?: (rule: ScheduleRule) => void;
  onToggleSchedule?: (rule: ScheduleRule, enabled: boolean) => Promise<void>;
  onOpenScheduleList?: () => void;
}

function formatOptionsEntries(options: Record<string, unknown> | undefined): Array<[string, string]> {
  if (!options) return [];
  return Object.entries(options)
    .filter(([, val]) => val !== undefined && val !== '')
    .map(([key, val]) => {
      if (typeof val === 'boolean') return [key, val ? '是' : '否'];
      if (typeof val === 'object' && val !== null) return [key, JSON.stringify(val)];
      return [key, String(val)];
    });
}

export function TimelineDetailPanel({
  entry,
  tasks,
  devices,
  schedules,
  queuesByDevice,
  onClose,
  onRefresh,
  onNotify,
  onReorderQueue,
  onRemoveQueueItem,
  onEditSchedule,
  onToggleSchedule,
  onOpenScheduleList,
}: TimelineDetailPanelProps) {
  const { isPhone } = useBreakpoint();
  const [historyItems, setHistoryItems] = useState<HistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [busyAction, setBusyAction] = useState(false);
  const [confirmRemoveOpen, setConfirmRemoveOpen] = useState(false);
  const [showFailureReport, setShowFailureReport] = useState(false);

  useEffect(() => {
    setConfirmRemoveOpen(false);
    setShowFailureReport(false);
    if (!entry || typeof consoleApi.listHistory !== 'function') {
      setHistoryItems([]);
      return;
    }
    let cancelled = false;
    setHistoryLoading(true);
    void consoleApi
      .listHistory(entry.source === 'history' ? 10 : 5, entry.task_key, entry.device_id)
      .then((res) => {
        if (!cancelled) setHistoryItems(res.items ?? []);
      })
      .catch(() => {
        if (!cancelled) setHistoryItems([]);
      })
      .finally(() => {
        if (!cancelled) setHistoryLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [entry?.id]);

  const taskMeta = useMemo(
    () => (entry ? tasks.find((t) => t.key === entry.task_key) : undefined),
    [entry, tasks],
  );

  const deviceQueue = useMemo(() => {
    if (!entry) return [];
    const items = queuesByDevice[entry.device_id];
    return Array.isArray(items) ? items : [];
  }, [entry, queuesByDevice]);

  const liveQueueItem = useMemo(() => {
    if (!entry) return undefined;
    const fromQueue = deviceQueue.find((it) => it.id === entry.queue_item_id);
    if (fromQueue) return fromQueue;
    const dev = devices.find((d) => d.id === entry.device_id);
    const cur = dev?.worker?.current_item;
    return cur && cur.id === entry.queue_item_id ? cur : undefined;
  }, [entry, deviceQueue, devices]);

  const liveRule = useMemo(() => {
    if (!entry || !entry.schedule_id || !schedules?.rules) return undefined;
    return schedules.rules.find((r) => r.id === entry.schedule_id);
  }, [entry, schedules]);

  const recentRuns = useMemo(() => {
    if (!entry) return [];
    return historyItems
      .filter(
        (item) =>
          (item.task === entry.task_key || item.task === entry.task_name) &&
          (!entry.device_id || !item.device_id || item.device_id === entry.device_id),
      )
      .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
      .slice(0, 5);
  }, [entry, historyItems]);

  const matchedHistory = useMemo(() => {
    if (!entry || entry.source !== 'history') return undefined;
    return historyItems.find(
      (item) =>
        entry.id === `hist-${item.id}` ||
        entry.id === `hist-${item.run_id}` ||
        (Boolean(entry.queue_item_id) && item.id === entry.queue_item_id) ||
        item.id === entry.id,
    );
  }, [entry, historyItems]);

  const liveOptions = useMemo(() => {
    if (!entry) return {};
    if (liveQueueItem?.options && Object.keys(liveQueueItem.options).length > 0) {
      return liveQueueItem.options;
    }
    if (liveRule?.options && Object.keys(liveRule.options).length > 0) {
      return liveRule.options;
    }
    return {};
  }, [entry, liveQueueItem, liveRule]);

  const optionEntries = useMemo(() => formatOptionsEntries(liveOptions), [liveOptions]);

  const moveUpIds = useMemo(
    () =>
      entry?.source === 'queue' && entry.queue_item_id
        ? computePendingSwapOrder(deviceQueue, entry.queue_item_id, -1)
        : null,
    [entry, deviceQueue],
  );

  const moveDownIds = useMemo(
    () =>
      entry?.source === 'queue' && entry.queue_item_id
        ? computePendingSwapOrder(deviceQueue, entry.queue_item_id, 1)
        : null,
    [entry, deviceQueue],
  );

  const handleReorder = async (orderedIds: string[] | null, label: string) => {
    if (!entry || !orderedIds) return;
    setBusyAction(true);
    try {
      if (onReorderQueue) {
        await onReorderQueue(entry.device_id, orderedIds);
      } else {
        await consoleApi.reorderQueue(entry.device_id, orderedIds);
      }
      await onRefresh();
      onNotify(`已${label}：${entry.task_name}`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : `${label}失败`, true);
    } finally {
      setBusyAction(false);
    }
  };

  const handleConfirmRemove = async () => {
    if (!entry || !entry.queue_item_id) return;
    setBusyAction(true);
    try {
      if (onRemoveQueueItem) {
        await onRemoveQueueItem(entry.device_id, entry.queue_item_id);
      } else {
        await consoleApi.removeQueueItem(entry.device_id, entry.queue_item_id);
      }
      setConfirmRemoveOpen(false);
      await onRefresh();
      onNotify(`已从队列移除：${entry.task_name}`);
      onClose();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '移除队列项失败', true);
    } finally {
      setBusyAction(false);
    }
  };

  const handleToggleRule = async () => {
    if (!liveRule || !onToggleSchedule) return;
    setBusyAction(true);
    try {
      await onToggleSchedule(liveRule, !liveRule.enabled);
      await onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '切换计划状态失败', true);
    } finally {
      setBusyAction(false);
    }
  };

  const sourceBadge = entry ? getSourceBadge(entry) : null;
  const warnings = entry ? getTimelineWarnings(entry, taskMeta?.enabled_by_default) : [];
  const hasFailureReport = Boolean(
    matchedHistory &&
      (matchedHistory.failures.length > 0 ||
        Boolean(matchedHistory.error) ||
        entry?.status === 'failed'),
  );

  const renderFooterActions = () => {
    if (!entry) return null;
    const actionButtons: ReactNode[] = [];

    if (entry.source === 'queue' && entry.queue_item_id) {
      actionButtons.push(
        <Button
          key="up"
          label="上移"
          size="sm"
          variant="secondary"
          isDisabled={!moveUpIds || busyAction}
          onClick={() => void handleReorder(moveUpIds, '上移')}
        />,
        <Button
          key="down"
          label="下移"
          size="sm"
          variant="secondary"
          isDisabled={!moveDownIds || busyAction}
          onClick={() => void handleReorder(moveDownIds, '下移')}
        />,
        <Button
          key="remove"
          label="删除"
          size="sm"
          variant="destructive"
          isDisabled={busyAction}
          onClick={() => setConfirmRemoveOpen(true)}
        />,
      );
    }

    if (entry.source === 'schedule' && liveRule) {
      if (onEditSchedule) {
        actionButtons.push(
          <Button
            key="edit"
            label="编辑计划"
            size="sm"
            variant="secondary"
            isDisabled={busyAction}
            onClick={() => {
              onClose();
              onEditSchedule(liveRule);
            }}
          />,
        );
      }
      if (onToggleSchedule) {
        actionButtons.push(
          <Button
            key="toggle"
            label={liveRule.enabled ? '暂停此计划' : '启用此计划'}
            size="sm"
            variant="secondary"
            isLoading={busyAction}
            onClick={() => void handleToggleRule()}
          />,
        );
      }
    }

    if (entry.source === 'foster' && onOpenScheduleList) {
      actionButtons.push(
        <Button
          key="foster"
          label="管理寄养设置"
          size="sm"
          variant="secondary"
          onClick={() => {
            onClose();
            onOpenScheduleList();
          }}
        />,
      );
    }

    if (entry.source === 'history' && hasFailureReport) {
      actionButtons.push(
        <Button
          key="report"
          label={showFailureReport ? '收起失败报告' : '查看失败报告'}
          size="sm"
          variant={showFailureReport ? 'ghost' : 'secondary'}
          onClick={() => setShowFailureReport((prev) => !prev)}
        />,
      );
    }

    return (
      <LayoutFooter hasDivider>
        <div className="timeline-detail-actions">
          {actionButtons}
          <Button label="关闭" size="sm" variant="ghost" onClick={onClose} />
        </div>
      </LayoutFooter>
    );
  };

  return (
    <>
      <Drawer
        isOpen={Boolean(entry)}
        onOpenChange={(open) => {
          if (!open) onClose();
        }}
        label={entry ? `${entry.task_name} 任务详情` : '任务详情'}
        width={isPhone ? '100%' : 520}
        experimental={{ isFullWidthOnMobile: true }}
        side="end"
      >
        {entry && sourceBadge ? (
          <Layout
            header={
              <DrawerHeader
                title={entry.task_name}
                subtitle={`${entry.device_name || '未绑定设备'} · ${formatDateTimeShort(entry.expected_start)} (${formatTimeRange(entry)})`}
                onOpenChange={(open) => {
                  if (!open) onClose();
                }}
              />
            }
            content={
              <LayoutContent>
                <div className="console-col" style={{ gap: 16 }}>
                  <div className="timeline-detail-badges">
                    <Badge label={sourceBadge.label} variant={sourceBadge.variant} />
                    <Badge
                      label={taskMeta?.verified ? '已实测' : '未实测'}
                      variant={taskMeta?.verified ? 'success' : 'orange'}
                    />
                    {entry.source !== 'history' && taskMeta?.enabled_by_default === false ? (
                      <Badge label="默认禁用任务" variant="orange" />
                    ) : null}
                  </div>

                  <Card variant="muted" padding={3}>
                    <div className="timeline-detail-meta-grid">
                      <div>
                        <span className="console-muted">预计时间</span>
                        <div className="console-mono">{formatTimeRange(entry)}</div>
                      </div>
                      <div>
                        <span className="console-muted">预计耗时</span>
                        <div>
                          {formatDurationCompact(entry.estimate_seconds)} ·{' '}
                          <span className="console-muted">
                            {getEstimateBasisLabel(entry.estimate_basis)}
                          </span>
                        </div>
                      </div>
                    </div>
                    {warnings.length > 0 ? (
                      <div className="timeline-detail-warnings">
                        {warnings.map((w) => (
                          <Badge key={w} label={w} variant="orange" />
                        ))}
                      </div>
                    ) : null}
                  </Card>

                  <div className="timeline-detail-section">
                    <h4 className="timeline-detail-heading">任务说明</h4>
                    <dl className="timeline-info-list">
                      <div className="timeline-info-row">
                        <dt>做什么</dt>
                        <dd>{taskMeta?.summary || '暂无说明'}</dd>
                      </div>
                      <div className="timeline-info-row">
                        <dt>什么时候结束</dt>
                        <dd>{taskMeta?.stop_when || '暂无说明'}</dd>
                      </div>
                      <div className="timeline-info-row">
                        <dt>开始前停在</dt>
                        <dd>{taskMeta?.start_screen || taskMeta?.start_hint || '暂无说明'}</dd>
                      </div>
                      <div className="timeline-info-row">
                        <dt>注意事项</dt>
                        <dd>{taskMeta?.notes || '无'}</dd>
                      </div>
                      <div className="timeline-info-row">
                        <dt>已实测?</dt>
                        <dd>{taskMeta?.verified ? '已实测' : '未实测'}</dd>
                      </div>
                    </dl>
                  </div>

                  <div className="timeline-detail-section">
                    <h4 className="timeline-detail-heading">本次参数</h4>
                    <dl className="timeline-info-list">
                      <div className="timeline-info-row">
                        <dt>执行次数</dt>
                        <dd className="console-mono">
                          {entry.source === 'running' || entry.source === 'history'
                            ? `${entry.completed} / ${entry.times || '-'}`
                            : entry.times > 0
                              ? `${entry.times} 次`
                              : '默认 / 单次'}
                        </dd>
                      </div>
                      <div className="timeline-info-row">
                        <dt>附加选项</dt>
                        <dd>
                          {optionEntries.length === 0 ? (
                            <span className="console-muted">默认设置</span>
                          ) : (
                            <div className="timeline-option-list">
                              {optionEntries.map(([key, val]) => (
                                <span key={key} className="timeline-option-chip console-mono">
                                  {key}={val}
                                </span>
                              ))}
                            </div>
                          )}
                        </dd>
                      </div>
                    </dl>
                  </div>

                  <div className="timeline-detail-section">
                    <h4 className="timeline-detail-heading">最近 5 次历史记录</h4>
                    {historyLoading ? (
                      <div className="console-muted">正在加载历史记录…</div>
                    ) : recentRuns.length === 0 ? (
                      <div className="console-muted">暂无该任务的历史运行记录。</div>
                    ) : (
                      <div className="timeline-history-list">
                        {recentRuns.map((run) => {
                          const outcomeMeta = TIMELINE_OUTCOME_META[run.outcome] ?? {
                            label: run.outcome || '已记录',
                            variant: 'neutral',
                          };
                          return (
                            <div key={run.id} className="timeline-history-row">
                              <span className="console-mono">
                                {formatDateTimeShort(run.started_at || run.timestamp)}
                              </span>
                              <span className="console-muted">
                                {run.duration_seconds != null
                                  ? formatDurationCompact(run.duration_seconds)
                                  : '-'}
                              </span>
                              <span className="console-mono console-muted">
                                {run.times ? `${run.completed}/${run.times}` : `完成 ${run.completed}`}
                              </span>
                              <Badge label={outcomeMeta.label} variant={outcomeMeta.variant} />
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  {entry.source === 'history' && showFailureReport ? (
                    <div className="timeline-detail-section">
                      <h4 className="timeline-detail-heading">失败现场报告</h4>
                      {matchedHistory ? (
                        <FailureReportContent
                          runId={matchedHistory.run_id}
                          error={matchedHistory.error}
                          failures={matchedHistory.failures}
                        />
                      ) : (
                        <div className="console-muted">未找到对应的 failures/ 现场报告。</div>
                      )}
                    </div>
                  ) : null}
                </div>
              </LayoutContent>
            }
            footer={renderFooterActions()}
          />
        ) : null}
      </Drawer>

      <ResponsiveConfirm
        isOpen={confirmRemoveOpen}
        onOpenChange={setConfirmRemoveOpen}
        title="从队列移除任务？"
        description={
          entry ? `确定要从「${entry.device_name}」队列中移除「${entry.task_name}」吗？` : ''
        }
        actionLabel="确认移除"
        cancelLabel="保留"
        actionVariant="destructive"
        isActionLoading={busyAction}
        onAction={() => void handleConfirmRemove()}
      />
    </>
  );
}
