import { useEffect, useLayoutEffect, useRef, useState, type PointerEvent, type ReactNode } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { IconButton } from '@astryxdesign/core/IconButton';
import { LayoutFooter } from '@astryxdesign/core/Layout';
import { VStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { RefreshCw, ZoomIn, ZoomOut } from 'lucide-react';
import { useScreenshotFrames } from '../hooks/useScreenshotFrames';
import { useScreenGestureInput } from '../hooks/useScreenGestureInput';
import type { Device, DeviceInput } from '../api/types';
import { InlineError, LoadingState } from './Panel';

export interface ScreenshotFullscreenDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  imageUrl: string;
  title: string;
  imageAlt: string;
  subtitle?: string;
  isPhone: boolean;
  closeLabel?: string;
  onFooterClose?: () => void;
  imageErrorMessage?: string;
  picker?: ReactNode;
  onFrameSwipe?: (direction: 'previous' | 'next') => void;
  capture?: {
    error?: string;
    notice?: ReactNode;
    isCapturing: boolean;
    autoRefresh: boolean;
    onAutoRefreshChange: (enabled: boolean) => void;
    onRefresh: () => Promise<void> | void;
    remote?: (input: DeviceInput) => void;
    hold?: Device['manual_hold'];
    onContinueManual?: (runId: string) => void;
    onDismissManual?: (runId: string) => void;
  };
}

