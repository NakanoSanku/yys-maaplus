import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { ProgressBar } from '@astryxdesign/core/ProgressBar';
import { Switch } from '@astryxdesign/core/Switch';
import { Tooltip } from '@astryxdesign/core/Tooltip';
import { Pause, Play, Square } from 'lucide-react';
import type { Device, WorkerSnapshot, WorkerState } from '../api/types';
import { STATE_META, formatActionableError } from '../utils/labels';

export interface ControlsBarProps {
  device: Device;
  snapshot: WorkerSnapshot;
  busy?: boolean;
  isPhone?: boolean;
  canAdmin?: boolean;
  onStart: () => void;
  onPause: () => void;
  onResume: () => void;
  onStop: () => void;
  onSkip: () => void;
  onToggleSafeMode: (next: boolean) => void;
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
  deviceError?: string;
}

export function CurrentTaskProgress({ snapshot, deviceError = '' }: CurrentTaskProgressProps) {
  const currentItem = snapshot.current_item;
  const targetCount = currentItem?.times && currentItem.times > 0 ? currentItem.times : 1;
  const completedCount = currentItem ? Math.min(targetCount, Math.max(0, currentItem.completed || 0)) : 0;
  const errorText = snapshot.last_error || deviceError || '';

  return (
    <>
      <div className="controls-progress-row">
        {currentItem ? (
          <ProgressBar
            label={`当前任务：${currentItem.task_name}`}
            value={completedCount}
            max={targetCount}
            hasValueLabel
            formatValueLabel={(val, max) => `${val} / ${max} 次`}
          />
        ) : (
          <div className="console-muted" data-testid="controls-no-active-task">
            当前没有正在执行的任务，点击常用任务或「添加任务」即可开始。
          </div>
        )}
      </div>

      {errorText && (
        <div className="controls-error-row">
          <Banner
            status="error"
            container="card"
            collapsible={false}
            title="运行遇到问题"
            description={formatActionableError(errorText)}
          />
        </div>
      )}
    </>
  );
}

export function ControlsBar({
  device,
  snapshot,
  busy = false,
  isPhone = false,
  canAdmin = true,
  onStart,
  onPause,
  onResume,
  onStop,
  onSkip,
  onToggleSafeMode,
}: ControlsBarProps) {
  const state = snapshot.state ?? device.worker?.state ?? 'idle';
  const meta = STATE_META[state] ?? STATE_META.idle;
  const isIdle = state === 'idle' || state === 'error';
  const canToggleSafeMode = canAdmin && !busy && (state === 'idle' || state === 'error');
  const canStop = !busy && !isIdle && state !== 'stopping';
  const canSkip = !busy && (state === 'running' || state === 'paused');

  const primary = getPrimaryAction(state, busy, { onStart, onPause, onResume });
  const safeDisabledMessage = !canAdmin
    ? '远程手机会话不可修改安全开关，请在电脑上操作'
    : '任务运行或暂停期间不可切换试运行模式';

  return (
    <Card
      padding={isPhone ? 3 : 4}
      variant="default"
      elevation="low"
      className={isPhone ? 'controls-bar-card is-phone' : 'controls-bar-card'}
      data-testid="controls-bar"
    >
      <div className="controls-header">
        <div className="controls-title-group">
          <div className="controls-title-row">
            <h2 className="controls-device-name">{device.name}</h2>
            <Badge label={meta.label} variant={meta.badgeVariant} />
            {device.safe_mode && (
              <Tooltip content="安全试运行会限制默认本地端口并最多运行 1～3 次，适合初次核对界面与点击。">
                <span>
                  <Badge label="安全试运行" variant="info" />
                </span>
              </Tooltip>
            )}
          </div>
          {!isPhone && (
            <div className="console-muted controls-subtitle">
              连接地址：{device.serial} · 配置文件：{device.config_file}
            </div>
          )}
          {!canAdmin && (
            <div className="console-muted controls-remote-hint" data-testid="controls-safe-mode-remote-hint">
              安全试运行开关限制：请在电脑上操作
            </div>
          )}
        </div>

        <div className={isPhone ? 'controls-action-row is-phone' : 'controls-action-row'}>
          {!isPhone && (
            <Switch
              label="安全试运行"
              size="sm"
              value={device.safe_mode}
              isDisabled={!canToggleSafeMode}
              disabledMessage={safeDisabledMessage}
              onChange={(next) => onToggleSafeMode(next)}
            />
          )}
          <div className={isPhone ? 'controls-primary-wrap is-phone' : 'controls-primary-wrap'}>
            <Button
              label={primary.label}
              variant="primary"
              size={isPhone ? 'lg' : 'md'}
              icon={primary.icon}
              isDisabled={primary.disabled}
              onClick={primary.onClick}
              className={isPhone ? 'controls-primary-btn' : undefined}
            />
          </div>
          {!isPhone && (
            <Button
              label="停止"
              variant="secondary"
              size="md"
              icon={<Square size={15} />}
              isDisabled={!canStop}
              onClick={onStop}
            />
          )}
          <MoreMenu
            label="更多控制"
            variant={isPhone ? 'secondary' : 'ghost'}
            size={isPhone ? 'lg' : 'md'}
            className={isPhone ? 'touch-target-btn' : undefined}
            items={[
              ...(isPhone
                ? [
                    {
                      label: '停止任务',
                      variant: 'destructive' as const,
                      isDisabled: !canStop,
                      onClick: onStop,
                    },
                  ]
                : []),
              {
                label: '跳过当前任务',
                isDisabled: !canSkip,
                onClick: onSkip,
              },
            ]}
          />
        </div>
      </div>

      {!isPhone && (
        <CurrentTaskProgress snapshot={snapshot} deviceError={device.last_error} />
      )}
    </Card>
  );
}
