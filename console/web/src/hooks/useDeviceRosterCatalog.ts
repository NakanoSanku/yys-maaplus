import { createContext, useContext, useMemo } from 'react';
import { consoleApi } from '../api/client';
import type { Device } from '../api/types';
import { createDeviceResourceStore, useDeviceResource } from './useDeviceResource';

export function createRosterCatalogStore() {
  return createDeviceResourceStore((deviceId, signal) => consoleApi.getRosterPresets(deviceId, signal),
    (device: Pick<Device, 'id' | 'identity' | 'serial'>) => device.identity || device.serial);
}

export const RosterCatalogContext = createContext<ReturnType<typeof createRosterCatalogStore> | null>(null);

export function useDeviceRosterCatalog(deviceId?: string) {
  const shared = useContext(RosterCatalogContext);
  const store = useMemo(() => shared ?? createRosterCatalogStore(), [shared]);
  const { status, value: catalog } = useDeviceResource(store, deviceId);
  return { status, catalog };
}
