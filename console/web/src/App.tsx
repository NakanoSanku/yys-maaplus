import { Suspense, lazy, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { AppShell } from '@astryxdesign/core/AppShell';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { IconButton } from '@astryxdesign/core/IconButton';
import { LayerProvider } from '@astryxdesign/core/Layer';
import { Spinner } from '@astryxdesign/core/Spinner';
import { useToast } from '@astryxdesign/core/Toast';
import { TopNav } from '@astryxdesign/core/TopNav';
import { Theme, type ThemeMode } from '@astryxdesign/core/theme';
import { Code2, HelpCircle, Home, Moon, Settings, Sun, X } from 'lucide-react';
import { defaultThemeSlug, themes } from '../astryx-themes.js';
import { connectConsoleWs, consoleApi } from './api/client';
import type {
  AuthStatus,
  ConsoleWsEvent,
  Device,
  PresetItemSpec,
  QueueEdit,
  QueueItem,
  QueuePreset,
  ScheduleRule,
  SchedulesState,
  TaskCatalogEntry,
  UiConfig,
  UpcomingSchedule,
} from './api/types';
import { FailureScreenshotDialog, failureScreenshotUrl } from './components/FailureScreenshotButton';
import type { LogFocus } from './components/VirtualizedLogPane';
import { useBreakpoint } from './hooks/useBreakpoint';
import { useConsoleLogs } from './hooks/useConsoleLogs';
import { DEFAULT_UI_CONFIG, type TipId } from './guide/defaults';
import {
  clearDismissedTipsInStorage,
  dismissTipInStorage,
  readDismissedTips,
  readGuideProgress,
  readLogsOpenPreference,
  readThemePreference,
  resetGuideProgress,
  writeGuideProgress,
  writeLogsOpenPreference,
  writeThemePreference,
  type GuideProgress,
} from './guide/storage';
import { formatActionableError } from './utils/labels';
const LazyHomeView = lazy(() => import('./views/HomeView').then(module => ({ default: module.HomeView })));

const LazyDesktopNavigation = lazy(() => import('./components/DesktopNavigation'));
const LazyFirstRunGuide = lazy(() => import('./guide/FirstRunGuide'));
const LazySchedulesView = lazy(() => import('./views/SchedulesView'));
const LazySettingsView = lazy(() => import('./views/SettingsView'));
const LazyDeveloperWorkbench = lazy(() => import('./views/DeveloperWorkbench'));
const LazyPairingGate = lazy(() => import('./components/PairingGate'));
const LazyMobileDeviceSelector = lazy(() => import('./components/MobileDeviceSelector'));

function getHttpStatus(err: unknown): number | null {
  if (err && typeof err === 'object' && 'status' in err) {
    const status = (err as { status?: unknown }).status;
    return typeof status === 'number' ? status : null;
  }
  return null;
}

type PageKey = 'home' | 'settings' | 'developer';

const NAV_ITEMS: Array<{ key: PageKey; label: string; title: string }> = [
  { key: 'home', label: '首页', title: 'YYS 控制台' },
  { key: 'settings', label: '设置', title: '系统设置' },
  { key: 'developer', label: '开发者', title: '开发者工作台' },
];
const INITIAL_SNAPSHOT_TIMEOUT_MS = 300;

function withQueueCount(device: Device, items: QueueItem[]): Device {
  return {
    ...device,
    queue_length: items.length,
    pending_count: items.reduce((count, item) => count + Number(item.status === 'pending'), 0),
  };
}

const EMPTY_SCHEDULES: SchedulesState = {
  rules: [],
  foster: {
    auto_refoster: false,
    device_id: '',
    auto_start: false,
    last_triggered_due: '',
    missed_due_at: '',
    exists: false,
    path: '',
    next_due_epoch: 0,
    next_due_at: '',
    reason: '',
  },
  missed: [],
};

function nextScheduleFor(schedules: SchedulesState, deviceId: string): UpcomingSchedule | undefined {
  let next: UpcomingSchedule | undefined;
  let nextTime = Infinity;
  const consider = (schedule: UpcomingSchedule) => {
    const time = Date.parse(schedule.at);
    if (time < nextTime) {
      next = schedule;
      nextTime = time;
    }
  };
  for (const rule of schedules.rules) {
    if (rule.enabled && rule.device_id === deviceId) {
      consider({ kind: 'rule', ruleId: rule.id, name: rule.name, at: rule.next_run_at, deviceId });
    }
  }
  const { foster } = schedules;
  if (foster.auto_refoster && foster.device_id === deviceId
      && Date.parse(foster.next_due_at) !== Date.parse(foster.last_triggered_due)) {
    consider({ kind: 'foster', name: '寄养到期自动续签', at: foster.next_due_at, deviceId });
  }
  return next;
}

interface ConsoleShellProps {
  themeMode: ThemeMode;
  onToggleTheme: () => void;
}

export function ConsoleShell({ themeMode, onToggleTheme }: ConsoleShellProps) {
  const toast = useToast();
  const { tier, isPhone } = useBreakpoint();
  const [sideNavCollapsed, setSideNavCollapsed] = useState(() => tier === 'tablet');
  const [page, setPage] = useState<PageKey>('home');
  const [developerOpened, setDeveloperOpened] = useState(false);
  const [hasConfigDraft, setHasConfigDraft] = useState(false);
  useEffect(() => { if (page === 'developer') setDeveloperOpened(true); }, [page]);
  const [authState, setAuthState] = useState<AuthStatus | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [pairError, setPairError] = useState('');
  const [pairBusy, setPairBusy] = useState(false);
  const authBootstrap = useRef<Promise<AuthStatus> | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const connectedRef = useRef(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    const expireSession = () => {
      setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
      setPairError('访问会话已失效，请重新配对。');
      setGuideOpen(false);
    };
    window.addEventListener('console-session-expired', expireSession);
    return () => window.removeEventListener('console-session-expired', expireSession);
  }, []);

  useEffect(() => {
    setSideNavCollapsed(tier === 'tablet');
  }, [tier]);

  const [tasks, setTasks] = useState<TaskCatalogEntry[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const latestDevices = useRef(devices);
  latestDevices.current = devices;
  const [presets, setPresets] = useState<QueuePreset[]>([]);
  const [schedules, setSchedules] = useState<SchedulesState>(EMPTY_SCHEDULES);
  const [scheduleLocation, setScheduleLocation] = useState<UpcomingSchedule>();
  const scheduleRevision = useRef(0);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [queuesByDevice, setQueuesByDevice] = useState<Record<string, QueueItem[]>>({});
  const currentQueues = useRef(queuesByDevice);
  const queueRequests = useRef(new Map<string, symbol>());
  const fallbackQueueRead = useRef<AbortController | null>(null);

  const [uiConfig, setUiConfig] = useState<UiConfig>(DEFAULT_UI_CONFIG);
  const [uiConfigLoaded, setUiConfigLoaded] = useState(false);
  const [guideProgress, setGuideProgress] = useState<GuideProgress>(() => readGuideProgress());
  const [guideOpen, setGuideOpen] = useState(false);
  const autoCheckedRef = useRef(false);

  const [dismissedTips, setDismissedTips] = useState<Set<TipId>>(() => readDismissedTips());
  // On a phone the log is a full-screen sheet; restoring it open would hide 首页 on every visit.
  const [logPanel, setLogPanel] = useState<'inline' | 'drawer' | null>(
    () => !isPhone && readLogsOpenPreference() ? 'inline' : null,
  );
  const logsOpen = logPanel !== null;
  const logsInDrawer = logsOpen && (isPhone || logPanel === 'drawer');
  useLayoutEffect(() => {
    // Keep a mounted drawer and its selected log across viewport changes.
    if (isPhone && logPanel === 'inline') setLogPanel('drawer');
  }, [isPhone, logPanel]);
  const [logSelection, setLogSelection] = useState<{ deviceId: string; focus: LogFocus; allRuns?: boolean }>();
  const [failureImage, setFailureImage] = useState('');
  const [screenshotVersions, setScreenshotVersions] = useState<Record<string, string>>({});
  const [screenshotErrors, setScreenshotErrors] = useState<Record<string, string>>({});
  const capturesInFlight = useRef(new Set<string>());
  const [capturingDevices, setCapturingDevices] = useState(() => new Set<string>());
  const [busyDevices, setBusyDevices] = useState(() => new Map<string, number>());

  const notify = useCallback(
    (msg: string, isError = false) => {
      toast({
        body: msg,
        type: isError ? 'error' : 'info',
        autoHideDuration: isError ? 5000 : 3000,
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
    setDevices((prev) => prev.map((device) => device.id === deviceId ? withQueueCount(device, items) : device));
  }, [replaceQueues]);

  const replaceSchedules = useCallback((next: SchedulesState) => {
    scheduleRevision.current += 1;
    setSchedules(next);
  }, []);

  const applyScheduleEnabled = useCallback((saved: ScheduleRule) => {
    scheduleRevision.current += 1;
    setSchedules((current) => ({
      ...current,
      rules: current.rules.map((rule) => rule.id === saved.id
        ? { ...rule, enabled: saved.enabled, next_run_at: saved.next_run_at }
        : rule),
    }));
  }, []);

  const refreshSnapshot = useCallback(async (signal?: AbortSignal) => {
    const previousQueues = currentQueues.current;
    const startedScheduleRevision = scheduleRevision.current;
    try {
      const snap = await consoleApi.getSnapshot(signal);
      if (signal?.aborted) return;
      const queues = { ...snap.queues };
      const nextDevices = snap.devices.map((device) => {
        const current = currentQueues.current[device.id];
        if (current === undefined || current === previousQueues[device.id]) return device;
        queues[device.id] = current;
        return withQueueCount(device, current);
      });
      setLoadError('');
      setTasks(snap.tasks);
      setDevices(nextDevices);
      setPresets(snap.presets);
      if (scheduleRevision.current === startedScheduleRevision) replaceSchedules(snap.schedules);
      replaceQueues(queues);
      setSelectedDeviceId((prev) =>
        snap.devices.some((d) => d.id === prev) ? prev : (snap.devices[0]?.id ?? ''),
      );
    } catch (err) {
      if (signal?.aborted) return;
      if (getHttpStatus(err) === 401) {
        setAuthState((prev) =>
          prev
            ? { ...prev, remote: true, paired: false, can_admin: false }
            : { lan: true, remote: true, paired: false, can_admin: false },
        );
        setPairError('访问会话已失效或已在电脑端断开，请重新扫码或输入配对口令。');
        return;
      }
      setLoadError(formatActionableError(err, '无法连接本地控制台服务，请确认后台服务已启动。'));
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [replaceQueues, replaceSchedules]);

  const loadUiConfig = useCallback(async () => {
    try {
      if (typeof consoleApi.getUiConfig === 'function') {
        const cfg = await consoleApi.getUiConfig();
        if (cfg && Array.isArray(cfg.quick_actions)) {
          setUiConfig(cfg);
        }
      }
    } catch {
      // Fall back safely to defaults when UI config endpoint is unavailable.
    } finally {
      setUiConfigLoaded(true);
    }
  }, []);

  const reportDeviceReadFailure = useCallback((err: unknown, message: string) => {
    if (getHttpStatus(err) === 401) {
      setAuthState((prev) =>
        prev
          ? { ...prev, remote: true, paired: false, can_admin: false }
          : { lan: true, remote: true, paired: false, can_admin: false },
      );
      setPairError('访问会话已失效或已在电脑端断开，请重新配对。');
      return;
    }
    notify(`${message}。${formatActionableError(err)}`, true);
  }, [notify]);

  const refreshQueue = useCallback(async (deviceId: string, signal?: AbortSignal) => {
    const request = Symbol();
    const current = currentQueues.current[deviceId];
    queueRequests.current.set(deviceId, request);
    try {
      const { items } = await consoleApi.getQueue(deviceId, signal);
      // A newer read or snapshot already supplied this device's queue.
      if (signal?.aborted || queueRequests.current.get(deviceId) !== request
        || currentQueues.current[deviceId] !== current) return;
      updateQueue(deviceId, items);
    } finally {
      if (queueRequests.current.get(deviceId) === request) queueRequests.current.delete(deviceId);
    }
  }, [updateQueue]);

  // Bootstrap auth status and auto-pair from ?pair= while immediately removing token from URL.
  useEffect(() => {
    let active = true;
    // Reuse the in-flight exchange across StrictMode effect setup/cleanup.
    // Otherwise the second setup sees a stripped URL and races status vs pair.
    authBootstrap.current ??= (async (): Promise<AuthStatus> => {
      const params = new URLSearchParams(window.location.search);
      const pairToken = params.get('pair');
      if (pairToken !== null) {
        params.delete('pair');
        const rest = params.toString();
        window.history.replaceState(null, '', `${window.location.pathname}${rest ? `?${rest}` : ''}${window.location.hash}`);
      }
      if (pairToken?.trim() && typeof consoleApi.pair === 'function') {
        return await consoleApi.pair(pairToken.trim());
      }
      if (typeof consoleApi.getAuthStatus === 'function') {
        return await consoleApi.getAuthStatus();
      }
      return { lan: false, remote: false, paired: true, can_admin: true };
    })();
    void authBootstrap.current.then((status) => {
      if (active) { setAuthState(status); setAuthChecked(true); }
    }).catch((err) => {
      if (!active) return;
      setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
      setPairError(formatActionableError(err, '无法确认访问权限，请重试或重新配对。'));
      setAuthChecked(true);
    });

    return () => {
      active = false;
    };
  }, []);

  const isRemote = Boolean(authState?.remote);
  const isPaired = authState ? authState.paired : false;
  useEffect(() => { if (!isPaired) setFailureImage(''); }, [isPaired]);
  const canAdmin = authState ? authState.can_admin : true;
  useEffect(() => { if (!isPaired || !canAdmin) setHasConfigDraft(false); }, [canAdmin, isPaired]);
  const selectedDevice = devices.find((d) => d.id === selectedDeviceId) ?? devices[0] ?? null;
  const logDeviceId = selectedDevice?.id ?? '';
  const activeLogSelection = logSelection?.deviceId === logDeviceId ? logSelection : undefined;
  const logRunId = activeLogSelection?.allRuns ? '' : (activeLogSelection?.focus.runId ?? '');
  const { logsByDevice, history: logHistory, append: appendLog, applyBacklog,
    reset: resetLogs, clear: clearLogs } = useConsoleLogs(
    logDeviceId, authChecked && isPaired && page === 'home' && logsOpen, logRunId,
  );

  useEffect(() => {
    if (!authChecked || !isPaired) return;
    void loadUiConfig();
  }, [authChecked, isPaired, loadUiConfig]);

  useEffect(() => {
    if (!authChecked || !isPaired || !selectedDeviceId || wsConnected) return;
    const controller = new AbortController();
    fallbackQueueRead.current = controller;
    const { signal } = controller;
    void refreshQueue(selectedDeviceId, signal).catch((error) => {
      if (!signal.aborted) reportDeviceReadFailure(error, '加载设备队列失败');
    });
    return () => {
      controller.abort();
      if (fallbackQueueRead.current === controller) fallbackQueueRead.current = null;
    };
  }, [authChecked, isPaired, selectedDeviceId, wsConnected, refreshQueue, reportDeviceReadFailure]);

  // Auto-open first-run guide once when starting locally with zero configured devices.
  useEffect(() => {
    if (!authChecked || !isPaired || !canAdmin) return;
    if (loading || !uiConfigLoaded || loadError || autoCheckedRef.current) return;
    autoCheckedRef.current = true;
    if (
      devices.length === 0 &&
      uiConfig.guide_enabled &&
      !guideProgress.completed &&
      !guideProgress.dismissed
    ) {
      setGuideOpen(true);
    }
  }, [
    authChecked,
    isPaired,
    canAdmin,
    loading,
    uiConfigLoaded,
    loadError,
    devices.length,
    uiConfig.guide_enabled,
    guideProgress,
  ]);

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
    const startupDeadline = window.setTimeout(loadInitialHttp, INITIAL_SNAPSHOT_TIMEOUT_MS);
    const cancelInitialHttp = () => {
      window.clearTimeout(startupDeadline);
      startup.abort();
    };
    const disconnect = connectConsoleWs({
      logBacklog: false,
      compactProgress: true,
      onStatusChange: (connected) => {
        if (disposed) return;
        if (connected) fallbackQueueRead.current?.abort();
        else {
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
        setPairError('访问会话已过期或已在电脑端断开，请重新配对。');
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
            setDevices(event.devices);
            setPresets(event.presets);
            replaceSchedules(event.schedules);
            replaceQueues(event.queues ?? {});
            setSelectedDeviceId((prev) =>
              event.devices.some((d) => d.id === prev) ? prev : (event.devices[0]?.id ?? ''),
            );
            break;

          case 'devices_updated':
            void refreshSnapshot();
            break;

          case 'ui_config_updated':
            setUiConfig(event.ui_config);
            break;

          case 'device_state':
            setDevices((prev) =>
              prev.map((d) =>
                d.id === event.device_id
                  ? {
                      ...d,
                      worker: {
                        device_id: event.device_id,
                        state: event.state,
                        last_error: event.last_error,
                        current_item: event.current_item,
                        has_screenshot: event.has_screenshot,
                        last_screenshot_at: event.last_screenshot_at,
                        connection: event.connection,
                      },
                    }
                  : d,
              ),
            );
            break;

          case 'queue_updated':
            updateQueue(event.device_id, event.items);
            break;

          case 'log_backlog':
            applyBacklog(event.device_id, event.entries, Boolean(event.replace));
            break;

          case 'log':
            appendLog(event.device_id, event.entry);
            break;

          case 'task_finished':
            if (event.item.status === 'done' || event.item.status === 'failed') {
              const item = event.item;
              const runId = item.status === 'failed' && item.error ? item.run_id || '' : '';
              setDevices((prev) => prev.map((device) => device.id === event.device_id
                ? { ...device, last_error: item.error, last_error_run_id: runId, last_error_task: runId ? item.task_name : '' }
                : device));
            }
            if (event.item.status === 'done') {
              notify(`${event.device_name}：「${event.item.task_name}」已完成`);
            } else if (event.item.status === 'failed') {
              const { device_id: deviceId, item } = event;
              const title = `「${item.task_name}」在${event.device_name}执行失败`;
              const reason = item.error ? formatActionableError(item.error) : '';
              const screenshot = failureScreenshotUrl(deviceId, item.run_id, item.report_path);
              const logsAction = (
                <Button label="查看日志" size="sm" variant="ghost" className="task-toast-action" onClick={() => {
                  dismiss();
                  if (!latestDevices.current.some((device) => device.id === deviceId)) return;
                  setPage('home');
                  setSelectedDeviceId(deviceId);
                  setLogSelection({ deviceId, focus: { task: item.task_name, problemsOnly: true, runId: item.run_id } });
                  setLogPanel((current) => current ?? 'inline');
                }} />
              );
              const dismiss = toast({
                body: reason ? `${title}。${reason}` : title,
                type: 'error',
                endContent: screenshot ? (
                  <div className="task-failure-toast-actions">
                    <Button label="查看故障截图" size="sm" variant="secondary" className="task-toast-action"
                      aria-haspopup="dialog" onClick={() => {
                        dismiss();
                        if (latestDevices.current.some((device) => device.id === deviceId)) setFailureImage(screenshot);
                      }} />
                    {logsAction}
                  </div>
                ) : logsAction,
                renderContent: ({ dismiss: closeToast, endContent }) => (
                  <div className="task-failure-toast">
                    <strong>{title}</strong>
                    <IconButton label="关闭通知" variant="ghost" size="sm" icon={<X size={16} />} onClick={closeToast} />
                    {reason && <p>{reason}</p>}
                    {endContent}
                  </div>
                ),
              });
            }
            break;

          case 'schedule_fired':
            notify(`定时计划已触发：${event.name}`);
            void refreshSnapshot();
            break;

          case 'schedule_missed': {
            notify(event.reason ? `计划没有执行：${event.name}。${event.reason}` : `错过的计划：${event.name}（${event.missed_at}）`, true);
            const startedScheduleRevision = scheduleRevision.current;
            void consoleApi
              .listSchedules()
              .then((next) => {
                if (!disposed && scheduleRevision.current === startedScheduleRevision) replaceSchedules(next);
              })
              .catch(() => {});
            break;
          }

          case 'cleanup_finished':
            if (event.result.freed_bytes > 0) {
              notify(`已自动清理旧调试文件，腾出 ${(event.result.freed_bytes / 1024 ** 3).toFixed(1)} GB`);
            }
            break;

          case 'trace':
          case 'pong':
            break;
        }
      },
    });
    return () => {
      disposed = true;
      cancelInitialHttp();
      disconnect();
    };
  }, [appendLog, applyBacklog, authChecked, isPaired, notify, refreshSnapshot, replaceQueues, replaceSchedules, resetLogs, toast, updateQueue]);

  const updateProgress = (next: GuideProgress) => {
    setGuideProgress(next);
    writeGuideProgress(next);
  };

  const handleGuideStepChange = (step: number) => {
    setGuideProgress((current) => {
      const next = { ...current, currentStep: step };
      writeGuideProgress(next);
      return next;
    });
  };

  const handleGuideSkip = (atStep: number) => {
    updateProgress({ completed: false, dismissed: true, currentStep: atStep });
    setGuideOpen(false);
  };

  const handleGuideFinish = () => {
    updateProgress({ completed: true, dismissed: false, currentStep: 4 });
    setGuideOpen(false);
  };

  const handleOpenGuideAtStep = (step: number) => {
    updateProgress({ ...guideProgress, currentStep: step });
    setGuideOpen(true);
  };

  const handleReopenGuideFromSettings = () => {
    const fresh = resetGuideProgress();
    setGuideProgress(fresh);
    setGuideOpen(true);
  };

  const handleHeaderHelpClick = () => {
    if (guideProgress.completed) {
      updateProgress({ ...guideProgress, currentStep: 0 });
    }
    setGuideOpen(true);
  };

  const handleDismissTip = (tipId: TipId) => {
    setDismissedTips(dismissTipInStorage(tipId));
  };

  const handleResetTips = () => {
    setDismissedTips(clearDismissedTipsInStorage());
    notify('操作提示已重新开启');
  };

  const handleLogsOpenChange = (open: boolean, focus?: LogFocus) => {
    const asDrawer = isPhone || logsInDrawer;
    setLogSelection(open && focus ? { deviceId: logDeviceId, focus } : undefined);
    setLogPanel(open ? (asDrawer ? 'drawer' : 'inline') : null);
    if (!asDrawer) writeLogsOpenPreference(open);
  };

  const handleShowAllLogRuns = () => {
    setLogSelection((current) => current?.deviceId === logDeviceId ? { ...current, allRuns: true } : current);
  };

  const withBusyDevice = async <T,>(deviceId: string, fn: () => Promise<T>) => {
    const adjust = (delta: number) => setBusyDevices((previous) => {
      const next = new Map(previous);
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

  const runDeviceOp = async (deviceId: string, fn: () => Promise<unknown>) => {
    try {
      await withBusyDevice(deviceId, fn);
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleGlobalControl = async (
    action: 'start' | 'pause' | 'resume' | 'stop' | 'skip',
  ) => {
    try {
      await consoleApi.controlGlobal(action);
      await refreshSnapshot();
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const sendDeviceControl = async (
    deviceId: string,
    action: 'start' | 'pause' | 'resume' | 'stop' | 'skip',
  ) => {
    const before = latestDevices.current.find((device) => device.id === deviceId)?.worker;
    const reply = await consoleApi.controlDevice(deviceId, action);
    if (reply && 'state' in reply && reply.device_id === deviceId) {
      // An intervening live state is newer than this request's starting point.
      setDevices((previous) => previous.map((device) => device.id === deviceId && device.worker === before
        ? { ...device, worker: reply } : device));
    }
    if (!connectedRef.current) await refreshSnapshot();
  };

  const handleDeviceControl = (deviceId: string, action: Parameters<typeof sendDeviceControl>[1]) =>
    runDeviceOp(deviceId, () => sendDeviceControl(deviceId, action));

  const handleToggleSafeMode = async (device: Device, next: boolean) => {
    await runDeviceOp(device.id, async () => {
      await consoleApi.updateDevice(device.id, { safe_mode: next });
      await refreshSnapshot();
      notify(next ? '已开启安全试运行' : '已关闭安全试运行');
    });
  };

  const finishQueueAddition = async (
    deviceId: string, item: QueueItem | undefined, subject: '任务' | '方案', inlineFeedback = false,
  ) => {
    // The response identifies added tasks. The queue event or refresh gives the full list.
    if (!currentQueues.current[deviceId]?.some((row) => row.id === item?.id)) {
      try {
        await refreshQueue(deviceId);
      } catch (error) {
        reportDeviceReadFailure(error, `${subject}已加入，队列暂未刷新`);
        return item;
      }
    }
    if (!inlineFeedback) notify(`${subject}已加入队列`);
    return item;
  };

  const handleEnqueue = (
    deviceId: string,
    task: string,
    times: number | null,
    options?: Record<string, unknown>,
    inlineFeedback = false,
  ) => withBusyDevice(deviceId, async () => {
    const { item } = await consoleApi.enqueue(deviceId, { task, times, options });
    return finishQueueAddition(deviceId, item, '任务', inlineFeedback);
  });

  const sendQueueUpdate = async (deviceId: string, request: () => Promise<{ items: QueueItem[] }>) => {
    const before = currentQueues.current[deviceId];
    const { items } = await request();
    if (!connectedRef.current || currentQueues.current[deviceId] === before) updateQueue(deviceId, items);
    return items;
  };

  const handleReorderQueue = (deviceId: string, orderedIds: string[]) =>
    runDeviceOp(deviceId, () => sendQueueUpdate(deviceId, () => consoleApi.reorderQueue(deviceId, orderedIds)));

  const handleMoveQueueItem = (deviceId: string, itemId: string, position: number) =>
    withBusyDevice(deviceId, async () => {
      await sendQueueUpdate(deviceId, () => consoleApi.moveQueueItem(deviceId, itemId, position));
    });

  const handlePrioritizeQueueItem = async (deviceId: string, itemId: string) => {
    await runDeviceOp(deviceId, async () => {
      await sendQueueUpdate(deviceId, () => consoleApi.prioritizeQueueItem(deviceId, itemId));
      notify('已移到队首');
    });
  };

  const handleRemoveQueueItem = (deviceId: string, itemId: string) =>
    runDeviceOp(deviceId, () => sendQueueUpdate(deviceId, () => consoleApi.removeQueueItem(deviceId, itemId)));

  const handleRetryQueueItem = async (deviceId: string, itemId: string) => {
    let queued = false;
    await runDeviceOp(deviceId, async () => {
      await sendQueueUpdate(deviceId, () => consoleApi.retryQueueItem(deviceId, itemId));
      queued = true;
      try {
        await sendDeviceControl(deviceId, 'start');
        notify('任务已重新排队运行');
      } catch (err) {
        notify(`任务已重新排队。启动失败，${formatActionableError(err)}`, true);
      }
    });
    return queued;
  };

  const handleUpdateQueueItem = (deviceId: string, itemId: string, patch: QueueEdit) =>
    withBusyDevice(deviceId, async () => {
      const items = await sendQueueUpdate(deviceId, () => consoleApi.updateQueueItem(deviceId, itemId, patch));
      notify('队列任务已修改');
      return items.find((item) => item.id === itemId);
    });

  const handleRepeatQueue = (deviceId: string, itemIds: string[], rounds: number) =>
    withBusyDevice(deviceId, async () => {
      await sendQueueUpdate(deviceId, () => consoleApi.repeatQueue(deviceId, itemIds, rounds));
      try {
        await sendDeviceControl(deviceId, 'start');
        notify(rounds === 0 ? '队列已开始持续循环' : `队列已开始运行，共 ${rounds} 轮`);
      } catch (err) { notify(`队列已准备好，启动失败：${formatActionableError(err)}`, true); }
    });

  const handleEndQueueLoops = async (deviceId: string) => {
    await runDeviceOp(deviceId, async () => {
      await sendQueueUpdate(deviceId, () => consoleApi.endQueueLoops(deviceId));
      notify('当前轮结束后不再循环');
    });
  };

  const handleClearQueue = (deviceId: string, onlyFinished: boolean) =>
    runDeviceOp(deviceId, () => sendQueueUpdate(deviceId, () => consoleApi.clearQueue(deviceId, onlyFinished)));

  const handleApplyPreset = (deviceId: string, presetId: string) =>
    withBusyDevice(deviceId, async () => {
      const { items } = await consoleApi.applyPreset(deviceId, presetId);
      return finishQueueAddition(deviceId, items[0], '方案');
    });

  const handleSavePreset = async (name: string, items: PresetItemSpec[], rounds = 1) => {
    try {
      await consoleApi.savePreset({ name, items, rounds });
      await refreshSnapshot();
      notify(`已保存方案「${name}」`);
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleDeletePreset = async (presetId: string) => {
    try {
      await consoleApi.deletePreset(presetId);
      await refreshSnapshot();
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleCaptureScreenshot = useCallback(
    async (deviceId: string) => {
      const requests = capturesInFlight.current;
      if (requests.has(deviceId)) return;
      requests.add(deviceId);
      setCapturingDevices(new Set(requests));
      let error = '';
      try {
        const res = await consoleApi.captureScreenshot(deviceId, true);
        if (res.captured) {
          setScreenshotVersions((prev) => prev[deviceId] === res.captured_at
            ? prev : { ...prev, [deviceId]: res.captured_at });
          setDevices((prev) => prev.map((device) => device.id === deviceId ? {
            ...device, worker: { ...device.worker, has_screenshot: true, last_screenshot_at: res.captured_at },
          } : device));
        } else {
          error = formatActionableError(res.reason || res.message, '暂时无法获取画面，请稍后重试。');
        }
      } catch (err) {
        error = formatActionableError(err, '刷新画面失败');
      } finally {
        setScreenshotErrors((prev) => (prev[deviceId] ?? '') === error ? prev : { ...prev, [deviceId]: error });
        requests.delete(deviceId);
        setCapturingDevices(new Set(requests));
      }
    },
    [],
  );

  const handleClearLogs = async (deviceId: string) => {
    try {
      await clearLogs(deviceId);
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const runningCount = devices.filter(
    (d) =>
      d.worker?.state === 'running' ||
      d.worker?.state === 'starting' ||
      d.worker?.state === 'pausing',
  ).length;

  const fetchAuthStatus = useCallback(async (): Promise<AuthStatus> => {
    if (typeof consoleApi.getAuthStatus === 'function') {
      try {
        return await consoleApi.getAuthStatus();
      } catch (err) {
        if (getHttpStatus(err) === 401) {
          return { lan: true, remote: true, paired: false, can_admin: false };
        }
        return { lan: true, remote: true, paired: false, can_admin: false };
      }
    }
    return { lan: false, remote: false, paired: true, can_admin: true };
  }, []);

  const handleSubmitPairToken = useCallback(
    async (token: string) => {
      if (typeof consoleApi.pair !== 'function') return;
      setPairBusy(true);
      setPairError('');
      try {
        await consoleApi.pair(token);
        const st = await fetchAuthStatus();
        setAuthState(st);
        setLoading(true);
      } catch (err) {
        setPairError(
          formatActionableError(err, '配对口令无效或尝试过于频繁，请在电脑端重新获取。'),
        );
      } finally {
        setPairBusy(false);
      }
    },
    [fetchAuthStatus],
  );

  const handleRetryAuthStatus = useCallback(async () => {
    setPairBusy(true);
    try {
      const st = await fetchAuthStatus();
      setAuthState(st);
      if (st.paired) {
        setPairError('');
        setLoading(true);
      }
    } finally {
      setPairBusy(false);
    }
  }, [fetchAuthStatus]);

  if (!authChecked) {
    return (
      <div role="status" className="console-muted" style={{ padding: 24, textAlign: 'center' }}>
        正在检查访问状态…
      </div>
    );
  }

  if (!isPaired) {
    return (
      <Suspense
        fallback={
          <div role="status" className="console-muted" style={{ padding: 24, textAlign: 'center' }}>
            正在加载配对界面…
          </div>
        }
      >
        <LazyPairingGate
          lanEnabled={authState ? authState.lan : true}
          error={pairError}
          busy={pairBusy}
          onSubmitToken={handleSubmitPairToken}
          onRetryStatus={handleRetryAuthStatus}
        />
      </Suspense>
    );
  }

  const currentNavMeta = NAV_ITEMS.find((item) => item.key === page) ?? NAV_ITEMS[0];
  const workspaceLoading = (
    <div role="status" className="console-startup-status">
      <span aria-hidden="true"><Spinner size="sm" /></span>
      正在读取设备和队列…
    </div>
  );

  return (
    <div className={isPhone ? 'console-shell-phone' : undefined}>
      <AppShell
        variant="elevated"
        contentPadding={isPhone ? 3 : 5}
        mobileNav={false}
        topNav={
          <TopNav
            heading={isPhone ? currentNavMeta.title : 'YYS-MaaPlus 控制台'}
            endContent={
              isPhone ? (
                <div className="console-row phone-header-actions">
                  <span
                    className={`ws-status-dot ${wsConnected ? 'is-connected' : 'is-disconnected'}`}
                    title={wsConnected ? '实时连接正常' : '正在重连'}
                    aria-label={wsConnected ? '已连接' : '重连中'}
                  />
                  {devices.length > 1 && page !== 'home' && (
                    <div className="phone-header-device-select">
                      <Suspense fallback={null}>
                        <LazyMobileDeviceSelector
                          devices={devices}
                          value={selectedDevice?.id ?? ''}
                          onChange={setSelectedDeviceId}
                        />
                      </Suspense>
                    </div>
                  )}
                  <IconButton
                    label="打开新手引导"
                    tooltip="新手引导"
                    icon={<HelpCircle size={18} />}
                    size="md"
                    variant="ghost"
                    className="touch-target-btn"
                    onClick={handleHeaderHelpClick}
                  />
                </div>
              ) : (
                <div className="console-row">
                  <Badge
                    label={wsConnected ? '已连接' : '重连中…'}
                    variant={wsConnected ? 'success' : 'warning'}
                  />
                  {runningCount > 0 && (
                    <Badge label={`运行中 ${runningCount}/${devices.length}`} variant="info" />
                  )}
                  <IconButton
                    label="打开新手引导"
                    tooltip="新手引导"
                    icon={<HelpCircle size={17} />}
                    size="sm"
                    variant="ghost"
                    onClick={handleHeaderHelpClick}
                  />
                  <Button
                    label={themeMode === 'dark' ? '浅色模式' : '深色模式'}
                    size="sm"
                    variant="secondary"
                    icon={themeMode === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
                    onClick={onToggleTheme}
                  />
                </div>
              )
            }
          />
        }
        sideNav={
          isPhone ? undefined : (
            <Suspense fallback={null}>
              <LazyDesktopNavigation page={page} setPage={setPage} sideNavCollapsed={sideNavCollapsed}
                setSideNavCollapsed={setSideNavCollapsed} canAdmin={canAdmin} />
            </Suspense>
          )
        }
      >
        {loadError && (
          <div style={{ marginBottom: 16 }}>
            <Banner
              status="error"
              title="连接控制台后端失败"
              description={loadError}
              endContent={
                <Button label="重新加载" size="sm" variant="secondary" onClick={() => void refreshSnapshot()} />
              }
            />
          </div>
        )}

        {loading && devices.length === 0 ? (
          workspaceLoading
        ) : (
          <>
            {page === 'home' && (
              <Suspense fallback={workspaceLoading}>
              <LazyHomeView
                devices={devices}
                selectedDevice={selectedDevice}
                tasks={tasks}
                presets={presets}
                queuesByDevice={queuesByDevice}
                logsByDevice={logsByDevice}
                logHistory={logHistory}
                logFocus={activeLogSelection?.focus}
                logRunId={logRunId}
                onShowAllLogRuns={handleShowAllLogRuns}
                uiConfig={uiConfig}
                dismissedTips={dismissedTips}
                onDismissTip={handleDismissTip}
                logsOpen={logsOpen}
                logsInDrawer={logsInDrawer}
                onLogsOpenChange={handleLogsOpenChange}
                screenshotVersions={screenshotVersions}
                screenshotErrors={screenshotErrors}
                capturingId={selectedDevice && capturingDevices.has(selectedDevice.id) ? selectedDevice.id : null}
                busyDeviceId={selectedDevice && busyDevices.has(selectedDevice.id) ? selectedDevice.id : null}
                isPhone={isPhone}
                canAdmin={canAdmin}
                onSelectDevice={setSelectedDeviceId}
                onOpenGuideDeviceStep={() => handleOpenGuideAtStep(1)}
                onGlobalControl={handleGlobalControl}
                onDeviceControl={handleDeviceControl}
                onToggleSafeMode={handleToggleSafeMode}
                onEnqueue={handleEnqueue}
                onReorderQueue={handleReorderQueue}
                onMoveQueueItem={handleMoveQueueItem}
                onPrioritizeQueueItem={handlePrioritizeQueueItem}
                onRemoveQueueItem={handleRemoveQueueItem}
                onRetryQueueItem={handleRetryQueueItem}
                onUpdateQueueItem={handleUpdateQueueItem}
                onRepeatQueue={handleRepeatQueue}
                onEndQueueLoops={handleEndQueueLoops}
                onClearQueue={handleClearQueue}
                onApplyPreset={handleApplyPreset}
                onSavePreset={handleSavePreset}
                onDeletePreset={handleDeletePreset}
                onCaptureScreenshot={handleCaptureScreenshot}
                onClearLogs={handleClearLogs}
                nextSchedule={isPhone && selectedDevice ? nextScheduleFor(schedules, selectedDevice.id) : undefined}
                onLocateSchedule={setScheduleLocation}
                schedulesSection={
                  <Suspense fallback={<div className="console-muted">正在加载定时计划…</div>}>
                    <LazySchedulesView
                      embedded
                      devices={devices}
                      selectedDeviceId={selectedDevice?.id}
                      tasks={tasks}
                      presets={presets}
                      schedules={schedules}
                      locateSchedule={scheduleLocation}
                      onScheduleLocated={() => setScheduleLocation(undefined)}
                      onRuleEnabled={applyScheduleEnabled}
                      onRefresh={refreshSnapshot}
                      onNotify={notify}
                    />
                  </Suspense>
                }
              />
              </Suspense>
            )}

            {(page === 'developer' || developerOpened) && canAdmin && (
              <div hidden={page !== 'developer'}>
                <Suspense fallback={<div role="status">正在加载开发者工作台…</div>}>
                  <LazyDeveloperWorkbench devices={devices} canAdmin={canAdmin} />
                </Suspense>
              </div>
            )}
            {(page === 'settings' || (canAdmin && hasConfigDraft)) && (
              <Suspense
                fallback={page === 'settings' && (
                  <div className="console-muted" style={{ padding: 24 }}>
                    正在加载设置页面…
                  </div>
                )}
              >
                <LazySettingsView
                  active={page === 'settings'}
                  hasConfigDraft={hasConfigDraft}
                  onConfigDraftChange={setHasConfigDraft}
                  devices={devices}
                  selectedDeviceId={selectedDevice?.id}
                  tasks={tasks}
                  uiConfig={uiConfig}
                  wsConnected={wsConnected}
                  canAdmin={canAdmin}
                  remote={isRemote}
                  themeMode={themeMode}
                  onToggleTheme={onToggleTheme}
                  onRefresh={refreshSnapshot}
                  onOpenDeviceOnHome={(deviceId) => {
                    setSelectedDeviceId(deviceId);
                    setPage('home');
                  }}
                  onUiConfigSaved={setUiConfig}
                  onReopenGuide={handleReopenGuideFromSettings}
                  onResetTips={handleResetTips}
                  onNotify={notify}
                />
              </Suspense>
            )}
          </>
        )}

        {guideOpen && (
          <Suspense fallback={null}>
            <LazyFirstRunGuide
              isOpen={guideOpen}
              activeStep={guideProgress.currentStep}
              uiConfig={uiConfig}
              devices={devices}
              tasks={tasks}
              selectedDeviceId={selectedDeviceId}
              isPhone={isPhone}
              canAdmin={canAdmin}
              onSelectDevice={setSelectedDeviceId}
              onStepChange={handleGuideStepChange}
              onSkip={handleGuideSkip}
              onFinish={handleGuideFinish}
              onRefreshDevices={refreshSnapshot}
            />
          </Suspense>
        )}
      </AppShell>

      {isPhone && (
        <nav
          className="mobile-bottom-nav"
          aria-label="主导航"
          data-testid="mobile-bottom-nav"
        >
          {NAV_ITEMS.filter(item => item.key !== 'developer' || canAdmin).map((item) => {
            const active = page === item.key;
            const icon =
              item.key === 'home' ? (
                <Home size={20} />
              ) : item.key === 'developer' ? <Code2 size={20} /> : (
                <Settings size={20} />
              );
            return (
              <button
                key={item.key}
                type="button"
                className={`mobile-bottom-nav-item${active ? ' is-active' : ''}`}
                aria-current={active ? 'page' : undefined}
                onClick={() => setPage(item.key)}
              >
                <span className="mobile-bottom-nav-icon" aria-hidden="true">{icon}</span>
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      )}
      {failureImage && <FailureScreenshotDialog src={failureImage} isPhone={isPhone} onClose={() => setFailureImage('')} />}
    </div>
  );
}

export function App() {
  const [themeMode, setThemeMode] = useState<ThemeMode>(() => readThemePreference());

  const handleToggleTheme = () => {
    setThemeMode((prev) => {
      const next: ThemeMode = prev === 'dark' ? 'light' : 'dark';
      writeThemePreference(next);
      return next;
    });
  };

  return (
    <Theme theme={themes[defaultThemeSlug]} mode={themeMode}>
      <LayerProvider toast={{ position: 'bottomEnd', maxVisible: 4 }} inset={{ blockEnd: 'var(--console-toast-inset, 0px)' }}>
        <ConsoleShell themeMode={themeMode} onToggleTheme={handleToggleTheme} />
      </LayerProvider>
    </Theme>
  );
}

export default App;
