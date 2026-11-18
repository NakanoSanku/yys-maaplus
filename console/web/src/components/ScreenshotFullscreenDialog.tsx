import { useLayoutEffect, useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { IconButton } from '@astryxdesign/core/IconButton';
import { LayoutFooter } from '@astryxdesign/core/Layout';
import { Switch } from '@astryxdesign/core/Switch';
import { RefreshCw, ZoomIn, ZoomOut } from 'lucide-react';

export interface ScreenshotFullscreenDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  imageUrl: string;
  title: string;
  imageAlt: string;
  subtitle?: string;
  isPhone: boolean;
  closeLabel?: string;
  imageErrorMessage?: string;
  capture?: {
    error?: string;
    isCapturing: boolean;
    autoRefresh: boolean;
    onAutoRefreshChange: (enabled: boolean) => void;
    onRefresh: () => Promise<void> | void;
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
  imageErrorMessage,
  capture,
}: ScreenshotFullscreenDialogProps) {
  const refreshLabel = capture?.isCapturing ? '刷新中…' : '刷新画面';
  const stageRef = useRef<HTMLDivElement>(null);
  const [imageSize, setImageSize] = useState<{ width: number; height: number } | null>(null);
  const [loadedFrame, setLoadedFrame] = useState<{ url: string; subtitle?: string }>();
  const [zoomed, setZoomed] = useState(false);
  const [failedUrl, setFailedUrl] = useState<string>();
  const retainedFrame = capture && loadedFrame && loadedFrame.url !== imageUrl ? loadedFrame : undefined;
  const loadFailed = failedUrl === imageUrl;
  const unavailable = loadFailed && !retainedFrame;
  const imageUrls = retainedFrame ? [retainedFrame.url] : [];
  if (!loadFailed) imageUrls.push(imageUrl);
  const refreshError = capture?.error || (loadFailed && retainedFrame ? '新画面加载失败，正在显示上一帧' : '');
  const originalSize = zoomed && !unavailable ? imageSize : null;
  const ZoomButton = capture && isPhone ? IconButton : Button;

  const refresh = async () => {
    await capture?.onRefresh();
    // Capturing the same task frame can leave the screenshot URL unchanged.
    if (loadFailed) setFailedUrl((previous) => previous === imageUrl ? undefined : previous);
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
          onOpenChange={onOpenChange}
          hasDivider
        />
        <div ref={stageRef} className={`screenshot-fullscreen-stage${originalSize ? ' is-zoomed' : ''}`}
          role={originalSize ? 'region' : undefined} aria-label={originalSize ? '可滚动的原尺寸画面' : undefined}
          tabIndex={originalSize ? 0 : undefined}>
          {unavailable && (
            <p className="screenshot-fullscreen-status" role="status">{imageErrorMessage ?? '游戏画面加载失败'}</p>
          )}
          {imageUrls.map((url) => {
            const isLatest = url === imageUrl;
            const hidden = Boolean(retainedFrame && isLatest);
            return <img key={url} src={url} alt={hidden ? '' : imageAlt} hidden={hidden}
              className="screenshot-fullscreen-img" style={originalSize ?? undefined}
              draggable={originalSize ? false : undefined}
              onError={isLatest && (capture || imageErrorMessage) ? () => setFailedUrl(url) : undefined}
              onLoad={(event) => {
                const { naturalWidth: width, naturalHeight: height } = event.currentTarget;
                if (!isLatest || !width || !height) return;
                setImageSize((previous) => previous?.width === width && previous.height === height
                  ? previous : { width, height });
                if (capture) setLoadedFrame({ url, subtitle });
              }} />;
          })}
        </div>
        <LayoutFooter className="screenshot-fullscreen-controls" padding={4} hasDivider>
          {refreshError && <p className="screenshot-error" role="alert">{refreshError}</p>}
          <div className="screenshot-fullscreen-footer">
            {capture && <Switch label="每 5 秒刷新" size="sm" className="screenshot-auto-refresh"
              value={capture.autoRefresh} onChange={capture.onAutoRefreshChange} />}
            <ZoomButton label={originalSize ? '适应屏幕' : '原始尺寸'} variant="secondary" size="md"
              icon={originalSize ? <ZoomOut size={16} /> : <ZoomIn size={16} />}
              isDisabled={!imageSize || unavailable} onClick={() => setZoomed((value) => !value)} />
            {capture && (isPhone ? (
              <IconButton label={refreshLabel} variant="secondary" size="md"
                icon={<RefreshCw size={16} />} isDisabled={capture.isCapturing} onClick={() => void refresh()} />
            ) : (
              <Button label={refreshLabel} variant="secondary" size="md"
                icon={<RefreshCw size={16} />} isDisabled={capture.isCapturing} onClick={() => void refresh()} />
            ))}
            <Button label={closeLabel} variant="primary" size="md" onClick={() => onOpenChange(false)} />
          </div>
        </LayoutFooter>
      </div>
    </Dialog>
  );
}

export default ScreenshotFullscreenDialog;
