import { useLayoutEffect, useRef, type ReactNode } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { FeedbackButton } from './FeedbackButton';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { ProgressBar } from '@astryxdesign/core/ProgressBar';
import { Tooltip } from '@astryxdesign/core/Tooltip';
import { ListChecks, ListFilter, Pause, Play, ScrollText, Square } from 'lucide-react';
import type { Device, QueueItem, WorkerSnapshot, WorkerState } from '../api/types';
import { STATE_META, formatActionableError } from '../utils/labels';

export interface ControlsBarProps {
  device: Device;
  snapshot: WorkerSnapshot;
  nextItem?: QueueItem | null;
  deviceSelector?: ReactNode;
  busy?: boolean;
  isPhone?: boolean;
  canAdmin?: boolean;
  onAddTask?: () => void;
  onStart: () => void;
  onPause: () => void;
  onResume: () => void;
  onStop: () => void;
  onSkip: () => void;
  onOpenLogs?: (task: string, problemsOnly: boolean, runId?: string) => void;
  onLocateCurrent?: () => void;
  onToggleSafeMode?: (next: boolean) => void;
}

function getPrimaryAction(
  state: WorkerState,
  busy: boolean,
  handlers: { onStart: () => void; onPause: () => void; onResume: () => void },
) {
  switch (state) {
    case 'running':
      return {
        label: '暂停',
        icon: <Pause size={16} />,
        disabled: busy,
        onClick: handlers.onPause,
      };
    case 'paused':
      return {
        label: '继续',
        icon: <Play size={16} />,
        disabled: busy,
        onClick: handlers.onResume,
      };
    case 'starting':
      return { label: '启动中…', icon: <Play size={16} />, disabled: true, onClick: () => undefined };
    case 'pausing':
      return { label: '暂停中…', icon: <Pause size={16} />, disabled: true, onClick: () => undefined };
    case 'stopping':
      return { label: '停止中…', icon: <Square size={16} />, disabled: true, onClick: () => undefined };
    case 'idle':
    case 'error':
    default:
      return {
        label: '开始',
        icon: <Play size={16} />,
        disabled: busy,
        onClick: handlers.onStart,
      };
  }
}

export interface CurrentTaskProgressProps {
  snapshot: WorkerSnapshot;
  nextItem?: QueueItem | null;
}

export function CurrentTaskProgress({ snapshot, nextItem }: CurrentTaskProgressProps) {
  const currentItem = snapshot.current_item;
  const target = currentItem?.progress_target;

  return (
    <div className="controls-progress-row">
      {currentItem && target != null && target > 0 ? (
        <ProgressBar
          label={`当前任务：${currentItem.task_name}`}
          value={currentItem.completed}
          max={target}
          hasValueLabel
          formatValueLabel={() => `${currentItem.completed} / ${target} 次`}
        />
      ) : currentItem ? (
        <div className="console-muted">
          当前任务：{currentItem.task_name}
          {currentItem.completed > 0 && ` · 已完成 ${currentItem.completed} 次`}
        </div>
      ) : (
        <div className="controls-next-task" data-testid="controls-no-active-task">
          <ListChecks size={16} aria-hidden="true" />
          {nextItem ? <span>下一项 <strong>{nextItem.task_name}</strong></span> : <span>队列暂无待运行任务</span>}
        </div>
      )}
    </div>
  );
}

