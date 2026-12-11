import { Button } from '@astryxdesign/core/Button';
import { Pause, Play, SkipForward, Square } from 'lucide-react';
import type { Device, QueueItem } from '../api/types';

export interface RunControlsProps {
  device: Device;
  queue?: QueueItem[];
  busy: boolean;
  isPhone?: boolean;
  onStart: () => void;
  onContinueManual: (runId: string) => void;
  onDismissManual?: (runId: string) => void;
  onPause: () => void;
  onResume: () => void;
  onStop?: () => void;
  onSkip?: () => void;
}

/** Start / pause / skip / stop for the selected device, shown in the top bar. */
export function RunControls({
  device,
  queue,
  busy,
  isPhone = false,
  onStart,
  onContinueManual,
  onDismissManual,
  onPause,
  onResume,
  onStop,
  onSkip,
}: RunControlsProps) {
  const state = device.worker?.state ?? 'idle';
  const isIdle = state === 'idle' || state === 'error';
  const hasPending = queue?.some((i) => i.status === 'pending') ?? (device.pending_count > 0);
  const manualHold = device.manual_hold;
  const itemStatus = device.worker?.current_item?.status;
  const hasCurrentItem = itemStatus === 'running' || itemStatus === 'paused';
  const canPause = state === 'running' || state === 'starting';
  const canResume = state === 'paused' || state === 'pausing';
  const disabledDeviceMessage = !device.enabled ? '模拟器已停用，请在设置中启用' : undefined;
  const stop = onStop && <Button label="停止" variant="destructive" size="sm" icon={<Square size={16} />}
    isIconOnly={isPhone} isDisabled={busy} onClick={onStop} />;

  return (
    <div className="yys-run-controls" data-testid="run-controls">
      {state === 'stopping' ? (
        <Button label="停止中…" variant="secondary" size="sm" icon={isPhone ? <Square size={16} /> : undefined}
          isIconOnly={isPhone} isDisabled />
      ) : manualHold ? (
        <>
          <Button
            label="处理好了，继续"
            variant="secondary"
            size="sm"
            icon={<Play size={16} />}
            isIconOnly={isPhone}
            isDisabled={busy || !isIdle || !device.enabled}
            tooltip={disabledDeviceMessage}
            onClick={() => onContinueManual(manualHold.run_id)}
          />
          {onDismissManual && <Button label="放弃挂起" variant="destructive" size="sm" icon={<Square size={16} />}
            isIconOnly={isPhone} isDisabled={busy || !isIdle} onClick={() => onDismissManual(manualHold.run_id)} />}
        </>
      ) : canPause || canResume ? (
        <>
          {canResume ? (
            <Button label="继续" variant="secondary" size="sm" icon={<Play size={16} />}
              isIconOnly={isPhone} isDisabled={busy} onClick={onResume}>
              {state === 'pausing' ? '暂停中… · 继续' : '继续'}
            </Button>
          ) : (
            <Button label={state === 'starting' ? '启动中…' : '暂停'} variant="secondary" size="sm"
              icon={<Pause size={16} />} isIconOnly={isPhone} isDisabled={busy || state === 'starting'} onClick={onPause} />
          )}
          {onSkip && (
            <Button label="跳过" variant="ghost" size="sm" icon={<SkipForward size={16} />} isIconOnly={isPhone}
              isDisabled={busy || !hasCurrentItem || state === 'starting'} onClick={onSkip} />
          )}
          {stop}
        </>
      ) : hasPending ? (
        <Button
          label="开始运行"
          variant="secondary"
          size="sm"
          icon={<Play size={16} />}
          isIconOnly={isPhone}
          isDisabled={busy || !device.enabled}
          tooltip={disabledDeviceMessage}
          onClick={onStart}
        />
      ) : null}
    </div>
  );
}
