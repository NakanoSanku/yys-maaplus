import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { consoleApi } from '../api/client';
import { MAX_LOG_BUFFER, mergeLogEntries } from '../api/logBuffer';
import type { LogEntry } from '../api/types';
import { formatActionableError } from '../utils/labels';

export interface LogHistoryState {
  loaded: boolean;
  error: string;
  onRetry: () => void;
  archive?: LogEntry[];
}

interface ArchiveRead {
  deviceId: string;
  runId: string;
  entries?: LogEntry[];
  error?: string;
}

export function useConsoleLogs(deviceId: string, open: boolean, runId = '', task = '') {
  const [logsByDevice, setLogsByDevice] = useState<Record<string, LogEntry[]>>({});
  const [loaded, setLoaded] = useState(() => new Map<string, string>());
  const [failure, setFailure] = useState<{ deviceId: string; runId: string; message: string } | null>(null);
  const [archive, setArchive] = useState<ArchiveRead>();
  const [readVersion, setReadVersion] = useState(0);
  const pending = useRef<Record<string, LogEntry[]>>({});
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeRead = useRef<{ deviceId: string; controller: AbortController } | null>(null);
  const replacements = useRef(new Map<string, symbol>());
  // A device-wide response covers every run in its retained history.
  const loadedRunId = loaded.get(deviceId);
  const historyLoaded = loadedRunId === '' || loadedRunId === runId;
  const deviceLogs = logsByDevice[deviceId];
  const needsArchive = useMemo(
    () => Boolean(runId && historyLoaded && !deviceLogs?.some((entry) => entry.run_id === runId && (!task || entry.task === task))),
    [deviceLogs, historyLoaded, runId, task],
  );
  const archiveRead = needsArchive && archive?.deviceId === deviceId && archive.runId === runId ? archive : undefined;

  const markLoaded = useCallback((id: string, scope = '') => {
    setLoaded((previous) => {
      const current = previous.get(id);
      return current === '' || current === scope ? previous : new Map(previous).set(id, scope);
    });
  }, []);

  const retry = useCallback(() => {
    setFailure(null);
    setArchive(undefined);
    setReadVersion((version) => version + 1);
  }, []);

  useEffect(() => {
    if (!open || !deviceId || historyLoaded) return;
    const controller = new AbortController();
    const read = { deviceId, controller };
    activeRead.current = read;
    setFailure(null);
    void (async () => {
      try {
        const { entries } = await consoleApi.getLogs(
          deviceId, { limit: MAX_LOG_BUFFER, ...(runId ? { run_id: runId } : {}) }, controller.signal,
        );
        if (controller.signal.aborted) return;
        setLogsByDevice((previous) => ({
          ...previous,
          [deviceId]: mergeLogEntries(previous[deviceId] ?? [], entries),
        }));
        markLoaded(deviceId, runId);
      } catch (error) {
        if (!controller.signal.aborted) {
          setFailure({ deviceId, runId, message: formatActionableError(error, '历史日志读取失败') });
        }
      }
    })();
    return () => {
      controller.abort();
      if (activeRead.current === read) activeRead.current = null;
    };
  }, [deviceId, historyLoaded, markLoaded, open, readVersion, runId]);

  useEffect(() => {
    if (!open || !deviceId || !needsArchive || archiveRead) return;
    const controller = new AbortController();
    void (async () => {
      try {
        const { entries } = await consoleApi.getLogs(deviceId, { limit: MAX_LOG_BUFFER, run_id: runId, archive: true }, controller.signal);
        if (!controller.signal.aborted) setArchive({ deviceId, runId, entries });
      } catch (error) {
        if (!controller.signal.aborted) {
          setArchive({ deviceId, runId, error: formatActionableError(error, '归档日志读取失败') });
        }
      }
    })();
    return () => controller.abort();
  }, [archiveRead, deviceId, needsArchive, open, readVersion, runId]);

  const append = useCallback((id: string, entry: LogEntry) => {
    const batch = pending.current[id] ?? [];
    batch.push(entry);
    if (batch.length > MAX_LOG_BUFFER) batch.shift();
    pending.current[id] = batch;
    if (timer.current !== null) return;
    timer.current = setTimeout(() => {
      timer.current = null;
      const batches = Object.entries(pending.current);
      pending.current = {};
      if (!batches.length) return;
      setLogsByDevice((previous) => {
        const next = { ...previous };
        for (const [device, entries] of batches) {
          next[device] = mergeLogEntries(next[device] ?? [], entries);
        }
        return next;
      });
    }, 100);
  }, []);

  useEffect(() => () => {
    if (timer.current !== null) clearTimeout(timer.current);
    timer.current = null;
    pending.current = {};
  }, []);

  const applyBacklog = useCallback((id: string, entries: LogEntry[], replace: boolean) => {
    if (replace) {
      if (activeRead.current?.deviceId === id) activeRead.current.controller.abort();
      delete pending.current[id];
      replacements.current.set(id, Symbol());
      markLoaded(id);
    }
    setLogsByDevice((previous) => ({
      ...previous,
      [id]: mergeLogEntries(replace ? [] : (previous[id] ?? []), entries),
    }));
  }, [markLoaded]);

  const reset = useCallback(() => {
    activeRead.current?.controller.abort();
    pending.current = {};
    replacements.current = new Map();
    setLoaded(new Map());
    setLogsByDevice({});
    retry();
  }, [retry]);

  const clear = useCallback(async (id: string) => {
    const version = replacements.current;
    const lastReplacement = version.get(id);
    await consoleApi.clearLogs(id);
    // Keep new live entries if the WebSocket already applied the clear.
    if (version === replacements.current && lastReplacement === version.get(id)) {
      applyBacklog(id, [], true);
    }
  }, [applyBacklog]);

  const history: LogHistoryState = {
    loaded: historyLoaded && (!needsArchive || Boolean(archiveRead?.entries)),
    error: failure?.deviceId === deviceId && failure.runId === runId ? failure.message : (archiveRead?.error ?? ''),
    onRetry: retry,
    archive: archiveRead?.entries?.length ? archiveRead.entries : undefined,
  };

  return { logsByDevice, history, append, applyBacklog, reset, clear };
}
