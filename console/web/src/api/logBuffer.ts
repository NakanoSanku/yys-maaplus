import type { LogEntry } from './types';

const MAX_LOG_BUFFER = 20000;

export function mergeLogEntries(existing: LogEntry[], incoming: LogEntry[]): LogEntry[] {
  if (incoming.length === 0) return existing;
  const seen = new Set(existing.map((e) => e.seq));
  const next = existing.slice();
  for (const item of incoming) {
    if (!seen.has(item.seq)) {
      seen.add(item.seq);
      next.push(item);
    }
  }
  next.sort((a, b) => a.seq - b.seq);
  if (next.length > MAX_LOG_BUFFER) {
    return next.slice(next.length - MAX_LOG_BUFFER);
  }
  return next;
}

