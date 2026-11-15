import { useCallback, useEffect, useRef, useState } from 'react';
import { consoleApi } from '../api/client';
import type { TimelineResponse } from '../api/types';

/** One request at a time; burst invalidations coalesce and old filters cannot win. */
export function useTimeline(deviceId: string, revision: string) {
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const request = useRef<() => Promise<void>>(async () => {});
  const invalidate = useRef<() => void>(() => {});
  const previous = useRef({ deviceId, revision });

  useEffect(() => {
    let disposed = false;
    let busy = false;
    let pending = false;
    let debounce: number | undefined;
    setTimeline(null);
    setErrorMsg('');
    const schedule = () => {
      window.clearTimeout(debounce);
      debounce = window.setTimeout(() => void load(), 250);
    };
    const load = async () => {
      if (disposed || typeof consoleApi.getTimeline !== 'function') return;
      if (busy) { pending = true; return; }
      busy = true;
      setLoading(true);
      try {
        const result = await consoleApi.getTimeline(deviceId, 24);
        if (!disposed) { setTimeline(result); setErrorMsg(''); }
      } catch (error) {
        if (!disposed) setErrorMsg(error instanceof Error ? error.message : '加载时间轴失败');
      } finally {
        busy = false;
        if (!disposed) {
          setLoading(false);
          if (pending) { pending = false; schedule(); }
        }
      }
    };
    request.current = load;
    invalidate.current = schedule;
    void load();
    const interval = window.setInterval(() => void load(), 60_000);
    return () => {
      disposed = true;
      window.clearInterval(interval);
      window.clearTimeout(debounce);
    };
  }, [deviceId]);

  useEffect(() => {
    if (previous.current.deviceId === deviceId && previous.current.revision !== revision) {
      invalidate.current();
    }
    previous.current = { deviceId, revision };
  }, [deviceId, revision]);

  const refresh = useCallback(async (_silent = false) => request.current(), []);
  return { timeline, loading, errorMsg, refresh };
}
