export interface GameMaintenance { reason: string; expected_at: string; next_probe_at: string; attempts: number }

export type WorkerState =
  | 'maintenance_wait'
  | 'idle'
  | 'starting'
  | 'running'
  | 'pausing'
  | 'paused'
  | 'stopping'
  | 'error';

export type BackupCategory = 'devices' | 'presets' | 'schedules' | 'ui' | 'notifications' | 'task_configs' | 'account_state';
export type BackupMode = 'merge' | 'replace';

export interface BackupCategoryChanges {
  present: boolean;
  selected: boolean;
  added: number;
  overwritten: number;
  skipped: number;
  removed: number;
}

export interface BackupImportResult {
  dry_run: boolean;
  mode: BackupMode;
  secrets_included: boolean;
  categories: Record<Exclude<BackupCategory, 'account_state'>, BackupCategoryChanges> & { account_state?: BackupCategoryChanges };
  warnings: string[];
  conflicts: string[];
  backup_dir?: string | null;
  requires_webhook_confirmation?: boolean;
}

export type QueueStatus =
  | 'maintenance_wait'
  | 'pending'
  | 'running'
  | 'paused'
  | 'done'
  | 'failed'
  | 'cancelled'
  | 'skipped';

export type ChallengeValue = string | number | boolean;
export type ChallengeOptionValue = ChallengeValue | string[];
export type TaskDefaults = Record<string, Record<string, ChallengeOptionValue>>;

type ChallengeCondition = { field: string } & ({ equals: ChallengeValue } | { one_of: ChallengeValue[] });

export type ChallengeField = {
  label: string;
  description?: string;
  visible_when?: { show_when_unset?: boolean } & (ChallengeCondition | { all_of: ChallengeCondition[] });
} & (
  | { kind?: 'choice'; values: ChallengeValue[]; value_labels?: Record<string, string> }
  | { kind: 'multiple'; groups: Record<string, string[]>; group_labels?: Record<string, string>; all_value: string; value_labels: Record<string, string> }
  | { kind: 'text'; max_length: number }
  | { kind: 'number'; min_value: number; max_value?: number; unit: string; value_labels?: Record<string, string> }
);

export interface TaskCatalogEntry {
  accepts_stamina_cost?: boolean;
  default_stamina_cost?: number;
  key: string;
  name: string;
  scene: string;
  start_hint: string;
  enabled_by_default: boolean;
  takes_times: boolean;
  times_label?: string;
  category: 'routine' | 'activity' | 'battle';
  summary?: string;
  stop_when?: string;
  start_screen?: string;
  notes?: string;
  verified?: boolean;
  card_types?: string[];
  supports_team_preset?: boolean;
  team_preset_count?: 2;
  supports_queue_remaining?: boolean;
  supports_cut_in?: boolean;
  default_cut_in?: boolean;
  /** Device maintenance run from Settings; not offered as a queue or schedule task. */
  internal?: boolean;
  challenge_options?: Record<string, ChallengeField>;
  device_options?: Record<string, ChallengeField>;
}

export interface RosterCatalog {
  updated_at: string;
  groups: Array<{ name: string; teams: string[]; updated_at?: string }>;
}

export interface RosterAudit {
  updated_at: string;
  errors: number;
  warnings: number;
  rows: Array<{
    task: string;
    origin: 'config' | 'plan' | 'schedule';
    source: string;
    reference: string;
    level: 'ok' | 'warning' | 'error';
    updated_at: string;
    issues: Array<{ code: string; level: 'warning' | 'error'; message: string }>;
  }>;
}

export interface QueueEdit {
  account_id?: string;
  task: string;
  times: number | null;
  options?: Record<string, unknown>;
  expected_status?: QueueStatus;
}

