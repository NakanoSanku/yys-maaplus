import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Switch } from '@astryxdesign/core/Switch';
import { RefreshCw } from 'lucide-react';

export interface ScreenshotFullscreenDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  imageUrl: string;
  deviceName: string;
  lastUpdatedText: string;
  error?: string;
  isCapturing: boolean;
  isPhone: boolean;
  autoRefresh: boolean;
  onAutoRefreshChange: (enabled: boolean) => void;
  onRefresh: () => void;
}

export function ScreenshotFullscreenDialog({
  isOpen,
  onOpenChange,
  imageUrl,
  deviceName,
  lastUpdatedText,
  error,
  isCapturing,
  isPhone,
  autoRefresh,
  onAutoRefreshChange,
  onRefresh,
}: ScreenshotFullscreenDialogProps) {
  const refreshLabel = isCapturing ? '刷新中…' : '刷新画面';
  return (
    <Dialog
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      variant="fullscreen"
      purpose="info"
      data-testid="screenshot-fullscreen-dialog"
    >
      <Layout
        header={
          <DialogHeader
            title={`${deviceName} · 游戏画面`}
            subtitle={lastUpdatedText}
            onOpenChange={onOpenChange}
            hasDivider
          />
        }
        content={
          <LayoutContent className="screenshot-fullscreen-content" padding={0} isScrollable={false}>
            <div className="screenshot-fullscreen-stage">
              <img src={imageUrl} alt={`${deviceName} 全屏游戏画面`} className="screenshot-fullscreen-img" />
            </div>
          </LayoutContent>
        }
        footer={
          <LayoutFooter hasDivider>
            {error && <p className="screenshot-error" role="alert">{error}</p>}
            <div className="screenshot-fullscreen-footer">
              <Switch label="每 5 秒刷新" size="sm" className="screenshot-auto-refresh"
                value={autoRefresh} onChange={onAutoRefreshChange} />
              {isPhone ? (
                <IconButton label={refreshLabel} variant="secondary" size="md"
                  icon={<RefreshCw size={16} />} isDisabled={isCapturing} onClick={onRefresh} />
              ) : (
                <Button label={refreshLabel} variant="secondary" size="md"
                  icon={<RefreshCw size={16} />} isDisabled={isCapturing} onClick={onRefresh} />
              )}
              <Button
                label="关闭"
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
