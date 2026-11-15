import { Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react';
import { AppShell } from '@astryxdesign/core/AppShell';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { IconButton } from '@astryxdesign/core/IconButton';
import { ToastViewport, useToast } from '@astryxdesign/core/Toast';
import { TopNav } from '@astryxdesign/core/TopNav';
import { Theme, type ThemeMode } from '@astryxdesign/core/theme';
import { CalendarClock, HelpCircle, History, Home, Moon, Settings, Sun } from 'lucide-react';
import { defaultThemeSlug, themes } from '../astryx-themes.js';
import { connectConsoleWs, consoleApi } from './api/client';
import { mergeLogEntries } from './api/logBuffer';
import type {
  AuthStatus,
  ConsoleWsEvent,
  Device,
  LogEntry,
  PresetItemSpec,
  QueueItem,
  QueuePreset,
  QuickActionConfig,
  SchedulesState,
  TaskCatalogEntry,
  UiConfig,
} from './api/types';
import { useBreakpoint } from './hooks/useBreakpoint';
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
const LazyHistoryView = lazy(() => import('./views/HistoryView'));
const LazySettingsView = lazy(() => import('./views/SettingsView'));
const LazyPairingGate = lazy(() => import('./components/PairingGate'));
const LazyMobileDeviceSelector = lazy(() => import('./components/MobileDeviceSelector'));

function getHttpStatus(err: unknown): number | null {
  if (err && typeof err === 'object' && 'status' in err) {
    const status = (err as { status?: unknown }).status;
    return typeof status === 'number' ? status : null;
  }
  return null;
}

type PageKey = 'home' | 'schedules' | 'history' | 'settings';

const NAV_ITEMS: Array<{ key: PageKey; label: string; title: string }> = [
  { key: 'home', label: '首页', title: 'YYS 控制台' },
  { key: 'schedules', label: '计划', title: '定时计划' },
  { key: 'history', label: '记录', title: '执行记录' },
  { key: 'settings', label: '设置', title: '系统设置' },
];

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

interface ConsoleShellProps {
  themeMode: ThemeMode;
  onToggleTheme: () => void;
}

export function ConsoleShell({ themeMode, onToggleTheme }: ConsoleShellProps) {
  const toast = useToast();
  const { tier, isPhone } = useBreakpoint();
  const [sideNavCollapsed, setSideNavCollapsed] = useState(() => tier === 'tablet');
  const [page, setPage] = useState<PageKey>('home');
  const [timelineRevision, setTimelineRevision] = useState(0);
  const [schedulesTab, setSchedulesTab] = useState<'timeline' | 'list'>('timeline');
  const [schedulesOpenNonce, setSchedulesOpenNonce] = useState(0);
  const [authState, setAuthState] = useState<AuthStatus | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [pairError, setPairError] = useState('');
  const [pairBusy, setPairBusy] = useState(false);
  const authBootstrap = useRef<Promise<AuthStatus> | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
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
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [queuesByDevice, setQueuesByDevice] = useState<Record<string, QueueItem[]>>({});
  const [logsByDevice, setLogsByDevice] = useState<Record<string, LogEntry[]>>({});

  const [uiConfig, setUiConfig] = useState<UiConfig>(DEFAULT_UI_CONFIG);
  const [uiConfigLoaded, setUiConfigLoaded] = useState(false);
  const [guideProgress, setGuideProgress] = useState<GuideProgress>(() => readGuideProgress());
  const [guideOpen, setGuideOpen] = useState(false);
  const autoCheckedRef = useRef(false);

  const [dismissedTips, setDismissedTips] = useState<Set<TipId>>(() => readDismissedTips());
  // On a phone the log is a full-screen sheet; restoring it open would hide 首页 on every visit.
  const [logsOpen, setLogsOpen] = useState<boolean>(() => !isPhone && readLogsOpenPreference());
  const [screenshotVersions, setScreenshotVersions] = useState<Record<string, number>>({});
  const [capturingId, setCapturingId] = useState<string | null>(null);
  const [busyDeviceId, setBusyDeviceId] = useState<string | null>(null);

  const pendingLogs = useRef<Record<string, LogEntry[]>>({});
  useEffect(() => {
    const timer = setInterval(() => {
      const pending = pendingLogs.current;
      pendingLogs.current = {};
      if (Object.keys(pending).length === 0) return;
      setLogsByDevice((prev) => {
        const next = { ...prev };
        for (const [id, entries] of Object.entries(pending)) {
          next[id] = mergeLogEntries(next[id] ?? [], entries);
        }
        return next;
      });
    }, 100);
    return () => clearInterval(timer);
  }, []);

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

  const bumpTimelineRevision = useCallback(() => {
    setTimelineRevision((n) => n + 1);
  }, []);

  const openScheduleTimeline = useCallback(() => {
    setSchedulesTab('timeline');
    setSchedulesOpenNonce((n) => n + 1);
    setPage('schedules');
  }, []);

  const refreshSnapshot = useCallback(async () => {
    try {
      const snap = await consoleApi.getSnapshot();
      setLoadError('');
      setTasks(snap.tasks);
      setDevices(snap.devices);
      setPresets(snap.presets);
      setSchedules(snap.schedules);
      setQueuesByDevice(snap.queues ?? {});
      setSelectedDeviceId((prev) =>
        snap.devices.some((d) => d.id === prev) ? prev : (snap.devices[0]?.id ?? ''),
      );
      bumpTimelineRevision();
    } catch (err) {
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
      setLoading(false);
    }
  }, []);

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

  const refreshDeviceData = useCallback(
    async (deviceId: string) => {
      if (!deviceId) return;
      try {
        const [queueRes, logsRes] = await Promise.all([
          consoleApi.getQueue(deviceId),
          consoleApi.getLogs(deviceId, { limit: 20000 }),
        ]);
        setQueuesByDevice((prev) => ({ ...prev, [deviceId]: queueRes.items }));
        setLogsByDevice((prev) => ({
          ...prev,
          [deviceId]: mergeLogEntries(prev[deviceId] ?? [], logsRes.entries),
        }));
      } catch (err) {
        if (getHttpStatus(err) === 401) {
          setAuthState((prev) =>
            prev
              ? { ...prev, remote: true, paired: false, can_admin: false }
              : { lan: true, remote: true, paired: false, can_admin: false },
          );
          setPairError('访问会话已失效或已在电脑端断开，请重新配对。');
          return;
        }
        notify(formatActionableError(err, '加载设备队列与日志失败'), true);
      }
    },
    [notify],
  );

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
  const canAdmin = authState ? authState.can_admin : true;

  useEffect(() => {
    if (!authChecked || !isPaired) return;
    void refreshSnapshot();
    void loadUiConfig();
  }, [authChecked, isPaired, refreshSnapshot, loadUiConfig]);

  useEffect(() => {
    if (!authChecked || !isPaired || !selectedDeviceId) return;
    void refreshDeviceData(selectedDeviceId);
  }, [authChecked, isPaired, selectedDeviceId, refreshDeviceData]);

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
    const disconnect = connectConsoleWs({
      onStatusChange: setWsConnected,
      onUnauthorized: () => {
        setWsConnected(false);
        setAuthState({ lan: true, remote: true, paired: false, can_admin: false });
        setPairError('访问会话已过期或已在电脑端断开，请重新配对。');
      },
      onEvent: (event: ConsoleWsEvent) => {
        switch (event.type) {
          case 'snapshot':
            setLoading(false);
            setLoadError('');
            setTasks(event.tasks);
            setDevices(event.devices);
            setPresets(event.presets);
            setSchedules(event.schedules);
            setQueuesByDevice(event.queues ?? {});
            setSelectedDeviceId((prev) =>
              event.devices.some((d) => d.id === prev) ? prev : (event.devices[0]?.id ?? ''),
            );
            bumpTimelineRevision();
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
            bumpTimelineRevision();
            break;

          case 'queue_updated':
            setQueuesByDevice((prev) => ({ ...prev, [event.device_id]: event.items }));
            setDevices((prev) =>
              prev.map((d) =>
                d.id === event.device_id
                  ? {
                      ...d,
                      queue_length: event.items.length,
                      pending_count: event.items.filter((it) => it.status === 'pending').length,
                    }
                  : d,
              ),
            );
            bumpTimelineRevision();
            break;

          case 'log_backlog':
            pendingLogs.current[event.device_id] = [];
            setLogsByDevice((prev) => ({
              ...prev,
              [event.device_id]: mergeLogEntries(
                event.replace ? [] : (prev[event.device_id] ?? []),
                event.entries,
              ),
            }));
            break;

          case 'log': {
            const entries = pendingLogs.current[event.device_id] ?? [];
            entries.push(event.entry);
            if (entries.length > 20000) entries.shift();
            pendingLogs.current[event.device_id] = entries;
            break;
          }

          case 'task_finished':
            if (event.item.status === 'done') {
              notify(`${event.device_name}：「${event.item.task_name}」已完成`);
            } else if (event.item.status === 'failed') {
              notify(
                `${event.device_name}：「${event.item.task_name}」失败：${formatActionableError(event.item.error, '请查看日志或记录详情')}`,
                true,
              );
            }
            bumpTimelineRevision();
            break;

          case 'schedule_fired':
            notify(`定时计划已触发：${event.name}`);
            void refreshSnapshot();
            void consoleApi
              .getQueue(event.device_id)
              .then((res) => {
                setQueuesByDevice((prev) => ({ ...prev, [event.device_id]: res.items }));
                bumpTimelineRevision();
              })
              .catch(() => {});
            break;

          case 'schedule_missed':
            notify(event.reason ? `计划没有执行：${event.name}。${event.reason}` : `错过的计划：${event.name}（${event.missed_at}）`, true);
            void consoleApi
              .listSchedules()
              .then((next) => {
                setSchedules(next);
                bumpTimelineRevision();
              })
              .catch(() => {});
            break;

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
    return disconnect;
  }, [authChecked, isPaired, notify, refreshSnapshot]);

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

  const handleLogsOpenChange = (open: boolean) => {
    setLogsOpen(open);
    if (!isPhone) writeLogsOpenPreference(open);
  };

  const runDeviceOp = async (deviceId: string, fn: () => Promise<void>) => {
    setBusyDeviceId(deviceId);
    try {
      await fn();
    } catch (err) {
      notify(formatActionableError(err), true);
    } finally {
      setBusyDeviceId(null);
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

  const handleDeviceControl = async (
    deviceId: string,
    action: 'start' | 'pause' | 'resume' | 'stop' | 'skip',
  ) => {
    await runDeviceOp(deviceId, async () => {
      await consoleApi.controlDevice(deviceId, action);
      await refreshSnapshot();
    });
  };

  const handleToggleSafeMode = async (device: Device, next: boolean) => {
    await runDeviceOp(device.id, async () => {
      await consoleApi.updateDevice(device.id, { safe_mode: next });
      await refreshSnapshot();
      notify(next ? '已开启安全试运行' : '已关闭安全试运行');
    });
  };

  const handleQuickRun = async (
    device: Device,
    action: QuickActionConfig,
    count: number,
  ) => {
    const wasIdle = device.worker?.state === 'idle';
    await runDeviceOp(device.id, async () => {
      await consoleApi.enqueue(device.id, { task: action.task_key, times: count });
      const current = latestDevices.current.find((entry) => entry.id === device.id);
      if (wasIdle && current?.worker?.state === 'idle') {
        await consoleApi.controlDevice(device.id, 'start');
        notify(`已加入并开始「${action.label}」`);
      } else {
        notify(`已加入排队「${action.label}」`);
      }
      await refreshDeviceData(device.id);
      await refreshSnapshot();
    });
  };

  const handleEnqueue = async (
    deviceId: string,
    task: string,
    times: number | null,
    options?: Record<string, unknown>,
  ) => {
    await runDeviceOp(deviceId, async () => {
      await consoleApi.enqueue(deviceId, { task, times, options });
      await refreshDeviceData(deviceId);
      bumpTimelineRevision();
      notify('已加入任务队列');
    });
  };

  const handleReorderQueue = async (deviceId: string, orderedIds: string[]) => {
    await runDeviceOp(deviceId, async () => {
      const res = await consoleApi.reorderQueue(deviceId, orderedIds);
      setQueuesByDevice((prev) => ({ ...prev, [deviceId]: res.items }));
      bumpTimelineRevision();
    });
  };

  const handleRemoveQueueItem = async (deviceId: string, itemId: string) => {
    await runDeviceOp(deviceId, async () => {
      const res = await consoleApi.removeQueueItem(deviceId, itemId);
      setQueuesByDevice((prev) => ({ ...prev, [deviceId]: res.items }));
      bumpTimelineRevision();
    });
  };

  const handleRetryQueueItem = async (deviceId: string, itemId: string) => {
    await runDeviceOp(deviceId, async () => {
      const res = await consoleApi.retryQueueItem(deviceId, itemId);
      setQueuesByDevice((prev) => ({ ...prev, [deviceId]: res.items }));
      bumpTimelineRevision();
    });
  };

  const handleClearQueue = async (deviceId: string, onlyFinished: boolean) => {
    await runDeviceOp(deviceId, async () => {
      const res = await consoleApi.clearQueue(deviceId, onlyFinished);
      setQueuesByDevice((prev) => ({ ...prev, [deviceId]: res.items }));
      bumpTimelineRevision();
    });
  };

  const handleApplyPreset = async (deviceId: string, presetId: string) => {
    await runDeviceOp(deviceId, async () => {
      const res = await consoleApi.applyPreset(deviceId, presetId);
      setQueuesByDevice((prev) => ({ ...prev, [deviceId]: res.items }));
      bumpTimelineRevision();
      notify('预设已加入队列');
    });
  };

  const handleSavePreset = async (name: string, items: PresetItemSpec[]) => {
    try {
      await consoleApi.savePreset({ name, items });
      await refreshSnapshot();
      notify(`已保存预设「${name}」`);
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
      setCapturingId(deviceId);
      try {
        const res = await consoleApi.captureScreenshot(deviceId);
        if (res.captured) {
          setScreenshotVersions((prev) => ({ ...prev, [deviceId]: Date.now() }));
          setDevices((prev) => prev.map((device) => device.id === deviceId ? {
            ...device, worker: { ...device.worker, has_screenshot: true, last_screenshot_at: res.captured_at },
          } : device));
        } else {
          notify(formatActionableError(res.reason || res.message, '暂时无法获取画面，请稍后重试。'));
        }
      } catch (err) {
        notify(formatActionableError(err, '刷新画面失败'), true);
      } finally {
        setCapturingId((curr) => (curr === deviceId ? null : curr));
      }
    },
    [notify],
  );

  const handleClearLogs = async (deviceId: string) => {
    try {
      await consoleApi.clearLogs(deviceId);
      pendingLogs.current[deviceId] = [];
      setLogsByDevice((prev) => ({ ...prev, [deviceId]: [] }));
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const selectedDevice =
    devices.find((d) => d.id === selectedDeviceId) ?? devices[0] ?? null;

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
  const deviceSelectOptions = devices.map((dev) => ({
    value: dev.id,
    label: dev.name,
  }));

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
                  {devices.length > 1 && (
                    <div className="phone-header-device-select">
                      <Suspense fallback={null}>
                        <LazyMobileDeviceSelector
                          options={deviceSelectOptions}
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
                setSideNavCollapsed={setSideNavCollapsed} />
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
                <Button label="重新加载" size="sm" variant="secondary" onClick={refreshSnapshot} />
              }
            />
          </div>
        )}

        {loading && devices.length === 0 ? (
          <div role="status" className="console-muted" style={{ padding: 24 }}>
            正在加载控制台…
          </div>
        ) : (
          <>
            {page === 'home' && (
              <Suspense fallback={<div role="status">正在加载设备工作台…</div>}>
              <LazyHomeView
                devices={devices}
                selectedDevice={selectedDevice}
                tasks={tasks}
                presets={presets}
                queuesByDevice={queuesByDevice}
                logsByDevice={logsByDevice}
                uiConfig={uiConfig}
                dismissedTips={dismissedTips}
                onDismissTip={handleDismissTip}
                logsOpen={logsOpen}
                onLogsOpenChange={handleLogsOpenChange}
                screenshotVersions={screenshotVersions}
                capturingId={capturingId}
                busyDeviceId={busyDeviceId}
                isPhone={isPhone}
                canAdmin={canAdmin}
                timelineRevision={timelineRevision}
                onOpenTimeline={openScheduleTimeline}
                onSelectDevice={setSelectedDeviceId}
                onOpenGuideDeviceStep={() => handleOpenGuideAtStep(1)}
                onGlobalControl={handleGlobalControl}
                onDeviceControl={handleDeviceControl}
                onToggleSafeMode={handleToggleSafeMode}
                onQuickRun={handleQuickRun}
                onEnqueue={handleEnqueue}
                onReorderQueue={handleReorderQueue}
                onRemoveQueueItem={handleRemoveQueueItem}
                onRetryQueueItem={handleRetryQueueItem}
                onClearQueue={handleClearQueue}
                onApplyPreset={handleApplyPreset}
                onSavePreset={handleSavePreset}
                onDeletePreset={handleDeletePreset}
                onCaptureScreenshot={handleCaptureScreenshot}
                onClearLogs={handleClearLogs}
              />
              </Suspense>
            )}

            {page === 'schedules' && (
              <Suspense
                fallback={
                  <div className="console-muted" style={{ padding: 24 }}>
                    正在加载计划页面…
                  </div>
                }
              >
                <LazySchedulesView
                  devices={devices}
                  tasks={tasks}
                  presets={presets}
                  schedules={schedules}
                  queuesByDevice={queuesByDevice}
                  initialTab={schedulesTab}
                  tabResetKey={schedulesOpenNonce}
                  timelineRevision={timelineRevision}
                  uiConfig={uiConfig}
                  dismissedTips={dismissedTips}
                  onDismissTip={handleDismissTip}
                  onRefresh={refreshSnapshot}
                  onNotify={notify}
                  onReorderQueue={handleReorderQueue}
                  onRemoveQueueItem={handleRemoveQueueItem}
                />
              </Suspense>
            )}

            {page === 'history' && (
              <Suspense
                fallback={
                  <div className="console-muted" style={{ padding: 24 }}>
                    正在加载记录页面…
                  </div>
                }
              >
                <LazyHistoryView onNotify={notify} />
              </Suspense>
            )}

            {page === 'settings' && (
              <Suspense
                fallback={
                  <div className="console-muted" style={{ padding: 24 }}>
                    正在加载设置页面…
                  </div>
                }
              >
                <LazySettingsView
                  devices={devices}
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
          {NAV_ITEMS.map((item) => {
            const active = page === item.key;
            const icon =
              item.key === 'home' ? (
                <Home size={20} />
              ) : item.key === 'schedules' ? (
                <CalendarClock size={20} />
              ) : item.key === 'history' ? (
                <History size={20} />
              ) : (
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
                {icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      )}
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
      <ToastViewport position="bottomEnd" maxVisible={4} />
      <ConsoleShell themeMode={themeMode} onToggleTheme={handleToggleTheme} />
    </Theme>
  );
}

export default App;
