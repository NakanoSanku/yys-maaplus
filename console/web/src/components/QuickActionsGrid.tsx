import { useEffect, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Minus, Play, Plus } from 'lucide-react';
import type { QuickActionConfig, TaskCatalogEntry, WorkerState } from '../api/types';
import { getTaskStartHint } from '../utils/labels';

export interface QuickActionsGridProps {
  actions: QuickActionConfig[];
  tasks: TaskCatalogEntry[];
  workerState: WorkerState;
  disabled?: boolean;
  onQuickRun: (action: QuickActionConfig, count: number) => Promise<void> | void;
}

export function QuickActionsGrid({
  actions,
  tasks,
  workerState,
  disabled = false,
  onQuickRun,
}: QuickActionsGridProps) {
  const [counts, setCounts] = useState<Record<number, number>>({});
  const [runningIdx, setRunningIdx] = useState<number | null>(null);

  useEffect(() => {
    const next: Record<number, number> = {};
    actions.forEach((action, idx) => {
      next[idx] = Math.max(1, action.default_count || 1);
    });
    setCounts(next);
  }, [actions]);

  if (actions.length === 0) {
    return (
      <div className="console-muted" data-testid="quick-actions-empty">
        暂无常用任务，可在「设置 → 引导与提示」中添加快捷卡片。
      </div>
    );
  }

  const adjustCount = (idx: number, delta: number) => {
    setCounts((prev) => {
      const current = prev[idx] ?? actions[idx]?.default_count ?? 1;
      const updated = Math.max(1, Math.min(9999, current + delta));
      return { ...prev, [idx]: updated };
    });
  };

  const triggerAction = async (idx: number, action: QuickActionConfig, takesTimes: boolean) => {
    if (disabled || runningIdx !== null) return;
    const count = takesTimes ? Math.max(1, counts[idx] ?? action.default_count ?? 1) : 1;
    setRunningIdx(idx);
    try {
      await onQuickRun(action, count);
    } finally {
      setRunningIdx(null);
    }
  };

  const isIdleAutoStart = workerState === 'idle';

  return (
    <div className="quick-actions-grid" data-testid="quick-actions-grid">
      {actions.map((action, idx) => {
        const spec = tasks.find((t) => t.key === action.task_key);
        const takesTimes = spec ? spec.takes_times : false;
        const count = takesTimes ? Math.max(1, counts[idx] ?? action.default_count ?? 1) : 1;
        const isBusy = runningIdx === idx;
        const hint = getTaskStartHint(spec);

        return (
          <div key={`${action.task_key}-${idx}`} className="quick-action-card">
            <button
              type="button"
              className="quick-action-trigger"
              disabled={disabled || runningIdx !== null || !spec}
              onClick={() => void triggerAction(idx, action, takesTimes)}
            >
              <div className="quick-action-head">
                <span className="quick-action-title">{action.label}</span>
                <Badge
                  label={takesTimes ? `${count} 次` : '单次'}
                  variant={takesTimes ? 'info' : 'neutral'}
                />
              </div>
              <div className="quick-action-hint">{hint}</div>
              {spec && !spec.enabled_by_default && (
                <div className="quick-action-hint">默认未启用，请先在「设置 → 配置」确认活动与安全开关。</div>
              )}
              <div className="quick-action-cta">
                <Play size={14} aria-hidden="true" />
                <span>
                  {isBusy ? '加入中…' : isIdleAutoStart ? '点击直接开始' : '加入排队'}
                </span>
              </div>
            </button>

            {takesTimes && (
              <div className="quick-action-stepper" aria-label={`${action.label} 次数调整`}>
                <span className="console-muted quick-action-count-label">次数</span>
                <div className="quick-action-stepper-controls">
                  <IconButton
                    label={`减少 ${action.label} 次数`}
                    icon={<Minus size={14} />}
                    size="sm"
                    variant="ghost"
                    isDisabled={disabled || count <= 1}
                    onClick={() => adjustCount(idx, -1)}
                  />
                  <span className="quick-action-count-val" data-testid={`quick-count-${idx}`}>
                    {count}
                  </span>
                  <IconButton
                    label={`增加 ${action.label} 次数`}
                    icon={<Plus size={14} />}
                    size="sm"
                    variant="ghost"
                    isDisabled={disabled || count >= 9999}
                    onClick={() => adjustCount(idx, 1)}
                  />
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
