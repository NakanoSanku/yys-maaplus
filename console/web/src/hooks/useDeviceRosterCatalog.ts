import { createContext, useContext, useMemo } from 'react';
import { consoleApi } from '../api/client';
import type { Device } from '../api/types';
import { accountResource, createDeviceResourceStore, useDeviceResource } from './useDeviceResource';

export function createRosterCatalogStore() {
  return createDeviceResourceStore((deviceId, signal, accountId) => accountId
    ? consoleApi.getRosterPresets(deviceId, signal, accountId) : consoleApi.getRosterPresets(deviceId, signal),
    (device: Pick<Device, 'id' | 'identity' | 'serial' | 'accounts'>) => JSON.stringify([device.identity || device.serial, device.accounts]));
}

export const RosterCatalogContext = createContext<ReturnType<typeof createRosterCatalogStore> | null>(null);

export function useDeviceRosterCatalog(deviceId?: string, accountId = '') {
  const shared = useContext(RosterCatalogContext);
  const store = useMemo(() => shared ?? createRosterCatalogStore(), [shared]);
  const { status, value: catalog } = useDeviceResource(store, accountResource(deviceId, accountId));
  return { status, catalog };
}
