import type { Dispatch, RefObject, SetStateAction } from 'react';
import type { Device, QueueItem, WorkerSnapshot } from '../api/types';
import type { LogFocus } from '../components/LogPanel';

export type Setter<T> = Dispatch<SetStateAction<T>>;
export type QueueMap = Record<string, QueueItem[]>;
export type WorkerMap = RefObject<Map<string, WorkerSnapshot>>;
export type HoldMap = RefObject<Map<string, Device['manual_hold']>>;
export type LogSelection = { deviceId: string; focus?: LogFocus; allRuns?: boolean };

export function getHttpStatus(err: unknown): number | null {
  if (err && typeof err === 'object' && 'status' in err) {
    const status = (err as { status?: unknown }).status;
    return typeof status === 'number' ? status : null;
  }
  return null;
}

export function withQueueCount(device: Device, items: QueueItem[]): Device {
  return {
    ...device,
    queue_length: items.filter((item) => ['pending', 'running', 'paused'].includes(item.status)).length,
    pending_count: items.reduce((count, item) => count + Number(item.status === 'pending'), 0),
  };
}

