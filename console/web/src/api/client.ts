import type {
  AuthStatus,
  BackupCategory,
  BackupImportResult,
  BackupMode,
  ConfigView,
  ConsoleSnapshot,
  ConsoleWsEvent,
  CreateConfigFromExampleResponse,
  DeviceConfig,
  DeviceInput,
  DeviceInputResult,
  DiscoveredAliasGroup,
  FeedbackBundle,
  FailureImage,
  HistoryStats,
  HistoryStatsDays,
  LanInfo,
  LogEntry,
  NotificationChanges,
  NotificationSettings,
  SavePresetRequest,
  QueueEdit,
  QueueItem,
  QueuePreset,
  RosterCatalog,
  RosterAudit,
  SaveConfigResponse,
  ScheduleRule,
  SaveScheduleRequest,
  SchedulesState,
  ScreenshotCaptureResult,
  SkipResult,
  TaskDefaults,
  UiConfig,
  WorkerSnapshot, CleanupPolicy, CleanupResult, MaintenanceStatus } from './types';

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export async function request(url: string, init?: RequestInit): Promise<Response> {
  const res = await fetch(url, {
    credentials: 'same-origin',
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    if (res.status === 401 && !url.startsWith('/api/auth/')) {
      window.dispatchEvent(new Event('console-session-expired'));
    }
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) {
        detail = body.detail;
      }
    } catch {
      // ignore non-json error bodies
    }
    throw new ApiError(res.status, detail);
  }
  return res;
}

export async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  return (await request(url, init)).json() as Promise<T>;
}

