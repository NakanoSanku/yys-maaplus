export type WorkerState =
  | 'idle'
  | 'starting'
  | 'running'
  | 'pausing'
  | 'paused'
  | 'stopping'
  | 'error';

export type QueueStatus =
  | 'pending'
  | 'running'
  | 'paused'
  | 'done'
  | 'failed'
  | 'cancelled'
  | 'skipped';

export interface TaskCatalogEntry {
  key: string;
  name: string;
  scene: string;
  start_hint: string;
  enabled_by_default: boolean;
  takes_times: boolean;
  category: 'routine' | 'activity' | 'battle';
  summary?: string;
  stop_when?: string;
  start_screen?: string;
  notes?: string;
  verified?: boolean;
  /** Set for 一键日常 / 一键绘卷: adding it queues the tasks of that plan one by one. */
  plan_id?: string;
}

export interface QueueItem {
  id: string;
  task: string;
  task_name: string;
  times: number | null;
  options: Record<string, unknown>;
  status: QueueStatus;
  completed: number;
  result: Record<string, unknown> | null;
  error: string;
  report_path: string;
  created_at: string;
  started_at: string;
  finished_at: string;
  schedule_id: string;
  /** Plan (组合方案) this item belongs to, and which round of it. */
  group_id?: string;
  group_name?: string;
  round?: number;
  rounds?: number;
}

export interface WorkerSnapshot {
  connection?: 'connected' | 'disconnected';
  device_id: string;
  state: WorkerState;
  last_error: string;
  current_item: QueueItem | null;
  has_screenshot: boolean;
  last_screenshot_at: string;
}

export interface Device {
  id: string;
  name: string;
  serial: string;
  adb_path: string;
  config_file: string;
  enabled: boolean;
  safe_mode: boolean;
  identity: string;
  last_error: string;
  worker: WorkerSnapshot;
  queue_length: number;
  pending_count: number;
  next_schedule_at: string;
}

export interface DiscoveredAliasGroup {
  identity: string;
  addresses: string[];
  adb_path: string;
  selected_address: string;
  model: string;
}

export interface PresetItemSpec {
  task: string;
  times?: number | null;
  options?: Record<string, unknown>;
}

export interface QueuePreset {
  id: string;
  name: string;
  items: PresetItemSpec[];
  created_at: string;
  rounds?: number;
  rest?: boolean;
  description?: string;
}

export type ScheduleKind = 'daily' | 'interval' | 'once';

export interface ScheduleRule {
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
  /** Run at the due time inside the running task (at its next round boundary). */
  cut_in?: boolean;
  last_run_at: string;
  next_run_at: string;
  missed_at: string;
  missed_reason: string;
  last_error: string;
}

export interface FosterState {
  auto_refoster: boolean;
  device_id: string;
  auto_start: boolean;
  last_triggered_due: string;
  missed_due_at: string;
  exists: boolean;
  path: string;
  next_due_epoch: number;
  next_due_at: string;
  reason: string;
}

export interface MissedScheduleEvent {
  kind: string;
  rule_id: string;
  name: string;
  device_id: string;
  missed_at: string;
  reason: string;
}

export interface SchedulesState {
  rules: ScheduleRule[];
  foster: FosterState;
  missed: MissedScheduleEvent[];
}

export interface LogEntry {
  seq: number;
  ts: string;
  device_id: string;
  level: string;
  logger: string;
  task: string;
  message: string;
  kind: 'log' | 'trace';
  event: string;
  fields: Record<string, unknown>;
}

export interface FailureReport {
  id: string;
  report_dir: string;
  summary: Record<string, unknown>;
  summary_md: string;
  traceback: string;
  images: string[];
}

export interface HistoryItem {
  id: string;
  source: 'queue' | 'run_dir';
  run_id: string;
  device_id: string;
  device_name: string;
  task: string;
  task_name: string;
  outcome: string;
  completed: number;
  times: number | null;
  result: Record<string, unknown> | null;
  error: string;
  report_path: string;
  schedule_id?: string;
  started_at?: string;
  finished_at?: string;
  duration_seconds?: number | null;
  timestamp: string;
  failures: FailureReport[];
}

export type TimelineSource = 'running' | 'queue' | 'schedule' | 'foster' | 'history';
export type EstimateBasis = 'history' | 'default' | 'unknown';

export interface TimelineEntry {
  id: string;
  device_id: string;
  device_name: string;
  source: TimelineSource;
  task_key: string;
  task_name: string;
  times: number;
  completed: number;
  status: string;
  planned_at: string;
  expected_start: string;
  expected_end: string;
  estimate_seconds: number | null;
  estimate_basis: EstimateBasis;
  schedule_id: string;
  schedule_name: string;
  queue_item_id: string;
  auto_start: boolean;
  note: string;
}

export interface TimelineResponse {
  now: string;
  hours: number;
  device_id: string;
  entries: TimelineEntry[];
}

export interface SafetyWarning {
  key: string;
  label: string;
  old_value: unknown;
  new_value: unknown;
  reason: string;
}

export interface ConfigView {
  path: string;
  exists: boolean;
  raw_toml: string;
  settings: Record<string, Record<string, unknown>>;
  validation_error: string;
  has_backup: boolean;
}

export interface SaveConfigResponse {
  saved: boolean;
  requires_confirmation: boolean;
  warnings: SafetyWarning[];
  path: string;
  backup_path: string;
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
  quick_actions: QuickActionConfig[];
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

export interface SkipResult {
  skipped: boolean;
  mode: 'active' | 'pending' | 'empty';
  item?: QueueItem;
}

export interface ConsoleSnapshot {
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
  | { type: 'trace'; device_id: string; event: string; task: string; fields: Record<string, unknown> }
  | ({ type: 'device_state' } & WorkerSnapshot)
  | { type: 'queue_updated'; device_id: string; items: QueueItem[] }
  | { type: 'task_finished'; device_id: string; device_name: string; item: QueueItem }
  | { type: 'schedule_fired'; rule_id: string; name: string; device_id: string; ts?: string; due_at?: string }
  | ({ type: 'schedule_missed' } & MissedScheduleEvent)
  | { type: 'devices_updated' }
  | { type: 'ui_config_updated'; ui_config: UiConfig }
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

export type DeviceConfig = Omit<Device, 'worker' | 'queue_length' | 'pending_count' | 'next_schedule_at'>;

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
