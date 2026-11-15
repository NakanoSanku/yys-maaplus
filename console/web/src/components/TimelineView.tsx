import { useEffect, useMemo, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Selector } from '@astryxdesign/core/Selector';
import { ChevronDown, ChevronRight, RefreshCw } from 'lucide-react';
import { useTimeline } from '../hooks/useTimeline';
import type {
  Device,
  QueueItem,
  ScheduleRule,
  SchedulesState,
  TaskCatalogEntry,
  TimelineEntry,
} from '../api/types';
import {
  TIMELINE_OUTCOME_META,
  formatEstimatedMinutes,
  formatHHMM,
  formatTimeRange,
  getDayGroupLabel,
  getEstimateBasisLabel,
  getSourceBadge,
  getTimelineWarnings,
} from '../utils/timeline';
import { TimelineDetailPanel } from './TimelineDetailPanel';

export interface TimelineViewProps {
  devices: Device[];
  tasks: TaskCatalogEntry[];
  schedules: SchedulesState | null;
  queuesByDevice: Record<string, QueueItem[]>;
  timelineRevision?: number;
  onRefresh: () => Promise<void> | void;
  onNotify: (msg: string, isError?: boolean) => void;
  onReorderQueue?: (deviceId: string, orderedIds: string[]) => Promise<void>;
  onRemoveQueueItem?: (deviceId: string, itemId: string) => Promise<void>;
  onEditSchedule?: (rule: ScheduleRule) => void;
  onToggleSchedule?: (rule: ScheduleRule, enabled: boolean) => Promise<void>;
  onOpenScheduleList?: () => void;
}

const DAY_GROUPS: Array<'今天' | '明天' | '后续'> = ['今天', '明天', '后续'];

