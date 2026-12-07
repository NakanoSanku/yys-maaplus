import { useEffect, useMemo, useState } from 'react';
import type {
  Device,
  DeviceInput,
  LogEntry,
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
import { LogPanel, type LogFocus } from '../components/LogPanel';
import { QueueCard, type UpcomingEntry } from '../components/QueueCard';
import { ScreenPreviewCard } from '../components/ScreenPreviewCard';
import { StatusBar } from '../components/StatusBar';
import { hasTaskCustomization } from '../components/TaskChallengeFields';
import { TaskCustomizeModal } from '../components/TaskCustomizeModal';
import type { LogHistoryState } from '../hooks/useConsoleLogs';

const UPCOMING_LIMIT = 2;

export interface HomeViewProps {
  devices: Device[];
  selectedDevice: Device | null;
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
  logs: LogEntry[];
  logHistory?: LogHistoryState;
  logFocus?: LogFocus;
  logRunId: string;
  onShowAllLogRuns: () => void;
  onDeviceConnected: (deviceId?: string) => Promise<void>;
  onQuickRun: (deviceId: string, taskKey: string, times?: number | null, options?: Record<string, unknown>, autoStart?: boolean) => Promise<boolean | void>;
  onApplyPresetAndRun: (deviceId: string, presetId: string, autoStart?: boolean) => Promise<boolean | void>;
  onSaveQueueAsPlan: (device: Device) => void;
  onReorderQueue: (deviceId: string, orderedIds: string[]) => Promise<void> | void;
  onRemoveQueueItem: (deviceId: string, itemId: string) => Promise<void> | void;
  onRetryQueueItem: (deviceId: string, itemId: string, expectedRunId?: string) => Promise<void> | void;
  onClearQueue: (deviceId: string, onlyFinished: boolean) => Promise<void> | void;
  onUpdateQueueItem: (deviceId: string, itemId: string, patch: QueueEdit) => Promise<void>;
  onSetQueueLoop: (deviceId: string, enabled: boolean) => Promise<void>;
  onScreenAction: (deviceId: string, input?: DeviceInput) => Promise<void>;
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
  devices,
  selectedDevice,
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
  logs,
  logHistory,
  logFocus,
  logRunId,
  onShowAllLogRuns,
  onDeviceConnected,
  onQuickRun,
  onApplyPresetAndRun,
  onSaveQueueAsPlan,
  onReorderQueue,
  onRemoveQueueItem,
  onRetryQueueItem,
  onClearQueue,
  onUpdateQueueItem,
  onSetQueueLoop,
  onScreenAction,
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
        />
      </div>

      <div className="yys-workspace-queue">
        <QueueCard
          items={queue}
          currentItem={snapshot.current_item}
          tasks={tasks}
          busy={isBusy}
          onReorder={(ids) => void onReorderQueue(device.id, ids)}
          onRemove={(id) => void onRemoveQueueItem(device.id, id)}
          onEdit={setEditingItem}
          onClearAll={() => void onClearQueue(device.id, false)}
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
        />
        <LogPanel
          deviceId={device.id}
          entries={logs}
          history={logHistory}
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
          isPhone={isPhone}
          onClose={() => setCustomizingTask(null)}
          onSave={async (times, options) => {
            await onQuickRun(device.id, customizingTask.key, times, options, false);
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
            isPhone={isPhone}
            initialItem={editingItem}
            onClose={() => setEditingItem(null)}
            onSave={(times, options) =>
              onUpdateQueueItem(device.id, editingItem.id, {
                task: editingItem.task,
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
            if (hasTaskCustomization(task)) {
              setCustomizingTask(task);
              return;
            }
            return onQuickRun(device.id, task.key, 1, undefined, false);
          }}
          onAddPreset={(preset) => onApplyPresetAndRun(device.id, preset.id, false)}
        />
      )}
    </div>
  );
}
