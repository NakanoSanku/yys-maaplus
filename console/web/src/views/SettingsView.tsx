import { useCallback, useContext, useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { CheckboxList, CheckboxListItem } from '@astryxdesign/core/CheckboxList';
import { Code } from '@astryxdesign/core/Code';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader, LayoutPanel } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, StackItem, VStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Token } from '@astryxdesign/core/Token';
import { Toolbar } from '@astryxdesign/core/Toolbar';
import { VisuallyHidden } from '@astryxdesign/core/VisuallyHidden';
import {
  ArrowLeft,
  Bell,
  ChevronRight,
  Copy,
  HardDrive,
  LayoutList,
  MonitorSmartphone,
  Plus,
  Send,
  Smartphone,
  Sparkles,
  Trash2,
  Unplug,
} from 'lucide-react';
import { consoleApi } from '../api/client';
import type {
  ConfigView,
  Device,
  LanInfo,
  MaintenanceStatus,
  NotificationSettings,
  PushProvider,
  SafetyWarning,
  TaskCatalogEntry,
} from '../api/types';
import { DeviceConnectCard } from '../components/DeviceConnectCard';
import { FeedbackButton } from '../components/FeedbackButton';
import { InlineError, LoadingState, PanelHeader } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { challengeValidationError, teamPresetError, type TeamPresetValue } from '../components/TaskChallengeFields';
import { TaskDefaultsContext } from '../hooks/useDeviceTaskDefaults';
import { AstryxZhCnProvider } from '../i18n/zhCn';
import { copyText } from '../utils/clipboard';
import { formatActionableError, formatBytes } from '../utils/labels';
import { encodeQrMatrix, renderQrPathD } from '../utils/qrSvg';
import { BackupSettings } from './BackupSettings';
import { BattleDefaultSettings, battleDefaultTasks, battleDefaultsPatch } from './BattleDefaultSettings';
import {
  DEFAULT_QUIET_HOURS, DEFAULT_WEBHOOK, EMPTY_WEBHOOK_DRAFT, QuietHoursFields, WebhookFields,
  WebhookPresetSelect, quietHoursError, readWebhookHeaders, webhookFormError, webhookTemplateFor,
  type QuietTimeErrors, type WebhookDraft,
} from './NotificationFields';
import { TaskPreferencesForm } from './TaskPreferencesForm';
import { configuredTeamPreset, TeamPresetSettings, type PresetDrafts } from './TeamPresetSettings';

const PUSH_PROVIDERS: Array<{ value: PushProvider; label: string }> = [
  { value: 'wxpusher', label: 'WxPusher' },
  { value: 'pushplus', label: 'pushplus（推送加）' },
  { value: 'webhook', label: 'Webhook' },
];

type PreferenceGroup = 'prefs' | 'roster';
type SettingsGroupKey = 'devices' | PreferenceGroup | 'notify' | 'lan' | 'storage';

const SETTINGS_GROUPS: Array<{ key: SettingsGroupKey; label: string; icon: ReactNode }> = [
  { key: 'devices', label: '模拟器', icon: <MonitorSmartphone size={16} aria-hidden="true" /> },
  { key: 'prefs', label: '任务配置', icon: <Sparkles size={16} aria-hidden="true" /> },
  { key: 'roster', label: '队伍预设', icon: <LayoutList size={16} aria-hidden="true" /> },
  { key: 'notify', label: '消息推送', icon: <Bell size={16} aria-hidden="true" /> },
  { key: 'lan', label: '手机遥控', icon: <Smartphone size={16} aria-hidden="true" /> },
  { key: 'storage', label: '存储与反馈', icon: <HardDrive size={16} aria-hidden="true" /> },
];

export interface SettingsViewProps {
  devices: Device[];
  selectedDeviceId: string;
  tasks: TaskCatalogEntry[];
  canAdmin: boolean;
  remote: boolean;
  isPhone: boolean;
  rosterSyncBusy: boolean;
  notificationsRevision?: number;
  importedTaskConfigsRevision?: number;
  onRefresh: () => Promise<void>;
  onSelectDevice: (deviceId: string) => void;
  onRunRosterSync: (deviceId: string) => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
}

function SettingsLoadNotice({ loading, error, onRetry }: { loading: string; error: string; onRetry: () => void }) {
  if (error) {
    return (
      <InlineError
        title={error}
        endContent={<Button label="重试" variant="secondary" size="sm" onClick={onRetry} />}
      />
    );
  }
  return <LoadingState>{loading}</LoadingState>;
}

function describeSafetyWarnings(warnings: SafetyWarning[]) {
  const labelsByReason = new Map<string, string[]>();
  for (const { label, reason } of warnings) {
    const labels = labelsByReason.get(reason) ?? [];
    labels.push(label);
    labelsByReason.set(reason, labels);
  }
  return Array.from(labelsByReason, ([reason, labels]) =>
    [reason, ...labels.map((label) => `• ${label}`)].join('\n'),
  ).join('\n\n');
}

interface DevicePreferencesProps extends Pick<SettingsViewProps, 'tasks' | 'canAdmin' | 'isPhone' | 'onNotify' | 'onRunRosterSync' | 'rosterSyncBusy'> {
  device: Device | null;
  barrierCardTypes?: string[];
  group: PreferenceGroup | null;
  onDirtyGroupsChange?: (dirty: { prefs: boolean; roster: boolean }) => void;
}

