import { useCallback, useEffect, type RefObject } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { IconButton } from '@astryxdesign/core/IconButton';
import type { useToast } from '@astryxdesign/core/Toast';
import { X } from 'lucide-react';
import { connectConsoleWs, consoleApi } from '../api/client';
import type { AuthStatus, ConsoleWsEvent, Device, QueueItem, QueuePreset, SchedulesState, TaskCatalogEntry } from '../api/types';
import { failureScreenshotSource, type FailureScreenshotSource } from '../components/FailureScreenshotButton';
import { announceBrowser } from '../components/BrowserAlerts';
import { formatActionableError } from '../utils/labels';
import type { createConsoleLogStore } from './useConsoleLogs';
import type { createDeviceResourceStore } from './useDeviceResource';
import type { createRosterCatalogStore } from './useDeviceRosterCatalog';
import type { createTaskDefaultsStore } from './useDeviceTaskDefaults';
import { getHttpStatus, withQueueCount, type HoldMap, type LogSelection, type QueueMap, type Setter, type WorkerMap } from './consoleAppState';

const INITIAL_SNAPSHOT_TIMEOUT_MS = 300;

interface ConsoleSocketOptions {
  authChecked: boolean;
  isPaired: boolean;
  connectedRef: RefObject<boolean>;
  snapshotGeneration: RefObject<number>;
  scheduleRevision: RefObject<number>;
  presetRevision: RefObject<number>;
  currentQueues: RefObject<QueueMap>;
  liveHolds: HoldMap;
  liveWorkers: WorkerMap;
  latestDevices: RefObject<Device[]>;
  logStore: ReturnType<typeof createConsoleLogStore>;
  rosterCatalogs: ReturnType<typeof createRosterCatalogStore>;
  taskDefaults: ReturnType<typeof createTaskDefaultsStore>;
  runHistory: ReturnType<typeof createDeviceResourceStore<QueueItem[], Device>>;
  setLoadError: Setter<string>;
  setTasks: Setter<TaskCatalogEntry[]>;
  setDevices: Setter<Device[]>;
  setSelectedDeviceId: Setter<string>;
  setAuthState: Setter<AuthStatus | null>;
  setPairError: Setter<string>;
  setLoading: Setter<boolean>;
  setWsConnected: Setter<boolean>;
  bumpImportedTaskConfigsRevision: Setter<number>;
  bumpNotificationsRevision: Setter<number>;
  setFailureImage: Setter<FailureScreenshotSource | undefined>;
  setLogSelection: Setter<LogSelection | undefined>;
  replacePresets: (presets: QueuePreset[]) => void;
  replaceSchedules: (schedules: SchedulesState) => void;
  replaceQueues: (queues: QueueMap) => void;
  updateQueue: (deviceId: string, items: QueueItem[]) => void;
  navigate: (page: 'home') => void;
  notify: (message: string, error?: boolean) => void;
  toast: ReturnType<typeof useToast>;
}

