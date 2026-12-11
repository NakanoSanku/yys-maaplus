import { useCallback, type RefObject } from 'react';
import { consoleApi } from '../api/client';
import type { Device, DeviceInput, QueueEdit, QueueItem, QueuePreset, SafetyWarning, SavePresetRequest, SchedulesState, TaskCatalogEntry } from '../api/types';
import { formatActionableError } from '../utils/labels';
import { formatScheduleRuleName } from '../utils/queuePlans';
import type { createTaskDefaultsStore } from './useDeviceTaskDefaults';
import { getHttpStatus, type HoldMap, type QueueMap, type Setter, type WorkerMap } from './consoleAppState';

export interface ApprovalDialog {
  deviceId: string;
  failedRunId?: string;
  configFile?: string;
  warnings: SafetyWarning[];
  submitting: boolean;
}

interface FleetActionOptions {
  currentQueues: RefObject<QueueMap>;
  connectedRef: RefObject<boolean>;
  liveHolds: HoldMap;
  liveWorkers: WorkerMap;
  latestDevices: RefObject<Device[]>;
  presetRevision: RefObject<number>;
  taskDefaults: ReturnType<typeof createTaskDefaultsStore>;
  tasks: TaskCatalogEntry[];
  presets: QueuePreset[];
  capturesInFlight: RefObject<Set<string>>;
  approvalDialog: ApprovalDialog | null;
  setDevices: Setter<Device[]>;
  setBusyDevices: Setter<Map<string, number>>;
  setPresets: Setter<QueuePreset[]>;
  setSchedules: Setter<SchedulesState>;
  setApprovalDialog: Setter<ApprovalDialog | null>;
  setCapturingDevices: Setter<Set<string>>;
  setScreenshotVersions: Setter<Record<string, string>>;
  setScreenshotErrors: Setter<Record<string, string>>;
  updateQueue: (deviceId: string, items: QueueItem[]) => void;
  refreshSnapshot: (signal?: AbortSignal) => Promise<void>;
  notify: (message: string, error?: boolean) => void;
}

export function useFleetActions({
  currentQueues, connectedRef, liveHolds, liveWorkers, latestDevices, presetRevision, taskDefaults, tasks,
  presets, capturesInFlight, approvalDialog, setDevices, setBusyDevices, setPresets, setSchedules, setApprovalDialog,
  setCapturingDevices, setScreenshotVersions, setScreenshotErrors, updateQueue, refreshSnapshot, notify,
}: FleetActionOptions) {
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

  const handleDismissManual = async (deviceId: string, runId: string) => {
    try {
      await withBusyDevice(deviceId, async () => {
        await consoleApi.dismissManualHold(deviceId, runId);
        if (liveHolds.current.get(deviceId)?.run_id === runId) liveHolds.current.set(deviceId, null);
        setDevices((current) => current.map((dev) => dev.id === deviceId && dev.manual_hold?.run_id === runId
          ? { ...dev, manual_hold: null } : dev));
        notify('已解除挂起，队列等待手动开始');
      });
    } catch (err) {
      notify(formatActionableError(err), true);
    }
  };

  const handleGlobalControl = async (action: 'start' | 'pause' | 'resume' | 'skip' | 'stop') => {
    try {
      await consoleApi.controlGlobal(action);
      await refreshSnapshot();
      notify(({ start: '已启动全部设备', pause: '已暂停全部设备', resume: '已继续全部设备', skip: '已请求跳过当前任务', stop: '已停止全部设备' })[action]);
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
    accountId?: string,
  ): Promise<boolean> => {
    const taskName = tasks.find((t) => t.key === taskKey)?.name ?? taskKey;
    try {
      await withBusyDevice(deviceId, async () => {
        await consoleApi.enqueue(deviceId, { task: taskKey, times, options, ...(accountId ? { account_id: accountId } : {}) });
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

  const handleApplyPresetAndRun = async (deviceId: string, presetId: string, autoStart = true, accountId?: string): Promise<boolean> => {
    const name = presets.find((p) => p.id === presetId)?.name ?? '方案';
    try {
      await withBusyDevice(deviceId, async () => {
        await (accountId ? consoleApi.applyPreset(deviceId, presetId, accountId) : consoleApi.applyPreset(deviceId, presetId));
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

  const handleMoveQueueItem = async (deviceId: string, itemId: string, position: number | 'first') => {
    try {
      await withBusyDevice(deviceId, async () => {
        const { items } = position === 'first'
          ? await consoleApi.prioritizeQueueItem(deviceId, itemId)
          : await consoleApi.moveQueueItem(deviceId, itemId, position);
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

  const handleRounds = async (deviceId: string, ids?: string[], rounds = 1) => {
    try {
      await withBusyDevice(deviceId, async () => {
        const { items } = ids ? await consoleApi.repeatQueue(deviceId, ids, rounds) : await consoleApi.endQueueLoops(deviceId);
        updateQueue(deviceId, items);
      });
    } catch (error) { notify(formatActionableError(error), true); }
  };

  const handleRemaining = async (deviceId: string, item: QueueItem) => {
    try {
      await withBusyDevice(deviceId, async () => {
        await consoleApi.queueRemaining(deviceId, item.queue_item_id || item.id, item.attempt_id || item.run_id || item.finished_at);
        if (!connectedRef.current) updateQueue(deviceId, (await consoleApi.getQueue(deviceId)).items);
        notify('剩余次数已加入队列');
      });
    } catch (error) { notify(formatActionableError(error), true); }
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
      const targetDevice = latestDevices.current.find((entry) => entry.id === deviceId);
      let failed = currentQueues.current[deviceId]?.find((item) => item.run_id === failedRunId && item.status === 'failed');
      if (!failed && failedRunId && Object.keys(targetDevice?.accounts || {}).length) {
        failed = (await consoleApi.getDeviceHistory(deviceId)).items.find((row) => row.run_id === failedRunId);
        if (!failed) throw new Error('找不到该次运行的账号，无法确认配置');
      }
      const configFile = failed?.account_id ? targetDevice?.accounts?.[failed.account_id]?.config_file : undefined;
      if (failed?.account_id && !configFile) throw new Error('此任务的账号已移除，无法确认原账号配置');
      const res = await consoleApi.saveConfig({ device_id: deviceId, ...(configFile ? { config_file: configFile } : {}), patch: {}, confirmed: false });
      if (res.requires_confirmation && res.warnings.length > 0) {
        setApprovalDialog({ deviceId, failedRunId, configFile, warnings: res.warnings, submitting: false });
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
    const { deviceId, failedRunId, configFile } = approvalDialog;
    setApprovalDialog({ ...approvalDialog, submitting: true });
    try {
      await consoleApi.saveConfig({ device_id: deviceId, ...(configFile ? { config_file: configFile } : {}), patch: {}, confirmed: true });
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

  return {
    handleDeviceControl, handleDismissManual, handleGlobalControl,
    handleQuickRun, handleApplyPresetAndRun, handleSavePreset,
    handleDeletePreset, handleReorderQueue, handleMoveQueueItem,
    handleRemoveQueueItem, handleRetryQueueItem, handleSetQueueLoop,
    handleUpdateQueueItem, handleRounds, handleRemaining,
    handleClearQueue, handleScreenAction, handleApproveConfig,
    handleConfirmApproval,
  };
}
