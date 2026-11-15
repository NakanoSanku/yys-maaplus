import { useMemo } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { ChevronRight } from 'lucide-react';
import { useTimeline } from '../hooks/useTimeline';
import type { Device, QueueItem, TaskCatalogEntry } from '../api/types';
import {
  formatNextUpSubtitle,
  getSourceBadge,
  getTimelineWarnings,
} from '../utils/timeline';

export interface NextUpCardProps {
  device: Device;
  tasks: TaskCatalogEntry[];
  queueItems: QueueItem[];
  timelineRevision?: number;
  onOpenTimeline?: () => void;
}

export function NextUpCard({
  device,
  tasks,
  queueItems,
  timelineRevision = 0,
  onOpenTimeline,
}: NextUpCardProps) {
  const { timeline, loading, errorMsg } = useTimeline(
    device.id, JSON.stringify([device.worker, queueItems, timelineRevision]),
  );
  const entries = timeline?.entries ?? [];

  const taskByKey = useMemo(() => {
    const map = new Map<string, TaskCatalogEntry>();
    for (const task of tasks) map.set(task.key, task);
    return map;
  }, [tasks]);

  const upcoming = useMemo(() => {
    const running = entries.filter((entry) => entry.source === 'running');
    const nextFuture = entries
      .filter(
        (entry) =>
          entry.source === 'queue' ||
          entry.source === 'schedule' ||
          entry.source === 'foster',
      )
      .slice(0, 3);
    return [...running, ...nextFuture];
  }, [entries]);

  return (
    <Card padding={3} variant="default" data-testid="next-up-card">
      <div className="nextup-header">
        <div className="console-inline-gap">
          <h3 className="panel-title">接下来</h3>
          {loading && upcoming.length === 0 && (
            <span className="console-muted" style={{ fontSize: 12 }}>
              更新中…
            </span>
          )}
        </div>
        <Button
          label="查看完整时间轴"
          variant="ghost"
          size="sm"
          icon={<ChevronRight size={15} />}
          onClick={() => onOpenTimeline?.()}
        />
      </div>

      {errorMsg && <div role="alert" className="console-muted">时间轴更新失败：{errorMsg}</div>}
      {upcoming.length === 0 && !loading && !errorMsg ? (
        <div className="nextup-empty console-muted">未来 24 小时暂无排队或计划任务</div>
      ) : (
        <div className="nextup-list">
          {upcoming.map((entry) => {
            const sourceBadge = getSourceBadge(entry);
            const taskMeta = taskByKey.get(entry.task_key);
            const warnings = getTimelineWarnings(entry, taskMeta?.enabled_by_default);
            return (
              <div key={entry.id} className="nextup-row" data-testid={`nextup-item-${entry.id}`}>
                <div className="nextup-row-main">
                  <div className="nextup-row-title">
                    <span className="nextup-task-name">{entry.task_name}</span>
                    <Badge label={sourceBadge.label} variant={sourceBadge.variant} />
                    {entry.source === 'running' && entry.times > 1 && (
                      <span className="console-muted" style={{ fontSize: 12 }}>
                        {entry.completed}/{entry.times} 次
                      </span>
                    )}
                    {entry.source !== 'running' && entry.times > 1 && (
                      <span className="console-muted" style={{ fontSize: 12 }}>
                        × {entry.times}
                      </span>
                    )}
                  </div>
                  <div className="nextup-row-sub">
                    <span>{formatNextUpSubtitle(entry, timeline?.now)}</span>
                    {warnings.map((warn) => (
                      <span key={warn} className="timeline-inline-warn">
                        · {warn}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}
export default NextUpCard;