export const consoleApi = {
  pendingJournals: (deviceId: string, accountId: string, signal?: AbortSignal) =>
    requestJson<{ items: import('./types').PendingJournal[] }>(`/api/devices/${encodeURIComponent(deviceId)}/journals/pending?account_id=${encodeURIComponent(accountId)}`, { signal }),
  resolveJournal: (deviceId: string, row: import('./types').PendingJournal & { account_id: string }, outcome: 'confirmed' | 'cleared') =>
    requestJson(`/api/devices/${encodeURIComponent(deviceId)}/journals/pending?account_id=${encodeURIComponent(row.account_id)}`, { method: 'POST',
      body: JSON.stringify({ journal: row.journal, entry: row.entry, revision: row.revision, outcome, confirm: true }) }),
  configureGuildWeek: (week: import('./types').GuildWeek, apply: boolean) =>
    requestJson<{rules: import('./types').ScheduleRule[]; applied: boolean}>('/api/schedules/guild-week', {method: 'POST', body: JSON.stringify({...week, apply})}),
  readMetrics: (signal?: AbortSignal) => request('/metrics', {signal, cache:'no-store'}).then((response) => response.text()),

  getAuthStatus: () => requestJson<AuthStatus>('/api/auth/status'),

  pair: (token: string) =>
    requestJson<AuthStatus & { ok: boolean }>('/api/auth/pair', {
      method: 'POST',
      body: JSON.stringify({ token }),
    }),

  getLanInfo: () => requestJson<LanInfo>('/api/auth/lan-info'),

  revokeAllSessions: () => requestJson<LanInfo>('/api/auth/revoke-all', { method: 'POST' }),

  getSnapshot: (signal?: AbortSignal) => requestJson<ConsoleSnapshot>('/api/snapshot', { signal }),

  exportBackup: async (includeSecrets: boolean, password?: string) => {
    const response = await request('/api/backup/export', password ? { cache: 'no-store', method: 'POST',
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ include_secrets: includeSecrets, password }) }
      : { cache: 'no-store' });
    const filename = /filename="(yys-maaplus-backup-[\d-]+\.(?:zip|yysbak))"/.exec(
      response.headers.get('Content-Disposition') ?? '',
    )?.[1] ?? (password ? 'yys-maaplus-backup.yysbak' : 'yys-maaplus-backup.zip');
    return { archive: await response.blob(), filename };
  },

  importBackup: async (file: File, options: { dryRun: boolean; mode: BackupMode; categories?: BackupCategory[];
      password?: string; confirmWebhook?: boolean },
    signal?: AbortSignal) => {
    const params = new URLSearchParams({ dry_run: String(options.dryRun), mode: options.mode });
    if (options.categories?.length === 0) params.set('categories', '');
    for (const category of options.categories ?? []) params.append('categories', category);
    if (options.confirmWebhook) params.set('confirm_webhook', 'true');
    if (options.password) {
      const archive = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onerror = () => reject(new Error('无法读取备份文件'));
        reader.onload = () => resolve(String(reader.result).split(',', 2)[1] ?? '');
        reader.readAsDataURL(file);
      });
      return requestJson<BackupImportResult>(`/api/backup/import?${params}`, { method: 'POST', signal,
        body: JSON.stringify({ archive, password: options.password }) });
    }
    return requestJson<BackupImportResult>(`/api/backup/import?${params}`, {
      method: 'POST', headers: { 'Content-Type': 'application/zip' }, body: file, signal,
    });
  },

  discoverDevices: (adbPath = 'adb') =>
    requestJson<{ groups: DiscoveredAliasGroup[] }>('/api/devices/discover', {
      method: 'POST',
      body: JSON.stringify({ adb_path: adbPath }),
    }),

  addDevice: (payload: {
    id?: string;
    name: string;
    serial: string;
    adb_path?: string;
    config_file?: string;
    enabled?: boolean;
    safe_mode?: boolean;
    identity?: string;
  }) =>
    requestJson<DeviceConfig>('/api/devices', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateDevice: (
    deviceId: string,
    payload: Partial<{
      name: string;
      serial: string;
      adb_path: string;
      config_file: string;
      enabled: boolean;
      safe_mode: boolean;
      identity: string;
      clone_config: boolean;
      daily_runtime_limit_minutes: number;
      accounts: NonNullable<DeviceConfig['accounts']>;
      confirm_account_switch: boolean;
    }>,
  ) =>
    requestJson<DeviceConfig>(`/api/devices/${encodeURIComponent(deviceId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  listEmulators: () => requestJson<{ instances: import('./types').EmulatorInstance[] }>('/api/emulators'),

  launchEmulator: (vendor: string, index: number) =>
    requestJson<unknown>(`/api/emulators/${encodeURIComponent(vendor)}/${index}/launch`, { method: 'POST' }),

  deleteDevice: (deviceId: string) =>
    requestJson<{ ok: boolean }>(`/api/devices/${encodeURIComponent(deviceId)}`, {
      method: 'DELETE',
    }),

  getQueue: (deviceId: string, signal?: AbortSignal) =>
    requestJson<{ items: QueueItem[] }>(`/api/devices/${encodeURIComponent(deviceId)}/queue`, { signal }),
  getDeviceHistory: (deviceId: string, signal?: AbortSignal) =>
    requestJson<{ items: QueueItem[] }>(`/api/devices/${encodeURIComponent(deviceId)}/history`, { signal }),

  getQueueHistoryPage: (offset: number, task = '', reason = '', signal?: AbortSignal) => {
    const params = new URLSearchParams({ queue_only: 'true', limit: '100', offset: String(offset), task, reason });
    return requestJson<{ items: QueueItem[] }>(`/api/history?${params}`, { signal });
  },

  getDigest: (deviceId: string, signal?: AbortSignal, accountId = '') =>
    requestJson<{ day: string; wins: number; losses: number; seconds: number;
      resources: Record<string, { first: { value: number; precision: number }; last: { value: number; precision: number }; delta: number }>;
      tasks?: Record<string, number>; battles?: Record<string, { wins: number; losses: number }>;
      soul_capacity?: { current: number; maximum: number; estimated: number; projected: number; threshold: number; warning: string };
      spent?: Record<string, number>; estimated_yields?: Record<string, number>;
      purchases: Record<string, number>; foster_cards: Record<string, number>; errors: Record<string, number> }>(
      `/api/stats/daily-digest?device_id=${encodeURIComponent(deviceId)}${accountId ? '&account_id=' + encodeURIComponent(accountId) : ''}`, { signal }),

  getHistoryStats: (days: HistoryStatsDays, deviceId?: string, signal?: AbortSignal) => {
    const params = new URLSearchParams({ days: String(days) });
    if (deviceId) params.set('device_id', deviceId);
    return requestJson<HistoryStats>(`/api/history/stats?${params}`, { signal });
  },

  getRosterPresets: (deviceId: string, signal?: AbortSignal, accountId?: string) =>
    requestJson<RosterCatalog>(`/api/devices/${encodeURIComponent(deviceId)}/roster-presets${accountId ? '?account_id=' + encodeURIComponent(accountId) : ''}`, { signal }),

  getRosterAudit: (deviceId: string, signal?: AbortSignal, accountId?: string) =>
    requestJson<RosterAudit>(`/api/devices/${encodeURIComponent(deviceId)}/roster-audit${accountId ? '?account_id=' + encodeURIComponent(accountId) : ''}`, { signal }),

  getTaskDefaults: (deviceId: string, signal?: AbortSignal, accountId?: string) =>
    requestJson<{ defaults: TaskDefaults }>(`/api/devices/${encodeURIComponent(deviceId)}/task-defaults${accountId ? '?account_id=' + encodeURIComponent(accountId) : ''}`, { signal }),

  enqueue: (
    deviceId: string,
    payload: { task: string; times?: number | null; options?: Record<string, unknown>; account_id?: string },
  ) =>
    requestJson<{ item: QueueItem }>(`/api/devices/${encodeURIComponent(deviceId)}/queue`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  reorderQueue: (deviceId: string, orderedIds: string[]) =>
    requestJson<{ items: QueueItem[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/queue/reorder`,
      {
        method: 'POST',
        body: JSON.stringify({ ordered_ids: orderedIds }),
      },
    ),

  moveQueueItem: (deviceId: string, itemId: string, position: number) =>
    requestJson<{ items: QueueItem[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/queue/${encodeURIComponent(itemId)}/move`,
      { method: 'POST', body: JSON.stringify({ position }) },
    ),

  clearQueue: (deviceId: string, onlyFinished = false) =>
    requestJson<{ items: QueueItem[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/queue/clear`,
      {
        method: 'POST',
        body: JSON.stringify({ only_finished: onlyFinished }),
      },
    ),

  prioritizeQueueItem: (deviceId: string, itemId: string) =>
    requestJson<{ items: QueueItem[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/queue/${encodeURIComponent(itemId)}/prioritize`,
      { method: 'POST' },
    ),

  retryQueueItem: (deviceId: string, itemId: string) =>
    requestJson<{ items: QueueItem[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/queue/${encodeURIComponent(itemId)}/retry`,
      { method: 'POST' },
    ),

  queueRemaining: (deviceId: string, itemId: string, resultId: string) =>
    requestJson<{ item: QueueItem }>(
      `/api/devices/${encodeURIComponent(deviceId)}/queue/${encodeURIComponent(itemId)}/remaining`,
      { method: 'POST', body: JSON.stringify({ result_id: resultId }) },
    ),

  updateQueueItem: (deviceId: string, itemId: string, patch: QueueEdit) =>
    requestJson<{ items: QueueItem[] }>(`/api/devices/${encodeURIComponent(deviceId)}/queue/${encodeURIComponent(itemId)}`,
      { method: 'PATCH', body: JSON.stringify(patch) }),

  setQueueLoop: (deviceId: string, enabled: boolean) =>
    requestJson<DeviceConfig>(`/api/devices/${encodeURIComponent(deviceId)}/queue/loop`, {
      method: 'POST',
      body: JSON.stringify({ enabled }),
    }),

  repeatQueue: (deviceId: string, itemIds: string[], rounds: number) =>
    requestJson<{ items: QueueItem[] }>(`/api/devices/${encodeURIComponent(deviceId)}/queue/repeat`,
      { method: 'POST', body: JSON.stringify({ item_ids: itemIds, rounds }) }),

  endQueueLoops: (deviceId: string) =>
    requestJson<{ items: QueueItem[] }>(`/api/devices/${encodeURIComponent(deviceId)}/queue/end-loops`, { method: 'POST' }),

  removeQueueItem: (deviceId: string, itemId: string) =>
    requestJson<{ items: QueueItem[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/queue/${encodeURIComponent(itemId)}`,
      { method: 'DELETE' },
    ),

  savePreset: (payload: SavePresetRequest) =>
    requestJson<QueuePreset>('/api/presets', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deletePreset: (presetId: string) =>
    requestJson<{ ok: boolean }>(`/api/presets/${encodeURIComponent(presetId)}`, {
      method: 'DELETE',
    }),

  applyPreset: (deviceId: string, presetId: string, accountId?: string) =>
    requestJson<{ items: QueueItem[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/presets/${encodeURIComponent(presetId)}/apply`,
      { method: 'POST', ...(accountId ? { body: JSON.stringify({ account_id: accountId }) } : {}) },
    ),

  controlDevice: (deviceId: string, action: 'start' | 'pause' | 'resume' | 'stop' | 'skip', manualRunId?: string) =>
    requestJson<WorkerSnapshot | SkipResult>(
      `/api/devices/${encodeURIComponent(deviceId)}/${action}`,
      { method: 'POST', ...(manualRunId && { body: JSON.stringify({ manual_run_id: manualRunId }) }) },
    ),

  dismissManualHold: (deviceId: string, runId: string) =>
    requestJson<{ ok: boolean }>(`/api/devices/${encodeURIComponent(deviceId)}/manual-hold/dismiss`, {
      method: 'POST', body: JSON.stringify({ manual_run_id: runId }),
    }),

  calibrateCourtyard: (deviceId: string) =>
    requestJson<{ labels: string[] }>(`/api/devices/${encodeURIComponent(deviceId)}/calibrate-courtyard`, { method: 'POST' }),

  controlGlobal: (action: 'start' | 'pause' | 'resume' | 'stop' | 'skip') =>
    requestJson<Record<string, unknown>>(`/api/global/${action}`, { method: 'POST' }),

  captureScreenshot: (deviceId: string, useTaskFrame = false) =>
    requestJson<ScreenshotCaptureResult>(
      `/api/devices/${encodeURIComponent(deviceId)}/screenshot/capture?defer_encode=true${useTaskFrame ? '&use_task_frame=true' : ''}`,
      { method: 'POST' },
    ),

  sendDeviceInput: (deviceId: string, input: DeviceInput) =>
    requestJson<DeviceInputResult>(`/api/devices/${encodeURIComponent(deviceId)}/input`, {
      method: 'POST',
      body: JSON.stringify(input),
    }),

  screenshotUrl: (deviceId: string, cacheKey: string | number, preview = false) =>
    `/api/devices/${encodeURIComponent(deviceId)}/screenshot?v=${encodeURIComponent(String(cacheKey))}${preview ? '&preview=true' : ''}`,

  getLogs: (
    deviceId: string,
    params?: { after_seq?: number; limit?: number; level?: string; kind?: string; task?: string; search?: string; run_id?: string; archive?: boolean },
    signal?: AbortSignal,
  ) => {
    const qs = new URLSearchParams();
    if (params?.after_seq !== undefined) qs.set('after_seq', String(params.after_seq));
    if (params?.limit !== undefined) qs.set('limit', String(params.limit));
    if (params?.level) qs.set('level', params.level);
    if (params?.kind) qs.set('kind', params.kind);
    if (params?.task) qs.set('task', params.task);
    if (params?.search) qs.set('search', params.search);
    if (params?.run_id) qs.set('run_id', params.run_id);
    if (params?.archive) qs.set('archive', 'true');
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return requestJson<{ entries: LogEntry[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/logs${suffix}`,
      { signal },
    );
  },

  listFailureImages: (deviceId: string, runId: string, reportId: string, signal?: AbortSignal) => {
    const query = new URLSearchParams({ run_id: runId, report_id: reportId });
    return requestJson<{ images: FailureImage[] }>(
      `/api/devices/${encodeURIComponent(deviceId)}/logs/failure-images?${query}`, { signal },
    );
  },

  failureImageUrl: (deviceId: string, runId: string, reportId: string, imageIndex?: number) => {
    const query = new URLSearchParams({ run_id: runId, report_id: reportId });
    if (imageIndex !== undefined) query.set('image_index', String(imageIndex));
    return `/api/devices/${encodeURIComponent(deviceId)}/logs/failure-image?${query}`;
  },

  logsDownloadUrl: (
    deviceId: string,
    params?: { level?: string; kind?: string; task?: string; search?: string; run_id?: string; archive?: boolean },
  ) => {
    const qs = new URLSearchParams();
    if (params?.level) qs.set('level', params.level);
    if (params?.kind) qs.set('kind', params.kind);
    if (params?.task) qs.set('task', params.task);
    if (params?.search) qs.set('search', params.search);
    if (params?.run_id) qs.set('run_id', params.run_id);
    if (params?.archive) qs.set('archive', 'true');
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return `/api/devices/${encodeURIComponent(deviceId)}/logs/download${suffix}`;
  },

  createFeedback: (deviceId: string, description: string) =>
    requestJson<FeedbackBundle>(`/api/devices/${encodeURIComponent(deviceId)}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ description }),
    }),

  clearLogs: (deviceId: string) =>
    requestJson<{ ok: boolean }>(`/api/devices/${encodeURIComponent(deviceId)}/logs`, {
      method: 'DELETE',
    }),

  listSchedules: () => requestJson<SchedulesState>('/api/schedules'),

  upsertSchedule: (payload: SaveScheduleRequest) =>
    requestJson<ScheduleRule>('/api/schedules', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runScheduleNow: (rule: ScheduleRule) =>
    requestJson<{ ok: boolean }>(`/api/schedules/${encodeURIComponent(rule.id)}/run-now`, {
      method: 'POST', body: JSON.stringify({ next_run_at: rule.next_run_at }),
    }),

  setScheduleEnabled: (ruleId: string, enabled: boolean) =>
    requestJson<ScheduleRule>(`/api/schedules/${encodeURIComponent(ruleId)}/enabled`, {
      method: 'PATCH',
      body: JSON.stringify({ enabled }),
    }),

  deleteSchedule: (ruleId: string) =>
    requestJson<{ ok: boolean }>(`/api/schedules/${encodeURIComponent(ruleId)}`, {
      method: 'DELETE',
    }),

  clearMissedSchedules: () =>
    requestJson<{ ok: boolean }>('/api/schedules/missed/clear', { method: 'POST' }),

  getConfig: (params: { device_id?: string; config_file?: string; backup?: boolean }, signal?: AbortSignal) => {
    const qs = new URLSearchParams();
    if (params.device_id) qs.set('device_id', params.device_id);
    if (params.config_file) qs.set('config_file', params.config_file);
    return requestJson<ConfigView>(`/api/config${params.backup ? '/backup' : ''}?${qs.toString()}`, { signal });
  },

  saveConfig: (payload: {
    device_id?: string;
    config_file?: string;
    raw_toml?: string;
    patch?: Record<string, unknown>;
    confirmed?: boolean;
  }) =>
    requestJson<SaveConfigResponse>('/api/config', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  createConfigFromExample: (configFile = 'config.toml') =>
    requestJson<CreateConfigFromExampleResponse>('/api/config/from-example', {
      method: 'POST',
      body: JSON.stringify({ config_file: configFile }),
    }),

  getUiConfig: () => requestJson<UiConfig>('/api/ui-config'),

  getNotificationSettings: () => requestJson<NotificationSettings>('/api/notifications'),

  saveNotificationSettings: (payload: NotificationChanges) =>
    requestJson<NotificationSettings>('/api/notifications', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  testNotification: (channel?: string, image?: boolean) => requestJson<{ accepted: true }>('/api/notifications/test', { method: 'POST', ...(channel || image ? {body: JSON.stringify({channel, image})} : {}) }),

  getMaintenance: () => requestJson<MaintenanceStatus>('/api/maintenance'),

  saveMaintenance: (payload: { enabled: boolean; policy: CleanupPolicy }) =>
    requestJson<MaintenanceStatus>('/api/maintenance', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  runMaintenance: (dryRun: boolean) =>
    requestJson<CleanupResult>('/api/maintenance/run', {
      method: 'POST',
      body: JSON.stringify({ dry_run: dryRun }),
    }),

  saveUiConfig: (payload: Partial<UiConfig>) =>
    requestJson<UiConfig>('/api/ui-config', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

};

export interface WsConnectionHandlers {
  logBacklog?: boolean;
  compactProgress?: boolean;
  onEvent: (event: ConsoleWsEvent) => void;
  onStatusChange?: (connected: boolean) => void;
  onUnauthorized?: () => void;
}

export function connectConsoleWs(handlers: WsConnectionHandlers) {
  type Subscription = { device_id: string; mode: 'step' | 'all'; level?: string };
  let subscription: Subscription | undefined;
  const subscribeLogs = (value: Subscription) => {
    subscription = value;
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'subscribe_logs', ...value }));
  };
  let closedByUser = false;
  let socket: WebSocket | null = null;
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  let pingTimer: ReturnType<typeof setInterval> | null = null;
  let attempts = 0;

  const cleanupTimers = () => {
    if (reconnectTimer !== null) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (pingTimer !== null) {
      clearInterval(pingTimer);
      pingTimer = null;
    }
  };

  const open = () => {
    if (closedByUser) return;
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const params = new URLSearchParams();
    if (handlers.logBacklog === false) params.set('log_backlog', 'false');
    if (handlers.compactProgress) params.set('compact_progress', 'true');
    const query = params.toString();
    const ws = new WebSocket(`${proto}//${window.location.host}/api/ws${query ? `?${query}` : ''}`);
    socket = ws;

    ws.onopen = () => {
      handlers.onStatusChange?.(true);
      if (subscription) subscribeLogs(subscription);
      pingTimer = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send('ping');
        }
      }, 20000);
    };

    ws.onmessage = (msg) => {
      try {
        const parsed = JSON.parse(String(msg.data)) as ConsoleWsEvent;
        if (parsed.type === 'pong') attempts = 0;
        handlers.onEvent(parsed);
      } catch {
        // ignore malformed payloads
      }
    };

    ws.onclose = async (event) => {
      cleanupTimers();
      handlers.onStatusChange?.(false);
      if (event?.code === 1008) {
        closedByUser = true;
        handlers.onUnauthorized?.();
        return;
      }
      if (!closedByUser) {
        // A rejected HTTP upgrade is reported as 1006 by browsers, not the
        // server's pre-accept 1008. Check HTTP auth before retrying that socket.
        try {
          const auth = await consoleApi.getAuthStatus();
          if (closedByUser) return;
          if (!auth.paired) {
            closedByUser = true;
            handlers.onUnauthorized?.();
            return;
          }
        } catch {
          // A network outage still uses the ordinary reconnect backoff.
        }
        if (closedByUser) return;
        const delay = Math.min(60_000, 2000 * 2 ** Math.min(attempts++, 5));
        reconnectTimer = setTimeout(open, document.hidden ? Math.max(30_000, delay) : delay);
      }
    };

    ws.onerror = () => {
      ws.close();
    };
  };

  const onVisible = () => {
    if (document.hidden || !reconnectTimer || closedByUser) return;
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
    open();
  };
  document.addEventListener('visibilitychange', onVisible);
  open();

  return Object.assign(() => {
    closedByUser = true;
    document.removeEventListener('visibilitychange', onVisible);
    cleanupTimers();
    socket?.close();
  }, { subscribeLogs });
}