export function TimelineView({
  devices,
  tasks,
  schedules,
  queuesByDevice,
  timelineRevision = 0,
  onRefresh,
  onNotify,
  onReorderQueue,
  onRemoveQueueItem,
  onEditSchedule,
  onToggleSchedule,
  onOpenScheduleList,
}: TimelineViewProps) {
  const [deviceFilter, setDeviceFilter] = useState<string>('all');
  const { timeline, loading, errorMsg, refresh: loadTimeline } = useTimeline(
    deviceFilter, JSON.stringify([timelineRevision, devices, schedules, queuesByDevice]),
  );
  const [historyCollapsed, setHistoryCollapsed] = useState(false);
  const [selectedEntry, setSelectedEntry] = useState<TimelineEntry | null>(null);

  useEffect(() => {
    if (deviceFilter !== 'all' && !devices.some((d) => d.id === deviceFilter)) {
      setDeviceFilter('all');
    }
  }, [deviceFilter, devices]);

  const taskByKey = useMemo(() => new Map(tasks.map((t) => [t.key, t])), [tasks]);

  const entries = timeline?.entries ?? [];
  const nowIso = timeline?.now ?? new Date().toISOString();
  const detailEntry = selectedEntry && timeline
    ? entries.find((entry) => entry.id === selectedEntry.id) ?? null : selectedEntry;

  const historyEntries = useMemo(
    () => entries.filter((e) => e.source === 'history'),
    [entries],
  );
  const runningEntries = useMemo(
    () => entries.filter((e) => e.source === 'running'),
    [entries],
  );
  const upcomingGroups = useMemo(() => {
    const grouped: Record<'今天' | '明天' | '后续', TimelineEntry[]> = {
      今天: [],
      明天: [],
      后续: [],
    };
    entries
      .filter((e) => e.source !== 'history' && e.source !== 'running')
      .forEach((entry) => {
        grouped[getDayGroupLabel(entry.expected_start, nowIso)].push(entry);
      });
    return grouped;
  }, [entries, nowIso]);

  const hasUpcoming = DAY_GROUPS.some((day) => upcomingGroups[day].length > 0);
  const showDeviceTag = devices.length > 1 && deviceFilter === 'all';

  const deviceOptions = useMemo(
    () => [
      { value: 'all', label: '全部设备' },
      ...devices.map((d) => ({ value: d.id, label: d.name })),
    ],
    [devices],
  );

  const renderEntryCard = (entry: TimelineEntry) => {
    const taskMeta = taskByKey.get(entry.task_key);
    const sourceBadge = getSourceBadge(entry);
    const warnings = getTimelineWarnings(entry, taskMeta?.enabled_by_default);
    const outcomeMeta =
      entry.source === 'history'
        ? TIMELINE_OUTCOME_META[entry.status] ?? {
            label: entry.status || '已记录',
            variant: 'neutral' as const,
          }
        : null;
    const isHistory = entry.source === 'history';
    const isRunning = entry.source === 'running';

    return (
      <button
        key={entry.id}
        type="button"
        className={`timeline-card${isHistory ? ' is-history' : ''}${isRunning ? ' is-running' : ''}`}
        data-testid={`timeline-card-${entry.id}`}
        onClick={() => setSelectedEntry(entry)}
      >
        <div className="timeline-card-time console-mono">
          <span>{formatTimeRange(entry)}</span>
          {showDeviceTag && entry.device_name ? (
            <span className="timeline-card-device">{entry.device_name}</span>
          ) : null}
        </div>

        <div className="timeline-card-body">
          <div className="timeline-card-top">
            <span className="timeline-card-title">{entry.task_name}</span>
            <div className="timeline-card-badges">
              <Badge label={sourceBadge.label} variant={sourceBadge.variant} />
              {outcomeMeta ? (
                <Badge label={outcomeMeta.label} variant={outcomeMeta.variant} />
              ) : null}
              {isRunning ? (
                <span className="console-mono console-muted">
                  已完成 {entry.completed}/{entry.times || '-'}
                </span>
              ) : entry.times > 0 ? (
                <span className="console-mono console-muted">{entry.times} 次</span>
              ) : null}
            </div>
          </div>

          <div className="timeline-card-meta">
            <span className="timeline-card-estimate">
              {formatEstimatedMinutes(entry.estimate_seconds)} ·{' '}
              {getEstimateBasisLabel(entry.estimate_basis)}
            </span>
            {warnings.map((w) => (
              <Badge key={w} label={w} variant="orange" />
            ))}
          </div>
        </div>
      </button>
    );
  };

  return (
    <div className="timeline-view" data-testid="timeline-view">
      <Card padding={4}>
        <div className="timeline-toolbar">
          <div className="timeline-toolbar-left">
            <h3 className="panel-title">未来 24 小时安排</h3>
            <span className="console-muted">自动按当前队列、定时计划与寄养推算时间</span>
            <span className="console-muted">时间按当前浏览器时区（{Intl.DateTimeFormat().resolvedOptions().timeZone}）显示</span>
          </div>
          <div className="timeline-toolbar-actions">
            {devices.length > 1 ? (
              <div className="timeline-device-filter">
                <Selector
                  label="设备筛选"
                  size="sm"
                  options={deviceOptions}
                  value={deviceFilter}
                  onChange={setDeviceFilter}
                />
              </div>
            ) : null}
            <Button
              label="刷新"
              size="sm"
              variant="secondary"
              icon={<RefreshCw size={14} />}
              isLoading={loading}
              onClick={() => void loadTimeline(false)}
            />
          </div>
        </div>

        {errorMsg ? <div className="queue-row-error">{errorMsg}</div> : null}

        {entries.length === 0 && !loading && !errorMsg ? (
          <EmptyState
            isCompact
            title="未来 24 小时暂无安排"
            description="在首页加入队列或切到「计划列表」添加定时任务后，会在这里按时间顺序展示。"
          />
        ) : (
          <div className="timeline-sections">
            {historyEntries.length > 0 ? (
              <section className="timeline-group" data-testid="timeline-group-history">
                <button
                  type="button"
                  className="timeline-group-toggle"
                  onClick={() => setHistoryCollapsed((prev) => !prev)}
                >
                  {historyCollapsed ? <ChevronRight size={16} /> : <ChevronDown size={16} />}
                  <span>已完成 ({historyEntries.length})</span>
                </button>
                {!historyCollapsed ? (
                  <div className="timeline-list">{historyEntries.map(renderEntryCard)}</div>
                ) : null}
              </section>
            ) : null}

            <div className="timeline-now-marker" data-testid="timeline-now-marker">
              <span className="timeline-now-dot" aria-hidden="true" />
              <span className="timeline-now-label">现在 {formatHHMM(nowIso)}</span>
              <span className="timeline-now-line" aria-hidden="true" />
            </div>

            {runningEntries.length > 0 ? (
              <section className="timeline-group" data-testid="timeline-group-running">
                <h4 className="timeline-group-title">正在运行</h4>
                <div className="timeline-list">{runningEntries.map(renderEntryCard)}</div>
              </section>
            ) : null}

            {hasUpcoming ? (
              <section className="timeline-group" data-testid="timeline-group-upcoming">
                <h4 className="timeline-group-title">接下来</h4>
                {DAY_GROUPS.map((day) => {
                  const list = upcomingGroups[day];
                  if (list.length === 0) return null;
                  return (
                    <div key={day} className="timeline-day-bucket" data-testid={`timeline-day-${day}`}>
                      <div className="timeline-day-heading">{day}</div>
                      <div className="timeline-list">{list.map(renderEntryCard)}</div>
                    </div>
                  );
                })}
              </section>
            ) : runningEntries.length === 0 ? (
              <div className="console-muted" style={{ padding: '8px 0' }}>
                接下来 24 小时暂无待执行任务。
              </div>
            ) : null}
          </div>
        )}
      </Card>

      <TimelineDetailPanel
        entry={detailEntry}
        tasks={tasks}
        devices={devices}
        schedules={schedules}
        queuesByDevice={queuesByDevice}
        onClose={() => setSelectedEntry(null)}
        onRefresh={async () => {
          await onRefresh();
          await loadTimeline(true);
        }}
        onNotify={onNotify}
        onReorderQueue={onReorderQueue}
        onRemoveQueueItem={onRemoveQueueItem}
        onEditSchedule={onEditSchedule}
        onToggleSchedule={onToggleSchedule}
        onOpenScheduleList={onOpenScheduleList}
      />
    </div>
  );
}
