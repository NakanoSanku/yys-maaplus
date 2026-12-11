import { describe, expect, it } from 'vitest';
import { createConsoleLogStore } from '../hooks/useConsoleLogs';
import type { LogEntry } from '../api/types';

const entry = (seq: number) => ({ seq, message: '已读取', run_id: 'run-a' }) as LogEntry;
describe('console log sequence and scoped history', () => {
  it('retains bookmarks across reconnection and starts a clean stream after a server restart', () => {
    const store = createConsoleLogStore();
    store.reconnect('process-a');
    store.bookmark('dev', 'scope', [entry(42)]);
    store.applyBacklog('dev', [entry(42)], false);
    store.markLoaded('dev', 'scope');
    store.reconnect('process-a');
    expect(store.cursor('scope')).toBe(42);
    store.reconnect('process-b');
    expect(store.cursor('scope')).toBeUndefined();
    expect(store.scope('dev')).toBeUndefined();
    expect(store.getEntries('dev')).toEqual([]);
    store.applyBacklog('dev', [entry(1)], false);
    expect(store.getEntries('dev')[0].seq).toBe(1);
  });
  it('keeps a live subscription snapshot separate from the HTTP run scope', () => {
    const store = createConsoleLogStore();
    store.markLoaded('dev', 'old-run');
    const before = store.version('dev');
    store.applyBacklog('dev', [entry(10)], true);
    expect(store.version('dev')).toBe(before);
    expect(store.scope('dev')).toBe('old-run');
    store.markLoaded('dev', 'new-run');
    expect(store.scope('dev')).toBe('new-run');
  });
});
