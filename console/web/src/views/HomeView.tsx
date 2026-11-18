import { Suspense, lazy, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Collapsible } from '@astryxdesign/core/Collapsible';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { Switch } from '@astryxdesign/core/Switch';
import { CalendarClock, ChevronDown, Maximize2, Monitor, MonitorSmartphone, RefreshCw, ScrollText } from 'lucide-react';
import { consoleApi } from '../api/client';
import type {
  Device,
  LogEntry,
  PresetItemSpec,
  QueueEdit,
  QueueItem,
  QueuePreset,
  TaskCatalogEntry,
  UiConfig,
  UpcomingSchedule,
  WorkerSnapshot,
} from '../api/types';
import { ControlsBar } from '../components/ControlsBar';
import { MobileDeviceSelector } from '../components/MobileDeviceSelector';
import { DEFAULT_PHONE_QUEUE_FILTERS, QueuePanel, type PhoneQueueFilters, type QueuePanelHandle } from '../components/QueuePanel';
import type { LogFocus } from '../components/VirtualizedLogPane';
import { ContextualTip } from '../guide/ContextualTip';
import type { TipId } from '../guide/defaults';
import { useBreakpoint } from '../hooks/useBreakpoint';
import type { LogHistoryState } from '../hooks/useConsoleLogs';
const LazyMultiDeviceOverview = lazy(() => import('../components/MultiDeviceOverview'));

const LazyLogPane = lazy(() => import('../components/VirtualizedLogPane'));
const LazyMobileLogDrawer = lazy(() => import('../components/MobileLogDrawer'));
const LazyScreenshotFullscreenDialog = lazy(
  () => import('../components/ScreenshotFullscreenDialog'),
);

export interface HomeViewProps {
  devices: Device[];
  selectedDevice: Device | null;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  queuesByDevice: Record<string, QueueItem[]>;
  logsByDevice: Record<string, LogEntry[]>;
  logHistory?: LogHistoryState;
  logFocus?: LogFocus;
  logRunId?: string;
  onShowAllLogRuns?: () => void;
  uiConfig: UiConfig;
  dismissedTips: Set<TipId>;
  onDismissTip: (tipId: TipId) => void;
  logsOpen: boolean;
  logsInDrawer?: boolean;
  onLogsOpenChange: (open: boolean, focus?: LogFocus) => void;
  screenshotVersions: Record<string, string>;
  screenshotErrors?: Record<string, string>;
  capturingId: string | null;
  busyDeviceId: string | null;
  isPhone?: boolean;
  canAdmin?: boolean;
  onSelectDevice: (deviceId: string) => void;
  onOpenGuideDeviceStep: () => void;
  onGlobalControl: (action: 'start' | 'pause' | 'resume' | 'stop' | 'skip') => Promise<void> | void;
  onDeviceControl: (
    deviceId: string,
    action: 'start' | 'pause' | 'resume' | 'stop' | 'skip',
  ) => Promise<void> | void;
  onToggleSafeMode: (device: Device, next: boolean) => Promise<void> | void;
  onEnqueue: (
    deviceId: string,
    task: string,
    times: number | null,
    options?: Record<string, unknown>,
    inlineFeedback?: boolean,
  ) => Promise<QueueItem | void> | void;
  onReorderQueue: (deviceId: string, orderedIds: string[]) => Promise<void> | void;
  onMoveQueueItem?: (deviceId: string, itemId: string, position: number) => Promise<void> | void;
  onPrioritizeQueueItem?: (deviceId: string, itemId: string) => Promise<void> | void;
  onRemoveQueueItem: (deviceId: string, itemId: string) => Promise<void> | void;
  onRetryQueueItem: (deviceId: string, itemId: string) => Promise<boolean | void> | void;
  onUpdateQueueItem?: (deviceId: string, itemId: string, patch: QueueEdit) => Promise<QueueItem | void> | void;
  onRepeatQueue?: (deviceId: string, itemIds: string[], rounds: number) => Promise<void> | void;
  onEndQueueLoops?: (deviceId: string) => Promise<void> | void;
  onClearQueue: (deviceId: string, onlyFinished: boolean) => Promise<void> | void;
  onApplyPreset: (deviceId: string, presetId: string) => Promise<QueueItem | void> | void;
  onSavePreset: (name: string, items: PresetItemSpec[], rounds?: number) => Promise<void> | void;
  onDeletePreset: (presetId: string) => Promise<void> | void;
  onCaptureScreenshot: (deviceId: string) => Promise<void> | void;
  onClearLogs: (deviceId: string) => Promise<void> | void;
  nextSchedule?: UpcomingSchedule;
  onLocateSchedule?: (schedule: UpcomingSchedule) => void;
  schedulesSection?: ReactNode;
}