export function ScreenshotFullscreenDialog({
  isOpen,
  onOpenChange,
  imageUrl,
  title,
  imageAlt,
  subtitle,
  isPhone,
  closeLabel = '关闭',
  onFooterClose,
  imageErrorMessage,
  picker,
  onFrameSwipe,
  capture,
}: ScreenshotFullscreenDialogProps) {
  const refreshLabel = capture?.isCapturing ? '刷新中…' : '刷新画面';
  const swipeStart = useRef<{ id: number; x: number; y: number } | null>(null);
  const [imageSize, setImageSize] = useState<{ width: number; height: number } | null>(null);
  const pan = useRef<{ id: number; x: number; y: number; left: number; top: number } | null>(null);
  const [zoomRemote, setZoomRemote] = useState(false);
  const [zoomed, setZoomed] = useState(false);
  const { retainedFrame, loadFailed, unavailable, imageUrls, markLoaded, markFailed, retry } =
    useScreenshotFrames({ url: imageUrl, subtitle, retainPrevious: Boolean(capture) });
  const refreshError = capture?.error || (loadFailed && retainedFrame ? '新画面加载失败，正在显示上一帧' : '');
  const displayError = unavailable ? imageErrorMessage ?? '游戏画面加载失败' : refreshError;
  const originalSize = zoomed && !unavailable ? imageSize : null;
  const ZoomButton = capture && isPhone ? IconButton : Button;
  const frameSwipe = !originalSize ? onFrameSwipe : undefined;
  const remoteMode = Boolean(capture?.remote && (!originalSize || zoomRemote));
  const remote = useScreenGestureInput(Boolean(remoteMode && imageSize && !retainedFrame && !loadFailed && !capture?.isCapturing),
    imageUrl, (input) => capture?.remote?.(input));
  const latestCapture = useRef(capture);
  latestCapture.current = capture;
  const { active } = remote;
  useEffect(() => {
    if (!isOpen || !capture?.autoRefresh) return;
    const poll = () => {
      if (!document.hidden && !active.current && !pan.current && !latestCapture.current?.isCapturing) void latestCapture.current?.onRefresh();
    };
    poll();
    const timer = window.setInterval(poll, 1500);
    return () => window.clearInterval(timer);
  }, [active, isOpen, capture?.autoRefresh]);
  const stageRef = remote.stage;

  const panning = {
    onPointerDown(event: PointerEvent<HTMLDivElement>) {
      if (event.pointerType === 'touch' || event.button !== 0) return;
      const el = event.currentTarget;
      el.setPointerCapture?.(event.pointerId);
      pan.current = { id: event.pointerId, x: event.clientX, y: event.clientY, left: el.scrollLeft, top: el.scrollTop };
    },
    onPointerMove(event: PointerEvent<HTMLDivElement>) {
      const from = pan.current;
      if (!from || from.id !== event.pointerId) return;
      event.currentTarget.scrollLeft = from.left + from.x - event.clientX;
      event.currentTarget.scrollTop = from.top + from.y - event.clientY;
    },
    onPointerUp() { pan.current = null; }, onPointerCancel() { pan.current = null; },
  };

  const beginSwipe = (event: PointerEvent<HTMLDivElement>) => {
    if (event.pointerType !== 'touch') return;
    swipeStart.current = event.isPrimary ? { id: event.pointerId, x: event.clientX, y: event.clientY } : null;
  };

  const finishSwipe = (event: PointerEvent<HTMLDivElement>) => {
    if (event.pointerType !== 'touch') return;
    const start = swipeStart.current;
    swipeStart.current = null;
    if (!start || start.id !== event.pointerId) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    if (Math.abs(dx) >= 44 && Math.abs(dx) > Math.abs(dy) * 1.4) frameSwipe?.(dx < 0 ? 'next' : 'previous');
  };

  const refresh = async () => {
    await capture?.onRefresh();
    // Capturing the same task frame can leave the screenshot URL unchanged.
    if (loadFailed) retry();
  };

  useLayoutEffect(() => {
    const stage = stageRef.current;
    if (!stage || !originalSize) return;
    stage.scrollLeft = (stage.scrollWidth - stage.clientWidth) / 2;
    stage.scrollTop = (stage.scrollHeight - stage.clientHeight) / 2;
  }, [originalSize]);

  return (
    <Dialog
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      variant="fullscreen"
      purpose="info"
      padding={0}
      aria-label={title}
      data-testid="screenshot-fullscreen-dialog"
    >
      <div className="screenshot-fullscreen-layout">
        <DialogHeader
          className="screenshot-fullscreen-header"
          title={title}
          subtitle={retainedFrame ? retainedFrame.subtitle : subtitle}
          hasDivider
        />
        <div ref={stageRef} className={`screenshot-fullscreen-stage${originalSize ? ' is-zoomed' : ''}`}
          style={remoteMode ? { touchAction: 'none' } : originalSize ? { touchAction: 'pan-x pan-y', cursor: 'grab' } : frameSwipe ? { touchAction: 'pan-y pinch-zoom' } : undefined}
          {...(remoteMode ? remote.handlers : originalSize ? panning : frameSwipe ? { onPointerDown: beginSwipe, onPointerUp: finishSwipe,
            onPointerCancel: () => { swipeStart.current = null; } } : {})}
          role={originalSize ? 'region' : undefined} aria-label={originalSize ? '可滚动的原尺寸画面' : undefined}
          tabIndex={originalSize ? 0 : undefined}>
          {!imageSize && !unavailable && (
            <div className="screenshot-fullscreen-status"><LoadingState>正在加载画面…</LoadingState></div>
          )}
          {imageUrls.map((url) => {
            const isLatest = url === imageUrl;
            const hidden = Boolean(retainedFrame && isLatest);
            return <img key={url} src={url} alt={hidden ? '' : imageAlt} hidden={hidden}
              className="screenshot-fullscreen-img" style={originalSize ?? undefined}
              draggable={originalSize || frameSwipe ? false : undefined}
              onError={isLatest ? markFailed : undefined}
              onLoad={(event) => {
                const { naturalWidth: width, naturalHeight: height } = event.currentTarget;
                if (!isLatest || !width || !height) return;
                setImageSize((previous) => previous?.width === width && previous.height === height
                  ? previous : { width, height });
                markLoaded();
              }} />;
          })}
          {remote.marker && <span className="yys-screen-marker" aria-hidden="true" style={{ left: remote.marker.left, top: remote.marker.top }} />}
        </div>
        <LayoutFooter padding={4} hasDivider>
          <VStack gap={2}>
            {displayError && <InlineError title={displayError} />}
            {remote.marker && <output>{remote.marker.point.join('，')}</output>}
            {capture?.hold && <div className="yys-panel-actions">
              <Button label="处理好了，继续" variant="primary" size="sm" onClick={() => capture.onContinueManual?.(capture.hold!.run_id)} />
              <Button label="放弃挂起" variant="destructive" size="sm" onClick={() => capture.onDismissManual?.(capture.hold!.run_id)} />
            </div>}
            {!retainedFrame && !unavailable && capture?.notice}
            <div className="screenshot-fullscreen-footer">
              {picker}
              <div className="yys-footer-actions">
                {capture?.remote && originalSize && <Switch label={zoomRemote ? '远程触控' : '浏览平移'} size="sm" value={zoomRemote}
                  onChange={(value) => { pan.current = null; setZoomRemote(value); }} />}
                {capture && <Switch label={capture.remote ? '每 1.5 秒刷新' : '自动刷新'} size="sm"
                  value={capture.autoRefresh} onChange={capture.onAutoRefreshChange} />}
                <ZoomButton label={originalSize ? '适应屏幕' : '原始尺寸'} tooltip={originalSize ? '适应屏幕' : '原始尺寸'} variant="secondary" size="md"
                  icon={originalSize ? <ZoomOut size={16} /> : <ZoomIn size={16} />}
                  isDisabled={!imageSize || unavailable} onClick={() => { setZoomRemote(false); setZoomed((value) => !value); }} />
                {capture && (isPhone ? (
                  <IconButton label={refreshLabel} tooltip="刷新画面" variant="secondary" size="md"
                    icon={<RefreshCw size={16} />} isDisabled={capture.isCapturing} onClick={() => void refresh()} />
                ) : (
                  <Button label={refreshLabel} variant="secondary" size="md"
                    icon={<RefreshCw size={16} />} isDisabled={capture.isCapturing} onClick={() => void refresh()} />
                ))}
                <Button label={closeLabel} variant="primary" size="md"
                  onClick={onFooterClose ?? (() => onOpenChange(false))} />
              </div>
            </div>
          </VStack>
        </LayoutFooter>
      </div>
    </Dialog>
  );
}

export default ScreenshotFullscreenDialog;
