import { useEffect, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { ProgressBar } from '@astryxdesign/core/ProgressBar';
import { Image, RotateCcw, ScrollText, ShieldCheck } from 'lucide-react';
import type { Device, QueueItem, TaskCatalogEntry, WorkerSnapshot } from '../api/types';
import { failureScreenshotSource, type FailureScreenshotSource } from './FailureScreenshotButton';
import { accountLabel } from './AccountSelector';
import { InlineError } from './Panel';
import { describeChallengeOptions, describeConfirmedChallenge, describeRunOptions } from './TaskChallengeFields';
import {
  STATE_META,
  TASK_PHASE_LABELS,
  deviceStateMeta,
  formatTaskError,
  isConfirmationError,
  isDeviceConnectionError,
  taskProgressUnit,
} from '../utils/labels';

export interface StatusBarProps {
  device: Device;
  snapshot: WorkerSnapshot;
  queue: QueueItem[];
  tasks: TaskCatalogEntry[];
  busy: boolean;
  canAdmin: boolean;
  isPhone?: boolean;
  onOpenLogs: (focus?: { task: string; problemsOnly: boolean; runId?: string }) => void;
  onOpenFailureImage: (source: FailureScreenshotSource) => void;
  onRetryFailed?: (itemId: string, runId: string) => void;
  onApproveConfig?: (runId?: string) => void;
  onOpenDeviceSettings?: () => void;
  onManualFullscreen?: () => void;
}

const DISMISSED_ERROR_STORAGE_KEY = 'yys-console-dismissed-error';

function readDismissedErrors(): Record<string, string> {
  try {
    const stored = window.sessionStorage.getItem(DISMISSED_ERROR_STORAGE_KEY);
    if (!stored) return {};
    if (stored.startsWith('{')) return JSON.parse(stored);
    // Migrate the previous single device:run:error entry.
    const separator = stored.indexOf(':');
    return separator > 0 ? { [stored.slice(0, separator)]: stored.slice(separator + 1) } : {};
  } catch {
    return {};
  }
}

/** Current time, refreshed every second while `active`. */
function useNow(active: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [active]);
  return now;
}

export function formatDuration(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const pad = (n: number) => String(n).padStart(2, '0');
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}

function formatRemaining(ms: number): string {
  const minutes = Math.max(1, Math.round(ms / 60000));
  if (minutes < 60) return `剩余约 ${minutes} 分`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m ? `剩余约 ${h} 时 ${m} 分` : `剩余约 ${h} 时`;
}

