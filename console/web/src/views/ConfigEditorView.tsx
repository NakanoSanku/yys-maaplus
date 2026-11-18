import { useEffect, useMemo, useRef, useState } from 'react';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { BarrierCardPriorityField, readBarrierCardPriority } from '../components/BarrierCardPriorityField';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { RefreshCw } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { ConfigView, Device, SafetyWarning, SaveConfigResponse } from '../api/types';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { formatActionableError } from '../utils/labels';

export interface ConfigEditorViewProps {
  active?: boolean;
  onDraftChange?: (hasDraft: boolean) => void;
  devices: Device[];
  selectedDeviceId?: string;
  barrierCardTypes?: string[];
  canAdmin?: boolean;
  onNotify: (msg: string, isError?: boolean) => void;
}

type DraftPatch = Record<string, Record<string, unknown>>;
type ConfigDraft = { patch?: DraftPatch; raw?: string };
const EMPTY_PATCH: DraftPatch = {};

function savedConfig(view: ConfigView, saved: SaveConfigResponse): ConfigView {
  return {
    ...view,
    exists: true,
    has_backup: Boolean(saved.backup_path) || view.has_backup,
    raw_toml: saved.raw_toml ?? view.raw_toml,
    settings: saved.settings ?? view.settings,
    validation_error: '',
  };
}

const CONFIG_SECTIONS = [
  { value: 'barrier', label: '寄养与结界' },
  { value: 'battle', label: '战斗与悬赏' },
  { value: 'device', label: '连接与保护' },
  { value: 'raw', label: 'TOML' },
] as const;

type ConfigSection = (typeof CONFIG_SECTIONS)[number]['value'];

// Values must match yys/settings.py (RaidSettings.strategy, ExplorationSettings.fodder);
// tests/test_console_form_options.py compares them against the back end.
export const PERSONAL_STRATEGY_OPTIONS = [
  { value: 'auto', label: '按段位自动', description: '57/58 保级，55/56 正常，59/60 降级' },
  { value: 'off', label: '正常进攻', description: '不保级不降级' },
  { value: 'keep', label: '保级' },
  { value: 'drop', label: '降级' },
];
export const EXPLORATION_FODDER_OPTIONS = [
  { value: 'off', label: '关闭' },
  { value: 'n', label: 'N 卡狗粮' },
  { value: 'material', label: '素材狗粮' },
];
export const FOSTER_STRATEGY_OPTIONS = [
  { value: 'all_cards', label: '按综合收益排序' },
  { value: 'taiko_only', label: '优先太鼓' },
  { value: 'douyu_only', label: '优先斗鱼' },
];

function strVal(obj: Record<string, unknown> | undefined, key: string, fallback = ''): string {
  const v = obj?.[key];
  return typeof v === 'string' ? v : fallback;
}

function numVal(obj: Record<string, unknown> | undefined, key: string, fallback = 0): number {
  const v = obj?.[key];
  return typeof v === 'number' && Number.isFinite(v) ? v : fallback;
}

function boolVal(obj: Record<string, unknown> | undefined, key: string, fallback = false): boolean {
  const v = obj?.[key];
  return typeof v === 'boolean' ? v : fallback;
}

const BATTLE_SECTIONS = [
  { value: 'solo', label: '单人副本' },
  { value: 'sougenbi', label: '业原火' },
  { value: 'spirit', label: '御灵' },
  { value: 'awakening', label: '觉醒' },
  { value: 'guild', label: '寮突破' },
  { value: 'exploration', label: '探索' },
  { value: 'team', label: '组队战斗' },
  { value: 'digui', label: '地域鬼王' },
  { value: 'secret', label: '秘闻副本' },
  { value: 'qiling', label: '契灵' },
];

