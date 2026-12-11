import { useEffect, useMemo, useState } from 'react';
import type {
  Device,
  DeviceInput,
  QueueItem,
  QueuePreset,
  SchedulesState,
  TaskCatalogEntry,
  QueueEdit,
  WorkerSnapshot,
} from '../api/types';
import { TaskPickerModal } from '../components/TaskPickerModal';
import { DeviceConnectCard } from '../components/DeviceConnectCard';
import type { FailureScreenshotSource } from '../components/FailureScreenshotButton';
import { ConnectedLogPanel, type LogFocus } from '../components/LogPanel';
import { QueueCard, type UpcomingEntry } from '../components/QueueCard';
import { ScreenPreviewCard } from '../components/ScreenPreviewCard';
import { QuickActions } from '../components/QuickActions';
import { PendingJournals } from './PendingJournals';
import { DailyGoalsCard } from './DailyGoalsCard';
import { StatusBar } from '../components/StatusBar';
import { hasTaskCustomization } from '../components/TaskChallengeFields';
import { TaskCustomizeModal } from '../components/TaskCustomizeModal';
import { AccountSelector } from '../components/AccountSelector';
import type { ConsoleLogStore } from '../hooks/useConsoleLogs';

const UPCOMING_LIMIT = 2;

export interface HomeViewProps {
  initialFullscreenDevice?: string;
  devices: Device[];
  selectedDevice: Device | null;
  queueAccount?: string;
  onQueueAccountChange?: (deviceId: string, accountId: string) => void;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  schedules: SchedulesState;
  queuesByDevice: Record<string, QueueItem[]>;
  screenshotVersions: Record<string, string>;
  screenshotErrors: Record<string, string>;
  capturingId: string | null;
  busyDeviceId: string | null;
  isPhone: boolean;
  canAdmin: boolean;
  logStore: ConsoleLogStore;
  logFocus?: LogFocus;
  logRunId: string;
  onShowAllLogRuns: () => void;
  onDeviceConnected: (deviceId?: string) => Promise<void>;
  onQuickRun: (deviceId: string, taskKey: string, times?: number | null, options?: Record<string, unknown>, autoStart?: boolean, accountId?: string) => Promise<boolean | void>;
  onApplyPresetAndRun: (deviceId: string, presetId: string, autoStart?: boolean, accountId?: string) => Promise<boolean | void>;
  onSaveQueueAsPlan: (device: Device) => void;
  onReorderQueue: (deviceId: string, orderedIds: string[]) => Promise<void> | void;
  onMoveQueueItem?: (deviceId: string, itemId: string, position: number | 'first') => Promise<void> | void;
  onRemoveQueueItem: (deviceId: string, itemId: string) => Promise<void> | void;
  onRetryQueueItem: (deviceId: string, itemId: string, expectedRunId?: string) => Promise<void> | void;
  onCreateSchedule?: (deviceId: string, item: QueueItem) => void;
  onRounds?: (deviceId: string, ids: string[], rounds: number) => Promise<void>;
  onEndLoops?: (deviceId: string) => Promise<void>;
  onRemaining?: (deviceId: string, item: QueueItem) => Promise<void>;
  onClearQueue: (deviceId: string, onlyFinished: boolean) => Promise<void> | void;
  onUpdateQueueItem: (deviceId: string, itemId: string, patch: QueueEdit) => Promise<void>;
  onSetQueueLoop: (deviceId: string, enabled: boolean) => Promise<void>;
  onScreenAction: (deviceId: string, input?: DeviceInput) => Promise<void>;
  onContinueManual?: (id: string, run: string) => void;
  onDismissManual?: (id: string, run: string) => void;
  onOpenLogs: (focus?: LogFocus) => void;
  onOpenFailureImage: (source: FailureScreenshotSource) => void;
  onApproveConfig: (deviceId: string, failedRunId?: string) => void;
  onOpenDeviceSettings: () => void;
  onEditSchedule: (ruleId: string) => void;
  onOpenSchedules: () => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

function parseTime(value: string): Date | null {
  if (!value) return null;
  const at = new Date(value);
  return Number.isNaN(at.getTime()) ? null : at;
}

/** Next schedules that will fire on this device, soonest first. */
function upcomingFor(
  deviceId: string, schedules: SchedulesState, tasks: TaskCatalogEntry[], presets: QueuePreset[], now: number,
): UpcomingEntry[] {
  const entries: UpcomingEntry[] = [];
  for (const rule of schedules.rules) {
    if (!rule.enabled || rule.device_id !== deviceId) continue;
    const at = parseTime(rule.next_run_at);
    if (!at || at.getTime() <= now) continue;
    const label = rule.target_type === 'task'
      ? (tasks.find((t) => t.key === rule.target_key)?.name ?? rule.target_key)
      : (presets.find((p) => p.id === rule.target_key)?.name ?? rule.target_key);
    entries.push({ id: rule.id, ruleId: rule.id, label, at, cutIn: Boolean(rule.cut_in) });
  }
  return entries.sort((a, b) => a.at.getTime() - b.at.getTime()).slice(0, UPCOMING_LIMIT);
}

export function HomeView({
  initialFullscreenDevice,
  devices,
  selectedDevice,
  queueAccount,
  onQueueAccountChange,
  tasks,
  presets,
  schedules,
  queuesByDevice,
  screenshotVersions,
  screenshotErrors,
  capturingId,
  busyDeviceId,
  isPhone,
  canAdmin,
  logStore,
  logFocus,
  logRunId,
  onShowAllLogRuns,
  onDeviceConnected,
  onQuickRun,
  onApplyPresetAndRun,
  onSaveQueueAsPlan,
  onReorderQueue,
  onMoveQueueItem,
  onRemoveQueueItem,
  onRetryQueueItem,
  onClearQueue, onCreateSchedule, onRounds, onEndLoops, onRemaining,
  onUpdateQueueItem,
  onSetQueueLoop,
  onScreenAction,
  onContinueManual,
  onDismissManual,
  onOpenLogs,
  onOpenFailureImage,
  onApproveConfig,
  onOpenDeviceSettings,
  onEditSchedule,
  onOpenSchedules,
  onNotify,
}: HomeViewProps) {
  const [customizingTask, setCustomizingTask] = useState<TaskCatalogEntry | null>(null);
  const [allTasksOpen, setAllTasksOpen] = useState(false);
  const [selectedAccount, setSelectedAccount] = useState({ device: '', id: '' });
  const [fullscreenDevice, setFullscreenDevice] = useState(initialFullscreenDevice || '');
  const [editingItem, setEditingItem] = useState<QueueItem | null>(null);
  const [upcomingNow, setUpcomingNow] = useState(Date.now);

  const deviceId = selectedDevice?.id ?? devices[0]?.id ?? '';
  useEffect(() => {
    if (!deviceId) return;
    setUpcomingNow(Date.now());
    const timer = window.setInterval(() => setUpcomingNow(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, [deviceId, schedules]);
  const schedulesById = useMemo(() => new Map(schedules.rules.map((r) => [r.id, r])), [schedules.rules]);
  const upcoming = useMemo(
    () => upcomingFor(deviceId, schedules, tasks, presets, upcomingNow),
    [deviceId, schedules, tasks, presets, upcomingNow],
  );
  const activeQueue = queuesByDevice[deviceId] ?? [];
  const queueTaskCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const item of activeQueue) {
      if (item.status === 'pending' || item.status === 'running' || item.status === 'paused') {
        counts.set(item.task, (counts.get(item.task) ?? 0) + 1);
      }
    }
    return counts;
  }, [activeQueue]);

  if (devices.length === 0) {
    return (
      <div className="yys-home-empty" data-testid="home-empty-state">
        <DeviceConnectCard
          devices={devices}
          canAdmin={canAdmin}
          autoScan
          onConnected={onDeviceConnected}
          onNotify={onNotify}
        />
      </div>
    );
  }

  const device = selectedDevice ?? devices[0];
  const desiredAccount = queueAccount ?? (selectedAccount.device === device.id ? selectedAccount.id : '');
  const accountId = device.accounts?.[desiredAccount] ? desiredAccount : '';
  const snapshot: WorkerSnapshot = device.worker ?? {
    device_id: device.id,
    state: 'idle',
    last_error: device.last_error || '',
    current_item: null,
    has_screenshot: false,
    last_screenshot_at: '',
  };
  const queue = queuesByDevice[device.id] ?? [];
  const isBusy = busyDeviceId === device.id;
  const isCapturing = capturingId === device.id;

  return (
    <div className="yys-workspace" data-testid="home-workspace">
      <div className="yys-workspace-progress">
        <StatusBar
          device={device}
          snapshot={snapshot}
          queue={queue}
          tasks={tasks}
          busy={isBusy}
          canAdmin={canAdmin}
          isPhone={isPhone}
          onOpenLogs={onOpenLogs}
          onOpenFailureImage={onOpenFailureImage}
          onRetryFailed={(itemId, runId) => void onRetryQueueItem(device.id, itemId, runId)}
          onApproveConfig={(runId) => onApproveConfig(device.id, runId)}
          onOpenDeviceSettings={onOpenDeviceSettings}
          onManualFullscreen={() => setFullscreenDevice(device.id)}
        />
        {canAdmin && <PendingJournals key={device.id} device={device} isPhone={isPhone} compact />}
        <DailyGoalsCard key={device.id + '/' + accountId} deviceId={device.id} accountId={accountId}
          canAdmin={canAdmin} revision={queue.map((item) => item.id + ':' + item.status).join(',')} />
      </div>

      <div className="yys-workspace-queue">
        <AccountSelector accounts={device.accounts} value={accountId} onChange={(id) => {
          if (onQueueAccountChange) onQueueAccountChange(device.id, id);
          else setSelectedAccount({ device: device.id, id });
        }}
          label="队列运行账号" isPhone={isPhone} disabled={isBusy} />
        <QuickActions tasks={tasks} presets={presets} isPhone={isPhone} busy={isBusy} canAdmin={canAdmin}
          run={(task, times) => void (accountId ? onQuickRun(device.id, task, times, undefined, true, accountId) : onQuickRun(device.id, task, times))}
          apply={(id) => void (accountId ? onApplyPresetAndRun(device.id, id, true, accountId) : onApplyPresetAndRun(device.id, id))} />
        <QueueCard
          accountNames={Object.fromEntries(Object.values(device.accounts ?? {}).map((profile) => [profile.id, profile.name]))}
          items={queue}
          currentItem={snapshot.current_item}
          tasks={tasks}
          busy={isBusy}
          onReorder={(ids) => void onReorderQueue(device.id, ids)}
          isPhone={isPhone}
          onMove={onMoveQueueItem && ((id, position) => void onMoveQueueItem(device.id, id, position))}
          onRemove={(id) => void onRemoveQueueItem(device.id, id)}
          onEdit={setEditingItem}
          onClearAll={() => void onClearQueue(device.id, false)}
          onClearFinished={() => void onClearQueue(device.id, true)}
          onCreateSchedule={onCreateSchedule && ((item) => onCreateSchedule(device.id, item))}
          onRounds={onRounds && ((ids, rounds) => onRounds(device.id, ids, rounds))}
          onEndLoops={onEndLoops && (() => onEndLoops(device.id))}
          onRemaining={onRemaining && ((item) => onRemaining(device.id, item))}
          looping={Boolean(device.queue_loop)}
          onLoopChange={(enabled) => void onSetQueueLoop(device.id, enabled)}
          onAddTask={() => setAllTasksOpen(true)}
          onSaveAsPlan={() => onSaveQueueAsPlan(device)}
          schedulesById={schedulesById}
          upcoming={upcoming}
          upcomingNow={upcomingNow}
          onOpenUpcoming={(entry) => onEditSchedule(entry.ruleId)}
          onOpenAllSchedules={onOpenSchedules}
        />
      </div>

      <div className="yys-workspace-side">
        <ScreenPreviewCard
          device={device}
          screenshotVersion={screenshotVersions[device.id]}
          screenshotError={screenshotErrors[device.id]}
          isCapturing={isCapturing}
          isPhone={isPhone}
          onScreenAction={onScreenAction}
          fullscreen={fullscreenDevice === device.id}
          onFullscreenChange={(open) => setFullscreenDevice(open ? device.id : '')}
          onContinueManual={(run) => onContinueManual?.(device.id, run)}
          onDismissManual={(run) => onDismissManual?.(device.id, run)}
        />
        <ConnectedLogPanel
          deviceId={device.id}
          store={logStore}
          focus={logFocus}
          runId={logRunId}
          isPhone={isPhone}
          onShowAllRuns={onShowAllLogRuns}
        />
      </div>

      {customizingTask && (
        <TaskCustomizeModal
          task={customizingTask}
          deviceId={device.id}
          accounts={device.accounts} defaultAccountId={accountId}
          isPhone={isPhone}
          onClose={() => setCustomizingTask(null)}
          onSave={async (times, options, policy) => {
            const ok = policy?.account_id ? await onQuickRun(device.id, customizingTask.key, times, options, false, policy.account_id)
              : await onQuickRun(device.id, customizingTask.key, times, options, false);
            if (ok === false) {
              throw new Error('任务未能加入队列。请检查任务配置后重试。');
            }
          }}
        />
      )}

      {editingItem && (() => {
        const editTask = tasks.find((t) => t.key === editingItem.task);
        return editTask ? (
          <TaskCustomizeModal
            key={editingItem.id}
            task={editTask}
            deviceId={device.id}
            accounts={device.accounts}
            isPhone={isPhone}
            initialItem={editingItem}
            onClose={() => setEditingItem(null)}
            onSave={(times, options, policy) =>
              onUpdateQueueItem(device.id, editingItem.id, {
                task: editingItem.task,
                ...(Object.keys(device.accounts ?? {}).length ? { account_id: policy?.account_id ?? '' } : {}),
                times,
                options: options ?? {},
                expected_status: 'pending',
              })
            }
          />
        ) : null;
      })()}

      {allTasksOpen && (
        <TaskPickerModal
          destination="queue"
          tasks={tasks}
          presets={presets}
          addedCounts={queueTaskCounts}
          isPhone={isPhone}
          busy={isBusy}
          onClose={() => setAllTasksOpen(false)}
          onAddTask={(task) => {
            if (hasTaskCustomization(task) || Object.keys(device.accounts ?? {}).length) {
              setCustomizingTask(task);
              return;
            }
            return onQuickRun(device.id, task.key, 1, undefined, false);
          }}
          onAddPreset={(preset) => accountId ? onApplyPresetAndRun(device.id, preset.id, false, accountId) : onApplyPresetAndRun(device.id, preset.id, false)}
        />
      )}
    </div>
  );
}
