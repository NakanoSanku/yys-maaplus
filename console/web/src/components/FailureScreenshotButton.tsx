import { lazy, Suspense, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { consoleApi } from '../api/client';

const ScreenshotViewer = lazy(() => import('./ScreenshotFullscreenDialog'));

export function failureScreenshotUrl(deviceId: string, runId: string | undefined, reportPath: unknown): string {
  if (!runId || typeof reportPath !== 'string') return '';
  const [reportRunId, folder, reportId, file] = reportPath.split(/[\\/]/).slice(-4);
  return runId === reportRunId && folder === 'failures' && reportId && file === 'summary.md'
    ? consoleApi.failureImageUrl(deviceId, runId, reportId) : '';
}

export function FailureScreenshotDialog({ src, closeLabel = '关闭截图', isPhone, onClose }: {
  src: string;
  closeLabel?: string;
  isPhone: boolean;
  onClose: () => void;
}) {
  return (
    <Suspense fallback={null}>
      <ScreenshotViewer isOpen onOpenChange={(open) => { if (!open) onClose(); }} isPhone={isPhone} imageUrl={src}
        title="故障截图" imageAlt="故障截图" closeLabel={closeLabel} imageErrorMessage="故障截图暂不可用" />
    </Suspense>
  );
}

export function FailureScreenshotButton({ src, closeLabel, isDisabled }: {
  src: string;
  closeLabel: string;
  isDisabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  return <>
    <Button label="查看故障截图" variant="secondary" size="md" className="touch-target-btn"
      aria-haspopup="dialog" isDisabled={isDisabled} onClick={() => setOpen(true)} />
    {open && <FailureScreenshotDialog src={src} closeLabel={closeLabel} isPhone onClose={() => setOpen(false)} />}
  </>;
}