export interface QueueItem {
  account_id?: string;
  id: string;
  task: string;
  task_name: string;
  times: number | null;
  options: Record<string, unknown>;
  status: QueueStatus;
  game_maintenance?: GameMaintenance;
  completed: number;
  progress_target?: number | null;
  confirmed_challenge?: Record<string, string | number | boolean> | null;
  run_parameters?: { times: number | null; options: TaskDefaults[string] } | null;
  result: Record<string, unknown> | null;
  error: string;
  report_path: string;
  created_at: string;
  started_at: string;
  finished_at: string;
  schedule_id: string;
  /** Added by a schedule that cut in ahead of the waiting queue. */
  cut_in?: boolean;
  attempt_id?: string;
  run_id?: string;
  archived?: boolean;
  device_id?: string;
  device_name?: string;
  queue_item_id?: string;
  failure_group?: string;
  /** Plan (组合方案) this item belongs to, and which round of it. */
  group_id?: string;
  group_name?: string;
  round?: number;
  rounds?: number;
  plan_index?: number;
}

export type HistoryStatsDays = 1 | 7 | 30;

export type HistoryTaskStats = {
  task: string;
  task_name: string;
  runs: number;
  success_rate: number;
  average_seconds: number | null;
  median_seconds: number | null;
  average_unit_seconds: number | null;
};

export interface HistoryStats {
  overview: {
    runs: number;
    done: number;
    failed: number;
    skipped: number;
    cancelled: number;
    success_rate: number | null;
    duration_seconds: number;
  };
  tasks: HistoryTaskStats[];
  daily: Array<{ date: string; runs: number; duration_seconds: number }>;
  failures: Array<{ task: string; task_name: string; reason: string; count: number; last_at: string }>;
}

export interface WorkerSnapshot {
  connection?: 'connected' | 'disconnected';
  device_id: string;
  state: WorkerState;
  game_maintenance?: GameMaintenance;
  last_error: string;
  current_item: QueueItem | null;
  current_phase?: string | null;
  current_preset_step?: string | null;
  current_step?: string | null;
  has_screenshot: boolean;
  last_screenshot_at: string;
}

export interface ManualQueueHold {
  run_id: string;
  task_name: string;
  reason: string;
}


export interface GameAccount {
  id: string;
  name: string;
  channel: string;
  login_id: string;
  server: string;
  role: string;
  config_file: string;
  daily_runtime_limit_minutes?: number;
}

export interface Device {
  current_account_id?: string;
  accounts?: Record<string, GameAccount>;
  id: string;
  name: string;
  serial: string;
  adb_path: string;
  config_file: string;
  daily_runtime_limit_minutes?: number;
  enabled: boolean;
  safe_mode: boolean;
  identity: string;
  last_error: string;
  last_error_run_id?: string;
  last_error_task?: string;
  worker: WorkerSnapshot;
  manual_hold?: ManualQueueHold | null;
  queue_length: number;
  pending_count: number;
  next_schedule_at: string;
  /** Finished tasks go back to the end of the queue. */
  queue_loop?: boolean;
}

export interface DiscoveredAliasGroup {
  identity: string;
  addresses: string[];
  adb_path: string;
  selected_address: string;
  model: string;
}

export interface PresetItemSpec {
  account_id?: string;
  only_if?: 'tickets_full' | 'previous_success' | 'previous_failed';
  stamina_cost?: number;
  task: string;
  times?: number | null;
  options?: Record<string, unknown>;
}

export interface QueuePreset {
  max_stamina_budget?: number | null;
  on_no_stamina?: 'stop' | 'skip_stamina_tasks' | 'refill_from_stamina_box' | null;
  on_task_failed?: 'stop' | 'continue' | null;
  id: string;
  name: string;
  items: PresetItemSpec[];
  created_at: string;
  rounds?: number;
  rest?: boolean;
  description?: string;
}

export type SavePresetRequest = Pick<QueuePreset, 'name' | 'items'> & Partial<Pick<QueuePreset,
  'id' | 'rounds' | 'rest' | 'description' | 'max_stamina_budget' | 'on_no_stamina' | 'on_task_failed'>>;

export type ScheduleKind = 'daily' | 'interval' | 'once';

export interface ScheduleRetry {
  attempt: number;
  limit: number;
  next_at: string;
}

export interface PendingJournal {
  journal: string;
  entry: string;
  revision: string;
  details: Record<string, unknown>;
}

export interface GuildWeek {
  device_id: string; account_id: string; kirin_at: string; boss_at: string; feast_at: string;
  feast_weekdays: number[]; raid_at: string; daily_at: string; block_minutes: number;
}