export function ControlsBar({
  device,
  snapshot,
  nextItem,
  deviceSelector,
  busy = false,
  isPhone = false,
  onAddTask,
  onStart,
  onPause,
  onResume,
  onStop,
  onSkip,
  onOpenLogs,
  onLocateCurrent,
}: ControlsBarProps) {
  const phoneDockRef = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (!isPhone) return;
    const dock = phoneDockRef.current;
    const scroller = dock?.closest<HTMLElement>('#astryx-app-shell-main');
    if (!dock || !scroller) return;

    const updateInset = () => scroller.style.setProperty('--console-phone-dock-height', `${dock.offsetHeight}px`);
    updateInset();
    const observer = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(updateInset);
    observer?.observe(dock);
    return () => {
      observer?.disconnect();
      scroller.style.removeProperty('--console-phone-dock-height');
    };
  }, [isPhone]);

  const state = snapshot.state ?? device.worker?.state ?? 'idle';
  const meta = STATE_META[state] ?? STATE_META.idle;
  const isIdle = state === 'idle' || state === 'error';
  const canStop = !busy && !isIdle && state !== 'stopping';
  const canSkip = !busy && (state === 'running' || state === 'paused');

  const noPending = nextItem === null || (nextItem === undefined && device.pending_count === 0);
  const primary = onAddTask
    ? { label: '添加任务', icon: undefined, disabled: busy, onClick: onAddTask }
    : getPrimaryAction(state, busy || (isIdle && (noPending || !device.enabled)), { onStart, onPause, onResume });
  const currentItem = snapshot.current_item;
  const currentTask = currentItem?.task_name ?? '';
  const target = currentItem?.progress_target;
  const hasTarget = target != null && target > 0;
  const openTaskLogs = currentTask && onOpenLogs ? () => onOpenLogs(currentTask, false, currentItem?.run_id) : undefined;
  const hasRecordedRun = Boolean(device.last_error && device.last_error_run_id && (state !== 'error' || !snapshot.last_error));
  const errorText = hasRecordedRun ? device.last_error : snapshot.last_error || device.last_error;
  const openErrorLogs = errorText && onOpenLogs ? () => onOpenLogs(
    hasRecordedRun ? device.last_error_task || '' : '', true, hasRecordedRun ? device.last_error_run_id : undefined,
  ) : undefined;

  const statusBadges = (
    <>
      <Badge label={meta.label} variant={meta.badgeVariant} />
      {device.safe_mode && (
        <Tooltip content="安全试运行每次最多运行 1～3 次。可在「设备」页编辑这台设备时关闭。">
          <span><Badge label="安全试运行" variant="info" /></span>
        </Tooltip>
      )}
    </>
  );
  const progress = <CurrentTaskProgress snapshot={snapshot} nextItem={nextItem} />;
  const error = errorText && (
    <div className="controls-error-row">
      <Banner status="error" container="card" collapsible={false} title="最近记录的故障"
        description={formatActionableError(errorText)}
        endContent={isPhone && openErrorLogs && <Button label="查看故障日志" variant="secondary" size="sm"
          className="touch-target-btn" onClick={openErrorLogs} />} />
    </div>
  );
  const actions = (
    <div className={isPhone ? 'controls-action-row is-phone' : 'controls-action-row'}>
      <Button
        label={primary.label}
        variant="primary"
        size="md"
        icon={primary.icon}
        isDisabled={primary.disabled}
        isLoading={isPhone && busy}
        onClick={primary.onClick}
        className={isPhone ? 'controls-primary-btn' : undefined}
      />
      {!isPhone && (
        <Button label="停止" variant="secondary" size="md" icon={<Square size={15} />}
          isDisabled={!canStop} onClick={onStop} />
      )}
      {!isPhone && (openTaskLogs || openErrorLogs) && (
        <Button
          label={currentTask ? '任务日志' : '查看异常'}
          variant="ghost"
          size="md"
          icon={<ListFilter size={16} />}
          onClick={openTaskLogs || openErrorLogs}
        />
      )}
      <MoreMenu
        label="更多控制"
        variant={isPhone ? 'secondary' : 'ghost'}
        size="md"
        className={isPhone ? 'touch-target-btn' : undefined}
        items={[
          ...(isPhone ? [{
            label: '停止任务',
            variant: 'destructive' as const,
            isDisabled: !canStop,
            onClick: onStop,
          }] : []),
          {
            label: '跳过当前任务',
            isDisabled: !canSkip,
            onClick: onSkip,
          },
        ]}
      />
      {!isPhone && <FeedbackButton deviceId={device.id} />}
    </div>
  );

  if (isPhone) {
    return (
      <>
        <div className="mobile-control-dock" ref={phoneDockRef}>
          <Card padding={2} variant="default" elevation="low"
            className="controls-bar-card is-phone" data-testid="controls-bar">
            <div className="controls-mobile-device">
              {deviceSelector ?? <h2 className="controls-device-name" title={device.name}>{device.name}</h2>}
            </div>
            {actions}
            {currentItem && (
              <div className="controls-dock-task">
                <div className="controls-dock-summary">
                  <strong className="controls-dock-task-name" title={currentTask}>{currentTask}</strong>
                  <div className="controls-phone-status">
                    {statusBadges}
                    {(hasTarget || currentItem.completed > 0) && (
                      <span className="console-muted controls-dock-count">
                        {hasTarget ? `${currentItem.completed} / ${target} 次` : `已完成 ${currentItem.completed} 次`}
                      </span>
                    )}
                  </div>
                </div>
                {(onLocateCurrent || openTaskLogs) && (
                  <div className="controls-dock-actions">
                    {onLocateCurrent && <Button label="定位" aria-label="定位当前任务" variant="ghost"
                      size="sm" className="touch-target-btn" onClick={onLocateCurrent} />}
                    {openTaskLogs && <Button label="日志" aria-label="任务日志" icon={<ScrollText size={16} />}
                      variant="secondary" size="sm" className="touch-target-btn" onClick={openTaskLogs} />}
                  </div>
                )}
                {hasTarget && <progress className="controls-dock-progress" aria-label="当前运行进度"
                  aria-valuetext={`${currentItem.completed} / ${target} 次`} value={currentItem.completed} max={target} />}
              </div>
            )}
          </Card>
        </div>
        {(!currentItem || errorText) && (
          <Card padding={3} variant="default" className="controls-phone-progress" data-testid="current-task-card">
            {!currentItem && <><div className="controls-phone-status">{statusBadges}</div>{progress}</>}
            {error}
          </Card>
        )}
      </>
    );
  }

  return (
    <Card padding={4} variant="default" elevation="low" className="controls-bar-card" data-testid="controls-bar">
      <div className="controls-header">
        <div className="controls-title-group">
          <div className="controls-title-row">
            <h2 className="controls-device-name">{device.name}</h2>
            {statusBadges}
          </div>
          <div className="console-muted controls-subtitle">
            连接地址：{device.serial} · 配置文件：{device.config_file}
          </div>
        </div>
        {actions}
      </div>
      {progress}
      {error}
    </Card>
  );
}
