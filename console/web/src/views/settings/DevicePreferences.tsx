import { useContext, useEffect, useMemo, useRef, useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Code } from '@astryxdesign/core/Code';
import { Section } from '@astryxdesign/core/Section';
import { safetyLabel } from '../../utils/safetyLabels';
import { AccountSelector } from '../../components/AccountSelector';
import { RawConfigEditor } from '../../components/RawConfigEditor';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { Copy } from 'lucide-react';
import { consoleApi } from '../../api/client';
import type { ConfigView, Device, SafetyWarning } from '../../api/types';
import { InlineError } from '../../components/Panel';
import { ResponsiveConfirm } from '../../components/ResponsiveConfirm';
import { challengeValidationError, teamPresetError, type TeamPresetValue } from '../../components/TaskChallengeFields';
import { TaskDefaultsContext } from '../../hooks/useDeviceTaskDefaults';
import { copyText } from '../../utils/clipboard';
import { formatActionableError } from '../../utils/labels';
import { BattleDefaultSettings, battleDefaultTasks, battleDefaultsPatch } from '../BattleDefaultSettings';
import { ProfileMigration } from '../ProfileMigration';
import { TaskPreferencesForm } from '../TaskPreferencesForm';
import { configuredTeamPreset, TeamPresetSettings, type PresetDrafts } from '../TeamPresetSettings';
import type { SettingsViewProps } from '../SettingsView';
import { SettingsLoadNotice } from './SettingsLoadNotice';

export type PreferenceGroup = 'prefs' | 'roster';

function describeSafetyWarnings(warnings: SafetyWarning[]) {
  const labelsByReason = new Map<string, string[]>();
  for (const warning of warnings) {
    const { reason } = warning;
    const label = safetyLabel(warning);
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

export function DevicePreferences({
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
  const [accountId, setAccountId] = useState('');
  const accountFile = device?.accounts?.[accountId]?.config_file;
  const configTarget = useMemo(() => deviceId ? { device_id: deviceId, ...(accountFile ? { config_file: accountFile } : {}) }
    : { config_file: 'config.toml' }, [deviceId, accountFile]);
  const [configView, setConfigView] = useState<ConfigView>();
  const [editingRaw, setEditingRaw] = useState(false);
  const migration = configView?.migration;
  const migrationCommand = 'yys config migrate --dry-run';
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
      onNotify(res.hot_reload ? '已保存，将在下一项任务生效' : isRoster ? '队伍预设已保存' : '偏好设置已保存');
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
      <AccountSelector accounts={device?.accounts} value={accountId} isPhone={isPhone} label="配置所属账号"
        inherited="设备默认配置" disabled={savingConfig || prefsDirty || rosterDirty}
        onChange={(value) => { setConfigView(undefined); setConfigError(''); setAccountId(value); setEditingRaw(false); }} />
      {group==='prefs' && canAdmin && configView && <ProfileMigration target={configTarget} accountId={accountId} canMigrate={Boolean(migration && migration.source_version < migration.target_version)} isPhone={isPhone} disabled={prefsDirty || savingConfig} onDone={reloadConfig}/>}
      {isRoster ? (
        <TeamPresetSettings accountId={accountId}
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
          onRunRosterSync={(id) => accountId ? onRunRosterSync(id, accountId) : onRunRosterSync(id)}
        />
      ) : (
        <TaskPreferencesForm
          deviceName={device?.name}
          shopField={tasks.find((task) => task.key === 'weekly_shop')?.challenge_options?.selected_products}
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
          notice={(loadNotice || preferenceError || (migration && migration.source_version < migration.target_version)) && <>
            {loadNotice || (preferenceError && <InlineError title={preferenceError} />)}
            {migration && migration.source_version < migration.target_version && (
              <Banner status="info" container="card" collapsible={false}
                title={`配置可从版本 ${migration.source_version} 升级至 ${migration.target_version}`}
                description={<VStack gap={1.5}>
                  <Text>在电脑终端预览迁移{migration.removed.length ? `，已停用字段：${migration.removed.join('、')}` : ''}。</Text>
                  <HStack gap={2} align="center" wrap="wrap"><Code>{migrationCommand}</Code>
                    <Button size="sm" variant="ghost" label="复制迁移命令" icon={<Copy size={14} />}
                      onClick={() => void copyText(migrationCommand).then(() => onNotify('迁移命令已复制'),
                        () => onNotify('请手动复制迁移命令', true))} />
                  </HStack>
                </VStack>} />
            )}
          </>}
          actions={actions}
          dirtySummary={prefsDirtySummary}
          isPhone={isPhone}
          disabled={!canAdmin || savingConfig}
          onChange={setPref}
          onSave={() => void savePreferences()}
        />
      )}

      {!isRoster && canAdmin && configView && <Section variant="transparent" padding={4}>
        <Button label="编辑配置源码" size="sm" variant="secondary" isDisabled={hasConfigChanges || savingConfig}
          onClick={() => setEditingRaw(true)} />
      </Section>}
      {editingRaw && configView && <RawConfigEditor key={accountFile || deviceId} view={configView} deviceId={deviceId} configFile={accountFile} isPhone={isPhone}
        close={() => setEditingRaw(false)} saved={(hotReload) => {
          taskDefaults?.invalidateAll(); reloadConfig();
          onNotify(hotReload ? '已保存，将在下一项任务生效' : '配置源码已保存');
        }} />}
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