export function useConsoleSocket({
  authChecked, isPaired, connectedRef, snapshotGeneration, scheduleRevision, presetRevision,
  currentQueues, liveHolds, liveWorkers, latestDevices, logStore, rosterCatalogs, taskDefaults, runHistory,
  setLoadError, setTasks, setDevices, setSelectedDeviceId, setAuthState, setPairError, setLoading,
  setWsConnected, bumpImportedTaskConfigsRevision, bumpNotificationsRevision, setFailureImage,
  setLogSelection, replacePresets, replaceSchedules, replaceQueues, updateQueue, navigate, notify, toast,
}: ConsoleSocketOptions) {
  const refreshSnapshot = useCallback(async (signal?: AbortSignal) => {
    const generation = ++snapshotGeneration.current;
    const queuesAtRequest = currentQueues.current;
    const holdsAtRequest = new Map(liveHolds.current);
    const startedRev = scheduleRevision.current;
    const startedPresetRev = presetRevision.current;
    const workersAtRequest = new Map(liveWorkers.current);
    try {
      const snap = await consoleApi.getSnapshot(signal);
      if (signal?.aborted || generation !== snapshotGeneration.current) return;
      setLoadError('');
      setTasks(snap.tasks);
      rosterCatalogs.syncDevices(snap.devices);
      taskDefaults.syncDevices(snap.devices);
      runHistory.syncDevices(snap.devices);
      const queues = { ...snap.queues };
      setDevices(snap.devices.map((device) => {
        const liveWorker = liveWorkers.current.get(device.id);
        let fresh = liveWorker && liveWorker !== workersAtRequest.get(device.id) ? { ...device, worker: liveWorker } : device;
        const hold = liveHolds.current.get(device.id);
        if (hold !== holdsAtRequest.get(device.id)) fresh = { ...fresh, manual_hold: hold };
        const queue = currentQueues.current[device.id];
        if (queue && queue !== queuesAtRequest[device.id]) {
          queues[device.id] = queue;
          fresh = withQueueCount(fresh, queue);
        }
        return fresh;
      }));
      if (presetRevision.current === startedPresetRev) replacePresets(snap.presets);
      if (scheduleRevision.current === startedRev) replaceSchedules(snap.schedules);
      replaceQueues(queues);
      setSelectedDeviceId((prev) =>
        snap.devices.some((d) => d.id === prev) ? prev : (snap.devices[0]?.id ?? ''),
      );
    } catch (err) {
      if (signal?.aborted || generation !== snapshotGeneration.current) return;
      if (getHttpStatus(err) === 401) {
        setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
        setPairError('访问会话已失效，请重新扫码配对。');
        return;
      }
      setLoadError(formatActionableError(err, '无法连接本地服务，请确认后台已启动。'));
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [replacePresets, replaceQueues, replaceSchedules, rosterCatalogs, taskDefaults, runHistory]);

  // WebSocket live connection
  useEffect(() => {
    if (!authChecked || !isPaired) return;
    const startup = new AbortController();
    let startedHttp = false;
    let disposed = false;
    const loadInitialHttp = () => {
      if (startedHttp || startup.signal.aborted) return;
      startedHttp = true;
      void refreshSnapshot(startup.signal);
    };
    const timer = window.setTimeout(loadInitialHttp, INITIAL_SNAPSHOT_TIMEOUT_MS);
    const cancelInitialHttp = () => {
      window.clearTimeout(timer);
      startup.abort();
    };

    const disconnect = connectConsoleWs({
      logBacklog: false,
      compactProgress: true,
      onStatusChange: (connected) => {
        if (disposed) return;
        if (!connected) {
          logStore.disconnect();
          loadInitialHttp();
        }
        connectedRef.current = connected;
        setWsConnected(connected);
      },
      onUnauthorized: () => {
        if (disposed) return;
        cancelInitialHttp();
        setWsConnected(false);
        setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
        setPairError('访问会话已过期，请重新配对。');
      },
      onEvent: (event: ConsoleWsEvent) => {
        if (disposed) return;
        switch (event.type) {
          case 'snapshot':
            snapshotGeneration.current++;
            cancelInitialHttp();
            logStore.reconnect(event.server_boot_id);
            setLoading(false);
            setLoadError('');
            setTasks(event.tasks);
            rosterCatalogs.syncDevices(event.devices, true);
            taskDefaults.syncDevices(event.devices, true);
            runHistory.syncDevices(event.devices, true);
            liveWorkers.current = new Map(event.devices.map((device) => [device.id, device.worker]));
            liveHolds.current = new Map(event.devices.map((device) => [device.id, device.manual_hold]));
            setDevices(event.devices);
            replacePresets(event.presets);
            replaceSchedules(event.schedules);
            replaceQueues(event.queues ?? {});
            setSelectedDeviceId((prev) =>
              event.devices.some((d) => d.id === prev) ? prev : (event.devices[0]?.id ?? ''),
            );
            break;

          case 'devices_updated':
            void refreshSnapshot();
            break;

          case 'task_defaults_updated':
            taskDefaults.invalidateAll();
            if (event.from_backup) bumpImportedTaskConfigsRevision((revision) => revision + 1);
            break;

          case 'ui_config_updated':
            window.dispatchEvent(new CustomEvent('yys-ui-config', { detail: event.ui_config }));
            break;

          case 'notifications_updated':
            bumpNotificationsRevision((revision) => revision + 1);
            break;

          case 'presets_updated':
            replacePresets(event.presets);
            break;

          case 'schedules_updated':
            replaceSchedules(event.schedules);
            break;

          case 'device_state': {
            const { type: _type, ...worker } = event;
            liveWorkers.current.set(worker.device_id, worker);
            setDevices((prev) =>
              prev.map((d) => (d.id === worker.device_id ? { ...d, worker } : d)),
            );
            break;
          }

          case 'queue_updated':
            updateQueue(event.device_id, event.items);
            break;

          case 'manual_hold_updated':
            if (event.manual_hold && liveHolds.current.get(event.device_id)?.run_id !== event.manual_hold.run_id) {
              announceBrowser('hold', `「${event.manual_hold.task_name}」需要手动处理`, `hold-${event.device_id}`);
            }
            liveHolds.current.set(event.device_id, event.manual_hold);
            setDevices((prev) =>
              prev.map((d) => (d.id === event.device_id ? { ...d, manual_hold: event.manual_hold } : d)),
            );
            break;

          case 'log_backlog':
            logStore.applyBacklog(event.device_id, event.entries, Boolean(event.replace));
            break;

          case 'log':
            logStore.append(event.device_id, event.entry);
            if (event.entry.event === 'roster.audit') notify(event.entry.message, true);
            break;

          case 'task_finished': {
            const { device_id: devId, item } = event;
            const deviceLabel = latestDevices.current.length > 1
              ? `[${latestDevices.current.find((dev) => dev.id === devId)?.name ?? devId}] ` : '';
            runHistory.refresh(devId);
            if (item.status === 'done' || item.status === 'failed') {
              announceBrowser(item.status, `${deviceLabel}「${item.task_name}」${item.status === 'done' ? '已完成' : '执行失败'}`,
                `${devId}-${item.run_id ?? item.id}`);
              const runId = item.status === 'failed' && item.error ? item.run_id || '' : '';
              setDevices((prev) =>
                prev.map((d) =>
                  d.id === devId
                    ? { ...d, last_error: item.error, last_error_run_id: runId, last_error_task: runId ? item.task_name : '' }
                    : d,
                ),
              );
            }
            if (item.status === 'done') {
              if (item.task === 'roster_catalog') rosterCatalogs.refresh(devId);
              notify(`${deviceLabel}「${item.task_name}」已完成`);
            } else if (item.status === 'failed') {
              const reason = item.error ? formatActionableError(item.error) : '';
              const shot = failureScreenshotSource(devId, item.run_id, item.report_path);
              const dismiss = toast({
                body: `「${item.task_name}」执行失败${reason ? `：${reason}` : ''}`,
                type: 'error',
                renderContent: ({ dismiss: closeToast }) => (
                  <div className="yys-failure-toast">
                    <div className="yys-failure-toast-head">
                      <strong>{deviceLabel}「{item.task_name}」执行失败</strong>
                      <IconButton label="关闭" tooltip="关闭提示" variant="ghost" size="sm" icon={<X size={14} />} onClick={closeToast} />
                    </div>
                    {reason && <p>{reason}</p>}
                    <div className="yys-panel-actions">
                      {shot && (
                        <Button
                          label="看现场图"
                          size="sm"
                          variant="secondary"
                          onClick={() => {
                            dismiss();
                            setFailureImage(shot);
                          }}
                        />
                      )}
                      <Button
                        label="看日志"
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          dismiss();
                          setSelectedDeviceId(devId);
                          setLogSelection({
                            deviceId: devId,
                            focus: { task: item.task_name, problemsOnly: true, runId: item.run_id },
                          });
                          navigate('home');
                        }}
                      />
                    </div>
                  </div>
                ),
              });
            }
            break;
          }

          case 'schedule_fired':
            notify(`${latestDevices.current.length > 1 ? `[${latestDevices.current.find((d) => d.id === event.device_id)?.name ?? event.device_id}] ` : ''}定时已触发：${event.name}`);
            void refreshSnapshot();
            break;

          case 'schedule_missed':
            notify(`${latestDevices.current.length > 1 ? `[${latestDevices.current.find((d) => d.id === event.device_id)?.name ?? event.device_id}] ` : ''}定时未能执行：${event.name}`, true);
            void consoleApi.listSchedules().then(replaceSchedules).catch(() => undefined);
            break;

          case 'cleanup_finished':
            if (event.result.freed_bytes > 0) {
              notify(`已自动清理旧缓存，释放 ${(event.result.freed_bytes / 1024 ** 2).toFixed(0)} MB`);
            }
            break;

          default:
            break;
        }
      },
    });

    logStore.bind(disconnect.subscribeLogs);
    return () => {
      logStore.bind();
      disposed = true;
      cancelInitialHttp();
      disconnect();
    };
  }, [
    authChecked,
    isPaired,
    navigate,
    notify,
    refreshSnapshot,
    replacePresets,
    replaceQueues,
    replaceSchedules,
    logStore,
    rosterCatalogs,
    runHistory,
    taskDefaults,
    toast,
    updateQueue,
  ]);

  return refreshSnapshot;
}
