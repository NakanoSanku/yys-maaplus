import { lazy, Suspense, useEffect, useRef, useState, type CSSProperties } from 'react';
import { AspectRatio } from '@astryxdesign/core/AspectRatio';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Switch } from '@astryxdesign/core/Switch';
import { Text } from '@astryxdesign/core/Text';
import { Maximize2, RefreshCw } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { Device, DeviceInput } from '../api/types';
import { useScreenshotFrames } from '../hooks/useScreenshotFrames';
import { formatActionableError, formatShortTime } from '../utils/labels';
import { useScreenGestureInput } from '../hooks/useScreenGestureInput';
import { InlineError, PanelHeader } from './Panel';

const ScreenshotFullscreenDialog = lazy(() => import('./ScreenshotFullscreenDialog'));

export interface ScreenPreviewCardProps {
  device: Device;
  screenshotVersion?: string;
  screenshotError?: string;
  isCapturing: boolean;
  isPhone: boolean;
  fullscreen?: boolean;
  onFullscreenChange?: (open: boolean) => void;
  onContinueManual?: (runId: string) => void;
  onDismissManual?: (runId: string) => void;
  onScreenAction: (deviceId: string, input?: DeviceInput) => Promise<void> | void;
}

export function ScreenPreviewCard({
  device,
  screenshotVersion,
  screenshotError,
  isCapturing,
  isPhone,
  onScreenAction, fullscreen, onFullscreenChange, onContinueManual, onDismissManual,
}: ScreenPreviewCardProps) {
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [manualDeviceId, setManualDeviceId] = useState<string | null>(null);
  const [inputError, setInputError] = useState<{ deviceId: string; message: string }>();
  const [localFullscreen, setLocalFullscreen] = useState(false);
  const [fastRefresh, setFastRefresh] = useState(false);
  const fullOpen = fullscreen ?? localFullscreen;
  const setFullOpen = onFullscreenChange ?? setLocalFullscreen;
  const inputPending = useRef(false);

  const updatedAt = screenshotVersion ?? device.worker?.last_screenshot_at;
  const hasImage = Boolean(device.worker?.has_screenshot || screenshotVersion);
  const fullUrl = hasImage ? consoleApi.screenshotUrl(device.id, updatedAt || 'init') : '';
  const previewUrl = hasImage ? consoleApi.screenshotUrl(device.id, updatedAt || 'init', true) : '';
  const subtitle = updatedAt ? formatShortTime(updatedAt) : '';

  const frames = useScreenshotFrames({
    url: previewUrl,
    subtitle,
    deviceId: device.id,
    retainPrevious: true,
  });
  const available = hasImage && !frames.unavailable;
  const ratio = (available ? frames.aspectRatio : undefined) ?? 16 / 9;
  const state = device.worker?.state ?? 'idle';
  const blockedByTask = state !== 'idle' && state !== 'error' && state !== 'paused';
  const manual = manualDeviceId === device.id && !blockedByTask;
  const imageReady = available && Boolean(frames.aspectRatio) && !frames.retainedFrame;

  const sendInput = async (input: DeviceInput) => {
    if (inputPending.current || blockedByTask) return;
    inputPending.current = true;
    setInputError(undefined);
    try {
      await onScreenAction(device.id, input);
    } catch (error) {
      setInputError({ deviceId: device.id, message: formatActionableError(error, '手动操作失败') });
    } finally {
      inputPending.current = false;
    }
  };

  const remote = useScreenGestureInput(manual && imageReady && !isCapturing, previewUrl, sendInput);
  const gesture = remote.active;
  useEffect(() => {
    setManualDeviceId(null);
  }, [device.id, blockedByTask]);

  useEffect(() => {
    if (fullOpen || !autoRefresh) return;
    let timer: number | undefined;
    const run = () => {
      if (!document.hidden && !gesture.current && !inputPending.current) void onScreenAction(device.id);
    };
    const reset = () => {
      window.clearInterval(timer);
      if (document.hidden) return;
      run();
      timer = window.setInterval(run, 5000);
    };
    reset();
    document.addEventListener('visibilitychange', reset);
    return () => {
      document.removeEventListener('visibilitychange', reset);
      window.clearInterval(timer);
    };
  }, [autoRefresh, fullOpen, device.id, onScreenAction, gesture]);

  const openedDevice = useRef('');
  useEffect(() => {
    if (!fullOpen) { openedDevice.current=''; return; }
    if (openedDevice.current===device.id) return;
    openedDevice.current=device.id;
    if (!hasImage && !isCapturing) void onScreenAction(device.id);
  }, [fullOpen, device.id, hasImage, isCapturing, onScreenAction]);

  const refresh = async () => {
    if (inputPending.current || gesture.current) return;
    setInputError(undefined);
    await onScreenAction(device.id);
    if (frames.loadFailed) frames.retry();
  };

  const captureError = isCapturing
    ? ''
    : (screenshotError || (frames.loadFailed
      ? (frames.retainedFrame ? '刷新失败，仍显示上一帧' : '画面加载失败')
      : ''));
  const errorText = (inputError?.deviceId === device.id ? inputError.message : '') || captureError;

  return (
    <section className="yys-card yys-screen-card" data-testid="screenshot-card" aria-label="游戏画面">
      <PanelHeader
        title="游戏画面"
        meta={available && (frames.retainedFrame?.subtitle ?? subtitle) && (
          <Text type="supporting" hasTabularNumbers>最后截图 {frames.retainedFrame?.subtitle ?? subtitle}</Text>
        )}
        actions={<>
          <IconButton label="全屏遥控" tooltip="全屏遥控" size="sm" variant="ghost" icon={<Maximize2 size={16} />}
            onClick={() => setFullOpen(true)} />
          <Switch
            label="手动操作"
            description={blockedByTask ? '先暂停任务' : undefined}
            disabledMessage={blockedByTask || imageReady ? undefined : '先刷新画面'}
            size="sm"
            value={manual}
            isDisabled={blockedByTask || (!manual && !imageReady)}
            onChange={(checked) => {
              gesture.current = null;
              setInputError(undefined);
              setManualDeviceId(checked ? device.id : null);
            }}
          />
          <Switch label="自动刷新" labelTooltip="每 5 秒刷新一次" size="sm" value={autoRefresh} onChange={setAutoRefresh} />
          <IconButton
            label={isCapturing ? '刷新中…' : '刷新画面'}
            tooltip="刷新画面"
            size="sm"
            variant="ghost"
            icon={<RefreshCw size={16} />}
            isDisabled={isCapturing}
            onClick={() => void refresh()}
          />
        </>}
      />

      {errorText && <InlineError title={errorText} />}

      <div className="yys-screen-media" style={{ '--yys-screen-ratio': ratio } as CSSProperties}>
        <AspectRatio ratio={ratio} className="yys-screen-frame">
          <div
            ref={remote.stage}
            className="yys-screen-stage"
            data-manual={manual || undefined}
            role={manual ? 'group' : undefined}
            aria-label={manual ? '手动操作游戏画面' : undefined}
            aria-busy={isCapturing || undefined}
            {...remote.handlers}
            onContextMenu={manual ? (event) => event.preventDefault() : undefined}
          >
            {available ? (
              frames.imageUrls.map((url) => {
                const isLatest = url === previewUrl;
                const hidden = Boolean(frames.retainedFrame && isLatest);
                return (
                  <img
                    key={url}
                    src={url}
                    alt={hidden ? '' : `${device.name} 游戏画面`}
                    hidden={hidden}
                    draggable={false}
                    className="yys-screen-img"
                    onLoad={isLatest ? ({ currentTarget: { naturalWidth, naturalHeight } }) => {
                      frames.markLoaded(naturalWidth && naturalHeight ? naturalWidth / naturalHeight : undefined);
                    } : undefined}
                    onError={isLatest ? frames.markFailed : undefined}
                  />
                );
              })
            ) : (
              <span className="yys-screen-placeholder">
                <RefreshCw size={18} />
                <span>{isCapturing ? '获取中…' : '点击刷新画面'}</span>
              </span>
            )}
            {!manual && (
              <button
                type="button"
                className="yys-screen-refresh-target"
                disabled={isCapturing}
                onClick={() => void refresh()}
                aria-label="点击刷新游戏画面"
              />
            )}
            {manual && remote.marker && (
              <span className="yys-screen-marker" aria-hidden="true" style={{ left: remote.marker.left, top: remote.marker.top }} />
            )}
          </div>
        </AspectRatio>
      </div>
      {fullOpen && <Suspense fallback={null}><ScreenshotFullscreenDialog isOpen onOpenChange={setFullOpen}
        title={device.name} imageUrl={fullUrl} imageAlt={device.name + ' 游戏画面'} subtitle={subtitle} isPhone={isPhone}
        capture={{ error: errorText, isCapturing, autoRefresh: fastRefresh, onAutoRefreshChange: setFastRefresh, onRefresh: refresh,
          remote: !blockedByTask ? sendInput : undefined, hold: device.manual_hold,
          onContinueManual, onDismissManual }} /></Suspense>}
    </section>
  );
}
