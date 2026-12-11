import { useEffect, useState } from 'react';
import type { Device, QueuePreset, TaskCatalogEntry } from '../api/types';
import { unlockBrowserAudio } from '../components/BrowserAlerts';
import { NAV_ITEMS, type PageKey } from '../components/ConsoleNavigation';
import type { ConsoleCommand } from '../components/CommandPalette';
import type { useFleetActions } from './useFleetActions';

export function useCommandPalette() {
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [browserAlertsOpen, setBrowserAlertsOpen] = useState(false);
  const [releaseInfoOpen, setReleaseInfoOpen] = useState(false);
  useEffect(() => {
    const keyboard = (event: KeyboardEvent) => {
      if (event.repeat || event.isComposing || event.key.toLowerCase() !== 'k' || !(event.ctrlKey || event.metaKey)) return;
      if (!paletteOpen && document.querySelector('dialog[open]')) return;
      event.preventDefault();
      setPaletteOpen((open) => !open);
    };
    window.addEventListener('keydown', keyboard);
    return () => window.removeEventListener('keydown', keyboard);
  }, [paletteOpen]);
  useEffect(() => {
    window.addEventListener('pointerdown', unlockBrowserAudio, { once: true });
    window.addEventListener('keydown', unlockBrowserAudio, { once: true });
    return () => {
      window.removeEventListener('pointerdown', unlockBrowserAudio);
      window.removeEventListener('keydown', unlockBrowserAudio);
    };
  }, []);

  return { paletteOpen, setPaletteOpen, browserAlertsOpen, setBrowserAlertsOpen, releaseInfoOpen, setReleaseInfoOpen };
}

type Actions = ReturnType<typeof useFleetActions>;

interface CommandOptions {
  devices: Device[];
  selectedDevice: Device | null;
  canAdmin: boolean;
  busyDevices: Map<string, number>;
  queueAccounts: Record<string, string>;
  presets: QueuePreset[];
  tasks: TaskCatalogEntry[];
  navigate: (page: PageKey) => void;
  guardNavigation: (change: () => void) => void;
  setPage: (page: PageKey) => void;
  setFleetSelected: (shown: boolean) => void;
  setSelectedDeviceId: (id: string) => void;
  setBrowserAlertsOpen: (open: boolean) => void;
  setReleaseInfoOpen: (open: boolean) => void;
  chooseQueueAccount: (deviceId: string, accountId: string) => void;
  handleScreenAction: Actions['handleScreenAction'];
  handleDeviceControl: Actions['handleDeviceControl'];
  handleApplyPresetAndRun: Actions['handleApplyPresetAndRun'];
  handleQuickRun: Actions['handleQuickRun'];
}

export function consoleCommands({
  devices, selectedDevice, canAdmin, busyDevices, queueAccounts, presets, tasks, navigate, guardNavigation,
  setPage, setFleetSelected, setSelectedDeviceId, setBrowserAlertsOpen, setReleaseInfoOpen, chooseQueueAccount,
  handleScreenAction, handleDeviceControl, handleApplyPresetAndRun, handleQuickRun,
}: CommandOptions) {
  const commands: ConsoleCommand[] = [
    ...NAV_ITEMS.map((item) => ({ id: item.key, label: `打开${item.label}`, keywords: item.key, run: () => navigate(item.key) })),
    { id: 'alerts', label: '浏览器提醒', keywords: '通知 音量 静音 音效', run: () => setBrowserAlertsOpen(true) },
    ...devices.map((device) => ({ id: `dev:${device.id}`, label: `切换设备 · ${device.name}`, keywords: device.serial,
      run: () => guardNavigation(() => { setPage('home'); setFleetSelected(false); setSelectedDeviceId(device.id); }) })),
  ];
  if (canAdmin) commands.push({ id: 'version', label: '检查版本更新', keywords: '版本 GitHub release',
    run: () => setReleaseInfoOpen(true) });
  if (selectedDevice) {
    const id = selectedDevice.id;
    const account = selectedDevice.accounts?.[queueAccounts[id]] ? queueAccounts[id] : '';
    commands.push(...Object.values(selectedDevice.accounts ?? {}).map((profile) => ({
      id: `account:${profile.id}`, label: `选择运行账号 · ${profile.name}`, keywords: `${profile.role} ${profile.server}`,
      run: () => guardNavigation(() => { setPage('home'); setFleetSelected(false); chooseQueueAccount(id, profile.id); }),
    })));
    commands.push({ id: 'capture', label: '刷新游戏截图', keywords: '截屏 画面', run: () => void handleScreenAction(id) });
    if (selectedDevice.enabled && !busyDevices.has(id)) {
      if (selectedDevice.worker?.state === 'running') {
        commands.push({ id: 'pause', label: '暂停当前设备', run: () => void handleDeviceControl(id, 'pause') });
      }
      if (['starting', 'running', 'paused', 'pausing'].includes(selectedDevice.worker?.state || '')) {
        commands.push({ id: 'stop', label: '停止当前设备', run: () => void handleDeviceControl(id, 'stop') });
      }
      commands.push(...presets.map((plan) => ({ id: `preset:${plan.id}`, label: `入队方案 · ${plan.name}`,
        run: () => void handleApplyPresetAndRun(id, plan.id, false, account) })));
      commands.push(...tasks.filter((task) => !task.internal && task.enabled_by_default).map((task) => ({
        id: `task:${task.key}`, label: `入队任务 · ${task.name}`, keywords: task.key,
        run: () => void handleQuickRun(id, task.key, null, undefined, false, account),
      })));
    }
  }

  return commands;
}
