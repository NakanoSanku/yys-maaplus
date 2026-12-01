import { useEffect, useState } from 'react';

interface FrameSource {
  url: string;
  deviceId?: string;
}

interface LoadedFrame extends FrameSource {
  subtitle?: string;
  aspectRatio?: number;
}

export function useScreenshotFrames({ url, subtitle, deviceId, retainPrevious = false }: {
  url: string;
  subtitle?: string;
  deviceId?: string;
  retainPrevious?: boolean;
}) {
  const [loadedFrame, setLoadedFrame] = useState<LoadedFrame>();
  const [failedFrame, setFailedFrame] = useState<FrameSource>();
  useEffect(() => {
    if (!url) {
      setLoadedFrame(undefined);
      setFailedFrame(undefined);
    }
  }, [url]);

  const currentFrame = url && loadedFrame?.deviceId === deviceId ? loadedFrame : undefined;
  const retainedFrame = retainPrevious && currentFrame?.url !== url ? currentFrame : undefined;
  const loadFailed = Boolean(failedFrame && failedFrame.url === url && failedFrame.deviceId === deviceId);
  const imageUrls = retainedFrame ? [retainedFrame.url] : [];
  if (url && !loadFailed) imageUrls.push(url);

  return {
    imageUrls,
    retainedFrame,
    aspectRatio: currentFrame?.aspectRatio,
    loadFailed,
    unavailable: loadFailed && !retainedFrame,
    markLoaded: (aspectRatio?: number) => {
      if (retainPrevious) setLoadedFrame({ url, deviceId, subtitle, aspectRatio });
    },
    markFailed: () => setFailedFrame({ url, deviceId }),
    retry: () => setFailedFrame((previous) => previous?.url === url && previous.deviceId === deviceId ? undefined : previous),
  };
}
