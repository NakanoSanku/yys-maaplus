import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { RefreshCw } from 'lucide-react';

export interface ScreenshotFullscreenDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  imageUrl: string;
  deviceName: string;
  lastUpdatedText: string;
  error?: string;
  isCapturing: boolean;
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
  onRefresh,
}: ScreenshotFullscreenDialogProps) {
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
              <Button
                label={isCapturing ? '刷新中…' : '刷新画面'}
                variant="secondary"
                size="md"
                icon={<RefreshCw size={16} />}
                isDisabled={isCapturing}
                onClick={onRefresh}
              />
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
