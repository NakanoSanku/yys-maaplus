import { Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react';
import { AppShell } from '@astryxdesign/core/AppShell';
import { Button } from '@astryxdesign/core/Button';
import type { SelectorOptionType } from '@astryxdesign/core/Selector';
import { useToast } from '@astryxdesign/core/Toast';
import type { ThemeMode } from '@astryxdesign/core/theme';
import { LayoutGrid, Settings } from 'lucide-react';
import { consoleApi } from './api/client';
import { withQueueCount } from './hooks/consoleAppState';
import { useConsoleSocket } from './hooks/useConsoleSocket';
import { useHashNavigation } from './hooks/useHashNavigation';
import { useFleetActions, type ApprovalDialog } from './hooks/useFleetActions';
import { useConsoleAuth } from './hooks/useConsoleAuth';
import { consoleCommands, useCommandPalette } from './hooks/useCommandPalette';
import type {
  Device,
  QueueItem,
  QueuePreset,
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
import { DesktopSideNav, MobileBottomNav, TopNavBar, FLEET_OVERVIEW_OPTION,
  MANAGE_DEVICES_OPTION, type PageKey } from './components/ConsoleNavigation';
import { useBreakpoint } from './hooks/useBreakpoint';
import { createConsoleLogStore } from './hooks/useConsoleLogs';
import { createDeviceResourceStore } from './hooks/useDeviceResource';
import { RosterCatalogContext, createRosterCatalogStore } from './hooks/useDeviceRosterCatalog';
import { TaskDefaultsContext, createTaskDefaultsStore } from './hooks/useDeviceTaskDefaults';
import { OnboardingWizard } from './views/OnboardingWizard';
import { deviceStateMeta, formatActionableError } from './utils/labels';
import { safetyLabel } from './utils/safetyLabels';
import { presetItemsFromQueue, type PlanQueueSource } from './utils/queuePlans';
import { CountdownRadar } from './components/CountdownRadar';
import { CommandPalette } from './components/CommandPalette';
import { BrowserAlerts } from './components/BrowserAlerts';
import { ReleaseInfo } from './components/ReleaseInfo';
import { FleetOverview } from './views/FleetOverview';
import { HomeView } from './views/HomeView';
import type { ScheduleIntent } from './views/SchedulesView';

const LazySchedulesView = lazy(() => import('./views/SchedulesView'));
const LazyTaskPlansView = lazy(() => import('./views/TaskPlansView'));
const LazyRunHistoryView = lazy(() => import('./views/RunHistoryView'));
const LazySettingsView = lazy(() => import('./views/SettingsView'));
const LazyPairingGate = lazy(() => import('./components/PairingGate'));

const EMPTY_SCHEDULES: SchedulesState = {
  rules: [],
  missed: [],
};

interface ConsoleShellProps {
  themeMode: ThemeMode;
  onToggleTheme: () => void;
}

export function ConsoleShell({ themeMode, onToggleTheme }: ConsoleShellProps) {
  const toast = useToast();
  const { isPhone } = useBreakpoint();
  const [devices, setDevices] = useState<Device[]>([]);
  const latestDevices = useRef(devices);
  latestDevices.current = devices;
  const {
    page, setPage, navigationDirty, updateNavigationDirty, pendingNavigation, setPendingNavigation, guardNavigation,
    activeHash, selectedDeviceId, setSelectedDeviceId, fleetSelected, setFleetSelected, logSelection, setLogSelection,
  } = useHashNavigation(devices.length, latestDevices);
  const [fleetRemote, setFleetRemote] = useState('');
  useEffect(() => { if (!fleetSelected && fleetRemote) setFleetRemote(''); }, [fleetSelected, fleetRemote]);
  const [sideNavCollapsed, setSideNavCollapsed] = useState(false);
  const { paletteOpen, setPaletteOpen, browserAlertsOpen, setBrowserAlertsOpen, releaseInfoOpen, setReleaseInfoOpen } = useCommandPalette();
  const [queueAccounts, setQueueAccounts] = useState<Record<string, string>>({});

  const [wsConnected, setWsConnected] = useState(false);
  const connectedRef = useRef(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const {
    authState, setAuthState, authChecked, pairError, setPairError, pairBusy,
    isRemote, isPaired, canAdmin, handleSubmitPairToken, handleRetryAuth,
  } = useConsoleAuth(setLoading);

  const [tasks, setTasks] = useState<TaskCatalogEntry[]>([]);
  const [presets, setPresets] = useState<QueuePreset[]>([]);
  const [schedules, setSchedules] = useState<SchedulesState>(EMPTY_SCHEDULES);
  const [notificationsRevision, bumpNotificationsRevision] = useState(0);
  const [importedTaskConfigsRevision, bumpImportedTaskConfigsRevision] = useState(0);
  const [queuesByDevice, setQueuesByDevice] = useState<Record<string, QueueItem[]>>({});

  const [rosterCatalogs] = useState(createRosterCatalogStore);
  const [taskDefaults] = useState(createTaskDefaultsStore);
  const [runHistory] = useState(() => createDeviceResourceStore(
    async (deviceId, signal) => (await consoleApi.getDeviceHistory(deviceId, signal)).items,
    (device: Device) => device.identity || device.serial,
  ));

  const liveWorkers = useRef(new Map<string, WorkerSnapshot>());
  const liveHolds = useRef(new Map<string, Device['manual_hold']>());
  const snapshotGeneration = useRef(0);
  const currentQueues = useRef(queuesByDevice);
  const presetRevision = useRef(0);
  const scheduleRevision = useRef(0);

  const [scheduleIntent, setScheduleIntent] = useState<ScheduleIntent>();
  const [planQueueSource, setPlanQueueSource] = useState<PlanQueueSource>();
  const scheduleIntentNonce = useRef(0);
  const [failureImage, setFailureImage] = useState<FailureScreenshotSource>();
  const [screenshotVersions, setScreenshotVersions] = useState<Record<string, string>>({});
  const [screenshotErrors, setScreenshotErrors] = useState<Record<string, string>>({});
  const capturesInFlight = useRef(new Set<string>());
  const [capturingDevices, setCapturingDevices] = useState(() => new Set<string>());
  const [busyDevices, setBusyDevices] = useState(() => new Map<string, number>());

  const [approvalDialog, setApprovalDialog] = useState<ApprovalDialog | null>(null);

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

  const navigate = useCallback((next: PageKey) => guardNavigation(() => {
    setScheduleIntent(undefined);
    setPlanQueueSource(undefined);
    setFleetSelected(false);
    setPage(next);
  }), [guardNavigation]);

  useEffect(() => {
    if (isPaired) return;
    setFailureImage(undefined);
    rosterCatalogs.syncDevices([]);
    taskDefaults.syncDevices([]);
    runHistory.syncDevices([]);
  }, [isPaired, rosterCatalogs, taskDefaults, runHistory]);

  const selectedDevice = devices.find((d) => d.id === selectedDeviceId) ?? devices[0] ?? null;
  const hasFleet = devices.length > 1;
  const fleetVisible = hasFleet && page === 'home' && fleetSelected;
  useEffect(() => {
    if (devices.length === 1) setFleetSelected(false);
  }, [devices.length]);
  const logDeviceId = selectedDevice?.id ?? '';
  useEffect(() => {
    if (!logDeviceId) return;
    setLogSelection((selection) => selection?.deviceId === logDeviceId ? selection : undefined);
  }, [logDeviceId]);
  const activeLogSelection = logSelection?.deviceId === logDeviceId ? logSelection : undefined;
  const logRunId = activeLogSelection?.allRuns ? '' : (activeLogSelection?.focus?.runId ?? '');
  const [logStore] = useState(createConsoleLogStore);
  useEffect(() => () => logStore.dispose(), [logStore]);

  const refreshSnapshot = useConsoleSocket({
    authChecked, isPaired, connectedRef, snapshotGeneration, scheduleRevision, presetRevision,
    currentQueues, liveHolds, liveWorkers, latestDevices, logStore, rosterCatalogs, taskDefaults, runHistory,
    setLoadError, setTasks, setDevices, setSelectedDeviceId, setAuthState, setPairError, setLoading,
    setWsConnected, bumpImportedTaskConfigsRevision, bumpNotificationsRevision, setFailureImage,
    setLogSelection, replacePresets, replaceSchedules, replaceQueues, updateQueue, navigate, notify, toast,
  });

  const {
    handleDeviceControl, handleDismissManual, handleGlobalControl,
    handleQuickRun, handleApplyPresetAndRun, handleSavePreset,
    handleDeletePreset, handleReorderQueue, handleMoveQueueItem,
    handleRemoveQueueItem, handleRetryQueueItem, handleSetQueueLoop,
    handleUpdateQueueItem, handleRounds, handleRemaining,
    handleClearQueue, handleScreenAction, handleApproveConfig,
    handleConfirmApproval,
  } = useFleetActions({
    currentQueues, connectedRef, liveHolds, liveWorkers, latestDevices, presetRevision, taskDefaults, tasks,
    presets, capturesInFlight, approvalDialog, setDevices, setBusyDevices, setPresets, setSchedules, setApprovalDialog,
    setCapturingDevices, setScreenshotVersions, setScreenshotErrors, updateQueue, refreshSnapshot, notify,
  });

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

  const radar = <CountdownRadar devices={devices} rules={schedules.rules} run={async (rule) => {
    try {
      await consoleApi.runScheduleNow(rule);
      await refreshSnapshot();
      notify('已提前执行定时任务');
    } catch (error) { notify(formatActionableError(error), true); }
  }} />;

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

  const selectedQueue = selectedDevice ? (queuesByDevice[selectedDevice.id] ?? []) : [];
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
  const openDevice = (deviceId: string) => guardNavigation(() => {
    setFleetSelected(false);
    setSelectedDeviceId(deviceId);
  });
  const openFleet = () => guardNavigation(() => { setPage('home'); setFleetSelected(true); });
  const chooseQueueAccount = (deviceId: string, accountId: string) => {
    setQueueAccounts((current) => ({ ...current, [deviceId]: accountId }));
  };
  const commands = consoleCommands({
    devices, selectedDevice, canAdmin, busyDevices, queueAccounts, presets, tasks, navigate, guardNavigation,
    setPage, setFleetSelected, setSelectedDeviceId, setBrowserAlertsOpen, setReleaseInfoOpen, chooseQueueAccount,
    handleScreenAction, handleDeviceControl, handleApplyPresetAndRun, handleQuickRun,
  });

  return (
    <TaskDefaultsContext.Provider value={taskDefaults}>
      <RosterCatalogContext.Provider value={rosterCatalogs}>
        <AppShell
          className="yys-app"
          variant="elevated"
          sideNav={isPhone ? undefined : <DesktopSideNav page={page} navigate={navigate}
            sideNavCollapsed={sideNavCollapsed} setSideNavCollapsed={setSideNavCollapsed} />}
          mobileNav={isPhone ? false : undefined}
          topNav={<TopNavBar brandStatus={brandStatus} selectedDevice={selectedDevice} deviceCount={devices.length}
            isPhone={isPhone} fleetVisible={fleetVisible} deviceOptions={deviceOptions} navigate={navigate} openFleet={openFleet}
            openDevice={openDevice} handleGlobalControl={handleGlobalControl} handleDeviceControl={handleDeviceControl}
            handleDismissManual={handleDismissManual} selectedQueue={selectedQueue} busyDevices={busyDevices}
            onOpenPalette={() => setPaletteOpen(true)} themeMode={themeMode} onToggleTheme={onToggleTheme} />}
          contentPadding={0}
        >
          {hasFleet && (
            <nav className="yys-device-pills" aria-label="模拟器工作区">
              <Button size="sm" variant={fleetVisible ? 'primary' : 'secondary'} label="全部总览" onClick={openFleet} />
              {devices.map((device) => <Button key={device.id} size="sm"
                label={device.name} variant={!fleetVisible && device.id === selectedDeviceId ? 'secondary' : 'ghost'}
                icon={<span className={`yys-status-dot tone-${deviceStateMeta(device).tone}`} />}
                endContent={device.manual_hold || device.last_error ? <span aria-label="异常或挂起数量">{Number(Boolean(device.manual_hold)) + Number(Boolean(device.last_error))}</span> : undefined}
                onClick={() => openDevice(device.id)} />)}
            </nav>
          )}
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
              <FleetOverview onFocusRemote={(id)=>{setFleetRemote(id);openDevice(id);}} isPhone={isPhone} devices={devices} busyDevices={busyDevices}
                onSelectDevice={openDevice} onControl={handleDeviceControl} onGlobal={handleGlobalControl}
                onApply={handleApplyPresetAndRun} presets={presets} radar={radar} onDismiss={handleDismissManual}
                onFailure={async (dev) => {
                  try {
                    const { items } = await consoleApi.getDeviceHistory(dev.id);
                    const last = items.find((row) => row.status === 'failed');
                    const shot = last && failureScreenshotSource(dev.id, last.run_id, last.report_path);
                    if (shot) setFailureImage(shot);
                    else {
                      openDevice(dev.id);
                      setLogSelection({ deviceId: dev.id, focus: { runId: last?.run_id, task: last?.task_name || '', problemsOnly: true }, allRuns: !last?.run_id });
                    }
                  } catch (error) { notify(formatActionableError(error), true); }
                }} />
            ) : page === 'home' ? (
              <HomeView initialFullscreenDevice={fleetRemote}
                devices={devices}
                selectedDevice={selectedDevice}
                queueAccount={selectedDevice ? queueAccounts[selectedDevice.id] || '' : ''}
                onQueueAccountChange={chooseQueueAccount}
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
                logStore={logStore}
                logFocus={activeLogSelection?.focus}
                logRunId={logRunId}
                onShowAllLogRuns={() => {
                  setLogSelection({ deviceId: logDeviceId, allRuns: true });
                  const hash = new URLSearchParams({ page: 'home', device: logDeviceId });
                  window.history.replaceState(null, '', '#' + hash);
                  activeHash.current = window.location.hash;
                }}
                onDeviceConnected={async (devId) => {
                  await refreshSnapshot();
                  if (devId) setSelectedDeviceId(devId);
                }}
                onQuickRun={handleQuickRun}
                onContinueManual={(id, run) => void handleDeviceControl(id, 'start', run)}
                onDismissManual={(id, run) => void handleDismissManual(id, run)}
                onApplyPresetAndRun={handleApplyPresetAndRun}
                onSaveQueueAsPlan={openPlanFromQueue}
                onReorderQueue={handleReorderQueue}
                onMoveQueueItem={handleMoveQueueItem}
                onRemoveQueueItem={handleRemoveQueueItem}
                onRetryQueueItem={handleRetryQueueItem}
                onClearQueue={handleClearQueue} onRounds={handleRounds} onEndLoops={(id) => handleRounds(id)} onRemaining={handleRemaining}
                onCreateSchedule={(deviceId, item) => openScheduleIntent({ type: 'create', deviceId, taskKey: item.task, times: item.times,
                  accountId: item.account_id, options: item.options, nonce: ++scheduleIntentNonce.current })}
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
                  squadDevices={canAdmin ? devices : undefined}
                  onSquadLaunched={() => { notify('协作组队正在等待成员就位'); void refreshSnapshot(); }}
                  queue={selectedQueue}
                  tasks={tasks}
                  presets={presets}
                  rules={schedules.rules}
                  queueSource={planQueueSource}
                  isPhone={isPhone}
                  deviceBusy={Boolean(selectedDevice && busyDevices.has(selectedDevice.id))}
                  onSave={handleSavePreset}
                  onDelete={handleDeletePreset}
                  onApply={(deviceId, presetId, accountId) => handleApplyPresetAndRun(deviceId, presetId, false, accountId)}
                  onEditSchedule={(ruleId) => openScheduleIntent({ type: 'edit', ruleId, nonce: ++scheduleIntentNonce.current })}
                  onSchedulePreset={(presetId) => { if (selectedDevice) openScheduleIntent({ type: 'create', targetType: 'preset', deviceId: selectedDevice.id,
                    taskKey: presetId, times: null, options: {}, nonce: ++scheduleIntentNonce.current }); }}
                  onNavigationDirty={updateNavigationDirty}
                  onQueueSourceConsumed={() => setPlanQueueSource(undefined)}
                  onNotify={notify}
                />
              </Suspense>
            ) : page === 'schedules' ? (
              <Suspense fallback={<LoadingState>正在加载定时…</LoadingState>}>
                <LazySchedulesView canAdmin={canAdmin}
                  devices={devices}
                  selectedDeviceId={selectedDevice?.id ?? ''}
                  tasks={tasks}
                  presets={presets}
                  schedules={schedules}
                  isPhone={isPhone}
                  intent={scheduleIntent} radar={radar}
                  onNavigationDirty={updateNavigationDirty}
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
                  history={runHistory} devices={devices} onRemaining={handleRemaining} onReplay={(id, item) =>
                    handleQuickRun(id, item.task, item.run_parameters?.times ?? item.times, item.options, true, item.account_id)}
                  isPhone={isPhone}
                  canAdmin={canAdmin}
                  onOpenLogs={(runId, task, id) => {
                    if (id) openDevice(id);
                    setLogSelection({ deviceId: id || logDeviceId, focus: { runId, task: task ?? '', problemsOnly: false }, allRuns: false });
                    navigate('home');
                  }}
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
                  onSelectDevice={openDevice}
                  onDirtyChange={updateNavigationDirty}
                  onRunRosterSync={async (devId, accountId) => {
                    await handleQuickRun(devId, 'roster_catalog', null, undefined, true, accountId);
                  }}
                  onNotify={notify}
                />
              </Suspense>
            )}
          </div>
        </AppShell>

        {isPhone && <MobileBottomNav page={page} navigate={navigate} />}
        <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} commands={commands} />
        <BrowserAlerts open={browserAlertsOpen} onOpenChange={setBrowserAlertsOpen} />
        <ReleaseInfo open={releaseInfoOpen} onOpenChange={setReleaseInfoOpen} />
        <ResponsiveConfirm isOpen={Boolean(pendingNavigation)} onOpenChange={(open) => { if (!open) setPendingNavigation(null); }}
          title="放弃未保存的修改？" description="离开后需要重新填写当前草稿。" actionLabel="放弃并离开"
          cancelLabel="继续编辑" actionVariant="destructive" onAction={() => {
            navigationDirty.current = false;
            setPendingNavigation(null);
            pendingNavigation?.();
          }} />
        {failureImage && (
          <FailureScreenshotDialog
            key={failureImage.url}
            source={failureImage}
            isPhone={isPhone}
            onClose={() => setFailureImage(undefined)}
          />
        )}

        {authState?.can_admin && !loading && <OnboardingWizard devices={devices} selectedDevice={selectedDevice} isPhone={isPhone}
          onConnected={async (id) => { await refreshSnapshot(); setSelectedDeviceId(id); }}
          onTrial={(id) => handleQuickRun(id, 'mail', 1)} />}

        <ResponsiveConfirm
          isOpen={Boolean(approvalDialog)}
          onOpenChange={(open) => {
            if (!open && !approvalDialog?.submitting) setApprovalDialog(null);
          }}
          title="确认允许自动操作"
          description={
            approvalDialog
              ? `当前配置文件启用了以下自动操作，首次使用需确认一次：\n${approvalDialog.warnings
                  .map((warning) => `• ${safetyLabel(warning)}`)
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
