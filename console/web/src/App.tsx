import { Suspense, lazy, useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { AppShell } from '@astryxdesign/core/AppShell';
import { Button } from '@astryxdesign/core/Button';
import { IconButton } from '@astryxdesign/core/IconButton';
import { InternationalizationProvider } from '@astryxdesign/core/i18n';
import { LayerProvider } from '@astryxdesign/core/Layer';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { Selector } from '@astryxdesign/core/Selector';
import type { SelectorOptionType } from '@astryxdesign/core/Selector';
import { SideNav, SideNavCollapseButton, SideNavItem } from '@astryxdesign/core/SideNav';
import { Text } from '@astryxdesign/core/Text';
import { useToast } from '@astryxdesign/core/Toast';
import { Theme, type ThemeMode } from '@astryxdesign/core/theme';
import { Tooltip } from '@astryxdesign/core/Tooltip';
import { TopNav } from '@astryxdesign/core/TopNav';
import { CalendarClock, History, Layers, LayoutGrid, Moon, PlayCircle, Settings, Sun, X } from 'lucide-react';
import { defaultThemeSlug, themes } from '../astryx-themes.js';
import { connectConsoleWs, consoleApi } from './api/client';
import type {
  AuthStatus,
  ConsoleWsEvent,
  Device,
  DeviceInput,
  QueueEdit,
  QueueItem,
  QueuePreset,
  SavePresetRequest,
  SafetyWarning,
  ScheduleRule,
  SchedulesState,
  TaskCatalogEntry,
  WorkerSnapshot,
} from './api/types';
import {
  FailureScreenshotDialog,
  failureScreenshotSource,
  type FailureScreenshotSource,
} from './components/FailureScreenshotButton';
import type { LogFocus } from './components/LogPanel';
import { InlineError, LoadingState } from './components/Panel';
import { ResponsiveConfirm } from './components/ResponsiveConfirm';
import { RunControls } from './components/RunControls';
import { useBreakpoint } from './hooks/useBreakpoint';
import { useConsoleLogs } from './hooks/useConsoleLogs';
import { createDeviceResourceStore } from './hooks/useDeviceResource';
import { ZH_CN_MESSAGES } from './i18n/zhCn';
import { RosterCatalogContext, createRosterCatalogStore } from './hooks/useDeviceRosterCatalog';
import { TaskDefaultsContext, createTaskDefaultsStore } from './hooks/useDeviceTaskDefaults';
import { deviceStateMeta, formatActionableError } from './utils/labels';
import { formatScheduleRuleName, presetItemsFromQueue, type PlanQueueSource } from './utils/queuePlans';
import { readThemePreference, writeThemePreference } from './utils/theme';
import { FleetOverview } from './views/FleetOverview';
import { HomeView } from './views/HomeView';
import type { ScheduleIntent } from './views/SchedulesView';

const LazySchedulesView = lazy(() => import('./views/SchedulesView'));
const LazyTaskPlansView = lazy(() => import('./views/TaskPlansView'));
const LazyRunHistoryView = lazy(() => import('./views/RunHistoryView'));
const LazySettingsView = lazy(() => import('./views/SettingsView'));
const LazyPairingGate = lazy(() => import('./components/PairingGate'));

type PageKey = 'home' | 'plans' | 'schedules' | 'history' | 'settings';

const MANAGE_DEVICES_OPTION = '__manage_devices__';
const FLEET_OVERVIEW_OPTION = '__fleet_overview__';

const NAV_ITEMS: Array<{ key: PageKey; label: string; icon: ReactNode }> = [
  { key: 'home', label: '挂机', icon: <PlayCircle size={18} /> },
  { key: 'plans', label: '任务方案', icon: <Layers size={18} /> },
  { key: 'schedules', label: '定时', icon: <CalendarClock size={18} /> },
  { key: 'history', label: '执行记录', icon: <History size={18} /> },
  { key: 'settings', label: '设置', icon: <Settings size={18} /> },
];

const INITIAL_SNAPSHOT_TIMEOUT_MS = 300;

const EMPTY_SCHEDULES: SchedulesState = {
  rules: [],
  missed: [],
};

function getHttpStatus(err: unknown): number | null {
  if (err && typeof err === 'object' && 'status' in err) {
    const status = (err as { status?: unknown }).status;
    return typeof status === 'number' ? status : null;
  }
  return null;
}

function withQueueCount(device: Device, items: QueueItem[]): Device {
  return {
    ...device,
    queue_length: items.length,
    pending_count: items.reduce((count, item) => count + Number(item.status === 'pending'), 0),
  };
}

interface ConsoleShellProps {
  themeMode: ThemeMode;
  onToggleTheme: () => void;
}

export function ConsoleShell({ themeMode, onToggleTheme }: ConsoleShellProps) {
  const toast = useToast();
  const { isPhone } = useBreakpoint();
  const [page, setPage] = useState<PageKey>('home');
  const [sideNavCollapsed, setSideNavCollapsed] = useState(false);

  const [authState, setAuthState] = useState<AuthStatus | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [pairError, setPairError] = useState('');
  const [pairBusy, setPairBusy] = useState(false);
  const authBootstrap = useRef<Promise<AuthStatus> | null>(null);

  const [wsConnected, setWsConnected] = useState(false);
  const connectedRef = useRef(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const [tasks, setTasks] = useState<TaskCatalogEntry[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [presets, setPresets] = useState<QueuePreset[]>([]);
  const [schedules, setSchedules] = useState<SchedulesState>(EMPTY_SCHEDULES);
  const [notificationsRevision, bumpNotificationsRevision] = useState(0);
  const [importedTaskConfigsRevision, bumpImportedTaskConfigsRevision] = useState(0);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [fleetSelected, setFleetSelected] = useState(false);
  const [queuesByDevice, setQueuesByDevice] = useState<Record<string, QueueItem[]>>({});

  const [rosterCatalogs] = useState(createRosterCatalogStore);
  const [taskDefaults] = useState(createTaskDefaultsStore);
  const [runHistory] = useState(() => createDeviceResourceStore(
    async (deviceId, signal) => (await consoleApi.getDeviceHistory(deviceId, signal)).items,
    (device: Device) => device.identity || device.serial,
  ));

  const latestDevices = useRef(devices);
  latestDevices.current = devices;
  const liveWorkers = useRef(new Map<string, WorkerSnapshot>());
  const currentQueues = useRef(queuesByDevice);
  const presetRevision = useRef(0);
  const scheduleRevision = useRef(0);

  const [scheduleIntent, setScheduleIntent] = useState<ScheduleIntent>();
  const [planQueueSource, setPlanQueueSource] = useState<PlanQueueSource>();
  const scheduleIntentNonce = useRef(0);
  const [logSelection, setLogSelection] = useState<{ deviceId: string; focus?: LogFocus; allRuns?: boolean }>();
  const [failureImage, setFailureImage] = useState<FailureScreenshotSource>();
  const [screenshotVersions, setScreenshotVersions] = useState<Record<string, string>>({});
  const [screenshotErrors, setScreenshotErrors] = useState<Record<string, string>>({});
  const capturesInFlight = useRef(new Set<string>());
  const [capturingDevices, setCapturingDevices] = useState(() => new Set<string>());
  const [busyDevices, setBusyDevices] = useState(() => new Map<string, number>());

  const [approvalDialog, setApprovalDialog] = useState<{
    deviceId: string;
    failedRunId?: string;
    warnings: SafetyWarning[];
    submitting: boolean;
  } | null>(null);

  const notify = useCallback(
    (msg: string, isError = false) => {
      toast({
        body: msg,
        type: isError ? 'error' : 'info',
        autoHideDuration: isError ? 5000 : 2800,
      });
    },
    [toast],
  );

  const replaceQueues = useCallback((queues: Record<string, QueueItem[]>) => {
    currentQueues.current = queues;
    setQueuesByDevice(queues);
  }, []);

  const updateQueue = useCallback((deviceId: string, items: QueueItem[]) => {
    replaceQueues({ ...currentQueues.current, [deviceId]: items });
    setDevices((prev) => prev.map((d) => (d.id === deviceId ? withQueueCount(d, items) : d)));
  }, [replaceQueues]);

  const replaceSchedules = useCallback((next: SchedulesState) => {
    scheduleRevision.current += 1;
    setSchedules(next);
  }, []);

  const replacePresets = useCallback((next: QueuePreset[]) => {
    presetRevision.current += 1;
    setPresets(next);
  }, []);

  const applyScheduleCreated = useCallback((saved: ScheduleRule) => {
    scheduleRevision.current += 1;
    setSchedules((cur) =>
      cur.rules.some((r) => r.id === saved.id) ? cur : { ...cur, rules: [...cur.rules, saved] },
    );
  }, []);

  const applyScheduleEnabled = useCallback((saved: ScheduleRule) => {
    scheduleRevision.current += 1;
    setSchedules((cur) => ({
      ...cur,
      rules: cur.rules.map((r) =>
        r.id === saved.id ? { ...r, enabled: saved.enabled, next_run_at: saved.next_run_at, retry: saved.retry } : r,
      ),
    }));
  }, []);

  useEffect(() => {
    const expireSession = () => {
      setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
      setPairError('访问会话已失效，请重新配对。');
    };
    window.addEventListener('console-session-expired', expireSession);
    return () => window.removeEventListener('console-session-expired', expireSession);
  }, []);

  const navigate = useCallback((next: PageKey) => {
    setScheduleIntent(undefined);
    setPlanQueueSource(undefined);
    setFleetSelected(false);
    setPage(next);
  }, []);

  // Auth & ?pair= bootstrap
  useEffect(() => {
    let active = true;
    authBootstrap.current ??= (async (): Promise<AuthStatus> => {
      const params = new URLSearchParams(window.location.search);
      const pairToken = params.get('pair');
      if (pairToken !== null) {
        params.delete('pair');
        const rest = params.toString();
        window.history.replaceState(
          null,
          '',
          `${window.location.pathname}${rest ? `?${rest}` : ''}${window.location.hash}`,
        );
      }
      if (pairToken?.trim()) {
        return await consoleApi.pair(pairToken.trim());
      }
      return await consoleApi.getAuthStatus();
    })();
    void authBootstrap.current
      .then((status) => {
        if (active) {
          setAuthState(status);
          setAuthChecked(true);
        }
      })
      .catch((err) => {
        if (!active) return;
        setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
        setPairError(formatActionableError(err, '无法确认访问权限，请重新配对。'));
        setAuthChecked(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const isRemote = Boolean(authState?.remote);
  const isPaired = authState ? authState.paired : false;
  const canAdmin = authState ? authState.can_admin : true;

  useEffect(() => {
    if (isPaired) return;
    setFailureImage(undefined);
    rosterCatalogs.syncDevices([]);
    taskDefaults.syncDevices([]);
    runHistory.syncDevices([]);
  }, [isPaired, rosterCatalogs, taskDefaults, runHistory]);

  const selectedDevice = devices.find((d) => d.id === selectedDeviceId) ?? devices[0] ?? null;
  const hasFleet = page === 'home' && devices.length > 1;
  const fleetVisible = hasFleet && fleetSelected;
  useEffect(() => {
    if (devices.length < 2) setFleetSelected(false);
  }, [devices.length]);
  const logDeviceId = selectedDevice?.id ?? '';
  useEffect(() => {
    setLogSelection((selection) => selection?.deviceId === logDeviceId ? selection : undefined);
  }, [logDeviceId]);
  const activeLogSelection = logSelection?.deviceId === logDeviceId ? logSelection : undefined;
  const logRunId = activeLogSelection?.allRuns ? '' : (activeLogSelection?.focus?.runId ?? '');
  const {
    logsByDevice,
    history: logHistory,
    append: appendLog,
    applyBacklog,
    reset: resetLogs,
  } = useConsoleLogs(
    logDeviceId,
    authChecked && isPaired && page === 'home' && !fleetVisible,
    logRunId,
    activeLogSelection?.focus?.task,
  );

  const refreshSnapshot = useCallback(async (signal?: AbortSignal) => {
    const startedRev = scheduleRevision.current;
    const startedPresetRev = presetRevision.current;
    const workersAtRequest = new Map(liveWorkers.current);
    try {
      const snap = await consoleApi.getSnapshot(signal);
      if (signal?.aborted) return;
      setLoadError('');
      setTasks(snap.tasks);
      rosterCatalogs.syncDevices(snap.devices);
      taskDefaults.syncDevices(snap.devices);
      runHistory.syncDevices(snap.devices);
      setDevices(snap.devices.map((device) => {
        const liveWorker = liveWorkers.current.get(device.id);
        return liveWorker && liveWorker !== workersAtRequest.get(device.id) ? { ...device, worker: liveWorker } : device;
      }));
      if (presetRevision.current === startedPresetRev) replacePresets(snap.presets);
      if (scheduleRevision.current === startedRev) replaceSchedules(snap.schedules);
      replaceQueues(snap.queues ?? {});
      setSelectedDeviceId((prev) =>
        snap.devices.some((d) => d.id === prev) ? prev : (snap.devices[0]?.id ?? ''),
      );
    } catch (err) {
      if (signal?.aborted) return;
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
          if (connectedRef.current) resetLogs();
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
            cancelInitialHttp();
            resetLogs();
            setLoading(false);
            setLoadError('');
            setTasks(event.tasks);
            rosterCatalogs.syncDevices(event.devices, true);
            taskDefaults.syncDevices(event.devices, true);
            runHistory.syncDevices(event.devices, true);
            liveWorkers.current = new Map(event.devices.map((device) => [device.id, device.worker]));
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
            setDevices((prev) =>
              prev.map((d) => (d.id === event.device_id ? { ...d, manual_hold: event.manual_hold } : d)),
            );
            break;

          case 'log_backlog':
            applyBacklog(event.device_id, event.entries, Boolean(event.replace));
            break;

          case 'log':
            appendLog(event.device_id, event.entry);
            break;

          case 'task_finished': {
            const { device_id: devId, item } = event;
            runHistory.refresh(devId);
            if (item.status === 'done' || item.status === 'failed') {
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
              notify(`「${item.task_name}」已完成`);
            } else if (item.status === 'failed') {
              const reason = item.error ? formatActionableError(item.error) : '';
              const shot = failureScreenshotSource(devId, item.run_id, item.report_path);
              const dismiss = toast({
                body: `「${item.task_name}」执行失败${reason ? `：${reason}` : ''}`,
                type: 'error',
                renderContent: ({ dismiss: closeToast }) => (
                  <div className="yys-failure-toast">
                    <div className="yys-failure-toast-head">
                      <strong>「{item.task_name}」执行失败</strong>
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
            notify(`定时已触发：${event.name}`);
            void refreshSnapshot();
            break;

          case 'schedule_missed':
            notify(`定时未能执行：${event.name}`, true);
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

    return () => {
      disposed = true;
      cancelInitialHttp();
      disconnect();
    };
  }, [
    appendLog,
    applyBacklog,
    authChecked,
    isPaired,
    navigate,
    notify,
    refreshSnapshot,
    replacePresets,
    replaceQueues,
    replaceSchedules,
    resetLogs,
    rosterCatalogs,
    runHistory,
    taskDefaults,
    toast,
    updateQueue,
  ]);

  const withBusyDevice = async <T,>(deviceId: string, fn: () => Promise<T>) => {
    const adjust = (delta: number) =>
      setBusyDevices((prev) => {
        const next = new Map(prev);
        const count = (next.get(deviceId) ?? 0) + delta;
        if (count > 0) next.set(deviceId, count);
        else next.delete(deviceId);
        return next;
      });
    adjust(1);
    try {
      return await fn();
    } finally {
      adjust(-1);
    }
  };

  const sendDeviceControl = async (
    deviceId: string,
    action: 'start' | 'pause' | 'resume' | 'stop' | 'skip',
    manualRunId?: string,
  ) => {
    const workerAtRequest = liveWorkers.current.get(deviceId);
    const reply = manualRunId
      ? await consoleApi.controlDevice(deviceId, action, manualRunId)
      : await consoleApi.controlDevice(deviceId, action);
    // A device can finish stopping before its HTTP response reaches the browser.
    if (reply && 'state' in reply && reply.device_id === deviceId && liveWorkers.current.get(deviceId) === workerAtRequest) {
      setDevices((prev) => prev.map((d) => (d.id === deviceId ? { ...d, worker: reply } : d)));
    }
    if (!connectedRef.current) await refreshSnapshot();
  };

  const handleDeviceControl = async (
    deviceId: string,
    action: 'start' | 'pause' | 'resume' | 'stop' | 'skip',
    manualRunId?: string,
  ) => {
    try {
      await withBusyDevice(deviceId, () => sendDeviceControl(deviceId, action, manualRunId));
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleGlobalControl = async (action: 'start' | 'stop') => {
    try {
      await consoleApi.controlGlobal(action);
      await refreshSnapshot();
      notify(action === 'start' ? '已启动全部设备' : '已停止全部设备');
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const maybeAutoStart = async (deviceId: string, label: string, autoStart: boolean) => {
    const dev = latestDevices.current.find((d) => d.id === deviceId);
    const state = dev?.worker?.state ?? 'idle';
    const canStartNow = autoStart && dev?.enabled && !dev.manual_hold && (state === 'idle' || state === 'error');
    if (canStartNow) {
      try {
        await sendDeviceControl(deviceId, 'start');
        notify(`已开始「${label}」`);
        return;
      } catch (err) {
        notify(`「${label}」已入队，但启动失败：${formatActionableError(err)}`, true);
        return;
      }
    }
    notify(`「${label}」已加入队列`);
  };

  const handleQuickRun = async (
    deviceId: string,
    taskKey: string,
    times: number | null = null,
    options?: Record<string, unknown>,
    autoStart = true,
  ): Promise<boolean> => {
    const taskName = tasks.find((t) => t.key === taskKey)?.name ?? taskKey;
    try {
      await withBusyDevice(deviceId, async () => {
        await consoleApi.enqueue(deviceId, { task: taskKey, times, options });
        if (!connectedRef.current) {
          const { items } = await consoleApi.getQueue(deviceId);
          updateQueue(deviceId, items);
        }
        await maybeAutoStart(deviceId, taskName, autoStart);
      });
      return true;
    } catch (err) {
      notify(formatActionableError(err, `启动「${taskName}」失败`), true);
      return false;
    }
  };

  const handleApplyPresetAndRun = async (deviceId: string, presetId: string, autoStart = true): Promise<boolean> => {
    const name = presets.find((p) => p.id === presetId)?.name ?? '方案';
    try {
      await withBusyDevice(deviceId, async () => {
        await consoleApi.applyPreset(deviceId, presetId);
        if (!connectedRef.current) {
          const { items } = await consoleApi.getQueue(deviceId);
          updateQueue(deviceId, items);
        }
        await maybeAutoStart(deviceId, name, autoStart);
      });
      return true;
    } catch (err) {
      notify(formatActionableError(err, `运行「${name}」失败`), true);
      return false;
    }
  };

  const handleSavePreset = async (payload: SavePresetRequest): Promise<QueuePreset> => {
    const revision = presetRevision.current;
    const saved = await consoleApi.savePreset(payload);
    if (revision === presetRevision.current) {
      presetRevision.current += 1;
      setPresets((current) => current.some((preset) => preset.id === saved.id)
        ? current.map((preset) => preset.id === saved.id ? saved : preset)
        : [...current, saved]);
      setSchedules((current) => {
        let changed = false;
        const rules = current.rules.map((rule) => {
          if (rule.target_type !== 'preset' || rule.target_key !== saved.id) return rule;
          const nextName = formatScheduleRuleName(rule, saved.name);
          if (nextName === rule.name) return rule;
          changed = true;
          return { ...rule, name: nextName };
        });
        return changed ? { ...current, rules } : current;
      });
    } else {
      void refreshSnapshot();
    }
    notify(`已保存「${saved.name}」`);
    return saved;
  };

  const handleDeletePreset = async (presetId: string) => {
    const revision = presetRevision.current;
    await consoleApi.deletePreset(presetId);
    if (revision === presetRevision.current) {
      presetRevision.current += 1;
      setPresets((current) => current.filter((preset) => preset.id !== presetId));
    } else {
      void refreshSnapshot();
    }
    notify('方案已删除');
  };

  const handleReorderQueue = async (deviceId: string, orderedIds: string[]) => {
    try {
      await withBusyDevice(deviceId, async () => {
        const { items } = await consoleApi.reorderQueue(deviceId, orderedIds);
        updateQueue(deviceId, items);
      });
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleRemoveQueueItem = async (deviceId: string, itemId: string) => {
    try {
      await withBusyDevice(deviceId, async () => {
        const { items } = await consoleApi.removeQueueItem(deviceId, itemId);
        updateQueue(deviceId, items);
      });
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleRetryQueueItem = async (deviceId: string, itemId: string, expectedRunId?: string) => {
    const item = currentQueues.current[deviceId]?.find((entry) => entry.id === itemId);
    if (expectedRunId && (item?.run_id !== expectedRunId || item.status !== 'failed')) {
      notify('失败记录已更新，请重新选择要重试的任务。', true);
      return;
    }
    try {
      await withBusyDevice(deviceId, async () => {
        const { items } = await consoleApi.retryQueueItem(deviceId, itemId);
        updateQueue(deviceId, items);
        await maybeAutoStart(deviceId, item?.task_name ?? '任务', true);
      });
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleSetQueueLoop = async (deviceId: string, enabled: boolean) => {
    try {
      const saved = await consoleApi.setQueueLoop(deviceId, enabled);
      setDevices((prev) => prev.map((d) => (d.id === deviceId ? { ...d, queue_loop: saved.queue_loop } : d)));
      notify(enabled ? '已开启队列循环，完成的任务会回到队尾' : '已关闭队列循环，剩下的任务各跑一次');
    } catch (err) {
      notify(getHttpStatus(err) === 405
        ? '后台还是旧版本，不支持队列循环。请重启控制台（yys console）后再开启。'
        : formatActionableError(err, '切换队列循环失败'), true);
    }
  };

  const handleUpdateQueueItem = async (deviceId: string, itemId: string, patch: QueueEdit) => {
    await withBusyDevice(deviceId, async () => {
      const { items } = await consoleApi.updateQueueItem(deviceId, itemId, patch);
      updateQueue(deviceId, items);
    });
    notify('任务已更新');
  };

  const handleClearQueue = async (deviceId: string, onlyFinished: boolean) => {
    try {
      await withBusyDevice(deviceId, async () => {
        const { items } = await consoleApi.clearQueue(deviceId, onlyFinished);
        updateQueue(deviceId, items);
      });
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleScreenAction = useCallback(async (deviceId: string, input?: DeviceInput) => {
    const inflight = capturesInFlight.current;
    if (inflight.has(deviceId)) {
      if (input) throw new Error('画面正忙');
      return;
    }
    inflight.add(deviceId);
    setCapturingDevices(new Set(inflight));
    let error = '';
    try {
      const res = input
        ? await consoleApi.sendDeviceInput(deviceId, input)
        : await consoleApi.captureScreenshot(deviceId, true);
      if (res.captured) {
        setScreenshotVersions((prev) => ({ ...prev, [deviceId]: res.captured_at }));
        setDevices((prev) =>
          prev.map((d) =>
            d.id === deviceId
              ? { ...d, worker: { ...d.worker, has_screenshot: true, last_screenshot_at: res.captured_at } }
              : d,
          ),
        );
      } else {
        error = formatActionableError(res.reason || res.message, '暂时无法获取画面');
        if (input) error = `操作已发送，${error}`;
      }
    } catch (err) {
      if (input) throw err;
      error = formatActionableError(err, '刷新画面失败');
    } finally {
      setScreenshotErrors((prev) => ({ ...prev, [deviceId]: error }));
      inflight.delete(deviceId);
      setCapturingDevices(new Set(inflight));
    }
  }, []);

  const handleApproveConfig = async (deviceId: string, failedRunId?: string) => {
    try {
      const res = await consoleApi.saveConfig({ device_id: deviceId, patch: {}, confirmed: false });
      if (res.requires_confirmation && res.warnings.length > 0) {
        setApprovalDialog({ deviceId, failedRunId, warnings: res.warnings, submitting: false });
      } else {
        notify('安全配置已确认');
        await refreshSnapshot();
      }
    } catch (err) {
      notify(formatActionableError(err, '读取安全确认项失败'), true);
    }
  };

  const handleConfirmApproval = async () => {
    if (!approvalDialog || approvalDialog.submitting) return;
    const { deviceId, failedRunId } = approvalDialog;
    setApprovalDialog({ ...approvalDialog, submitting: true });
    try {
      await consoleApi.saveConfig({ device_id: deviceId, patch: {}, confirmed: true });
      setApprovalDialog(null);
      taskDefaults.invalidateAll();
      const failedItem = failedRunId && currentQueues.current[deviceId]?.find(
        (item) => item.status === 'failed' && item.run_id === failedRunId,
      );
      if (failedItem && failedRunId) {
        await handleRetryQueueItem(deviceId, failedItem.id, failedRunId);
      } else {
        notify('安全配置已确认，现在可以直接运行');
      }
    } catch (err) {
      notify(formatActionableError(err, '确认配置失败'), true);
      setApprovalDialog((cur) => (cur ? { ...cur, submitting: false } : null));
    }
  };

  const handleSubmitPairToken = useCallback(async (token: string) => {
    setPairBusy(true);
    setPairError('');
    try {
      await consoleApi.pair(token);
      const st = await consoleApi.getAuthStatus();
      setAuthState(st);
      setLoading(true);
    } catch (err) {
      setPairError(formatActionableError(err, '配对口令无效，请重新扫码获取。'));
    } finally {
      setPairBusy(false);
    }
  }, []);

  const handleRetryAuth = useCallback(async () => {
    setPairBusy(true);
    try {
      const st = await consoleApi.getAuthStatus();
      setAuthState(st);
      if (st.paired) {
        setPairError('');
        setLoading(true);
      }
    } catch {
      setPairError('暂时连不上电脑端，请检查网络。');
    } finally {
      setPairBusy(false);
    }
  }, []);

  if (!authChecked) {
    return (
      <LoadingState>正在连接…</LoadingState>
    );
  }

  if (!isPaired) {
    return (
      <Suspense fallback={<LoadingState>正在加载配对界面…</LoadingState>}>
        <LazyPairingGate
          lanEnabled={authState ? authState.lan : true}
          error={pairError}
          busy={pairBusy}
          onSubmitToken={handleSubmitPairToken}
          onRetryStatus={handleRetryAuth}
        />
      </Suspense>
    );
  }

  const openLogs = (focus?: LogFocus) => {
    setLogSelection({ deviceId: logDeviceId, focus, allRuns: false });
    navigate('home');
  };

  const openScheduleIntent = (intent: ScheduleIntent) => {
    setPlanQueueSource(undefined);
    setScheduleIntent(intent);
    setPage('schedules');
  };

  const openPlanFromQueue = (device: Device) => {
    const items = presetItemsFromQueue(currentQueues.current[device.id] ?? [], tasks);
    if (!items.length) {
      notify('当前队列没有可保存的任务', true);
      return;
    }
    setScheduleIntent(undefined);
    setPlanQueueSource({ deviceName: device.name, items });
    setPage('plans');
  };

  const logs = logHistory?.archive ?? logsByDevice[logDeviceId] ?? [];
  const selectedQueue = selectedDevice ? (queuesByDevice[selectedDevice.id] ?? []) : [];
  const collapseLabel = sideNavCollapsed ? '展开侧栏' : '收起侧栏';
  // The brand doubles as the console status: connection first, then the selected device.
  const brandStatus: { tone: string; label: string } = !wsConnected
    ? { tone: 'offline', label: '连接中断，正在重连…' }
    : fleetVisible
      ? { tone: 'idle', label: `已连接 · ${devices.length} 台模拟器` }
      : selectedDevice
        ? { tone: deviceStateMeta(selectedDevice).tone, label: `${selectedDevice.name} · ${deviceStateMeta(selectedDevice).label}` }
        : { tone: 'idle', label: '已连接，尚未添加模拟器' };
  const deviceOptions: SelectorOptionType[] = [
    ...(hasFleet ? [{ value: FLEET_OVERVIEW_OPTION, label: '全部设备总览', icon: <LayoutGrid size={14} aria-hidden="true" /> }] : []),
    {
      type: 'section',
      title: '模拟器',
      options: devices.map((d) => ({
        value: d.id,
        label: d.name,
        description: deviceStateMeta(d).label,
        icon: <span className={`yys-status-dot tone-${deviceStateMeta(d).tone}`} aria-hidden="true" />,
      })),
    },
    ...(canAdmin
      ? [
        { type: 'divider' } as const,
        { value: MANAGE_DEVICES_OPTION, label: '管理模拟器…', icon: <Settings size={14} aria-hidden="true" /> },
      ]
      : []),
  ];
  const openDevice = (deviceId: string) => {
    setFleetSelected(false);
    setSelectedDeviceId(deviceId);
  };

  const sideNav = (
    <SideNav
      id="primary-navigation"
      aria-label="主导航"
      className="yys-side-nav"
      style={sideNavCollapsed ? undefined : { width: 208 }}
      collapsible={{ isCollapsed: sideNavCollapsed, onCollapsedChange: setSideNavCollapsed, hasButton: false }}
      footer={
        <div className="yys-side-nav-footer">
          <SideNavCollapseButton
            label={collapseLabel}
            aria-controls="primary-navigation"
            aria-expanded={!sideNavCollapsed}
          />
        </div>
      }
    >
      {NAV_ITEMS.map((item) => (
        <SideNavItem
          key={item.key}
          label={item.label}
          icon={item.icon}
          isSelected={page === item.key}
          aria-current={page === item.key ? 'page' : undefined}
          onClick={() => navigate(item.key)}
        />
      ))}
    </SideNav>
  );

  const topNav = (
    <TopNav
      label="设备与运行"
      heading={
        <Tooltip content={brandStatus.label}>
          <span
            className="yys-brand"
            data-tone={brandStatus.tone}
            role="status"
            aria-label={`控制台状态：${brandStatus.label}`}
            tabIndex={0}
          >
            <span className="yys-brand-name">MaaPlus</span>
          </span>
        </Tooltip>
      }
      endContent={
        <div className="yys-topbar-end">
          {selectedDevice && (
            <div className="yys-device-switcher">
              <Selector
                label="切换模拟器"
                isLabelHidden
                size="sm"
                variant="secondary"
                width={isPhone ? (devices.length > 1 ? '28vw' : 'min(35vw, 8.75rem)') : '13.75rem'}
                placement="below"
                value={fleetVisible ? FLEET_OVERVIEW_OPTION : selectedDevice.id}
                options={deviceOptions}
                renderValue={isPhone ? (option) => (
                  <Text type="inherit" maxLines={1}>{option.value === FLEET_OVERVIEW_OPTION ? '总览' : option.label}</Text>
                ) : undefined}
                onChange={(value) => {
                  if (value === MANAGE_DEVICES_OPTION) navigate('settings');
                  else if (value === FLEET_OVERVIEW_OPTION) setFleetSelected(true);
                  else openDevice(value);
                }}
              />
              {devices.length > 1 && (
                <MoreMenu
                  label="全部设备"
                  size="sm"
                  variant="ghost"
                  items={[
                    { label: '全部开始', onClick: () => void handleGlobalControl('start') },
                    { label: '全部停止', variant: 'destructive', onClick: () => void handleGlobalControl('stop') },
                  ]}
                />
              )}
            </div>
          )}

          {selectedDevice && !fleetVisible && (
            <RunControls
              device={selectedDevice}
              queue={selectedQueue}
              busy={busyDevices.has(selectedDevice.id)}
              isPhone={isPhone}
              onStart={() => void handleDeviceControl(selectedDevice.id, 'start')}
              onContinueManual={(runId) => void handleDeviceControl(selectedDevice.id, 'start', runId)}
              onPause={() => void handleDeviceControl(selectedDevice.id, 'pause')}
              onResume={() => void handleDeviceControl(selectedDevice.id, 'resume')}
              onStop={() => void handleDeviceControl(selectedDevice.id, 'stop')}
              onSkip={() => void handleDeviceControl(selectedDevice.id, 'skip')}
            />
          )}

          <IconButton
            label={themeMode === 'dark' ? '切换浅色外观' : '切换深色外观'}
            tooltip={themeMode === 'dark' ? '浅色外观' : '深色外观'}
            icon={themeMode === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
            size="sm"
            variant="ghost"
            onClick={onToggleTheme}
          />
        </div>
      }
    />
  );

  return (
    <TaskDefaultsContext.Provider value={taskDefaults}>
      <RosterCatalogContext.Provider value={rosterCatalogs}>
        <AppShell
          className="yys-app"
          variant="elevated"
          sideNav={sideNav}
          topNav={topNav}
          contentPadding={0}
        >
          <div className={`yys-main${page === 'home' && !fleetVisible ? ' is-workspace' : page === 'plans' ? ' is-plans-workspace' : ''}`}>
            {loadError && (
              <InlineError
                className="yys-snapshot-error"
                title="连接后台服务失败"
                description={loadError}
                endContent={
                  <Button label="重试" size="sm" variant="secondary" onClick={() => void refreshSnapshot()} />
                }
              />
            )}

            {loading && devices.length === 0 ? (
              <LoadingState>正在加载…</LoadingState>
            ) : fleetVisible ? (
              <FleetOverview devices={devices} busyDevices={busyDevices}
                onSelectDevice={openDevice} onControl={handleDeviceControl} />
            ) : page === 'home' ? (
              <HomeView
                devices={devices}
                selectedDevice={selectedDevice}
                tasks={tasks}
                presets={presets}
                schedules={schedules}
                queuesByDevice={queuesByDevice}
                screenshotVersions={screenshotVersions}
                screenshotErrors={screenshotErrors}
                capturingId={selectedDevice && capturingDevices.has(selectedDevice.id) ? selectedDevice.id : null}
                busyDeviceId={selectedDevice && busyDevices.has(selectedDevice.id) ? selectedDevice.id : null}
                isPhone={isPhone}
                canAdmin={canAdmin}
                logs={logs}
                logHistory={logHistory}
                logFocus={activeLogSelection?.focus}
                logRunId={logRunId}
                onShowAllLogRuns={() =>
                  setLogSelection((cur) => (cur ? { ...cur, allRuns: true } : undefined))
                }
                onDeviceConnected={async (devId) => {
                  await refreshSnapshot();
                  if (devId) setSelectedDeviceId(devId);
                }}
                onQuickRun={handleQuickRun}
                onApplyPresetAndRun={handleApplyPresetAndRun}
                onSaveQueueAsPlan={openPlanFromQueue}
                onReorderQueue={handleReorderQueue}
                onRemoveQueueItem={handleRemoveQueueItem}
                onRetryQueueItem={handleRetryQueueItem}
                onClearQueue={handleClearQueue}
                onUpdateQueueItem={handleUpdateQueueItem}
                onSetQueueLoop={handleSetQueueLoop}
                onScreenAction={handleScreenAction}
                onOpenLogs={openLogs}
                onOpenFailureImage={setFailureImage}
                onApproveConfig={(devId, runId) => void handleApproveConfig(devId, runId)}
                onOpenDeviceSettings={() => navigate('settings')}
                onEditSchedule={(ruleId) => openScheduleIntent({ type: 'edit', ruleId, nonce: ++scheduleIntentNonce.current })}
                onOpenSchedules={() => navigate('schedules')}
                onNotify={notify}
              />
            ) : page === 'plans' ? (
              <Suspense fallback={<LoadingState>正在加载任务方案…</LoadingState>}>
                <LazyTaskPlansView
                  device={selectedDevice}
                  queue={selectedQueue}
                  tasks={tasks}
                  presets={presets}
                  rules={schedules.rules}
                  queueSource={planQueueSource}
                  isPhone={isPhone}
                  deviceBusy={Boolean(selectedDevice && busyDevices.has(selectedDevice.id))}
                  onSave={handleSavePreset}
                  onDelete={handleDeletePreset}
                  onApply={(deviceId, presetId) => handleApplyPresetAndRun(deviceId, presetId, false)}
                  onEditSchedule={(ruleId) => openScheduleIntent({ type: 'edit', ruleId, nonce: ++scheduleIntentNonce.current })}
                  onQueueSourceConsumed={() => setPlanQueueSource(undefined)}
                  onNotify={notify}
                />
              </Suspense>
            ) : page === 'schedules' ? (
              <Suspense fallback={<LoadingState>正在加载定时…</LoadingState>}>
                <LazySchedulesView
                  devices={devices}
                  selectedDeviceId={selectedDevice?.id ?? ''}
                  tasks={tasks}
                  presets={presets}
                  schedules={schedules}
                  isPhone={isPhone}
                  intent={scheduleIntent}
                  onIntentHandled={() => setScheduleIntent(undefined)}
                  onRuleCreated={applyScheduleCreated}
                  onRuleEnabled={applyScheduleEnabled}
                  onRefresh={refreshSnapshot}
                  onNotify={notify}
                />
              </Suspense>
            ) : page === 'history' ? (
              <Suspense fallback={<LoadingState>正在加载执行记录…</LoadingState>}>
                <LazyRunHistoryView
                  device={selectedDevice}
                  tasks={tasks}
                  history={runHistory}
                  isPhone={isPhone}
                  onOpenLogs={(runId, task) => openLogs({ runId, task: task ?? '', problemsOnly: false })}
                />
              </Suspense>
            ) : (
              <Suspense fallback={<LoadingState>正在加载设置…</LoadingState>}>
                <LazySettingsView
                  devices={devices}
                  selectedDeviceId={selectedDevice?.id ?? ''}
                  tasks={tasks}
                  canAdmin={canAdmin}
                  remote={isRemote}
                  isPhone={isPhone}
                  notificationsRevision={notificationsRevision}
                  importedTaskConfigsRevision={importedTaskConfigsRevision}
                  rosterSyncBusy={Boolean(selectedDevice && busyDevices.has(selectedDevice.id)) || selectedQueue.some(
                    (item) => item.task === 'roster_catalog' && ['pending', 'running', 'paused'].includes(item.status),
                  )}
                  onRefresh={refreshSnapshot}
                  onSelectDevice={setSelectedDeviceId}
                  onRunRosterSync={async (devId) => {
                    await handleQuickRun(devId, 'roster_catalog', null, undefined, true);
                  }}
                  onNotify={notify}
                />
              </Suspense>
            )}
          </div>
        </AppShell>

        {failureImage && (
          <FailureScreenshotDialog
            key={failureImage.url}
            source={failureImage}
            isPhone={isPhone}
            onClose={() => setFailureImage(undefined)}
          />
        )}

        <ResponsiveConfirm
          isOpen={Boolean(approvalDialog)}
          onOpenChange={(open) => {
            if (!open && !approvalDialog?.submitting) setApprovalDialog(null);
          }}
          title="确认允许自动操作"
          description={
            approvalDialog
              ? `当前配置文件启用了以下自动操作，首次使用需确认一次：\n${approvalDialog.warnings
                  .map((w) => `• ${w.label}`)
                  .join('\n')}`
              : ''
          }
          cancelLabel="取消"
          actionLabel={approvalDialog?.failedRunId ? '确认并继续运行' : '确认配置'}
          actionVariant="primary"
          isActionLoading={Boolean(approvalDialog?.submitting)}
          onAction={() => void handleConfirmApproval()}
        />
      </RosterCatalogContext.Provider>
    </TaskDefaultsContext.Provider>
  );
}

export function App() {
  const [themeMode, setThemeMode] = useState<ThemeMode>(() => readThemePreference());

  useEffect(() => {
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', themeMode === 'dark' ? '#1b1b1b' : '#f1f1f1');
  }, [themeMode]);

  const handleToggleTheme = () => {
    setThemeMode((prev) => {
      const next: ThemeMode = prev === 'dark' ? 'light' : 'dark';
      writeThemePreference(next);
      return next;
    });
  };

  return (
    <Theme theme={themes[defaultThemeSlug]} mode={themeMode}>
      <InternationalizationProvider locale="zh-CN" messages={ZH_CN_MESSAGES}>
        <LayerProvider
          toast={{ position: 'bottomEnd', maxVisible: 3 }}
          inset={{ blockEnd: 'var(--yys-toast-inset, 0px)' }}
        >
          <ConsoleShell themeMode={themeMode} onToggleTheme={handleToggleTheme} />
        </LayerProvider>
      </InternationalizationProvider>
    </Theme>
  );
}

export default App;