export interface ScheduleRule {
  priority?: number;
  priority_is_default?: boolean;
  window_end_hhmm?: string;
  deadline_minutes?: number | null;
  drain_minutes?: number;
  jitter_minutes?: number;
  account_id?: string;
  id: string;
  name: string;
  device_id: string;
  kind: ScheduleKind;
  time_hhmm: string;
  weekdays: number[];
  interval_minutes: number;
  run_at: string;
  target_type: 'task' | 'preset';
  target_key: string;
  times: number | null;
  options: Record<string, unknown>;
  auto_start: boolean;
  enabled: boolean;
  retry_limit: number;
  retry_delay_minutes: number;
  retry: ScheduleRetry | null;
  /** Run at the due time inside the running task (at its next round boundary). */
  cut_in?: boolean;
  last_run_at: string;
  next_run_at: string;
  missed_at: string;
  missed_reason: string;
  last_error: string;
}

export type SaveScheduleRequest = Partial<Omit<ScheduleRule, 'retry' | 'priority' | 'priority_is_default'>> & Pick<ScheduleRule, 'device_id'> & {priority?: number | null};

export interface MissedScheduleEvent {
  kind: string;
  rule_id: string;
  name: string;
  device_id: string;
  missed_at: string;
  reason: string;
}

export interface SchedulesState {
  conflicts?: {device_id:string;first_rule_id:string;second_rule_id:string;at:string;suggestion:string}[];
  rules: ScheduleRule[];
  missed: MissedScheduleEvent[];
}

export interface FailureImage {
  index: number;
  roles: string[];
}

export interface LogEntry {
  seq: number;
  ts: string;
  device_id: string;
  level: string;
  logger: string;
  task: string;
  run_id?: string;
  message: string;
  kind: 'log' | 'step' | 'trace';
  event: string;
  fields: Record<string, unknown>;
}

export interface SafetyWarning {
  key: string;
  label: string;
  old_value: unknown;
  new_value: unknown;
  reason: string;
}

export interface ConfigView {
  migration?: { source_version: number; target_version: number; removed: string[] } | null;
  path: string;
  exists: boolean;
  raw_toml: string;
  settings: Record<string, Record<string, unknown>>;
  validation_error: string;
  has_backup: boolean;
}

export interface EmulatorInstance {
  vendor: string;
  index: number;
  name: string;
  address: string;
  aliases?: string[];
  running: boolean;
}

export interface SaveConfigResponse {
  saved: boolean;
  requires_confirmation: boolean;
  warnings: SafetyWarning[];
  path: string;
  backup_path: string;
  hot_reload?: boolean;
  raw_toml?: string;
  settings?: Record<string, Record<string, unknown>>;
}

export interface CreateConfigFromExampleResponse {
  created: boolean;
  already_exists: boolean;
  path: string;
  raw_toml?: string;
  settings?: Record<string, Record<string, unknown>>;
}

export interface QuickActionConfig {
  task_key: string;
  label: string;
  default_count: number;
}

export type GuideSuggestedTask = QuickActionConfig;

export interface GuideStepOverride {
  id: string;
  title?: string;
  description?: string;
}

export interface TipOverride {
  id: string;
  title?: string;
  body?: string;
}

export interface UiConfig {
  guide_enabled: boolean;
  tips_enabled: boolean;
  quick_actions: (QuickActionConfig | { preset_id: string; label: string })[];
  guide_try_task: GuideSuggestedTask;
  guide_try_secondary: GuideSuggestedTask | null;
  guide_steps: GuideStepOverride[];
  tips: TipOverride[];
}

export interface ScreenshotCaptureResult {
  captured: boolean;
  skipped: boolean;
  reason?: string;
  message?: string;
  captured_at: string;
  size?: number;
}

export type ScreenPoint = [x: number, y: number];

export type DeviceInput =
  | { type: 'tap'; x: number; y: number }
  | { type: 'swipe'; points: ScreenPoint[]; duration_ms: number };

export type DeviceInputResult = ScreenshotCaptureResult & { ok: true };

export interface SkipResult {
  skipped: boolean;
  mode: 'active' | 'pending' | 'empty';
  item?: QueueItem;
}

