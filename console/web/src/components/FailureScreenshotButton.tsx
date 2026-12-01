import { lazy, Suspense, useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { IconButton } from '@astryxdesign/core/IconButton';
import { ChevronDown, ChevronLeft, ChevronRight, Images } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { FailureImage } from '../api/types';

const ScreenshotViewer = lazy(() => import('./ScreenshotFullscreenDialog'));
const frameLabels: Record<string, string> = {
  'last-frame': '故障现场', 'last-input': '最后点击前', defeat: '战斗失败', 'last-hit': '最后识别命中',
};

export interface FailureScreenshotSource {
  deviceId: string;
  runId: string;
  reportId: string;
  url: string;
}

export function failureScreenshotSource(deviceId: string, runId: string | undefined, reportPath: unknown): FailureScreenshotSource | undefined {
  if (!runId || typeof reportPath !== 'string') return;
  const [reportRunId, folder, reportId, file] = reportPath.split(/[\\/]/).slice(-4);
  if (runId === reportRunId && folder === 'failures' && reportId && file === 'summary.md') {
    return { deviceId, runId, reportId, url: consoleApi.failureImageUrl(deviceId, runId, reportId) };
  }
}

export function FailureScreenshotDialog({ source, closeLabel = '关闭截图', isPhone, initialIndex, onClose }: {
  source: FailureScreenshotSource;
  closeLabel?: string;
  isPhone: boolean;
  initialIndex?: number;
  onClose: (index?: number) => void;
}) {
  const { deviceId, runId, reportId, url } = source;
  const [images, setImages] = useState<FailureImage[]>();
  const [selectedIndex, setSelectedIndex] = useState(initialIndex);
  useEffect(() => {
    const request = new AbortController();
    void consoleApi.listFailureImages(deviceId, runId, reportId, request.signal).then(({ images }) => {
      if (!request.signal.aborted) setImages(images);
    }).catch(() => {
      if (!request.signal.aborted) setImages([]); // Fall back to the default screenshot.
    });
    return () => request.abort();
  }, [deviceId, runId, reportId]);

  const index = images?.some((image) => image.index === selectedIndex) ? selectedIndex : images?.[0]?.index;
  const imageUrl = images ? (index === undefined ? url : consoleApi.failureImageUrl(deviceId, runId, reportId, index)) : '';
  const options = images?.map((image, position) => {
    const roles = image.roles.map((role) => frameLabels[role]).filter(Boolean);
    return { index: image.index, labels: roles.length ? roles : [`截图 ${position + 1}`] };
  });
  const position = options?.findIndex((option) => option.index === index) ?? -1;
  const selected = options?.[position];
  const paginate = Boolean(isPhone && selected && options && options.length > 1);
  const changeFrame = (direction: 'previous' | 'next') => {
    const target = options?.[position + (direction === 'previous' ? -1 : 1)];
    if (target) setSelectedIndex(target.index);
  };
  const picker = selected && options && options.length > 1 && (
    <div className="failure-frame-picker">
      {!paginate && <Images size={18} aria-hidden="true" />}
      <span className="failure-frame-picker-label" aria-hidden="true">
        {selected.labels[0]}
        {selected.labels.length > 1 && <span className="failure-frame-picker-context">
          {selected.labels.slice(1).join(' · ')}
        </span>}
      </span>
      <ChevronDown size={16} aria-hidden="true" />
      <select aria-label="选择故障画面" value={index} onChange={(event) => setSelectedIndex(Number(event.target.value))}>
        {options.map((option) => <option key={option.index} value={option.index}>{option.labels.join(' · ')}</option>)}
      </select>
    </div>
  );
  const framePicker = paginate && picker && options ? (
    <div className="failure-frame-navigation">
      {picker}
      <span className="failure-frame-position console-muted" role="status" aria-atomic="true"
        aria-label={`第 ${position + 1} 张，共 ${options.length} 张`}>{position + 1} / {options.length}</span>
      <IconButton label="上一张故障截图" tooltip="上一张故障截图" icon={<ChevronLeft size={20} />} variant="secondary"
        className="failure-frame-previous" isDisabled={position === 0} onClick={() => changeFrame('previous')} />
      <IconButton label="下一张故障截图" tooltip="下一张故障截图" icon={<ChevronRight size={20} />} variant="secondary"
        className="failure-frame-next" isDisabled={position === options.length - 1} onClick={() => changeFrame('next')} />
    </div>
  ) : picker;
  return (
    <Suspense fallback={null}>
      <ScreenshotViewer isOpen onOpenChange={(open) => { if (!open) onClose(index); }} isPhone={isPhone} imageUrl={imageUrl}
        title="故障截图" imageAlt="故障截图" closeLabel={closeLabel} imageErrorMessage="故障截图暂不可用"
        picker={framePicker} onFrameSwipe={paginate ? changeFrame : undefined} />
    </Suspense>
  );
}

export function FailureScreenshotButton({ source, closeLabel, isDisabled, isPhone }: {
  source: FailureScreenshotSource;
  closeLabel: string;
  isDisabled?: boolean;
  isPhone: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [lastFrames, setLastFrames] = useState(() => new Map<string, number>());
  return <>
    <Button label="查看故障截图" variant="secondary" size="md" className="touch-target-btn"
      aria-haspopup="dialog" isDisabled={isDisabled} onClick={() => setOpen(true)} />
    {open && <FailureScreenshotDialog key={source.url} source={source} closeLabel={closeLabel} isPhone={isPhone}
      initialIndex={lastFrames.get(source.url)} onClose={(index) => {
        if (index !== undefined) setLastFrames((previous) => new Map(previous).set(source.url, index));
        setOpen(false);
      }} />}
  </>;
}
