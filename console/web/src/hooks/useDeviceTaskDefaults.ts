import { createContext, useContext } from 'react';
import { consoleApi } from '../api/client';
import type { Device } from '../api/types';
import { createDeviceResourceStore, useDeviceResource } from './useDeviceResource';

export function createTaskDefaultsStore() {
  return createDeviceResourceStore(async (deviceId, signal, accountId) => (await (accountId
    ? consoleApi.getTaskDefaults(deviceId, signal, accountId) : consoleApi.getTaskDefaults(deviceId, signal))).defaults,
    (device: Pick<Device, 'id' | 'identity' | 'serial' | 'config_file' | 'accounts'>) => JSON.stringify([
      device.identity || device.serial, device.config_file, device.accounts,
    ]));
}

const standalone = createTaskDefaultsStore();
export const TaskDefaultsContext = createContext<ReturnType<typeof createTaskDefaultsStore> | null>(null);

export function useDeviceTaskDefaultsState(deviceId?: string) {
  const shared = useContext(TaskDefaultsContext);
  return useDeviceResource(shared ?? standalone, deviceId);
}

export function useDeviceTaskDefaults(deviceId?: string) {
  const { status, value } = useDeviceTaskDefaultsState(deviceId);
  return status === 'ready' ? value : undefined;
}
