import { afterEach, describe, expect, it, vi } from 'vitest';
import { consoleApi } from '../api/client';
import type { RosterCatalog } from '../api/types';
import { createRosterCatalogStore } from '../hooks/useDeviceRosterCatalog';
import { accountResource } from '../hooks/useDeviceResource';

const catalog = (name: string): RosterCatalog => ({ updated_at: '2026-11-19T19:55:00+07:00',
  groups: [{ name: '日常', teams: [name] }] });
const device = (id: string, identity = id) => ({ id, identity, serial: id });

afterEach(() => vi.restoreAllMocks());

describe('device roster catalogs', () => {
  it('keeps two accounts on one emulator distinct when delayed reads finish out of order', async () => {
    let completeMain!: (value: RosterCatalog) => void;
    const load = vi.spyOn(consoleApi, 'getRosterPresets').mockImplementation(async (_id, _signal, account) =>
      account === 'main' ? new Promise<RosterCatalog>((resolve) => { completeMain = resolve; }) : catalog('小号阵容'));
    const store = createRosterCatalogStore();
    store.syncDevices([device('emulator')]);
    const main = accountResource('emulator', 'main')!;
    const alt = accountResource('emulator', 'alt')!;
    const stopMain = store.subscribe(main, vi.fn());
    const stopAlt = store.subscribe(alt, vi.fn());
    await vi.waitFor(() => expect(store.snapshot(alt).value).toEqual(catalog('小号阵容')));
    expect(store.snapshot(main).value).toBeUndefined();
    completeMain(catalog('主号阵容'));
    await vi.waitFor(() => expect(store.snapshot(main).value).toEqual(catalog('主号阵容')));
    expect(store.snapshot(alt).value).toEqual(catalog('小号阵容'));
    expect(load.mock.calls.map(([id, , account]) => [id, account])).toEqual([['emulator', 'main'], ['emulator', 'alt']]);
    stopMain();
    stopAlt();
  });
  it('shares the active read and reuses a recent directory when the form is reopened', async () => {
    const load = vi.spyOn(consoleApi, 'getRosterPresets').mockResolvedValue(catalog('觉醒'));
    const now = vi.spyOn(Date, 'now').mockReturnValue(10_000);
    const store = createRosterCatalogStore();
    store.syncDevices([device('main')]);
    const first = store.subscribe('main', vi.fn());
    const second = store.subscribe('main', vi.fn());
    expect(load).toHaveBeenCalledTimes(1);
    await vi.waitFor(() => expect(store.snapshot('main').value).toEqual(catalog('觉醒')));
    first();
    second();
    store.subscribe('main', vi.fn())();
    expect(load).toHaveBeenCalledTimes(1);
    now.mockReturnValue(40_001);
    const reopen = store.subscribe('main', vi.fn());
    expect(load).toHaveBeenCalledTimes(2);
    reopen();
  });

  it('refreshes only the device that finished reading and ignores a late older response', async () => {
    let completeOld!: (value: RosterCatalog) => void;
    const load = vi.spyOn(consoleApi, 'getRosterPresets')
      .mockReturnValueOnce(new Promise<RosterCatalog>((resolve) => { completeOld = resolve; }))
      .mockResolvedValueOnce(catalog('备用设备的队伍'))
      .mockResolvedValueOnce(catalog('新队伍'));
    const store = createRosterCatalogStore();
    store.syncDevices([device('main'), device('other')]);
    store.subscribe('main', vi.fn());
    store.subscribe('other', vi.fn());
    const firstSignal = load.mock.calls[0][1];
    store.refresh('main');
    expect(firstSignal?.aborted).toBe(true);
    await vi.waitFor(() => expect(store.snapshot('main').value).toEqual(catalog('新队伍')));
    completeOld(catalog('旧队伍'));
    await Promise.resolve();
    expect(store.snapshot('main').value).toEqual(catalog('新队伍'));
    expect(store.snapshot('other').value).toEqual(catalog('备用设备的队伍'));
    expect(load.mock.calls.map(([id]) => id)).toEqual(['main', 'other', 'main']);
  });

  it('clears the old directory on device reassignment and lazily reloads inactive catalogs', async () => {
    const load = vi.spyOn(consoleApi, 'getRosterPresets')
      .mockResolvedValueOnce(catalog('原设备的队伍'))
      .mockResolvedValueOnce(catalog('换设备后的队伍'))
      .mockResolvedValueOnce(catalog('离线后同步的队伍'));
    const store = createRosterCatalogStore();
    store.syncDevices([device('main')]);
    const stop = store.subscribe('main', vi.fn());
    await vi.waitFor(() => expect(store.snapshot('main').value).toEqual(catalog('原设备的队伍')));
    store.syncDevices([device('main', 'replacement')]);
    expect(store.snapshot('main').value).toBeUndefined();
    await vi.waitFor(() => expect(store.snapshot('main').value).toEqual(catalog('换设备后的队伍')));
    stop();
    store.syncDevices([device('main', 'replacement')], true);
    expect(load).toHaveBeenCalledTimes(2);
    store.subscribe('main', vi.fn());
    await vi.waitFor(() => expect(store.snapshot('main').value).toEqual(catalog('离线后同步的队伍')));
  });
});
