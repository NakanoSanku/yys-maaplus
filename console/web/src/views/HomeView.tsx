import { Suspense, lazy, useEffect, useRef, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Collapsible } from '@astryxdesign/core/Collapsible';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { MoreMenu } from '@astryxdesign/core/MoreMenu';
import { ChevronRight, Maximize2, MonitorSmartphone, RefreshCw } from 'lucide-react';
import { consoleApi } from '../api/client';
import type {
  Device,
  LogEntry,
  PresetItemSpec,
  QueueItem,
  QueuePreset,
  QuickActionConfig,
  TaskCatalogEntry,
  UiConfig,
  WorkerSnapshot,
} from '../api/types';
import { ControlsBar, CurrentTaskProgress } from '../components/ControlsBar';
import { NextUpCard } from '../components/NextUpCard';
import { QueuePanel } from '../components/QueuePanel';
import { QuickActionsGrid } from '../components/QuickActionsGrid';
import { ContextualTip } from '../guide/ContextualTip';
import type { TipId } from '../guide/defaults';
import { useBreakpoint } from '../hooks/useBreakpoint';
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
  uiConfig: UiConfig;
  dismissedTips: Set<TipId>;
  onDismissTip: (tipId: TipId) => void;
  logsOpen: boolean;
  onLogsOpenChange: (open: boolean) => void;
  screenshotVersions: Record<string, number>;
  capturingId: string | null;
  busyDeviceId: string | null;
  isPhone?: boolean;
  canAdmin?: boolean;
  timelineRevision?: number;
  onOpenTimeline?: () => void;
  onSelectDevice: (deviceId: string) => void;
  onOpenGuideDeviceStep: () => void;
  onGlobalControl: (action: 'start' | 'pause' | 'resume' | 'stop' | 'skip') => Promise<void> | void;
  onDeviceControl: (
    deviceId: string,
    action: 'start' | 'pause' | 'resume' | 'stop' | 'skip',
  ) => Promise<void> | void;
  onToggleSafeMode: (device: Device, next: boolean) => Promise<void> | void;
  onQuickRun: (device: Device, action: QuickActionConfig, count: number) => Promise<void> | void;
  onEnqueue: (
    deviceId: string,
    task: string,
    times: number | null,
    options?: Record<string, unknown>,
  ) => Promise<void> | void;
  onReorderQueue: (deviceId: string, orderedIds: string[]) => Promise<void> | void;
  onRemoveQueueItem: (deviceId: string, itemId: string) => Promise<void> | void;
  onRetryQueueItem: (deviceId: string, itemId: string) => Promise<void> | void;
  onClearQueue: (deviceId: string, onlyFinished: boolean) => Promise<void> | void;
  onApplyPreset: (deviceId: string, presetId: string) => Promise<void> | void;
  onSavePreset: (name: string, items: PresetItemSpec[]) => Promise<void> | void;
  onDeletePreset: (presetId: string) => Promise<void> | void;
  onCaptureScreenshot: (deviceId: string) => Promise<void> | void;
  onClearLogs: (deviceId: string) => Promise<void> | void;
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
  uiConfig,
  dismissedTips,
  onDismissTip,
  logsOpen,
  onLogsOpenChange,
  screenshotVersions,
  capturingId,
  busyDeviceId,
  isPhone: isPhoneProp,
  canAdmin = true,
  timelineRevision = 0,
  onOpenTimeline,
  onSelectDevice,
  onOpenGuideDeviceStep,
  onGlobalControl,
  onDeviceControl,
  onToggleSafeMode,
  onQuickRun,
  onEnqueue,
  onReorderQueue,
  onRemoveQueueItem,
  onRetryQueueItem,
  onClearQueue,
  onApplyPreset,
  onSavePreset,
  onDeletePreset,
  onCaptureScreenshot,
  onClearLogs,
}: HomeViewProps) {
  const breakpoint = useBreakpoint();
  const isPhone = isPhoneProp ?? breakpoint.isPhone;
  const [autoRefreshScreen, setAutoRefreshScreen] = useState(false);
  const [fullscreenShotOpen, setFullscreenShotOpen] = useState(false);
  const longPressTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const longPressTriggeredRef = useRef(false);
  const pressOriginRef = useRef<{ x: number; y: number } | null>(null);

  const activeDeviceIdForRefresh = selectedDevice?.id ?? '';

  useEffect(() => {
    if (!autoRefreshScreen || !activeDeviceIdForRefresh) return;
    const timer = setInterval(() => {
      void onCaptureScreenshot(activeDeviceIdForRefresh);
    }, 5000);
    return () => clearInterval(timer);
  }, [autoRefreshScreen, activeDeviceIdForRefresh, onCaptureScreenshot]);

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
  const logs = logsByDevice[activeDevice.id] ?? [];
  const cacheKey =
    screenshotVersions[activeDevice.id] ?? snapshot.last_screenshot_at ?? 'init';
  const showScreenshotImg =
    snapshot.has_screenshot || Boolean(screenshotVersions[activeDevice.id]);
  const isBusy = busyDeviceId === activeDevice.id;
  const isCapturing = capturingId === activeDevice.id;
  const screenshotUrl = consoleApi.screenshotUrl(activeDevice.id, cacheKey);
  const lastUpdatedText = snapshot.last_screenshot_at
    ? `最近更新：${formatShortTime(snapshot.last_screenshot_at)}`
    : '点击画面即可抓取最新截图';

  // Ensure at most one contextual tip renders at a time across every breakpoint.
  const eligibleTips: TipId[] = [
    ...(activeDevice.safe_mode ? (['safe_mode'] as TipId[]) : []),
    'start_button',
    'quick_actions',
    ...(logsOpen && !isPhone ? (['logs'] as TipId[]) : []),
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
    void onCaptureScreenshot(activeDevice.id);
  };

  const controlsElement = (
    <>
      {activeTipId === 'safe_mode' && (
        <ContextualTip
          tipId="safe_mode"
          uiConfig={uiConfig}
          dismissedTips={dismissedTips}
          onDismiss={onDismissTip}
        />
      )}
      {activeTipId === 'start_button' && (
        <ContextualTip
          tipId="start_button"
          uiConfig={uiConfig}
          dismissedTips={dismissedTips}
          onDismiss={onDismissTip}
        />
      )}
      <ControlsBar
        device={activeDevice}
        snapshot={snapshot}
        busy={isBusy}
        isPhone={isPhone}
        canAdmin={canAdmin}
        onStart={() => void onDeviceControl(activeDevice.id, 'start')}
        onPause={() => void onDeviceControl(activeDevice.id, 'pause')}
        onResume={() => void onDeviceControl(activeDevice.id, 'resume')}
        onStop={() => void onDeviceControl(activeDevice.id, 'stop')}
        onSkip={() => void onDeviceControl(activeDevice.id, 'skip')}
        onToggleSafeMode={(next) => void onToggleSafeMode(activeDevice, next)}
      />
    </>
  );

  const quickActionsCard = (
    <Card padding={isPhone ? 3 : 4} variant="default">
      <div className="panel-header-row">
        <div>
          <h3 className="panel-title">常用任务</h3>
          <span className="console-muted">点击加入队列，空闲时自动开始</span>
        </div>
      </div>

      {activeTipId === 'quick_actions' && (
        <ContextualTip
          tipId="quick_actions"
          uiConfig={uiConfig}
          dismissedTips={dismissedTips}
          onDismiss={onDismissTip}
        />
      )}

      <QuickActionsGrid
        actions={uiConfig.quick_actions}
        tasks={tasks}
        workerState={snapshot.state}
        disabled={isBusy}
        onQuickRun={(action, count) => onQuickRun(activeDevice, action, count)}
      />
    </Card>
  );

  const queuePanelElement = (
    <QueuePanel
      deviceId={activeDevice.id}
      items={queue}
      tasks={tasks}
      presets={presets}
      busy={isBusy}
      isPhone={isPhone}
      onEnqueue={(task, times, options) => onEnqueue(activeDevice.id, task, times, options)}
      onReorder={(orderedIds) => onReorderQueue(activeDevice.id, orderedIds)}
      onRemove={(itemId) => onRemoveQueueItem(activeDevice.id, itemId)}
      onRetry={(itemId) => onRetryQueueItem(activeDevice.id, itemId)}
      onClearFinished={() => onClearQueue(activeDevice.id, true)}
      onClearAll={() => onClearQueue(activeDevice.id, false)}
      onApplyPreset={(presetId) => onApplyPreset(activeDevice.id, presetId)}
      onSavePreset={onSavePreset}
      onDeletePreset={onDeletePreset}
    />
  );

  const screenshotCard = (
    <Card padding={isPhone ? 3 : 4} variant="default" data-testid="screenshot-card">
      <div className="panel-header-row">
        <div>
          <h3 className="panel-title">画面预览</h3>
          <span className="console-muted">{lastUpdatedText}</span>
        </div>
        <div className="console-inline-gap">
          {autoRefreshScreen && <Badge label="自动刷新中" variant="info" />}
          {showScreenshotImg && (
            <Button
              label="全屏查看"
              variant="ghost"
              size="sm"
              icon={<Maximize2 size={14} />}
              onClick={() => setFullscreenShotOpen(true)}
            />
          )}
          <MoreMenu
            label="画面选项"
            variant="ghost"
            size="sm"
            items={[
              {
                label: '立即刷新画面',
                isDisabled: isCapturing,
                onClick: () => void onCaptureScreenshot(activeDevice.id),
              },
              {
                label: '全屏查看',
                isDisabled: !showScreenshotImg,
                onClick: () => setFullscreenShotOpen(true),
              },
              {
                label: autoRefreshScreen ? '关闭自动刷新' : '开启自动刷新（5 秒）',
                onClick: () => setAutoRefreshScreen((v) => !v),
              },
            ]}
          />
        </div>
      </div>

      <button
        type="button"
        className={`screenshot-click-area${isPhone ? ' is-phone' : ''}`}
        disabled={isCapturing}
        onClick={handleScreenshotClick}
        onPointerDown={handleScreenshotPointerDown}
        onPointerMove={handleScreenshotPointerMove}
        onPointerUp={clearLongPress}
        onPointerLeave={clearLongPress}
        onPointerCancel={clearLongPress}
        aria-label="点击刷新游戏画面"
      >
        {showScreenshotImg ? (
          <img
            src={screenshotUrl}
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
    <div className={`home-stack${isPhone ? ' is-phone' : ''}`} data-testid="home-device-workspace">
      {!isPhone && devices.length > 1 && (
        <Suspense fallback={null}>
          <LazyMultiDeviceOverview devices={devices} selectedDevice={activeDevice}
            onSelectDevice={onSelectDevice} onGlobalControl={onGlobalControl} />
        </Suspense>
      )}

      {controlsElement}

      <NextUpCard
        device={activeDevice}
        tasks={tasks}
        queueItems={queue}
        timelineRevision={timelineRevision}
        onOpenTimeline={onOpenTimeline}
      />

      {quickActionsCard}

      {isPhone ? (
        <>
          <Card padding={3} variant="default" data-testid="current-task-card">
            <CurrentTaskProgress snapshot={snapshot} deviceError={activeDevice.last_error} />
          </Card>

          {screenshotCard}

          {queuePanelElement}

          <Card padding={3} variant="default" data-testid="mobile-logs-entry-card">
            <button
              type="button"
              className="mobile-logs-entry-btn"
              onClick={() => onLogsOpenChange(true)}
            >
              <span className="logs-collapsible-trigger">
                <strong>查看日志</strong>
                <Badge label={`${logs.length} 条`} variant="neutral" />
              </span>
              <ChevronRight size={18} />
            </button>
          </Card>

          {logsOpen && (
            <Suspense fallback={null}>
              <LazyMobileLogDrawer
                isOpen={logsOpen}
                onOpenChange={onLogsOpenChange}
                deviceId={activeDevice.id}
                entries={logs}
                onClear={() => void onClearLogs(activeDevice.id)}
              />
            </Suspense>
          )}
        </>
      ) : (
        <>
          <div className="home-workbench-grid">
            <div className="home-queue-col">{queuePanelElement}</div>
            <div className="home-screen-col">{screenshotCard}</div>
          </div>

          <Card padding={3} variant="default" data-testid="logs-collapsible-card">
            <Collapsible
              trigger={
                <div className="logs-collapsible-trigger">
                  <strong>查看日志</strong>
                  <Badge label={`${logs.length} 条`} variant="neutral" />
                </div>
              }
              isOpen={logsOpen}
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
                {logsOpen && (
                  <Suspense
                    fallback={
                      <div className="console-muted" style={{ padding: '16px 0' }}>
                        正在加载日志面板…
                      </div>
                    }
                  >
                    <LazyLogPane
                      deviceId={activeDevice.id}
                      entries={logs}
                      onClear={() => void onClearLogs(activeDevice.id)}
                    />
                  </Suspense>
                )}
              </div>
            </Collapsible>
          </Card>
        </>
      )}

      {fullscreenShotOpen && showScreenshotImg && (
        <Suspense fallback={null}>
          <LazyScreenshotFullscreenDialog
            isOpen={fullscreenShotOpen}
            onOpenChange={setFullscreenShotOpen}
            imageUrl={screenshotUrl}
            deviceName={activeDevice.name}
            lastUpdatedText={lastUpdatedText}
            isCapturing={isCapturing}
            onRefresh={() => void onCaptureScreenshot(activeDevice.id)}
          />
        </Suspense>
      )}
    </div>
  );
}