function DevicePreferences({
  device,
  tasks,
  barrierCardTypes,
  canAdmin,
  isPhone,
  group,
  onNotify,
  onRunRosterSync,
  rosterSyncBusy,
  onDirtyGroupsChange,
}: DevicePreferencesProps) {
  const deviceId = device?.id;
  const taskDefaults = useContext(TaskDefaultsContext);
  const configTarget = useMemo(() => deviceId ? { device_id: deviceId } : { config_file: 'config.toml' }, [deviceId]);
  const [configView, setConfigView] = useState<ConfigView>();
  const [configError, setConfigError] = useState('');
  const [loadVersion, setLoadVersion] = useState(0);
  const [taskPatch, setTaskPatch] = useState<Record<string, Record<string, unknown>>>({});
  const [battleTaskKey, setBattleTaskKey] = useState('');
  const [presetDrafts, setPresetDrafts] = useState<PresetDrafts>({});
  const [savingConfig, setSavingConfig] = useState(false);
  const [confirmation, setConfirmation] = useState<{ group: PreferenceGroup; warnings: SafetyWarning[] } | null>(null);
  const configRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    const request = new AbortController();
    configRequest.current = request;
    void consoleApi.getConfig(configTarget, request.signal).then((config) => {
      if (!request.signal.aborted) setConfigView(config);
    }).catch((error) => {
      if (!request.signal.aborted) setConfigError(formatActionableError(error, '读取任务配置失败'));
    });
    return () => request.abort();
  }, [configTarget, loadVersion]);

  const reloadConfig = () => {
    setConfigView(undefined);
    setConfigError('');
    setLoadVersion((version) => version + 1);
  };

  const mergedSettings = useMemo(() => {
    const base = { ...configView?.settings };
    for (const [sec, fields] of Object.entries(taskPatch)) {
      base[sec] = { ...base[sec], ...fields };
    }
    return base;
  }, [configView, taskPatch]);

  const isRoster = group === 'roster';
  const title = isRoster ? '队伍预设' : '任务配置';
  const battleForms = useMemo(
    () => battleDefaultTasks(tasks).filter((task) => configView?.settings[task.key]),
    [tasks, configView],
  );
  const battleTask = battleForms.find((task) => task.key === battleTaskKey) ?? battleForms[0];
  const dirtyBattleKeys = useMemo(
    () => new Set(battleForms.filter((task) => Boolean(taskPatch[task.key])).map((task) => task.key)),
    [battleForms, taskPatch],
  );
  const { battleError, errorBattleKeys } = useMemo(() => {
    const errors = new Set<string>();
    let firstError = '';
    for (const task of battleForms) {
      if (!taskPatch[task.key]) continue;
      const error = challengeValidationError(task, mergedSettings[task.key], false);
      if (!error) continue;
      errors.add(task.key);
      if (!firstError) firstError = `「${task.name}」${error}`;
    }
    return { battleError: firstError, errorBattleKeys: errors };
  }, [battleForms, taskPatch, mergedSettings]);

  const presetEntries = Object.entries(presetDrafts);
  const invalidPreset = presetEntries.map(([key, value]) => {
    const task = tasks.find((task) => task.key === key);
    return { name: task?.name ?? key, error: teamPresetError(value, task?.team_preset_count === 2) };
  }).find(({ error }) => error);
  const rosterError = configView?.validation_error || (invalidPreset
    ? `「${invalidPreset.name}」${invalidPreset.error}`
    : '');
  const prefsDirty = Object.keys(taskPatch).length > 0;
  const rosterDirty = presetEntries.length > 0;
  const hasConfigChanges = isRoster ? rosterDirty : prefsDirty;

  useEffect(() => {
    onDirtyGroupsChange?.({ prefs: prefsDirty, roster: rosterDirty });
  }, [prefsDirty, rosterDirty, onDirtyGroupsChange]);

  const resetDraft = () => {
    if (isRoster) setPresetDrafts({});
    else setTaskPatch({});
  };
  const setPref = (section: string, key: string, value: unknown) => {
    setTaskPatch((prev) => {
      const stored = configView?.settings[section]?.[key];
      const nextSection = { ...prev[section], [key]: value };
      if (stored !== undefined && JSON.stringify(stored) === JSON.stringify(value)) {
        delete nextSection[key];
      }
      const next = { ...prev };
      if (Object.keys(nextSection).length > 0) next[section] = nextSection;
      else delete next[section];
      return next;
    });
  };
  const setBattleDefaults = (key: string, values: Record<string, unknown>) => {
    const patch = battleDefaultsPatch(key, values, configView?.settings[key]);
    setTaskPatch((prev) => {
      const next = { ...prev };
      if (Object.keys(patch).length) next[key] = patch;
      else delete next[key];
      return next;
    });
  };
  const resetBattleTask = (key: string) => {
    setTaskPatch((prev) => {
      if (!(key in prev)) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
  };
  const setPreset = (key: string, value: TeamPresetValue) => {
    setPresetDrafts((prev) => {
      const next = { ...prev, [key]: value };
      if (JSON.stringify(value) === JSON.stringify(configuredTeamPreset(configView?.settings[key]))) delete next[key];
      return next;
    });
  };
  const resetPresetTask = (key: string) => {
    setPresetDrafts((prev) => {
      if (!(key in prev)) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
  };

  const savePreferences = async (confirmed = false) => {
    const request = configRequest.current;
    if (!group || !canAdmin || !configView || !hasConfigChanges || !request || request.signal.aborted || savingConfig
      || (isRoster ? !deviceId || rosterError : battleError)) return;
    const patch = isRoster ? Object.fromEntries(presetEntries.map(([key, value]) => [key, value === false
      ? { preset_enabled: false }
      : { preset_enabled: true, preset: Array.isArray(value) ? value.map((team) => team.trim()) : value.trim() }])) : taskPatch;
    setSavingConfig(true);
    try {
      const res = await consoleApi.saveConfig({ ...configTarget, patch, confirmed });
      if (res.requires_confirmation) {
        if (!request.signal.aborted) setConfirmation({ group, warnings: res.warnings });
        return;
      }
      taskDefaults?.invalidateAll();
      if (request.signal.aborted) return;
      setConfirmation(null);
      resetDraft();
      reloadConfig();
      onNotify(isRoster ? '队伍预设已保存' : '偏好设置已保存');
    } catch (err) {
      if (!request.signal.aborted) onNotify(formatActionableError(err, isRoster ? '保存队伍预设失败' : '保存偏好失败'), true);
    } finally {
      if (!request.signal.aborted) setSavingConfig(false);
    }
  };

  if (!group) return null;

  const safetyWarnings = confirmation?.group === group ? confirmation.warnings : [];
  const loadNotice = !configView && (!isRoster || device) ? (
    <SettingsLoadNotice loading={`正在读取${title}…`} error={configError} onRetry={reloadConfig} />
  ) : null;
  const actions = canAdmin && configView && hasConfigChanges ? (
    <>
      <Button label="取消修改" size="sm" variant="ghost" isDisabled={savingConfig} onClick={resetDraft} />
      <Button
        label={isRoster ? '保存队伍预设' : '保存偏好'}
        type={isRoster ? 'button' : 'submit'}
        size="sm"
        variant="primary"
        isLoading={savingConfig}
        isDisabled={Boolean(isRoster ? rosterError : battleError)}
        onClick={isRoster ? () => void savePreferences() : undefined}
      />
    </>
  ) : null;
  const preferenceError = configView?.validation_error || battleError;
  const prefsChangedFields = Object.values(taskPatch).reduce((count, sec) => count + Object.keys(sec).length, 0);
  const prefsDirtySummary = preferenceError
    ? '存在未通过校验的配置，请修正后保存'
    : `已修改 ${prefsChangedFields} 项配置，保存后生效`;
  const rosterDirtySummary = rosterError
    ? '存在无效的队伍预设，请修正后保存'
    : `已修改 ${presetEntries.length} 项队伍预设，保存后生效`;

  return (
    <>
      {isRoster ? (
        <TeamPresetSettings
          device={device}
          tasks={tasks}
          settings={configView?.settings}
          drafts={presetDrafts}
          isPhone={isPhone}
          disabled={!canAdmin || savingConfig || Boolean(configView?.validation_error)}
          canSync={Boolean(device?.enabled && !savingConfig)}
          rosterSyncBusy={rosterSyncBusy}
          notice={loadNotice || (rosterError && device && <InlineError title={rosterError} />)}
          actions={actions}
          dirtySummary={rosterDirtySummary}
          onChange={setPreset}
          onResetTask={resetPresetTask}
          onRunRosterSync={onRunRosterSync}
        />
      ) : (
        <TaskPreferencesForm
          deviceName={device?.name}
          settings={configView ? mergedSettings : undefined}
          battleDefaults={battleTask && (
            <BattleDefaultSettings
              task={battleTask}
              tasks={battleForms}
              values={mergedSettings[battleTask.key]}
              dirtyKeys={dirtyBattleKeys}
              errorKeys={errorBattleKeys}
              isPhone={isPhone}
              disabled={!canAdmin || savingConfig}
              onSelect={setBattleTaskKey}
              onChange={(values) => setBattleDefaults(battleTask.key, values)}
              onResetTask={resetBattleTask}
            />
          )}
          barrierCardTypes={barrierCardTypes}
          notice={loadNotice || (preferenceError && <InlineError title={preferenceError} />)}
          actions={actions}
          dirtySummary={prefsDirtySummary}
          isPhone={isPhone}
          disabled={!canAdmin || savingConfig}
          onChange={setPref}
          onSave={() => void savePreferences()}
        />
      )}

      <ResponsiveConfirm
        isOpen={canAdmin && safetyWarnings.length > 0}
        onOpenChange={(open) => {
          if (!open) setConfirmation(null);
        }}
        title="确认自动操作开关"
        description={describeSafetyWarnings(safetyWarnings)}
        cancelLabel="取消"
        actionLabel="确认保存"
        actionVariant="destructive"
        isActionLoading={savingConfig}
        onAction={() => void savePreferences(true)}
      />
    </>
  );
}

export function SettingsView({
  devices,
  selectedDeviceId,
  tasks,
  canAdmin,
  remote,
  isPhone,
  rosterSyncBusy,
  notificationsRevision = 0,
  importedTaskConfigsRevision = 0,
  onRefresh,
  onSelectDevice,
  onRunRosterSync,
  onNotify,
}: SettingsViewProps) {
  const activeDevice = devices.find((d) => d.id === selectedDeviceId) ?? devices[0] ?? null;
  const barrierCardTypes = tasks.find((t) => t.key === 'barrier_card')?.card_types;
  const notifyHeadingId = useId();
  const deviceSwitchBaseId = useId();

  const [activeGroup, setActiveGroup] = useState<SettingsGroupKey>('devices');
  const [mobileView, setMobileView] = useState<'nav' | 'detail'>('nav');
  const [dirtyPrefGroups, setDirtyPrefGroups] = useState<{ prefs: boolean; roster: boolean }>({
    prefs: false,
    roster: false,
  });

  // --- Device management ---
  const [addingDevice, setAddingDevice] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Device | null>(null);
  const [deletingDevice, setDeletingDevice] = useState(false);
  const [deviceBusyId, setDeviceBusyId] = useState('');

  // --- Notifications ---
  const [notif, setNotif] = useState<NotificationSettings | null>(null);
  const [savedNotif, setSavedNotif] = useState<NotificationSettings | null>(null);
  const [notifToken, setNotifToken] = useState<string | undefined>(undefined);
  const [webhookDraft, setWebhookDraft] = useState<WebhookDraft>(EMPTY_WEBHOOK_DRAFT);
  const [notifBusy, setNotifBusy] = useState<'save' | 'test' | ''>('');
  const [notifDirty, setNotifDirty] = useState(false);
  const [notifValidated, setNotifValidated] = useState(false);
  const [quietTimeErrors, setQuietTimeErrors] = useState<QuietTimeErrors>({});
  const [quietResetKey, setQuietResetKey] = useState(0);
  const [notificationError, setNotificationError] = useState('');
  const quietHours = notif?.quiet_hours ?? DEFAULT_QUIET_HOURS;
  const isWebhook = notif?.provider === 'webhook';
  const {
    method = DEFAULT_WEBHOOK.method, content_type = DEFAULT_WEBHOOK.content_type,
    body_template = DEFAULT_WEBHOOK.body_template,
  } = notif ?? {};
  const webhookTemplate = { method, content_type, body_template };
  const hasDestination = isWebhook ? Boolean(notif?.url_origin) : Boolean(notif?.has_token);
  const notifValidationError = (quietHours.enabled && (quietTimeErrors.start || quietTimeErrors.end)
    ? '请填写有效的免打扰开始和结束时间' : quietHoursError(quietHours))
    || (isWebhook ? webhookFormError(webhookTemplate, webhookDraft, hasDestination) : '');

  const updateNotif = (changes: Partial<NotificationSettings>) => {
    setNotif((current) => current && { ...current, ...changes });
    setNotifDirty(true);
  };

  // --- LAN remote access ---
  const [lanInfo, setLanInfo] = useState<LanInfo | null>(null);
  const [lanError, setLanError] = useState('');
  const [revokingLan, setRevokingLan] = useState(false);

  // --- Storage cleanup ---
  const [storage, setStorage] = useState<MaintenanceStatus | null>(null);
  const [storageError, setStorageError] = useState('');
  const [cleaningStorage, setCleaningStorage] = useState(false);

  const loadNotifications = useCallback(async () => {
    setNotificationError('');
    try {
      const loaded = await consoleApi.getNotificationSettings();
      setNotif(loaded);
      setSavedNotif(loaded);
      setNotifToken(undefined);
      setWebhookDraft(EMPTY_WEBHOOK_DRAFT);
      setNotifDirty(false);
      setNotifValidated(false);
    } catch (error) {
      setNotificationError(formatActionableError(error, '读取推送设置失败'));
    }
  }, []);

  const loadLanInfo = useCallback(async () => {
    setLanError('');
    try {
      setLanInfo(await consoleApi.getLanInfo());
    } catch (error) {
      setLanError(formatActionableError(error, '读取手机遥控设置失败'));
    }
  }, []);

  const canManageLocalSettings = canAdmin && !remote;
  useEffect(() => {
    if (!canManageLocalSettings) return;
    void loadNotifications();
  }, [canManageLocalSettings, loadNotifications, notificationsRevision]);
  useEffect(() => {
    if (canManageLocalSettings) void loadLanInfo();
  }, [canManageLocalSettings, loadLanInfo]);

  const loadStorage = useCallback(async () => {
    setStorageError('');
    try {
      setStorage(await consoleApi.getMaintenance());
    } catch (error) {
      setStorageError(formatActionableError(error, '读取存储信息失败'));
    }
  }, []);

  useEffect(() => {
    void loadStorage();
  }, [loadStorage]);

  const handleDisableSafeMode = async (dev: Device) => {
    setDeviceBusyId(dev.id);
    try {
      await consoleApi.updateDevice(dev.id, { safe_mode: false, config_file: 'config.toml' });
      await onRefresh();
      onNotify(`已解除「${dev.name}」的试运行次数限制`);
    } catch (err) {
      onNotify(formatActionableError(err, '操作失败'), true);
    } finally {
      setDeviceBusyId('');
    }
  };

  const handleToggleDeviceEnabled = async (dev: Device, enabled: boolean) => {
    setDeviceBusyId(dev.id);
    try {
      await consoleApi.updateDevice(dev.id, { enabled });
      await onRefresh();
    } catch (err) {
      onNotify(formatActionableError(err, '更新设备失败'), true);
    } finally {
      setDeviceBusyId('');
    }
  };

  const handleSaveNotif = async () => {
    if (!notif || !notifDirty || notifBusy) return;
    setNotifValidated(true);
    if (notifValidationError) return;
    setNotifBusy('save');
    try {
      const saved = await consoleApi.saveNotificationSettings({
        enabled: notif.enabled,
        provider: notif.provider,
        on_success: notif.on_success,
        on_failure: notif.on_failure,
        task_keys: notif.task_keys,
        uid: isWebhook ? '' : notif.uid.trim(),
        quiet_hours: quietHours,
        ...(isWebhook ? {
          ...webhookTemplate,
          url: webhookDraft.url.trim() || undefined,
          headers: readWebhookHeaders(webhookDraft.headers),
        } : { token: notifToken?.trim() }),
      });
      setNotif(saved);
      setSavedNotif(saved);
      setNotifToken(undefined);
      setWebhookDraft({ ...EMPTY_WEBHOOK_DRAFT, preset: webhookDraft.preset });
      setNotifDirty(false);
      setNotifValidated(false);
      onNotify(isWebhook ? '消息推送设置已保存' : '微信推送设置已保存');
    } catch (err) {
      onNotify(formatActionableError(err, '保存推送失败'), true);
    } finally {
      setNotifBusy('');
    }
  };

  const handleResetNotif = () => {
    if (!savedNotif || notifBusy) return;
    setNotif(savedNotif);
    setNotifToken(undefined);
    setWebhookDraft(EMPTY_WEBHOOK_DRAFT);
    setNotifDirty(false);
    setNotifValidated(false);
    setQuietTimeErrors({});
    setQuietResetKey((key) => key + 1);
  };

  const handleTestNotif = async () => {
    if (notifBusy) return;
    setNotifBusy('test');
    try {
      await consoleApi.testNotification();
      onNotify(isWebhook ? 'Webhook 已接收测试请求，请查看接收端' : '测试消息已发送，请在微信查收');
    } catch (err) {
      onNotify(formatActionableError(err, '发送测试失败'), true);
    } finally {
      setNotifBusy('');
    }
  };

  const handleToggleAutoClean = async (enabled: boolean) => {
    if (!storage || !canAdmin) return;
    try {
      setStorage(await consoleApi.saveMaintenance({ enabled, policy: storage.policy }));
      onNotify(enabled ? '已开启每日自动清理' : '已关闭自动清理');
    } catch (err) {
      onNotify(formatActionableError(err), true);
    }
  };

  const handleCleanNow = async () => {
    if (!canAdmin || cleaningStorage) return;
    setCleaningStorage(true);
    try {
      const res = await consoleApi.runMaintenance(false);
      onNotify(
        res.freed_bytes > 0
          ? `清理完成，已释放 ${formatBytes(res.freed_bytes)}`
          : '当前很干净，没有需要清理的旧缓存',
      );
      await loadStorage();
    } catch (err) {
      onNotify(formatActionableError(err, '清理失败'), true);
    } finally {
      setCleaningStorage(false);
    }
  };

  const handleCopy = async (text: string) => {
    try {
      await copyText(text);
      onNotify('已复制到剪贴板');
    } catch {
      onNotify('复制失败，请手动复制', true);
    }
  };

  const handleRevokeLan = async () => {
    setRevokingLan(true);
    try {
      setLanInfo(await consoleApi.revokeAllSessions());
      onNotify('已断开所有手机连接，并更新配对码');
    } catch (err) {
      onNotify(formatActionableError(err), true);
    } finally {
      setRevokingLan(false);
    }
  };

  const lanUrl = lanInfo?.urls?.[0] ?? '';
  const pairingToken = useMemo(() => {
    if (!lanUrl) return '';
    try {
      return new URL(lanUrl).searchParams.get('pair')?.trim() ?? '';
    } catch {
      return '';
    }
  }, [lanUrl]);
  const qrMatrix = useMemo(() => (lanUrl ? encodeQrMatrix(lanUrl) : null), [lanUrl]);
  const qrSize = qrMatrix ? qrMatrix.length + 8 : 0;
  const qrPathD = useMemo(() => (qrMatrix ? renderQrPathD(qrMatrix, 4) : ''), [qrMatrix]);

  const groups = SETTINGS_GROUPS.filter((g) => canManageLocalSettings || (g.key !== 'notify' && g.key !== 'lan'));
  const groupAllowed = groups.some((g) => g.key === activeGroup);
  const group: SettingsGroupKey = groupAllowed ? activeGroup : 'devices';
  const effectiveMobileView = groupAllowed ? mobileView : 'nav';

  useEffect(() => {
    if (!groupAllowed) {
      setActiveGroup('devices');
      setMobileView('nav');
    }
  }, [groupAllowed]);

  const selectGroup = (key: SettingsGroupKey) => {
    setActiveGroup(key);
    if (isPhone) setMobileView('detail');
  };

  const isGroupDirty = (key: SettingsGroupKey) =>
    (key === 'prefs' && dirtyPrefGroups.prefs)
    || (key === 'roster' && dirtyPrefGroups.roster)
    || (key === 'notify' && notifDirty);

  const totalCacheBytes = (storage?.usage.runs ?? 0) + (storage?.usage.native ?? 0) + (storage?.usage.captures ?? 0);
  const detailVisible = !isPhone || effectiveMobileView === 'detail';
  const prefGroup: PreferenceGroup | null = detailVisible && (group === 'prefs' || group === 'roster') ? group : null;

  const remoteBanner = !canAdmin ? (
    <Banner
      status="info"
      container="card"
      collapsible={false}
      title="当前为手机遥控模式"
      description="模拟器管理和本机参数修改请在电脑端操作。"
    />
  ) : null;

  const devicesSubPage = detailVisible && group === 'devices' ? (
    <Card padding={0} className="yys-settings-card-shell">
      <Layout
        height="auto"
        defaultHasDividers
        header={
          <LayoutHeader padding={4}>
            <PanelHeader title="模拟器" level={1} icon={<MonitorSmartphone />}
              actions={canAdmin && (
                <Button
                  label={addingDevice ? '收起' : '添加模拟器'}
                  size="sm"
                  variant={addingDevice ? 'secondary' : 'primary'}
                  icon={addingDevice ? undefined : <Plus size={16} />}
                  aria-expanded={addingDevice}
                  onClick={() => setAddingDevice((v) => !v)}
                />
              )}
            />
          </LayoutHeader>
        }
        content={
          <LayoutContent padding={0} isScrollable={false}>
            <VStack>
              <Section
                variant="transparent"
                padding={4}
                dividers={addingDevice && canAdmin ? ['bottom'] : undefined}
              >
                {devices.length === 0 ? (
                  <EmptyState
                    title="暂未连接任何模拟器"
                    description={canAdmin ? '点击「添加模拟器」扫描并连接本机模拟器。' : '请在电脑端连接模拟器。'}
                    icon={<MonitorSmartphone size={24} aria-hidden="true" />}
                    isCompact
                  />
                ) : (
                  <List edge="flush" hasDividers aria-label="模拟器列表">
                    {devices.map((dev) => {
                      const switchLabelId = `${deviceSwitchBaseId}-${dev.id}`;
                      return (
                        <ListItem
                          key={dev.id}
                          align="center"
                          label={
                            <HStack gap={1.5} align="center" wrap="wrap">
                              <Text weight="semibold">{dev.name}</Text>
                              {dev.id === activeDevice?.id && <Token size="sm" color="blue" label="当前" />}
                              {dev.safe_mode && <Badge label="试运行限制" variant="warning" />}
                            </HStack>
                          }
                          description={<Code color="secondary">{dev.serial}</Code>}
                          endContent={
                            canAdmin ? (
                              <HStack gap={2} align="center" wrap="wrap">
                                {dev.safe_mode && (
                                  <Button
                                    label="解除次数限制"
                                    size="sm"
                                    variant="secondary"
                                    isDisabled={deviceBusyId === dev.id}
                                    onClick={() => void handleDisableSafeMode(dev)}
                                  />
                                )}
                                <VisuallyHidden id={switchLabelId}>{`启用 ${dev.name}`}</VisuallyHidden>
                                <Switch
                                  label="启用"
                                  isLabelHidden={isPhone}
                                  aria-labelledby={switchLabelId}
                                  size="sm"
                                  value={dev.enabled}
                                  isDisabled={deviceBusyId === dev.id}
                                  onChange={(val) => void handleToggleDeviceEnabled(dev, val)}
                                />
                                <IconButton
                                  label={`删除 ${dev.name}`}
                                  tooltip="移除模拟器"
                                  icon={<Trash2 size={14} />}
                                  size="sm"
                                  variant="ghost"
                                  isDisabled={deviceBusyId === dev.id}
                                  onClick={() => setDeleteTarget(dev)}
                                />
                              </HStack>
                            ) : undefined
                          }
                        />
                      );
                    })}
                  </List>
                )}
              </Section>

              {addingDevice && canAdmin && (
                <Section variant="transparent" padding={4} role="region" aria-label="添加模拟器">
                  <DeviceConnectCard
                    devices={devices}
                    canAdmin={canAdmin}
                    autoScan
                    compact
                    onConnected={async (devId) => {
                      setAddingDevice(false);
                      await onRefresh();
                      if (devId) onSelectDevice(devId);
                    }}
                    onNotify={onNotify}
                  />
                </Section>
              )}
            </VStack>
          </LayoutContent>
        }
      />
    </Card>
  ) : null;

  const devicePreferencesNode = (
    <DevicePreferences
      key={JSON.stringify([activeDevice?.id, activeDevice?.config_file, importedTaskConfigsRevision])}
      device={activeDevice}
      tasks={tasks}
      barrierCardTypes={barrierCardTypes}
      canAdmin={canAdmin}
      isPhone={isPhone}
      group={prefGroup}
      onNotify={onNotify}
      onRunRosterSync={onRunRosterSync}
      rosterSyncBusy={rosterSyncBusy}
      onDirtyGroupsChange={setDirtyPrefGroups}
    />
  );

  const notifySubPage = detailVisible && group === 'notify' && canManageLocalSettings ? (
    <form
      aria-labelledby={notifyHeadingId}
      onSubmit={(event) => {
        event.preventDefault();
        void handleSaveNotif();
      }}
    >
      <Card padding={0} className="yys-settings-card-shell" data-testid="notifications-section">
        <Layout
          height="auto"
          defaultHasDividers
          header={
            <LayoutHeader padding={4}>
              <PanelHeader title="消息推送" id={notifyHeadingId} level={1} icon={<Bell />}
                description="按任务结果发送通知。" />
            </LayoutHeader>
          }
          content={
            <LayoutContent padding={0} isScrollable={false}>
              <VStack>
                {!notif ? (
                  <Section variant="transparent" padding={4}>
                    <SettingsLoadNotice
                      loading="正在读取推送设置…"
                      error={notificationError}
                      onRetry={() => void loadNotifications()}
                    />
                  </Section>
                ) : (
                  <>
                    <Section variant="transparent" padding={4} dividers={['bottom']}>
                      <FormLayout direction="vertical">
                        <CheckboxInput
                          label={isWebhook ? '启用自动推送' : '开启微信通知'}
                          value={notif.enabled}
                          isDisabled={Boolean(notifBusy)}
                          onChange={(enabled) => updateNotif({ enabled })}
                        />
                        <div className="yys-form-columns">
                          <Selector
                            label="推送平台"
                            options={PUSH_PROVIDERS}
                            value={notif.provider}
                            placeholder="请选择推送平台"
                            emptyText="暂无可用平台"
                            width="100%"
                            presentation={isPhone ? 'bottom-sheet' : undefined}
                            isDisabled={Boolean(notifBusy)}
                            onChange={(provider) => {
                              if (provider === notif.provider) return;
                              setNotifToken(undefined);
                              setWebhookDraft(EMPTY_WEBHOOK_DRAFT);
                              const credentials = provider === savedNotif?.provider ? savedNotif : null;
                              updateNotif({
                                method: credentials?.method,
                                content_type: credentials?.content_type,
                                body_template: credentials?.body_template,
                                provider: provider as PushProvider,
                                uid: credentials?.uid ?? '',
                                has_token: credentials?.has_token ?? false,
                                url_origin: credentials?.url_origin,
                                has_headers: credentials?.has_headers,
                              });
                            }}
                          />
                          {isWebhook ? (
                            <WebhookPresetSelect value={webhookDraft.preset} disabled={Boolean(notifBusy)}
                              isPhone={isPhone} onSelect={(preset) => {
                                setWebhookDraft({ ...webhookDraft, preset });
                                updateNotif(webhookTemplateFor(preset));
                              }} />
                          ) : (
                            <TextInput
                              label={notif.provider === 'wxpusher' ? '应用令牌' : '推送令牌'}
                              type="password"
                              width="100%"
                              placeholder={notif.has_token ? '已保存（留空沿用）' : '粘贴令牌'}
                              value={notifToken ?? ''}
                              isDisabled={Boolean(notifBusy)}
                              onChange={(val) => {
                                setNotifToken(val || undefined);
                                setNotifDirty(true);
                              }}
                            />
                          )}
                          {notif.provider === 'wxpusher' && (
                            <TextInput
                              label="接收人 UID"
                              width="100%"
                              placeholder="UID_…"
                              value={notif.uid}
                              isDisabled={Boolean(notifBusy)}
                              onChange={(uid) => updateNotif({ uid })}
                            />
                          )}
                        </div>
                      </FormLayout>
                    </Section>

                    {isWebhook && (
                      <Section variant="transparent" padding={4} dividers={['bottom']}>
                        <WebhookFields
                          template={webhookTemplate}
                          draft={webhookDraft}
                          savedOrigin={notif.url_origin}
                          hasHeaders={notif.has_headers}
                          disabled={Boolean(notifBusy)}
                          isPhone={isPhone}
                          onTemplateChange={updateNotif}
                          onDraftChange={(draft) => {
                            setWebhookDraft(draft);
                            setNotifDirty(true);
                          }}
                        />
                      </Section>
                    )}

                    <Section variant="transparent" padding={4} dividers={['bottom']}>
                      <FormLayout direction="vertical">
                        <CheckboxList
                          label="推送时机"
                          isDisabled={Boolean(notifBusy)}
                          value={[
                            ...(notif.on_success ? ['on_success'] : []),
                            ...(notif.on_failure ? ['on_failure'] : []),
                          ]}
                          onChange={(selected) => updateNotif({
                            on_success: selected.includes('on_success'),
                            on_failure: selected.includes('on_failure'),
                          })}
                        >
                          <CheckboxListItem value="on_success" label="完成时推送" />
                          <CheckboxListItem value="on_failure" label="出错时推送" />
                        </CheckboxList>
                      </FormLayout>
                    </Section>
                    <Section variant="transparent" padding={4}>
                      <QuietHoursFields key={quietResetKey} value={quietHours} disabled={Boolean(notifBusy)}
                        isPhone={isPhone} errors={quietTimeErrors}
                        onErrorChange={(field, invalid) => setQuietTimeErrors((errors) =>
                          errors[field] === invalid ? errors : { ...errors, [field]: invalid })}
                        onChange={(quiet_hours) => updateNotif({ quiet_hours })} />
                    </Section>
                  </>
                )}
              </VStack>
            </LayoutContent>
          }
          footer={
            notif ? (
              <LayoutFooter padding={4} className="yys-sticky-footer">
                <VStack gap={2}>
                  {notifValidated && notifValidationError && <InlineError title={notifValidationError} />}
                  <HStack justify="between" align="center" gap={2} wrap="wrap">
                    <Text type="supporting">
                      {notifDirty ? '存在未保存的修改' : hasDestination ? '配置已保存，可发送测试消息' : '保存渠道设置后即可测试'}
                    </Text>
                    <div className="yys-footer-actions">
                      {notifDirty && (
                        <Button
                          label="取消修改"
                          size="sm"
                          variant="ghost"
                          isDisabled={Boolean(notifBusy)}
                          onClick={handleResetNotif}
                        />
                      )}
                      <Button
                        label="发测试消息"
                        size="sm"
                        variant="secondary"
                        icon={<Send size={14} />}
                        isLoading={notifBusy === 'test'}
                        isDisabled={Boolean(notifBusy) || notifDirty || !hasDestination}
                        onClick={() => void handleTestNotif()}
                      />
                      <Button
                        label="保存通知设置"
                        type="submit"
                        size="sm"
                        variant="primary"
                        isLoading={notifBusy === 'save'}
                        isDisabled={Boolean(notifBusy) || !notifDirty}
                      />
                    </div>
                  </HStack>
                </VStack>
              </LayoutFooter>
            ) : undefined
          }
        />
      </Card>
    </form>
  ) : null;

  const lanQrBox = qrMatrix ? (
    <div className="yys-lan-qr-box" data-testid="lan-qr-code">
      <svg
        viewBox={`0 0 ${qrSize} ${qrSize}`}
        width={144}
        height={144}
        role="img"
        aria-label="手机扫码配对二维码"
        shapeRendering="crispEdges"
      >
        <rect width={qrSize} height={qrSize} fill="#ffffff" />
        <path d={qrPathD} fill="#000000" />
      </svg>
    </div>
  ) : null;

  const lanLinksBlock = (
    <VStack gap={2} className="yys-lan-links-stack">
      <Text type="supporting">同一 Wi-Fi 下，手机扫码即可远程启停、看画面和日志。</Text>
      <HStack gap={2} align="center" justify="between" wrap="wrap">
        <Code color="primary" className="yys-lan-code">{lanUrl}</Code>
        <Button
          label="复制链接"
          size="sm"
          variant="secondary"
          icon={<Copy size={14} />}
          onClick={() => void handleCopy(lanUrl)}
        />
      </HStack>
      {pairingToken && (
        <HStack gap={2} align="center" justify="between" wrap="wrap">
          <HStack gap={1.5} align="center" wrap="wrap">
            <Text type="supporting">配对令牌：</Text>
            <Code color="secondary">{pairingToken}</Code>
          </HStack>
          <Button
            label="复制令牌"
            size="sm"
            variant="secondary"
            icon={<Copy size={14} />}
            onClick={() => void handleCopy(pairingToken)}
          />
        </HStack>
      )}
    </VStack>
  );

  const lanSubPage = detailVisible && group === 'lan' && canManageLocalSettings ? (
    <Card padding={0} className="yys-settings-card-shell" data-testid="lan-section">
      <Layout
        height="auto"
        defaultHasDividers
        header={
          <LayoutHeader padding={4}>
            <PanelHeader title="手机遥控" level={1} icon={<Smartphone />}
              meta={lanInfo?.lan && <Badge label={`已连 ${lanInfo.session_count} 台`} variant="success" />}
              actions={lanInfo?.lan && (
                <Button
                  label="断开所有手机"
                  size="sm"
                  variant="destructive"
                  icon={<Unplug size={14} />}
                  isLoading={revokingLan}
                  onClick={() => void handleRevokeLan()}
                />
              )}
            />
          </LayoutHeader>
        }
        content={
          <LayoutContent padding={0} isScrollable={false}>
            <VStack>
              <Section variant="transparent" padding={4}>
                {!lanInfo ? (
                  <SettingsLoadNotice
                    loading="正在读取手机遥控设置…"
                    error={lanError}
                    onRetry={() => void loadLanInfo()}
                  />
                ) : lanInfo.lan && lanUrl ? (
                  isPhone ? (
                    <VStack gap={3} align="stretch">
                      {lanQrBox && <HStack justify="center">{lanQrBox}</HStack>}
                      {lanLinksBlock}
                    </VStack>
                  ) : (
                    <HStack gap={4} align="center" wrap="wrap">
                      {lanQrBox}
                      {lanLinksBlock}
                    </HStack>
                  )
                ) : (
                  <HStack gap={2} align="center" justify="between" wrap="wrap">
                    <HStack gap={2} align="center" wrap="wrap">
                      <Text type="supporting">想用手机控制？在电脑终端用此命令启动：</Text>
                      <Code>yys console --lan</Code>
                    </HStack>
                    <Button
                      label="复制命令"
                      size="sm"
                      variant="secondary"
                      icon={<Copy size={14} />}
                      onClick={() => void handleCopy('yys console --lan')}
                    />
                  </HStack>
                )}
              </Section>
            </VStack>
          </LayoutContent>
        }
      />
    </Card>
  ) : null;

  const storageSubPage = detailVisible && group === 'storage' ? (
    <Card padding={0} className="yys-settings-card-shell" data-testid="storage-section">
      <Layout
        height="auto"
        defaultHasDividers
        header={
          <LayoutHeader padding={4}>
            <PanelHeader title="存储与反馈" level={1} icon={<HardDrive />}
              meta={storage && <Token size="sm" label={`当前占用 ${formatBytes(totalCacheBytes)}`} />}
              actions={<>
                {canAdmin && storage && (
                  <Button
                    label="一键清理缓存"
                    size="sm"
                    variant="secondary"
                    isLoading={cleaningStorage}
                    onClick={() => void handleCleanNow()}
                  />
                )}
                {activeDevice && <FeedbackButton deviceId={activeDevice.id} isPhone={isPhone} size="sm" />}
              </>}
            />
          </LayoutHeader>
        }
        content={
          <LayoutContent padding={0} isScrollable={false}>
            <VStack>
              <Section variant="transparent" padding={4}>
                <VStack gap={2}>
                  {!storage ? (
                    <SettingsLoadNotice
                      loading="正在读取存储信息…"
                      error={storageError}
                      onRetry={() => void loadStorage()}
                    />
                  ) : canAdmin ? (
                    <Switch
                      label="每天自动清理过期调试截图和旧日志"
                      value={storage.enabled}
                      onChange={(v) => void handleToggleAutoClean(v)}
                    />
                  ) : (
                    <Text type="supporting">缓存清理请在电脑端操作。</Text>
                  )}
                  {!activeDevice && <Text type="supporting">连接模拟器后可提交问题反馈。</Text>}
                </VStack>
              </Section>
              {canManageLocalSettings && (
                <BackupSettings isPhone={isPhone} onRefresh={onRefresh}
                  importBlocked={devices.some(({ worker }) => worker.state !== 'idle' && worker.state !== 'error')} />
              )}
            </VStack>
          </LayoutContent>
        }
      />
    </Card>
  ) : null;

  return (
    <AstryxZhCnProvider>
      <div className="yys-content-column" data-testid="settings-view">
        {isPhone ? (
          <VStack gap={effectiveMobileView === 'detail' ? 2 : 3}>
            {effectiveMobileView === 'detail' && (
              <Toolbar
                label="设置详情导航"
                size="sm"
                startContent={
                  <Button
                    label="返回设置"
                    variant="ghost"
                    size="sm"
                    icon={<ArrowLeft size={16} />}
                    onClick={() => setMobileView('nav')}
                  />
                }
                endContent={isGroupDirty(group) ? <Token size="sm" color="blue" label="未保存" /> : undefined}
              />
            )}
            {remoteBanner}
            {devicesSubPage}
            {devicePreferencesNode}
            {notifySubPage}
            {lanSubPage}
            {storageSubPage}
            {effectiveMobileView === 'nav' && (
              <Card padding={0} className="yys-settings-card-shell">
                <Layout
                  height="auto"
                  defaultHasDividers
                  header={
                    <LayoutHeader padding={4}>
                      <PanelHeader title="设置" level={1} />
                    </LayoutHeader>
                  }
                  content={
                    <LayoutContent padding={4} isScrollable={false} role="navigation" label="设置分组">
                      <List density="balanced" hasDividers edge="flush">
                        {groups.map((g) => (
                          <ListItem
                            key={g.key}
                            label={g.label}
                            startContent={g.icon}
                            isSelected={false}
                            endContent={
                              <HStack gap={1.5} align="center">
                                {isGroupDirty(g.key) && <Token size="sm" color="blue" label="未保存" />}
                                <ChevronRight size={15} className="yys-muted" aria-hidden="true" />
                              </HStack>
                            }
                            onClick={() => selectGroup(g.key)}
                          />
                        ))}
                      </List>
                    </LayoutContent>
                  }
                />
              </Card>
            )}
          </VStack>
        ) : (
          <Layout
            height="auto"
            padding={0}
            start={
              <LayoutPanel
                role="navigation"
                label="设置分组"
                width="clamp(10rem, 18vw, 13.75rem)"
                padding={0}
                isScrollable={false}
                className="yys-settings-nav-panel"
              >
                <VStack gap={1} className="yys-settings-nav-sticky">
                  {groups.map((g) => {
                    const isSelected = group === g.key;
                    return (
                      <HStack key={g.key} gap={1.5} align="center">
                        <StackItem size="fill">
                          <Button
                            label={g.label}
                            icon={g.icon}
                            variant={isSelected ? 'secondary' : 'ghost'}
                            width="100%"
                            aria-current={isSelected ? 'page' : undefined}
                            style={{ justifyContent: 'flex-start' }}
                            onClick={() => selectGroup(g.key)}
                          />
                        </StackItem>
                        {isGroupDirty(g.key) && <Token size="sm" color="blue" label="未保存" />}
                      </HStack>
                    );
                  })}
                </VStack>
              </LayoutPanel>
            }
            content={
              <LayoutContent padding={0} isScrollable={false}>
                <VStack gap={3}>
                  {remoteBanner}
                  {devicesSubPage}
                  {devicePreferencesNode}
                  {notifySubPage}
                  {lanSubPage}
                  {storageSubPage}
                </VStack>
              </LayoutContent>
            }
          />
        )}

        <ResponsiveConfirm
          isOpen={Boolean(deleteTarget)}
          onOpenChange={(open) => {
            if (!open && !deletingDevice) setDeleteTarget(null);
          }}
          title="移除模拟器"
          description={`确定移除「${deleteTarget?.name ?? ''}」吗？`}
          cancelLabel="取消"
          actionLabel="移除"
          actionVariant="destructive"
          isActionLoading={deletingDevice}
          onAction={async () => {
            if (!deleteTarget || deletingDevice) return;
            setDeletingDevice(true);
            try {
              await consoleApi.deleteDevice(deleteTarget.id);
              setDeleteTarget(null);
              onNotify('已移除模拟器');
              await onRefresh();
            } catch (err) {
              onNotify(formatActionableError(err, '移除失败'), true);
            } finally {
              setDeletingDevice(false);
            }
          }}
        />
      </div>
    </AstryxZhCnProvider>
  );
}

export default SettingsView;
