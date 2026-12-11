import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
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

const NO_ENTRIES: LogEntry[] = [];

export function createConsoleLogStore() {
  const buffers = new Map<string, LogEntry[]>();
  const pending = new Map<string, LogEntry[]>();
  const scopes = new Map<string, string>();
  const versions = new Map<string, number>();
  const listeners = new Set<() => void>();
  let epoch = 0;
  let bootId = '';
  let timer: ReturnType<typeof setTimeout> | undefined;
  const cursors = new Map<string, number>();
  const lastScope = new Map<string, string>();
  const highWater = new Map<string, number>();
  let subscription: { device_id: string; mode: 'step' | 'all'; level?: string } = { device_id: '', mode: 'step' };
  let sender: ((value: typeof subscription) => void) | undefined;
  const emit = () => { for (const listener of listeners) listener(); };
  const merge = (id: string, incoming: LogEntry[], replace = false) => {
    if (replace) { pending.delete(id); versions.set(id, (versions.get(id) ?? 0) + 1); scopes.delete(id); }
    buffers.set(id, mergeLogEntries(replace ? [] : buffers.get(id) ?? [], incoming));
  };
  return {
    getEntries: (id: string) => buffers.get(id) ?? NO_ENTRIES,
    scope: (id: string) => scopes.get(id),
    cursor: (scope: string) => cursors.get(scope),
    bookmark: (id: string, scope: string, entries: LogEntry[]) => { lastScope.set(id, scope); cursors.set(scope, entries.at(-1)?.seq ?? cursors.get(scope) ?? 0); },
    markLoaded: (id: string, scope: string) => { scopes.set(id, scope); emit(); },
    version: (id: string) => versions.get(id) ?? 0,
    epoch: () => epoch,
    disconnect: () => {
      for (const [scope, seq] of highWater) cursors.set(scope, Math.max(seq, cursors.get(scope) ?? 0));
      highWater.clear();
    },
    reconnect: (value?: string) => {
      if (value && bootId && bootId !== value) {
        clearTimeout(timer); timer = undefined;
        for (const id of new Set([...buffers.keys(), ...lastScope.keys(), ...versions.keys()])) {
          versions.set(id, (versions.get(id) ?? 0) + 1);
        }
        buffers.clear(); pending.clear(); scopes.clear(); lastScope.clear(); cursors.clear(); highWater.clear();
      }
      if (value) bootId = value;
      epoch++; emit();
    },
    subscribe(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener); }; },
    append(id: string, entry: LogEntry) {
      const scope = lastScope.get(id);
      if (scope && subscription.device_id === id && cursors.has(scope)) highWater.set(scope, entry.seq);
      const batch = pending.get(id) ?? [];
      batch.push(entry);
      if (batch.length > MAX_LOG_BUFFER) batch.shift();
      pending.set(id, batch);
      if (timer !== undefined) return;
      timer = setTimeout(() => {
        timer = undefined;
        for (const [device, entries] of pending) merge(device, entries);
        pending.clear();
        emit();
      }, 100);
    },
    applyBacklog(id: string, entries: LogEntry[], replace: boolean) {
      // A WS subscription snapshot may arrive after or during the focused HTTP request.
      // Merge snapshots by sequence instead of invalidating that scoped request.
      if (replace && !entries.length) { merge(id, [], true); epoch++; }
      else merge(id, entries);
      emit();
    },
    async clear(id: string) {
      const previous = versions.get(id);
      await consoleApi.clearLogs(id);
      if (previous === versions.get(id)) { merge(id, [], true); epoch++; emit(); }
    },
    setSubscription(id: string, mode: 'step' | 'all', level = '') {
      if (id) lastScope.delete(id);
      subscription = { device_id: id, mode, level };
      sender?.(subscription);
    },
    bind(send?: typeof sender) { sender = send; send?.(subscription); },
    dispose() { clearTimeout(timer); timer = undefined; pending.clear(); },
  };
}
export type ConsoleLogStore = ReturnType<typeof createConsoleLogStore>;

export function useConsoleLogs(store: ConsoleLogStore, deviceId: string, runId = '', task = '', mode: 'step' | 'all' = 'step', level = '') {
  const deviceLogs = useSyncExternalStore(store.subscribe, () => store.getEntries(deviceId));
  const epoch = useSyncExternalStore(store.subscribe, store.epoch);
  const loadedScope = useSyncExternalStore(store.subscribe, () => store.scope(deviceId));
  const lastRead = useRef<{ scope: string; epoch: number; readVersion: number }>(undefined);
  const [failure, setFailure] = useState<{ deviceId: string; runId: string; message: string } | null>(null);
  const [archive, setArchive] = useState<ArchiveRead>();
  const [readVersion, setReadVersion] = useState(0);
  const historyLoaded = loadedScope === JSON.stringify([deviceId, runId, mode, level]);
  const needsArchive = useMemo(
    () => Boolean(runId && historyLoaded && !deviceLogs?.some((entry) => entry.run_id === runId && (!task || entry.task === task))),
    [deviceLogs, historyLoaded, runId, task],
  );
  const archiveRead = needsArchive && archive?.deviceId === deviceId && archive.runId === runId ? archive : undefined;

  useEffect(() => {
    store.setSubscription(deviceId, mode, level);
    return () => store.setSubscription('', 'step');
  }, [store, deviceId, mode, level]);
  const retry = useCallback(() => {
    setFailure(null);
    setArchive(undefined);
    setReadVersion((version) => version + 1);
  }, []);

  useEffect(() => {
    if (!deviceId) return;
    const previous = lastRead.current;
    const scope = JSON.stringify([deviceId, runId, mode, level]);
    if (previous?.scope === scope && previous.epoch === epoch && previous.readVersion === readVersion) return;
    const afterSeq = store.cursor(scope);
    const replacement = store.version(deviceId);
    const controller = new AbortController();

    setFailure(null);
    void (async () => {
      try {
        const { entries } = await consoleApi.getLogs(
          deviceId, { limit: MAX_LOG_BUFFER, ...(afterSeq ? { after_seq: afterSeq } : {}), ...(level ? { level } : {}), ...(mode === 'step' ? { kind: 'step' } : {}), ...(runId ? { run_id: runId } : {}) }, controller.signal,
        );
        if (controller.signal.aborted || store.version(deviceId) !== replacement) return;
        lastRead.current = { scope, epoch, readVersion };
        store.bookmark(deviceId, scope, entries);
        store.applyBacklog(deviceId, entries, false);
        store.markLoaded(deviceId, scope);
      } catch (error) {
        if (!controller.signal.aborted) {
          setFailure({ deviceId, runId, message: formatActionableError(error, '历史日志读取失败') });
        }
      }
    })();
    return () => controller.abort();
  }, [deviceId, store, epoch, readVersion, runId, mode, level]);

  useEffect(() => {
    if (!deviceId || !needsArchive || archiveRead) return;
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
  }, [archiveRead, deviceId, needsArchive, readVersion, runId]);

  const history: LogHistoryState = {
    loaded: historyLoaded && (!needsArchive || Boolean(archiveRead?.entries)),
    error: failure?.deviceId === deviceId && failure.runId === runId ? failure.message : (archiveRead?.error ?? ''),
    onRetry: retry,
    archive: archiveRead?.entries?.length ? archiveRead.entries : undefined,
  };

  return { entries: history.archive ?? deviceLogs, history };
}
