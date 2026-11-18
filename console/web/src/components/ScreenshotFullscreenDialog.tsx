import { useLayoutEffect, useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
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
    onRefresh: () => void;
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
  const [zoomed, setZoomed] = useState(false);
  const [failedUrl, setFailedUrl] = useState<string>();
  const unavailable = Boolean(imageErrorMessage && failedUrl === imageUrl);
  const originalSize = isPhone && zoomed && !unavailable ? imageSize : null;
  const ZoomButton = capture ? IconButton : Button;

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
      aria-label={title}
      data-testid="screenshot-fullscreen-dialog"
    >
      <Layout
        header={
          <DialogHeader
            title={title}
            subtitle={subtitle}
            onOpenChange={onOpenChange}
            hasDivider
          />
        }
        content={
          <LayoutContent className="screenshot-fullscreen-content" padding={0} isScrollable={false}>
            <div ref={stageRef} className={`screenshot-fullscreen-stage${originalSize ? ' is-zoomed' : ''}`}
              role={originalSize ? 'region' : undefined} aria-label={originalSize ? '可滚动的原尺寸画面' : undefined}
              tabIndex={originalSize ? 0 : undefined}>
              {unavailable ? (
                <p className="screenshot-fullscreen-status" role="status">{imageErrorMessage}</p>
              ) : <img src={imageUrl} alt={imageAlt} className="screenshot-fullscreen-img"
                style={originalSize ?? undefined} draggable={originalSize ? false : undefined}
                onError={imageErrorMessage ? () => setFailedUrl(imageUrl) : undefined}
                onLoad={(event) => {
                  const { naturalWidth: width, naturalHeight: height } = event.currentTarget;
                  if (width && height) {
                    setImageSize((previous) => previous?.width === width && previous.height === height
                      ? previous : { width, height });
                  }
                }} />}
            </div>
          </LayoutContent>
        }
        footer={
          <LayoutFooter hasDivider>
            {capture?.error && <p className="screenshot-error" role="alert">{capture.error}</p>}
            <div className="screenshot-fullscreen-footer">
              {capture && <Switch label="每 5 秒刷新" size="sm" className="screenshot-auto-refresh"
                value={capture.autoRefresh} onChange={capture.onAutoRefreshChange} />}
              {isPhone && <ZoomButton label={originalSize ? '适应屏幕' : '原始尺寸'} variant="secondary" size="md"
                icon={originalSize ? <ZoomOut size={16} /> : <ZoomIn size={16} />}
                isDisabled={!imageSize || unavailable} onClick={() => setZoomed((value) => !value)} />}
              {capture && (isPhone ? (
                <IconButton label={refreshLabel} variant="secondary" size="md"
                  icon={<RefreshCw size={16} />} isDisabled={capture.isCapturing} onClick={capture.onRefresh} />
              ) : (
                <Button label={refreshLabel} variant="secondary" size="md"
                  icon={<RefreshCw size={16} />} isDisabled={capture.isCapturing} onClick={capture.onRefresh} />
              ))}
              <Button
                label={closeLabel}
                variant="primary"
                size="md"
                onClick={() => onOpenChange(false)}
              />
            </div>
          </LayoutFooter>
        }
      />
    </Dialog>
  );
}

export default ScreenshotFullscreenDialog;