export interface ConsoleSnapshot {
  server_boot_id?: string;
  tasks: TaskCatalogEntry[];
  devices: Device[];
  presets: QueuePreset[];
  schedules: SchedulesState;
  queues?: Record<string, QueueItem[]>;
}

export type ConsoleWsEvent =
  | { type: 'cleanup_finished'; result: CleanupResult }
  | ({ type: 'snapshot' } & ConsoleSnapshot)
  | { type: 'log_backlog'; device_id: string; entries: LogEntry[]; replace?: boolean }
  | { type: 'log'; device_id: string; entry: LogEntry }
  | ({ type: 'device_state' } & WorkerSnapshot)
  | { type: 'manual_hold_updated'; device_id: string; manual_hold: ManualQueueHold | null }
  | { type: 'queue_updated'; device_id: string; items: QueueItem[] }
  | { type: 'task_finished'; device_id: string; device_name: string; item: QueueItem }
  | { type: 'schedule_fired'; rule_id: string; name: string; device_id: string; ts?: string; due_at?: string }
  | ({ type: 'schedule_missed' } & MissedScheduleEvent)
  | { type: 'devices_updated' }
  | { type: 'task_defaults_updated'; from_backup?: boolean }
  | { type: 'presets_updated'; presets: QueuePreset[] }
  | { type: 'schedules_updated'; schedules: SchedulesState }
  | { type: 'ui_config_updated'; ui_config: UiConfig }
  | { type: 'notifications_updated' }
  | { type: 'pong' };

export interface AuthStatus {
  lan: boolean;
  remote: boolean;
  paired: boolean;
  can_admin: boolean;
}

export interface LanInfo {
  lan: boolean;
  urls: string[];
  session_count: number;
}

export type PushProvider = 'wxpusher' | 'pushplus' | 'webhook' | 'feishu' | 'dingtalk' | 'telegram' | 'bark';
export type WebhookMethod = 'POST' | 'GET';
export type WebhookContentType = 'application/json' | 'application/x-www-form-urlencoded' | 'text/plain' | 'multipart/form-data';

export interface WebhookTemplate {
  method: WebhookMethod;
  content_type: WebhookContentType;
  body_template: string;
}

export interface QuietHours {
  enabled: boolean;
  start: string;
  end: string;
}

export interface NotificationSettings extends Partial<WebhookTemplate> {
  vault_locked?: boolean;
  vault_warning?: string;
  channels?: Record<string, NotificationSettings>;
  has_signing_secret?: boolean;
  signing_secret?: string;
  severities?: string[];
  lan_deep_links?: boolean;
  daily_digest_at?: string;
  enabled: boolean;
  provider: PushProvider;
  on_preview?: boolean;
  on_success: boolean;
  on_failure: boolean;
  task_keys: string[] | null;
  uid: string;
  has_token: boolean;
  url_origin?: string;
  has_headers?: boolean;
  quiet_hours?: QuietHours;
}

export type NotificationChanges = Omit<NotificationSettings, 'has_token' | 'url_origin' | 'has_headers'> & {
  token?: string;
  url?: string;
  headers?: Record<string, string>;
};

export type DeviceConfig = Omit<Device, 'worker' | 'queue_length' | 'pending_count' | 'next_schedule_at'> & { hot_reload?: boolean };

export interface CleanupPolicy {
  images_days: number;
  run_days: number;
  runs_max_bytes: number;
  native_keep: number;
  native_days: number;
  protect_hours: number;
}

export interface CleanupResult {
  dry_run: boolean;
  freed_bytes: number;
  images_removed: number;
  runs_removed: number;
  logs_removed: number;
  runs_bytes_after: number;
  finished_at: string;
  errors: string[];
  actions?: string[];
}

export interface MaintenanceStatus {
  enabled: boolean;
  policy: CleanupPolicy;
  defaults: CleanupPolicy;
  last_result: CleanupResult | null;
  running: boolean;
  usage: { runs?: number; native?: number; captures?: number };
}

export interface FeedbackBundle {
  filename: string;
  path: string;
  size: number;
  email: string;
  subject: string;
  body: string;
  runs: string[];
  skipped: string[];
  download_url: string;
}
