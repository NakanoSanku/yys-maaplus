import { useEffect, useState, type CSSProperties } from 'react';
import { AspectRatio } from '@astryxdesign/core/AspectRatio';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Switch } from '@astryxdesign/core/Switch';
import { RefreshCw } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { Device } from '../api/types';
import { useScreenshotFrames } from '../hooks/useScreenshotFrames';
import { formatShortTime } from '../utils/labels';

export interface ScreenPreviewCardProps {
  device: Device;
  screenshotVersion?: string;
  screenshotError?: string;
  isCapturing: boolean;
  isPhone: boolean;
  onCapture: (deviceId: string) => Promise<void> | void;
}

export function ScreenPreviewCard({
  device,
  screenshotVersion,
  screenshotError,
  isCapturing,
  isPhone,
  onCapture,
}: ScreenPreviewCardProps) {
  const [autoRefresh, setAutoRefresh] = useState(false);

  const updatedAt = screenshotVersion ?? device.worker?.last_screenshot_at;
  const hasImage = Boolean(device.worker?.has_screenshot || screenshotVersion);
  const fullUrl = hasImage ? consoleApi.screenshotUrl(device.id, updatedAt || 'init') : '';
  const previewUrl = hasImage && isPhone
    ? consoleApi.screenshotUrl(device.id, updatedAt || 'init', true)
    : fullUrl;
  const subtitle = updatedAt ? formatShortTime(updatedAt) : '';

  const frames = useScreenshotFrames({
    url: previewUrl,
    subtitle,
    deviceId: device.id,
    retainPrevious: true,
  });
  const available = hasImage && !frames.unavailable;
  const ratio = (available ? frames.aspectRatio : undefined) ?? 16 / 9;

  useEffect(() => {
    if (!autoRefresh) return;
    let timer: number | undefined;
    const run = () => {
      if (!document.hidden) void onCapture(device.id);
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
  }, [autoRefresh, device.id, onCapture]);

  const refresh = async () => {
    await onCapture(device.id);
    if (frames.loadFailed) frames.retry();
  };

  const errorText = isCapturing
    ? ''
    : (screenshotError || (frames.loadFailed
      ? (frames.retainedFrame ? '刷新失败，仍显示上一帧' : '画面加载失败')
      : ''));

  return (
    <section className="yys-card yys-screen-card" data-testid="screenshot-card" aria-label="游戏画面">
      <div className="yys-card-header yys-compact-header">
        <div className="yys-screen-heading">
          <h2>游戏画面</h2>
          {available && (frames.retainedFrame?.subtitle ?? subtitle) && (
            <span className="yys-muted">最后截图 <span className="yys-mono">{frames.retainedFrame?.subtitle ?? subtitle}</span></span>
          )}
        </div>
        <div className="yys-inline-actions">
          <Switch label="自动刷新" labelTooltip="每 5 秒刷新一次" size="sm" value={autoRefresh} onChange={setAutoRefresh} />
          <IconButton
            label={isCapturing ? '刷新中…' : '刷新画面'}
            tooltip="刷新画面"
            size="sm"
            variant="ghost"
            icon={<RefreshCw size={14} />}
            isDisabled={isCapturing}
            onClick={() => void refresh()}
          />
        </div>
      </div>

      {errorText && <p className="yys-inline-error" role="alert">{errorText}</p>}

      <div className="yys-screen-media" style={{ '--yys-screen-ratio': ratio } as CSSProperties}>
        <AspectRatio ratio={ratio} className="yys-screen-frame">
          <button
            type="button"
            className="yys-screen-stage"
            disabled={isCapturing}
            onClick={() => void refresh()}
            aria-label="点击刷新游戏画面"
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
          </button>
        </AspectRatio>
      </div>
    </section>
  );
}
