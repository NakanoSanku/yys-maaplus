import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useTimeline } from '../hooks/useTimeline';
import { formatNextUpSubtitle, formatTimeRange, getDayGroupLabel, getSourceBadge } from '../utils/timeline';
import type { TimelineEntry, TimelineResponse } from '../api/types';

const getTimeline = vi.hoisted(() => vi.fn());
vi.mock('../api/client', () => ({ consoleApi: { getTimeline } }));
const response = (id: string): TimelineResponse => ({ device_id: id, now: new Date().toISOString(), hours: 24, entries: [] });
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => { resolve = res; });
  return { promise, resolve };
}

describe('timeline refresh lifecycle', () => {
  beforeEach(() => { vi.useFakeTimers(); getTimeline.mockReset(); getTimeline.mockImplementation(async (id: string) => response(id)); });
  afterEach(() => { cleanup(); vi.useRealTimers(); });

  it('coalesces a WS burst, polls only every 60s, and removes timers on unmount', async () => {
    const { rerender, unmount } = renderHook(({ revision }) => useTimeline('all', revision), { initialProps: { revision: '0' } });
    await act(async () => {});
    expect(getTimeline).toHaveBeenCalledTimes(1);
    for (let i = 1; i <= 20; i++) {
      rerender({ revision: String(i) });
      await act(async () => { await vi.advanceTimersByTimeAsync(10); });
    }
    expect(getTimeline).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(250); });
    expect(getTimeline).toHaveBeenCalledTimes(2);
    await act(async () => { await vi.advanceTimersByTimeAsync(59_549); });
    expect(getTimeline).toHaveBeenCalledTimes(2);
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(getTimeline).toHaveBeenCalledTimes(3);
    rerender({ revision: 'pending-at-unmount' });
    unmount();
    await vi.advanceTimersByTimeAsync(120_000);
    expect(getTimeline).toHaveBeenCalledTimes(3);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('serializes slow requests and fetches one trailing update', async () => {
    const slow = deferred<TimelineResponse>();
    getTimeline.mockReturnValueOnce(slow.promise);
    const { rerender } = renderHook(({ revision }) => useTimeline('all', revision), { initialProps: { revision: '0' } });
    for (let i = 1; i < 5; i++) {
      rerender({ revision: String(i) });
      await act(async () => { await vi.advanceTimersByTimeAsync(300); });
    }
    expect(getTimeline).toHaveBeenCalledTimes(1);
    await act(async () => { slow.resolve(response('all')); });
    await act(async () => { await vi.advanceTimersByTimeAsync(250); });
    expect(getTimeline).toHaveBeenCalledTimes(2);
  });

  it('rejects old filter responses and refreshes the current device', async () => {
    const old = deferred<TimelineResponse>();
    getTimeline.mockReturnValueOnce(old.promise);
    const { result, rerender } = renderHook(({ id }) => useTimeline(id, '0'), { initialProps: { id: 'old' } });
    rerender({ id: 'new' });
    await act(async () => {});
    expect(result.current.timeline?.device_id).toBe('new');
    await act(async () => { old.resolve(response('old')); });
    expect(result.current.timeline?.device_id).toBe('new');
    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    expect(getTimeline).toHaveBeenLastCalledWith('new', 24);
  });

  it('exposes failed loads instead of claiming an empty schedule', async () => {
    getTimeline.mockRejectedValueOnce(new Error('网络断开'));
    const { result } = renderHook(() => useTimeline('one', '0'));
    await act(async () => {});
    expect(result.current.errorMsg).toBe('网络断开');
    expect(result.current.timeline).toBeNull();
  });
});

describe('timeline date and status labels', () => {
  const local = (day: number, hour: number, minute: number) => new Date(2026, 10, day, hour, minute).toISOString();
  const entry = { source: 'schedule', status: 'scheduled', expected_start: local(16, 0, 5),
    expected_end: local(16, 0, 15), estimate_seconds: 600, estimate_basis: 'default' } as TimelineEntry;
  it('labels tomorrow before midnight and today afterwards, including offset ISO inputs', () => {
    expect(formatNextUpSubtitle(entry, local(15, 23, 55))).toContain('明天 00:05');
    expect(formatNextUpSubtitle(entry, local(16, 0, 0))).not.toContain('明天');
    expect(getDayGroupLabel(entry.expected_start, local(15, 23, 55))).toBe('明天');
    const sameInstantWithOffset = new Date(entry.expected_start).toISOString();
    expect(getDayGroupLabel(sameInstantWithOffset, local(16, 0, 0))).toBe('今天');
    expect(formatTimeRange({ ...entry, expected_start: local(15, 23, 55) })).toBe('23:55–11-16 00:15');
  });
  it('never promises a finish for paused or unknown work', () => {
    expect(formatNextUpSubtitle({ ...entry, source: 'running', status: 'paused' })).toContain('已暂停');
    expect(getSourceBadge({ ...entry, source: 'running', status: 'paused' }).label).toBe('已暂停');
    expect(formatNextUpSubtitle({ ...entry, source: 'running', estimate_basis: 'unknown' })).toContain('耗时未知');
    expect(formatTimeRange({ ...entry, estimate_basis: 'unknown' })).toContain('结束时间未知');
  });
});