function formatShortTime(ts?: string): string {
  if (!ts) return '';
  const idx = ts.indexOf('T');
  return idx >= 0 ? ts.slice(idx + 1, idx + 9) : ts.slice(0, 8);
}

export function HomeView({
  devices,
  selectedDevice,
  tasks,
  presets,
  queuesByDevice,
  logsByDevice,
  logHistory,
  logFocus,
  logRunId,
  onShowAllLogRuns,
  uiConfig,
  dismissedTips,
  onDismissTip,
  logsOpen,
  logsInDrawer,
  onLogsOpenChange,
  screenshotVersions,
  screenshotErrors,
  capturingId,
  busyDeviceId,
  isPhone: isPhoneProp,
  canAdmin = true,
  onSelectDevice,
  onOpenGuideDeviceStep,
  onGlobalControl,
  onDeviceControl,
  onToggleSafeMode,
  onEnqueue,
  onReorderQueue,
  onMoveQueueItem,
  onPrioritizeQueueItem,
  onRemoveQueueItem,
  onRetryQueueItem,
  onUpdateQueueItem,
  onRepeatQueue,
  onEndQueueLoops,
  onClearQueue,
  onApplyPreset,
  onSavePreset,
  onDeletePreset,
  onCaptureScreenshot,
  onClearLogs,
  nextSchedule,
  onLocateSchedule,
  schedulesSection,
}: HomeViewProps) {
  const breakpoint = useBreakpoint();
  const isPhone = isPhoneProp ?? breakpoint.isPhone;
  const logDrawerOpen = logsOpen && (logsInDrawer ?? isPhone);
  const inlineLogsOpen = logsOpen && !logDrawerOpen;
  const [autoRefreshScreen, setAutoRefreshScreen] = useState(false);
  const [phonePreviewOpen, setPhonePreviewOpen] = useState(false);
  const [fullscreenShotOpen, setFullscreenShotOpen] = useState(false);
  const [taskPickerDeviceId, setTaskPickerDeviceId] = useState<string | null>(null);
  const [phoneQueueFilters, setPhoneQueueFilters] = useState(() => new Map<string, PhoneQueueFilters>());
  const workspaceRef = useRef<HTMLDivElement>(null);
  const phoneScrollByDevice = useRef(new Map<string, number>());
  const phoneScrollTarget = useRef<string | null>(null);
  const logsRef = useRef<HTMLDivElement>(null);
  const queueRef = useRef<QueuePanelHandle>(null);
  const longPressTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const longPressTriggeredRef = useRef(false);
  const pressOriginRef = useRef<{ x: number; y: number } | null>(null);

  const activeDeviceId = selectedDevice?.id ?? devices[0]?.id ?? '';
  const previewVisible = !isPhone || phonePreviewOpen || fullscreenShotOpen;

  useEffect(() => setTaskPickerDeviceId(null), [activeDeviceId]);

  const selectPhoneDevice = (deviceId: string) => {
    if (deviceId === activeDeviceId) return;
    const scroller = workspaceRef.current?.closest<HTMLElement>('#astryx-app-shell-main');
    if (scroller) {
      phoneScrollByDevice.current.set(activeDeviceId, scroller.scrollTop);
      phoneScrollTarget.current = deviceId;
    }
    onSelectDevice(deviceId);
  };

  useLayoutEffect(() => {
    if (!isPhone || phoneScrollTarget.current !== activeDeviceId) return;
    phoneScrollTarget.current = null;
    const scroller = workspaceRef.current?.closest<HTMLElement>('#astryx-app-shell-main');
    if (scroller) scroller.scrollTop = phoneScrollByDevice.current.get(activeDeviceId) ?? 0;
  }, [activeDeviceId, isPhone]);

  useEffect(() => {
    if (!autoRefreshScreen || !activeDeviceId || !previewVisible) return;
    let timer: number | undefined;
    const capture = () => {
      if (!document.hidden) void onCaptureScreenshot(activeDeviceId);
    };
    const updateTimer = () => {
      window.clearInterval(timer);
      if (document.hidden) return;
      capture();
      timer = window.setInterval(capture, 5000);
    };
    updateTimer();
    document.addEventListener('visibilitychange', updateTimer);
    return () => {
      document.removeEventListener('visibilitychange', updateTimer);
      window.clearInterval(timer);
    };
  }, [autoRefreshScreen, activeDeviceId, previewVisible, onCaptureScreenshot]);

  useEffect(() => {
    if (!inlineLogsOpen || !logFocus) return;
    logsRef.current?.focus({ preventScroll: true });
    logsRef.current?.scrollIntoView?.({ block: 'start' });
  }, [inlineLogsOpen, logFocus]);

  useEffect(() => {
    return () => {
      if (longPressTimerRef.current) {
        clearTimeout(longPressTimerRef.current);
      }
    };
  }, []);

  if (devices.length === 0) {
    return (
      <div className="home-empty-container" data-testid="home-empty-state">
        <Card padding={6} variant="default" elevation="low">
          <EmptyState
            icon={<MonitorSmartphone size={40} />}
            title="还没有连接模拟器"
            description={
              canAdmin
                ? '连接一台本地模拟器后，就能在这里一键开始日常、查看实时画面和任务进度。'
                : '当前尚无已配置的模拟器。添加与配置设备涉及本机环境，请在电脑上操作。'
            }
            actions={
              canAdmin ? (
                <Button
                  label="连接模拟器"
                  variant="primary"
                  size="lg"
                  onClick={onOpenGuideDeviceStep}
                />
              ) : undefined
            }
          />
        </Card>
      </div>
    );
  }

  const activeDevice = selectedDevice ?? devices[0];
  const snapshot: WorkerSnapshot = activeDevice.worker ?? {
    device_id: activeDevice.id,
    state: 'idle',
    last_error: activeDevice.last_error || '',
    current_item: null,
    has_screenshot: false,
    last_screenshot_at: '',
  };
  const queue = queuesByDevice[activeDevice.id] ?? [];
  const currentItem = snapshot.current_item;
  const activeQueueItem = isPhone && currentItem ? queue.find((item) =>
    item.id === currentItem.id && item.attempt_id === currentItem.attempt_id
      && (item.status === 'running' || item.status === 'paused'),
  ) : undefined;
  const logs = logHistory?.archive ?? logsByDevice[activeDevice.id] ?? [];
  const nextItem = queue.find((entry) => entry.status === 'pending') ?? null;
  const addTaskInControls = isPhone && snapshot.state === 'idle' && activeDevice.enabled
    && !snapshot.current_item && !nextItem && activeDevice.pending_count === 0 && tasks.length > 0;
  const changeTaskPickerOpen = (open: boolean) => setTaskPickerDeviceId(open ? activeDevice.id : null);
  const openLogs = (task: string, problemsOnly: boolean, runId?: string) => {
    onLogsOpenChange(true, { task, problemsOnly, runId });
  };
  const updatedAt = screenshotVersions[activeDevice.id] ?? snapshot.last_screenshot_at;
  const showScreenshotImg =
    snapshot.has_screenshot || Boolean(screenshotVersions[activeDevice.id]);
  const isBusy = busyDeviceId === activeDevice.id;
  const isCapturing = capturingId === activeDevice.id;
  const screenshotUrl = consoleApi.screenshotUrl(activeDevice.id, updatedAt || 'init');
  const previewUrl = isPhone ? consoleApi.screenshotUrl(activeDevice.id, updatedAt || 'init', true) : screenshotUrl;
  const screenshotError = isCapturing ? '' : (screenshotErrors?.[activeDevice.id] ?? '');
  const lastUpdatedText = updatedAt
    ? `最近更新 ${formatShortTime(updatedAt)}`
    : '点击画面即可抓取最新截图';

  // Ensure at most one contextual tip renders at a time across every breakpoint.
  const eligibleTips: TipId[] = [
    'start_button',
    ...(inlineLogsOpen ? (['logs'] as TipId[]) : []),
  ];
  const activeTipId = eligibleTips.find((tipId) => !dismissedTips.has(tipId)) ?? null;

  const clearLongPress = () => {
    if (longPressTimerRef.current) {
      clearTimeout(longPressTimerRef.current);
      longPressTimerRef.current = null;
    }
    pressOriginRef.current = null;
  };

  const handleScreenshotPointerDown = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (!showScreenshotImg) return;
    longPressTriggeredRef.current = false;
    pressOriginRef.current = { x: e.clientX, y: e.clientY };
    clearLongPress();
    pressOriginRef.current = { x: e.clientX, y: e.clientY };
    longPressTimerRef.current = setTimeout(() => {
      longPressTriggeredRef.current = true;
      longPressTimerRef.current = null;
      setFullscreenShotOpen(true);
    }, 500);
  };

  const handleScreenshotPointerMove = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (!pressOriginRef.current || !longPressTimerRef.current) return;
    const dx = Math.abs(e.clientX - pressOriginRef.current.x);
    const dy = Math.abs(e.clientY - pressOriginRef.current.y);
    if (dx > 10 || dy > 10) {
      clearLongPress();
    }
  };

  const handleScreenshotClick = () => {
    if (longPressTriggeredRef.current) {
      longPressTriggeredRef.current = false;
      return;
    }
    if (isPhone && showScreenshotImg) {
      setFullscreenShotOpen(true);
    } else {
      void onCaptureScreenshot(activeDevice.id);
    }
  };

  const togglePhonePreview = () => {
    setPhonePreviewOpen(!phonePreviewOpen);
    if (!phonePreviewOpen && !autoRefreshScreen && !showScreenshotImg && !isCapturing) {
      void onCaptureScreenshot(activeDevice.id);
    }
  };

  const startTip = activeTipId === 'start_button' && (
    <ContextualTip
      tipId="start_button"
      uiConfig={uiConfig}
      dismissedTips={dismissedTips}
      onDismiss={onDismissTip}
    />
  );
  const controlsElement = (
    <ControlsBar
      device={activeDevice}
      snapshot={snapshot}
      nextItem={nextItem}
      deviceSelector={isPhone && devices.length > 1 ? (
        <MobileDeviceSelector
          devices={devices}
          value={activeDevice.id}
          onChange={selectPhoneDevice}
        />
      ) : undefined}
      busy={isBusy}
      isPhone={isPhone}
      canAdmin={canAdmin}
      onAddTask={addTaskInControls ? () => changeTaskPickerOpen(true) : undefined}
      onStart={() => void onDeviceControl(activeDevice.id, 'start')}
      onPause={() => void onDeviceControl(activeDevice.id, 'pause')}
      onResume={() => void onDeviceControl(activeDevice.id, 'resume')}
      onStop={() => void onDeviceControl(activeDevice.id, 'stop')}
      onSkip={() => void onDeviceControl(activeDevice.id, 'skip')}
      onOpenLogs={openLogs}
      onLocateCurrent={activeQueueItem ? () => queueRef.current?.locateCurrent(activeQueueItem) : undefined}
      onToggleSafeMode={(next) => void onToggleSafeMode(activeDevice, next)}
    />
  );

  const queuePanelElement = (
    <QueuePanel
      key={activeDevice.id}
      ref={queueRef}
      deviceId={activeDevice.id}
      items={queue}
      currentItem={snapshot.current_item}
      tasks={tasks}
      presets={presets}
      busy={isBusy}
      isPhone={isPhone}
      phoneFilters={{
        value: phoneQueueFilters.get(activeDevice.id) ?? DEFAULT_PHONE_QUEUE_FILTERS,
        update: (change) => setPhoneQueueFilters((current) => new Map(current).set(
          activeDevice.id, change(current.get(activeDevice.id) ?? DEFAULT_PHONE_QUEUE_FILTERS),
        )),
      }}
      taskPicker={{ open: taskPickerDeviceId === activeDevice.id, onOpenChange: changeTaskPickerOpen, inControls: addTaskInControls }}
      onEnqueue={(...args) => onEnqueue(activeDevice.id, ...args)}
      onReorder={(orderedIds) => onReorderQueue(activeDevice.id, orderedIds)}
      onMove={onMoveQueueItem ? (itemId, position) => onMoveQueueItem(activeDevice.id, itemId, position) : undefined}
      onPrioritize={onPrioritizeQueueItem ? (itemId) => onPrioritizeQueueItem(activeDevice.id, itemId) : undefined}
      onRemove={(itemId) => onRemoveQueueItem(activeDevice.id, itemId)}
      onRetry={(itemId) => onRetryQueueItem(activeDevice.id, itemId)}
      onOpenLogs={openLogs}
      onUpdate={onUpdateQueueItem ? (itemId, patch) => onUpdateQueueItem(activeDevice.id, itemId, patch) : undefined}
      onRepeat={onRepeatQueue ? (ids, rounds) => onRepeatQueue(activeDevice.id, ids, rounds) : undefined}
      onEndLoops={onEndQueueLoops ? () => onEndQueueLoops(activeDevice.id) : undefined}
      onClearFinished={() => onClearQueue(activeDevice.id, true)}
      onClearAll={() => onClearQueue(activeDevice.id, false)}
      onApplyPreset={(presetId) => onApplyPreset(activeDevice.id, presetId)}
      onSavePreset={onSavePreset}
      onDeletePreset={onDeletePreset}
    />
  );

  const screenshotCard = (
    <Card padding={isPhone ? 3 : 4} variant="default" data-testid="screenshot-card">
      <div className={isPhone ? 'screenshot-preview-toolbar' : 'panel-header-row'}>
        <div className="screenshot-preview-status">
          {!isPhone && <h3 className="panel-title">画面预览</h3>}
          {isPhone && (
            <Switch label="每 5 秒刷新" size="sm" className="screenshot-auto-refresh"
              value={autoRefreshScreen} onChange={setAutoRefreshScreen} />
          )}
          {showScreenshotImg && <span className="console-muted">{lastUpdatedText}</span>}
        </div>
        <div className={isPhone ? 'screenshot-preview-actions' : 'console-inline-gap'}>
          {!isPhone && autoRefreshScreen && <Badge label="自动刷新中" variant="info" />}
          {isPhone && (
            <IconButton
              label={isCapturing ? '正在刷新画面' : '刷新画面'}
              size="md"
              variant="ghost"
              icon={<RefreshCw size={18} />}
              isDisabled={isCapturing}
              onClick={() => void onCaptureScreenshot(activeDevice.id)}
            />
          )}
          {isPhone && showScreenshotImg && (
            <IconButton label="全屏查看" icon={<Maximize2 size={18} />} size="md" variant="ghost"
              onClick={() => setFullscreenShotOpen(true)} />
          )}
          {!isPhone && showScreenshotImg && (
            <Button
              label="全屏查看"
              variant="ghost"
              size="sm"
              icon={<Maximize2 size={14} />}
              onClick={() => setFullscreenShotOpen(true)}
            />
          )}
          {!isPhone && <MoreMenu
            label="画面选项"
            variant="ghost"
            size="sm"
            items={[
              {
                label: '立即刷新画面',
                isDisabled: isCapturing,
                onClick: () => void onCaptureScreenshot(activeDevice.id),
              }, {
                label: '全屏查看',
                isDisabled: !showScreenshotImg,
                onClick: () => setFullscreenShotOpen(true),
              },
              {
                label: autoRefreshScreen ? '关闭自动刷新' : '开启自动刷新（5 秒）',
                onClick: () => setAutoRefreshScreen((v) => !v),
              },
            ]}
          />}
        </div>
      </div>

      {screenshotError && !fullscreenShotOpen && <p className="screenshot-error" role="alert">{screenshotError}</p>}
      <button
        type="button"
        className={`screenshot-click-area${isPhone ? ' is-phone' : ''}`}
        disabled={isCapturing && (!isPhone || !showScreenshotImg)}
        onClick={handleScreenshotClick}
        onPointerDown={handleScreenshotPointerDown}
        onPointerMove={handleScreenshotPointerMove}
        onPointerUp={clearLongPress}
        onPointerLeave={clearLongPress}
        onPointerCancel={clearLongPress}
        aria-label={isPhone && showScreenshotImg ? '全屏查看游戏画面' : '点击刷新游戏画面'}
      >
        {fullscreenShotOpen && showScreenshotImg ? (
          <span className="console-muted">正在打开全屏画面…</span>
        ) : showScreenshotImg ? (
          <img
            src={previewUrl}
            alt={`${activeDevice.name} 当前游戏画面`}
            className="screenshot-img"
          />
        ) : (
          <div className="screenshot-placeholder">
            <RefreshCw size={22} />
            <span>{isCapturing ? '正在获取画面…' : '点击这里刷新当前游戏画面'}</span>
          </div>
        )}
      </button>
    </Card>
  );

  return (
    <div ref={workspaceRef} className={`home-stack${isPhone ? ' is-phone' : ''}`} data-testid="home-device-workspace">
      {!isPhone && devices.length > 1 && (
        <Suspense fallback={null}>
          <LazyMultiDeviceOverview devices={devices} selectedDevice={activeDevice}
            onSelectDevice={onSelectDevice} onGlobalControl={onGlobalControl} />
        </Suspense>
      )}

      {isPhone ? (
        <>
          {controlsElement}
          {startTip}
          <div className={`mobile-workspace-tools${schedulesSection ? ' with-schedules' : ''}`}
            role="group" aria-label="设备工具">
            <button
              type="button"
              className="mobile-workspace-tool"
              aria-controls="phone-game-preview"
              aria-expanded={phonePreviewOpen}
              onClick={togglePhonePreview}
            >
              <Monitor size={18} aria-hidden="true" />
              <span>画面预览</span>
              <ChevronDown size={16} className="mobile-tool-chevron" aria-hidden="true" />
            </button>
            <button
              type="button"
              className="mobile-workspace-tool"
              onClick={() => onLogsOpenChange(true)}
            >
              <ScrollText size={18} aria-hidden="true" />
              <span>查看日志</span>
              {logHistory?.loaded !== false && logs.length > 0 &&
                <span className="mobile-tool-count" aria-label={`${logs.length} 条`}>{logs.length}</span>}
            </button>
            {schedulesSection && (
              <a className="mobile-workspace-tool" href="#home-schedules"
                title={nextSchedule?.name}
                onClick={(event) => {
                  if (!nextSchedule || !onLocateSchedule || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
                  event.preventDefault();
                  onLocateSchedule(nextSchedule);
                }}
                aria-label={nextSchedule ? `定时计划，下次执行 ${nextSchedule.name} ${nextSchedule.at.slice(0, 16).replace('T', ' ')}` : undefined}>
                <span className={nextSchedule ? 'mobile-tool-schedule-heading' : 'mobile-tool-schedule-label'}>
                  <CalendarClock size={nextSchedule ? 15 : 18} aria-hidden="true" />
                  <span>定时计划</span>
                </span>
                {nextSchedule && <>
                  <span className="mobile-tool-next-name">{nextSchedule.name}</span>
                  <time className="mobile-tool-next console-muted" dateTime={nextSchedule.at}>
                    {nextSchedule.at.slice(5, 16).replace('T', ' ')}
                  </time>
                </>}
              </a>
            )}
          </div>
          <div id="phone-game-preview" hidden={!phonePreviewOpen}>
            {phonePreviewOpen && screenshotCard}
          </div>

          {queuePanelElement}
        </>
      ) : (
        <>
          {startTip}
          {controlsElement}
          <div className="home-workbench-grid">
            <div className="home-queue-col">{queuePanelElement}</div>
            <div className="home-screen-col">{screenshotCard}</div>
          </div>

          <div className="home-logs-section" ref={logsRef} tabIndex={-1} role="region" aria-label="任务日志">
            <Card padding={4} variant="default" data-testid="logs-collapsible-card">
              <Collapsible
                trigger={
                  <div className="logs-collapsible-trigger">
                    <strong>查看日志</strong>
                    {!inlineLogsOpen && logHistory?.loaded !== false && <Badge label={`${logs.length} 条`} variant="neutral" />}
                  </div>
                }
                isOpen={inlineLogsOpen}
                onOpenChange={onLogsOpenChange}
              >
                <div className="logs-collapsible-body">
                  {activeTipId === 'logs' && (
                    <ContextualTip
                      tipId="logs"
                      uiConfig={uiConfig}
                      dismissedTips={dismissedTips}
                      onDismiss={onDismissTip}
                    />
                  )}
                  {inlineLogsOpen && (
                    <Suspense
                      fallback={
                        <div className="console-muted" style={{ padding: '16px 0' }}>
                          正在加载日志面板…
                        </div>
                      }
                    >
                      <LazyLogPane
                        key={activeDevice.id}
                        deviceId={activeDevice.id}
                        entries={logs}
                        history={logHistory}
                        focus={logFocus}
                        runId={logRunId}
                        onShowAllRuns={onShowAllLogRuns}
                        onClear={() => void onClearLogs(activeDevice.id)}
                      />
                    </Suspense>
                  )}
                </div>
              </Collapsible>
            </Card>
          </div>
        </>
      )}
      {logDrawerOpen && (
        <Suspense fallback={<p className="console-muted" role="status">正在打开日志…</p>}>
          <LazyMobileLogDrawer
            isOpen
            onOpenChange={onLogsOpenChange}
            key={activeDevice.id}
            deviceId={activeDevice.id}
            entries={logs}
            history={logHistory}
            focus={logFocus}
            runId={logRunId}
            onShowAllRuns={onShowAllLogRuns}
            onClear={() => void onClearLogs(activeDevice.id)}
          />
        </Suspense>
      )}
      {schedulesSection && (
        <section id="home-schedules" className="home-schedules" aria-label="定时计划" tabIndex={isPhone ? -1 : undefined}>
          {schedulesSection}
        </section>
      )}

      {fullscreenShotOpen && showScreenshotImg && (
        <Suspense fallback={null}>
          <LazyScreenshotFullscreenDialog
            key={activeDevice.id}
            isOpen={fullscreenShotOpen}
            onOpenChange={setFullscreenShotOpen}
            imageUrl={screenshotUrl}
            title={`${activeDevice.name} · 游戏画面`}
            imageAlt={`${activeDevice.name} 全屏游戏画面`}
            subtitle={lastUpdatedText}
            isPhone={isPhone}
            capture={{
              error: screenshotError,
              isCapturing,
              autoRefresh: autoRefreshScreen,
              onAutoRefreshChange: setAutoRefreshScreen,
              onRefresh: () => onCaptureScreenshot(activeDevice.id),
            }}
          />
        </Suspense>
      )}
    </div>
  );
}
