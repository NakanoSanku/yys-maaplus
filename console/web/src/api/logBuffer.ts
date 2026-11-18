import type { LogEntry } from './types';

export const MAX_LOG_BUFFER = 20000;

export function mergeLogEntries(existing: LogEntry[], incoming: LogEntry[]): LogEntry[] {
  if (incoming.length === 0) return existing;
  const last = existing.at(-1)?.seq ?? -Infinity;
  // The retained buffer is sorted. Most live batches can be appended directly.
  if (incoming.every((item, index) => item.seq > (index === 0 ? last : incoming[index - 1].seq))) {
    const next = existing.concat(incoming);
    return next.length <= MAX_LOG_BUFFER ? next : next.slice(-MAX_LOG_BUFFER);
  }
  const seen = new Set(existing.map((e) => e.seq));
  const next = existing.slice();
  for (const item of incoming) {
    if (!seen.has(item.seq)) {
      seen.add(item.seq);
      next.push(item);
    }
  }
  if (next.length === existing.length) return existing;
  next.sort((a, b) => a.seq - b.seq);
  if (next.length > MAX_LOG_BUFFER) {
    return next.slice(next.length - MAX_LOG_BUFFER);
  }
  return next;
}