export function ConfigEditorView({
  active = true,
  onDraftChange,
  devices,
  selectedDeviceId,
  barrierCardTypes,
  canAdmin = true,
  onNotify,
}: ConfigEditorViewProps) {
  const { isPhone } = useBreakpoint();
  const [section, setSection] = useState<ConfigSection>('barrier');
  const [battleTask, setBattleTask] = useState(BATTLE_SECTIONS[0].value);
  const [targetValue, setTargetValue] = useState(() => {
    const device = isPhone ? devices.find(({ id }) => id === selectedDeviceId) : undefined;
    return device && device.config_file !== 'config.toml' ? `dev:${device.id}` : 'default';
  });
  const [modeTab, setModeTab] = useState('form');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadedView, setView] = useState<(ConfigView & { target: string }) | null>(null);
  const view = loadedView?.target === targetValue ? loadedView : null;
  const [drafts, setDrafts] = useState(() => new Map<string, ConfigDraft>());
  const fileDraft = view ? drafts.get(view.path) : undefined;
  const patch = fileDraft?.patch ?? EMPTY_PATCH;
  const rawText = fileDraft?.raw ?? view?.raw_toml ?? '';
  const [errorMsg, setErrorMsg] = useState('');
  const [pendingWarnings, setPendingWarnings] = useState<SafetyWarning[]>([]);
  const [pendingSource, setPendingSource] = useState<'form' | 'raw' | null>(null);
  const pendingPayload = useRef<Parameters<typeof consoleApi.saveConfig>[0] | null>(null);
  const loadRequest = useRef(0);
  const latestSave = useRef<{ path: string; result: SaveConfigResponse } | null>(null);
  const showRaw = isPhone ? section === 'raw' : modeTab === 'raw';
  const show = (group: ConfigSection) => !isPhone || section === group;
  const readOnly = !canAdmin || loading || saving;
  const hasDraft = showRaw ? fileDraft?.raw !== undefined : fileDraft?.patch !== undefined;
  const hasAnyDraft = canAdmin && drafts.size > 0;

  useEffect(() => { onDraftChange?.(hasAnyDraft); }, [hasAnyDraft, onDraftChange]);

  const targetOptions = useMemo(() => {
    const base = [{ value: 'default', label: '默认配置 (config.toml)' }];
    const perDevice = devices.map((d) => ({
      value: `dev:${d.id}`,
      label: `${d.name} (${d.config_file})`,
    }));
    return [...base, ...perDevice];
  }, [devices]);

  const loadConfig = async (target: string) => {
    const request = ++loadRequest.current;
    const saveAtStart = latestSave.current;
    setLoading(true);
    setView(null);
    setErrorMsg('');
    try {
      const params = target.startsWith('dev:')
        ? { device_id: target.slice(4) }
        : { config_file: 'config.toml' };
      const data = await consoleApi.getConfig(params);
      if (request !== loadRequest.current) return;
      const save = latestSave.current;
      const current = save && save !== saveAtStart && save.path === data.path ? savedConfig(data, save.result) : data;
      setView({ ...current, target });
      if (current.validation_error) {
        setErrorMsg(`当前文件校验异常：${current.validation_error}`);
      }
    } catch (err) {
      if (request !== loadRequest.current) return;
      setErrorMsg(err instanceof Error ? err.message : '加载配置失败');
    } finally {
      if (request === loadRequest.current) setLoading(false);
    }
  };

  useEffect(() => {
    setPendingWarnings([]);
    setPendingSource(null);
    pendingPayload.current = null;
    void loadConfig(targetValue);
    return () => { loadRequest.current += 1; };
  }, [targetValue]);

  if (!active) return null;

  const updateDraft = (path: string, change: (draft: ConfigDraft) => ConfigDraft) => {
    setDrafts((current) => {
      const previous = current.get(path) ?? {};
      const updated = change(previous);
      if (updated === previous) return current;
      const next = new Map(current);
      if (updated.patch === undefined && updated.raw === undefined) next.delete(path);
      else next.set(path, updated);
      return next;
    });
  };

  const setField = (section: string, key: string, value: unknown) => {
    if (!view) return;
    updateDraft(view.path, (previous) => {
      const edits = { ...previous.patch?.[section] };
      if (JSON.stringify(value) === JSON.stringify(view.settings[section]?.[key])) delete edits[key];
      else edits[key] = value;
      const updated = { ...previous.patch };
      if (Object.keys(edits).length) updated[section] = edits;
      else delete updated[section];
      return { ...previous, patch: Object.keys(updated).length ? updated : undefined };
    });
  };

  const targetParams = () =>
    targetValue.startsWith('dev:')
      ? { device_id: targetValue.slice(4) }
      : { config_file: 'config.toml' };

  const submitSave = async (source: 'form' | 'raw', confirmed: boolean) => {
    if (readOnly || !view) return;
    const request = loadRequest.current;
    setSaving(true);
    setErrorMsg('');
    try {
      const payload = confirmed && pendingPayload.current ? { ...pendingPayload.current, confirmed: true } : {
        ...targetParams(),
        ...(source === 'raw' ? { raw_toml: rawText } : { patch }),
        confirmed,
      };
      const res = await consoleApi.saveConfig(payload);
      if (res.saved) {
        const path = res.path || view.path;
        latestSave.current = { path, result: res };
        setView((prev) => prev?.path === path ? { ...savedConfig(prev, res), target: prev.target } : prev);
        if (path === view.path) {
          updateDraft(path, (draft) => {
            if (source === 'raw' && draft.raw === payload.raw_toml) return { ...draft, raw: undefined };
            if (source === 'form' && draft.patch === payload.patch) return { ...draft, patch: undefined };
            return draft;
          });
        }
      }
      if (request !== loadRequest.current) return;
      if (res.requires_confirmation && !confirmed) {
        setPendingWarnings(res.warnings);
        setPendingSource(source);
        pendingPayload.current = payload;
        return;
      }
      if (!res.saved) throw new Error('未确认配置已保存，请重试');
      setPendingWarnings([]);
      setPendingSource(null);
      pendingPayload.current = null;
      const message = res.backup_path ? '配置已保存并创建备份' : '配置已校验并保存';
      const location = res.backup_path && !isPhone ? ` (${res.backup_path})` : '';
      onNotify(message + location);
    } catch (err) {
      if (request !== loadRequest.current) return;
      setErrorMsg(formatActionableError(err, '保存配置失败'));
    } finally {
      setSaving(false);
    }
  };

  const handleCreateExample = async () => {
    if (readOnly || !view) return;
    const request = loadRequest.current;
    const devFile = targetValue.startsWith('dev:')
      ? devices.find((d) => d.id === targetValue.slice(4))?.config_file
      : 'config.toml';
    const configFile = devFile || 'config.toml';
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await consoleApi.createConfigFromExample(configFile);
      if (request !== loadRequest.current) return;
      onNotify(
        res.already_exists
          ? `检测到 ${configFile} 已存在，已保留原文件`
          : `已从示例模板生成 ${configFile}`,
      );
      await loadConfig(targetValue);
    } catch (err) {
      if (request !== loadRequest.current) return;
      setErrorMsg(formatActionableError(err, '创建配置失败'));
    } finally {
      setLoading(false);
    }
  };

  const draft = { ...view?.settings };
  for (const [section, edits] of Object.entries(patch)) {
    draft[section] = { ...draft[section], ...edits };
  }
  const devSec = draft.device;
  const guardSec = draft.guards;
  const bountySec = draft.bounty;
  const personalSec = draft.personal;
  const explorationSec = draft.exploration;
  const fosterSec = draft.foster;
  const battleCounts = (
    <Card padding={4}>
      <div className="config-group">
        <h3>常用战斗默认次数</h3>
        {isPhone ? (
          <div className="config-battle-count">
            <Selector label="战斗任务" size="sm" options={BATTLE_SECTIONS} value={battleTask}
              onChange={setBattleTask} presentation="bottom-sheet" hasSearch
              searchPlaceholder="搜索战斗任务" emptySearchText="没有匹配的战斗任务"
              renderOption={(option) => <span className="phone-selector-option-label">{option.label}</span>} />
            <NumberInput key={battleTask} isDisabled={readOnly} label="默认次数" units="次"
              controlClassName="config-battle-count-input"
              value={numVal(draft[battleTask], 'times', 0)} min={0} isIntegerOnly
              onChange={(value) => setField(battleTask, 'times', value)} />
          </div>
        ) : (
          <div className="console-grid-cards">
            {BATTLE_SECTIONS.map(({ label, value }) => (
              <NumberInput isDisabled={readOnly} key={value} label={`${label} (${value})`}
                value={numVal(draft[value], 'times', 0)} min={0} isIntegerOnly
                onChange={(times) => setField(value, 'times', times)} />
            ))}
          </div>
        )}
      </div>
    </Card>
  );

  return (
    <div className="console-page config-editor" aria-busy={loading}>
      <div className="console-section-header">
        <div>
          <h2 className="console-title">运行参数配置</h2>
          {!isPhone && canAdmin && (
            <p className="console-subtitle">保存前会自动校验并备份旧配置</p>
          )}
        </div>
        <div className="config-target">
          <div className="config-target-select">
            <Selector
              label="目标配置文件"
              isLabelHidden
              size="sm"
              options={targetOptions}
              value={targetValue}
              onChange={setTargetValue}
              presentation={isPhone ? 'bottom-sheet' : undefined}
              hasSearch={isPhone && targetOptions.length > 3}
              searchPlaceholder="搜索设备或配置文件"
              emptySearchText="没有匹配的配置文件"
              renderOption={isPhone ? (option) => <span className="phone-selector-option-label">{option.label}</span> : undefined}
            />
          </div>
          <Button
            label="重新加载"
            size="sm"
            variant="secondary"
            icon={isPhone ? <RefreshCw size={16} /> : undefined}
            isIconOnly={isPhone}
            className={isPhone ? 'touch-target-btn' : undefined}
            isLoading={loading}
            isDisabled={saving}
            onClick={() => void loadConfig(targetValue)}
          />
        </div>
      </div>

      {!canAdmin && (
        <Banner
          status="info"
          title="运行参数配置为只读"
          description="请在电脑上修改设备默认配置。添加放置结界卡任务时可单独设置卡种优先级。"
        />
      )}

      {view && (!view.exists || !isPhone || showRaw) && (
        <div className="console-row config-file-meta">
          {!view.exists && <Badge label="使用默认模板预览" variant="neutral" />}
          {!view.exists && canAdmin && (
            <Button
              label="从示例创建配置文件"
              size="sm"
              variant="secondary"
              isDisabled={loading}
              onClick={() => void handleCreateExample()}
            />
          )}
          {(!isPhone || showRaw) && (
            <>
              {view.has_backup && <Badge label="已有备份" variant="success" />}
              <span className="console-mono console-muted">{view.path}</span>
            </>
          )}
        </div>
      )}

      {isPhone ? (
        <nav className="config-sections" aria-label="配置分类">
          {CONFIG_SECTIONS.map(({ value, label }) => (
            <button key={value} type="button" aria-pressed={section === value} onClick={() => setSection(value)}>
              {label}
            </button>
          ))}
        </nav>
      ) : (
        <Switch
          label="高级：编辑原始 TOML"
          size="sm"
          value={modeTab === 'raw'}
          onChange={(checked) => setModeTab(checked ? 'raw' : 'form')}
        />
      )}

      {!view && loading && <p className="console-muted" role="status">正在读取配置…</p>}
      {view && !showRaw && (
        <div className="config-form">
          {show('barrier') && (
            <>
              <Card padding={4}>
                <div className="config-group">
                  <h3>寄养</h3>
                  <div className="console-grid-cards">
                    <Selector isDisabled={readOnly}
                      label="选卡策略"
                      size={isPhone ? 'sm' : undefined}
                      options={FOSTER_STRATEGY_OPTIONS}
                      value={strVal(fosterSec, 'strategy', 'all_cards')}
                      onChange={(v) => setField('foster', 'strategy', v)}
                    />
                    <NumberInput isDisabled={readOnly}
                      label="每个好友页签最多扫描页数"
                      value={numVal(fosterSec, 'max_pages', 10)}
                      min={1}
                      max={10}
                      isIntegerOnly
                      onChange={(v) => setField('foster', 'max_pages', v)}
                    />
                  </div>
                </div>
              </Card>
              {Boolean(barrierCardTypes?.length) && (
                <Card padding={4}>
                  <div className="config-group">
                    <h3>放置结界卡</h3>
                    <BarrierCardPriorityField isPhone={isPhone} types={barrierCardTypes} allowDefault={false} disabled={readOnly}
                      value={readBarrierCardPriority(draft.barrier_card)}
                      onChange={({ order }) => setField('barrier_card', 'card_types', order)} />
                  </div>
                </Card>
              )}
            </>
          )}

          {show('device') && (
            <>
              <Card padding={4}>
                <div className="config-group">
                  <h3>设备与连接</h3>
                  <div className="console-grid-cards">
                    <TextInput isDisabled={readOnly}
                      label="连接地址 (device.serial)"
                      value={strVal(devSec, 'serial')}
                      onChange={(v) => setField('device', 'serial', v)}
                    />
                    <TextInput isDisabled={readOnly}
                      label="包名 (device.package)"
                      value={strVal(devSec, 'package')}
                      onChange={(v) => setField('device', 'package', v)}
                    />
                    <TextInput isDisabled={readOnly}
                      label="ADB 路径 (device.adb_path)"
                      value={strVal(devSec, 'adb_path', 'adb')}
                      onChange={(v) => setField('device', 'adb_path', v)}
                    />
                    <NumberInput isDisabled={readOnly}
                      label="轮询间隔 ms (device.interval_ms)"
                      value={numVal(devSec, 'interval_ms', 300)}
                      min={100}
                      max={10000}
                      isIntegerOnly
                      onChange={(v) => setField('device', 'interval_ms', v)}
                    />
                  </div>
                </div>
              </Card>
              <Card padding={4}>
                <div className="config-group">
                  <h3>登录与断线保护</h3>
                  <Switch isDisabled={readOnly}
                    label="断线自动重新登录 (guards.auto_login)"
                    value={boolVal(guardSec, 'auto_login', true)}
                    onChange={(v) => setField('guards', 'auto_login', v)}
                  />
                  <Switch isDisabled={readOnly}
                    label="顶号弹窗自动确认 (guards.auto_confirm_kicked)"
                    value={boolVal(guardSec, 'auto_confirm_kicked', false)}
                    onChange={(v) => setField('guards', 'auto_confirm_kicked', v)}
                  />
                  <Switch isDisabled={readOnly}
                    label="断线后重启客户端 (guards.restart_on_disconnect)"
                    value={boolVal(guardSec, 'restart_on_disconnect', true)}
                    onChange={(v) => setField('guards', 'restart_on_disconnect', v)}
                  />
                </div>
              </Card>
            </>
          )}

          {show('battle') && (
            <>
              {isPhone && battleCounts}
              <Card padding={4}>
                <div className="config-group">
                  <h3>战斗与悬赏策略</h3>
                  <Switch isDisabled={readOnly}
                    label={isPhone ? '悬赏封印仅做已有式神' : '悬赏封印仅做已有式神 (bounty.owned_only)'}
                    value={boolVal(bountySec, 'owned_only', true)}
                    onChange={(v) => setField('bounty', 'owned_only', v)}
                  />
                  <div className="console-grid-cards">
                    <Selector isDisabled={readOnly}
                      label={isPhone ? '个人突破策略' : '个人突破策略 (personal.strategy)'}
                      options={PERSONAL_STRATEGY_OPTIONS}
                      renderValue={(option) => option.label}
                      value={strVal(personalSec, 'strategy', 'auto')}
                      onChange={(v) => setField('personal', 'strategy', v)}
                    />
                    <Selector isDisabled={readOnly}
                      label={isPhone ? '探索狗粮轮换' : '探索狗粮轮换 (exploration.fodder)'}
                      options={EXPLORATION_FODDER_OPTIONS}
                      value={strVal(explorationSec, 'fodder', 'off')}
                      onChange={(v) => setField('exploration', 'fodder', v)}
                    />
                  </div>
                </div>
              </Card>
              {!isPhone && battleCounts}
            </>
          )}
        </div>
      )}
      {view && showRaw && (
        <Card padding={4}>
          <textarea
            aria-label="原始 TOML"
            className="console-textarea"
            value={rawText}
            readOnly={readOnly}
            onChange={(e) => {
              const text = e.currentTarget.value;
              updateDraft(view.path, (prev) => ({ ...prev, raw: text === view.raw_toml ? undefined : text }));
            }}
            spellCheck={false}
          />
        </Card>
      )}

      {(errorMsg || (view && canAdmin)) && (
        <div className="config-actions">
          {errorMsg && <Banner status="error" title="配置校验或读写提示" description={errorMsg} />}
          {view && canAdmin && (
            <div className="config-save-row">
              {hasDraft && <>
                <span className="console-muted" role="status">未保存修改</span>
                <Button label="放弃" aria-label="放弃修改" size="sm" variant="ghost" isDisabled={readOnly}
                  onClick={() => updateDraft(view.path, (draft) => showRaw
                    ? { ...draft, raw: undefined } : { ...draft, patch: undefined })} />
              </>}
              <Button
                label={isPhone ? (showRaw ? '保存 TOML' : '保存配置')
                  : (showRaw ? '校验并保存 TOML（自动备份 .bak）' : '保存配置（自动备份 .bak）')}
                variant="primary"
                isLoading={saving}
                isDisabled={loading}
                onClick={() => void submitSave(showRaw ? 'raw' : 'form', false)}
              />
            </div>
          )}
        </div>
      )}

      <ResponsiveConfirm
        isOpen={pendingWarnings.length > 0 && pendingSource !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPendingWarnings([]);
            setPendingSource(null);
          }
        }}
        title="检测到高风险或安全保护变更"
        description={pendingWarnings
          .map((w) => `• ${w.label} (${String(w.old_value)} → ${String(w.new_value)})：${w.reason}`)
          .join('\n')}
        cancelLabel="返回修改"
        actionLabel="确认仍然保存"
        actionVariant="destructive"
        isActionLoading={saving}
        onAction={async () => {
          if (pendingSource) {
            await submitSave(pendingSource, true);
          }
        }}
      />
    </div>
  );
}