/** Progress strip for the selected device: current task, progress, elapsed time and alerts. */
export function StatusBar({
  device,
  snapshot,
  queue,
  tasks,
  busy,
  canAdmin,
  isPhone = false,
  onOpenLogs,
  onOpenFailureImage,
  onRetryFailed,
  onApproveConfig,
  onOpenDeviceSettings,
  onManualFullscreen,
}: StatusBarProps) {
  const [dismissedErrors, setDismissedErrors] = useState(readDismissedErrors);

  const dismissError = (key: string) => {
    const next = { ...dismissedErrors, [device.id]: key };
    setDismissedErrors(next);
    try {
      window.sessionStorage.setItem(DISMISSED_ERROR_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore storage errors
    }
  };

  const state = snapshot.state ?? device.worker?.state ?? 'idle';
  const meta = state === 'idle' && device.enabled && !device.manual_hold ? STATE_META.idle : deviceStateMeta(device, state);
  const currentItem = snapshot.current_item;
  const pendingItems = queue.filter((i) => i.status === 'pending');
  const nextItem = pendingItems[0] ?? null;
  const isRunning = state === 'running' || state === 'starting';
  const manualHold = device.manual_hold;

  const taskSpec = currentItem ? tasks.find((t) => t.key === currentItem.task) : undefined;
  const confirmedLabels = currentItem ? describeConfirmedChallenge(taskSpec, currentItem) : [];
  const optionLabels = currentItem
    ? (confirmedLabels.length > 0
      ? confirmedLabels
      : (currentItem.run_parameters
        ? describeRunOptions(taskSpec, currentItem)
        : describeChallengeOptions(taskSpec, currentItem.options)))
    : [];
  const target = currentItem?.progress_target;
  const hasTarget = target != null && target > 0;
  const completed = currentItem?.completed ?? 0;
  const unit = taskProgressUnit(currentItem?.task);
  const phase = currentItem ? (snapshot.current_preset_step || TASK_PHASE_LABELS[snapshot.current_phase ?? ''] || '') : '';
  const step = currentItem && !snapshot.current_preset_step ? snapshot.current_step : '';

  const startedMs = currentItem?.started_at ? Date.parse(currentItem.started_at) : NaN;
  const now = useNow(Boolean(currentItem) && isRunning && Number.isFinite(startedMs));
  const elapsed = Number.isFinite(startedMs) ? Math.max(0, now - startedMs) : 0;
  const remaining = isRunning && target != null && completed > 0 && completed < target && elapsed > 0
    ? (elapsed / completed) * (target - completed)
    : 0;

  const rawError = snapshot.last_error || device.last_error;
  // The worker's error state reports a worker-level failure without a task run id.
  const recordedError = rawError === device.last_error && (!snapshot.last_error || state !== 'error');
  const currentFailure = currentItem?.status === 'failed' && currentItem.error === rawError ? currentItem : undefined;
  const errorRunId = currentFailure?.run_id || (recordedError ? device.last_error_run_id : undefined);
  const failedItem = errorRunId
    ? queue.find((item) => item.status === 'failed' && item.run_id === errorRunId) ?? currentFailure
    : undefined;
  const errorTask = failedItem?.task_name || (errorRunId && recordedError ? device.last_error_task : '');
  const errorKey = `${errorRunId ?? ''}:${rawError}`;
  const showError = Boolean(rawError && !manualHold && (state === 'idle' || state === 'error' || currentFailure)
    && dismissedErrors[device.id] !== errorKey);
  const needsApproval = isConfirmationError(rawError);
  const connectionError = !errorRunId && isDeviceConnectionError(rawError);
  const errorText = formatTaskError(rawError, errorTask).replace(/^\w+(?:Error|Exception):\s*/, '');
  const hasReadableError = /\p{Script=Han}/u.test(errorText) && !/[\\\r\n]/.test(errorText) && errorText.length <= 120;
  const errorSummary = hasReadableError ? errorText : '请检查模拟器和游戏画面后重试。';
  const failureShot = failedItem
    ? failureScreenshotSource(device.id, errorRunId, failedItem.report_path)
    : undefined;

  return (
    <section className="yys-card yys-status-bar" data-testid="status-bar" aria-label="运行状态">
      <div className="yys-status-row">
        <div className="yys-status-main">
          <Badge label={meta.label} variant={meta.badgeVariant} />
          {accountLabel(device, currentItem?.account_id) && <Badge label={accountLabel(device, currentItem?.account_id)} variant="neutral" />}
          {device.safe_mode && <Badge label="试运行" variant="warning" />}

          <span className="yys-status-detail">
            {currentItem ? (
              <>
                <strong>{currentItem.task_name}</strong>
                {currentItem.round != null && (currentItem.rounds ?? 0) > 1 && (
                  <Badge label={`第 ${currentItem.round}/${currentItem.rounds} 轮`} variant="neutral" />
                )}
                {hasTarget && (
                  <span className="yys-progress-num">{completed}/{target} {unit}</span>
                )}
                {!hasTarget && completed > 0 && (
                  <span className="yys-progress-num">已完成 {completed} {unit}</span>
                )}
                {optionLabels.length > 0 && <span className="yys-muted">{optionLabels.join(' · ')}</span>}
                {phase && <span className="yys-phase-chip">{phase}</span>}
                {step && <span className="yys-muted">{step}</span>}
              </>
            ) : nextItem ? (
              <span className="yys-muted">待运行 {pendingItems.length} 项 · 下一项：{nextItem.task_name}</span>
            ) : (
          <span className="yys-muted">暂无待运行任务</span>
            )}
          </span>
        </div>

        {currentItem && Number.isFinite(startedMs) && (
          <span className="yys-status-timing yys-mono">
            已运行 {formatDuration(elapsed)}
            {remaining > 0 && <> · {formatRemaining(remaining)}</>}
          </span>
        )}
      </div>

      {currentItem && hasTarget && (
        <ProgressBar
          label={`${currentItem.task_name} 进度`}
          isLabelHidden
          value={Math.min(completed, target!)}
          max={target!}
        />
      )}

      {snapshot.state === 'maintenance_wait' && snapshot.game_maintenance && <Banner status="warning" title={snapshot.game_maintenance.reason || '游戏维护中'}
        description={`预计开服 ${new Date(snapshot.game_maintenance.expected_at).toLocaleString('zh-CN')} · 下次探测 ${new Date(snapshot.game_maintenance.next_probe_at).toLocaleString('zh-CN')}`} collapsible={false} />}
      {manualHold && (
        <Banner
          status="warning"
          container="card"
          collapsible={false}
          role="status"
          title={`${manualHold.task_name}需要手动处理`}
          description={manualHold.reason}
        >
          {onManualFullscreen && <Button label="去全屏处理" variant="secondary" size="sm" onClick={onManualFullscreen} />}
        </Banner>
      )}

      {showError && (
        <div className="yys-status-alert" key={`${device.id}:${errorKey}`}>
          <InlineError
            title={connectionError ? '模拟器连接失败' : errorTask ? `「${errorTask}」执行失败` : '运行异常'}
            description={errorSummary}
            isDismissable
            dismissLabel="忽略此提示"
            onDismiss={() => dismissError(errorKey)}
            endContent={
              <div className="yys-panel-actions">
                {needsApproval && canAdmin && onApproveConfig && (
                  <Button
                    label="一键确认安全配置"
                    variant="secondary"
                    size="sm"
                    icon={<ShieldCheck size={14} />}
                    isDisabled={busy}
                    onClick={() => onApproveConfig(failedItem?.run_id || errorRunId)}
                  />
                )}
                {!needsApproval && failedItem && errorRunId && onRetryFailed && (
                  <Button
                    label="重试"
                    variant="secondary"
                    size="sm"
                    icon={<RotateCcw size={13} />}
                    isDisabled={busy}
                    onClick={() => onRetryFailed(failedItem.id, errorRunId)}
                  />
                )}
                {failureShot && (
                  <Button label="现场图" variant="secondary" size="sm" icon={<Image size={13} />} onClick={() => onOpenFailureImage(failureShot)} />
                )}
                {connectionError && onOpenDeviceSettings && (
                  <Button label="模拟器设置" variant="secondary" size="sm" onClick={onOpenDeviceSettings} />
                )}
                <Button
                  label="查看开发日志"
                  icon={<ScrollText size={16} />}
                  isIconOnly={isPhone}
                  variant="ghost"
                  size="sm"
                  onClick={() => onOpenLogs({ task: errorTask ?? '', problemsOnly: true, runId: errorRunId })}
                />
              </div>
            }
          />
        </div>
      )}
    </section>
  );
}
