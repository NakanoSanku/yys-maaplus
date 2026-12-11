import { useCallback, useSyncExternalStore } from 'react';

type Snapshot<T> = { status: 'idle' | 'loading' | 'ready' | 'error'; value?: T };
type Listener = () => void;
type Entry<T> = { snapshot: Snapshot<T>; listeners: Set<Listener>; expiresAt: number; request?: AbortController };

const idle = { status: 'idle' } as const;
const loading = { status: 'loading' } as const;
const REUSE_MS = 30_000;
export const accountResource = (deviceId?: string, accountId?: string) =>
  deviceId && accountId ? `${deviceId}\u0000${accountId}` : deviceId;

export function createDeviceResourceStore<T, D extends { id: string }>(
  read: (deviceId: string, signal: AbortSignal, accountId?: string) => Promise<T>,
  deviceKey: (device: D) => string,
) {
  const entries = new Map<string, Entry<T>>();
  let devicesById = new Map<string, string>();

  function publish(entry: Entry<T>, snapshot: Snapshot<T>) {
    entry.snapshot = snapshot;
    for (const listener of entry.listeners) listener();
  }

  async function load(deviceId: string, entry: Entry<T>, clear = false) {
    entry.request?.abort();
    const request = new AbortController();
    entry.request = request;
    const previous = clear ? undefined : entry.snapshot.value;
    publish(entry, previous === undefined ? loading : { status: 'loading', value: previous });
    try {
      const [id, accountId] = deviceId.split('\u0000');
      const value = await (accountId ? read(id, request.signal, accountId) : read(id, request.signal));
      if (request.signal.aborted) return;
      entry.expiresAt = Date.now() + REUSE_MS;
      publish(entry, { status: 'ready', value });
    } catch {
      if (request.signal.aborted) return;
      entry.expiresAt = 0;
      publish(entry, { status: 'error', value: previous });
    } finally {
      if (entry.request === request) entry.request = undefined;
    }
  }

  function discard(deviceId: string, entry: Entry<T>) {
    entry.request?.abort();
    entries.delete(deviceId);
  }

  function refresh(deviceId: string, clear = false) {
    const entry = entries.get(deviceId);
    if (!entry) return;
    if (entry.listeners.size) void load(deviceId, entry, clear);
    else discard(deviceId, entry);
  }

  return {
    snapshot: (deviceId?: string): Snapshot<T> => deviceId ? entries.get(deviceId)?.snapshot ?? loading : idle,
    subscribe(deviceId: string, listener: Listener) {
      let entry = entries.get(deviceId);
      if (!entry) {
        entry = { snapshot: loading, listeners: new Set(), expiresAt: 0 };
        entries.set(deviceId, entry);
      }
      entry.listeners.add(listener);
      if (!entry.request && entry.expiresAt <= Date.now()) void load(deviceId, entry);
      return () => {
        entry.listeners.delete(listener);
        if (!entry.listeners.size && !devicesById.has(deviceId.split('\u0000')[0])) discard(deviceId, entry);
      };
    },
    refresh(deviceId: string, clear = false) {
      for (const key of entries.keys()) {
        if (key === deviceId || key.startsWith(deviceId + '\u0000')) refresh(key, clear);
      }
    },
    invalidateAll() {
      for (const id of entries.keys()) refresh(id, true);
    },
    syncDevices(devices: readonly D[], reconnect = false) {
      const next = new Map(devices.map((device) => [device.id, deviceKey(device)]));
      const previous = devicesById;
      devicesById = next;
      for (const [id, entry] of entries) {
        const owner = id.split('\u0000')[0];
        const identityChanged = previous.get(owner) !== next.get(owner);
        if (!next.has(owner)) {
          if (!entry.listeners.size) discard(id, entry);
          else {
            entry.request?.abort();
            entry.expiresAt = 0;
            publish(entry, loading);
          }
        } else if (identityChanged || reconnect) refresh(id, identityChanged);
      }
    },
  };
}

export function useDeviceResource<T>(store: {
  subscribe: (deviceId: string, listener: Listener) => () => void;
  snapshot: (deviceId?: string) => Snapshot<T>;
}, deviceId?: string) {
  const subscribe = useCallback((listener: Listener) => (
    deviceId ? store.subscribe(deviceId, listener) : () => {}
  ), [store, deviceId]);
  const snapshot = useCallback(() => store.snapshot(deviceId), [store, deviceId]);
  return useSyncExternalStore(subscribe, snapshot);
}
