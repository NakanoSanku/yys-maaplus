import { useEffect, useMemo, useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { RotateCcw } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { TaskCatalogEntry, UiConfig } from '../api/types';
import { DEFAULT_QUICK_ACTIONS, DEFAULT_UI_CONFIG } from '../guide/defaults';
import { formatActionableError } from '../utils/labels';

export interface GuideSettingsTabProps {
  uiConfig: UiConfig;
  tasks: TaskCatalogEntry[];
  canAdmin?: boolean;
  onUiConfigSaved: (next: UiConfig) => void;
  onReopenGuide: () => void;
  onResetTips: () => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function GuideSettingsTab({
  uiConfig,
  tasks,
  canAdmin = true,
  onUiConfigSaved,
  onReopenGuide,
  onResetTips,
  onNotify,
}: GuideSettingsTabProps) {
  const [draft, setDraft] = useState<UiConfig>(uiConfig);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    setDraft(uiConfig);
  }, [uiConfig]);

  const taskByKey = useMemo(() => new Map(tasks.map((t) => [t.key, t])), [tasks]);
  const taskOptions = useMemo(
    () => tasks.map((t) => ({ value: t.key, label: `${t.name} (${t.key})` })),
    [tasks],
  );

  const persistDraft = async (payload: UiConfig, successMessage: string) => {
    setSaving(true);
    setError('');
    try {
      const saved = await consoleApi.saveUiConfig(payload);
      setDraft(saved);
      onUiConfigSaved(saved);
      onNotify(successMessage);
    } catch (err) {
      const msg = formatActionableError(err, '保存引导与提示配置失败');
      setError(msg);
      onNotify(msg, true);
    } finally {
      setSaving(false);
    }
  };

  const handleRestoreDefaults = () => {
    const resetConfig: UiConfig = {
      ...DEFAULT_UI_CONFIG,
      quick_actions: DEFAULT_QUICK_ACTIONS.map((item) => ({ ...item })),
      guide_try_task: { ...DEFAULT_UI_CONFIG.guide_try_task },
      guide_try_secondary: DEFAULT_UI_CONFIG.guide_try_secondary
        ? { ...DEFAULT_UI_CONFIG.guide_try_secondary }
        : null,
      guide_steps: [],
      tips: [],
    };
    void persistDraft(resetConfig, '已恢复默认引导配置');
  };

  const trySpec = taskByKey.get(draft.guide_try_task.task_key);

  return (
    <div className="console-col" style={{ gap: 16 }} data-testid="guide-settings-tab">
      {!canAdmin && (
        <Banner
          status="info"
          container="card"
          collapsible={false}
          title="手机遥控模式不可保存全局配置"
          description="保存快捷卡片与引导默认配置会修改电脑上的 ui.json，请在电脑上操作。"
        />
      )}

      {error && (
        <Banner
          status="error"
          container="card"
          collapsible={false}
          title="配置检验未通过"
          description={error}
        />
      )}

      <Card padding={4}>
        <div className="console-col" style={{ gap: 14 }}>
          <div className="panel-header-row">
            <div>
              <h3 className="panel-title">引导与提示开关</h3>
              <span className="console-muted">
                控制新手向导与页面轻提示是否展示，也可随时重新打开引导
              </span>
            </div>
            <div className="console-inline-gap">
              <Button
                label="重新打开新手引导"
                variant="secondary"
                size="sm"
                onClick={onReopenGuide}
              />
              <Button
                label="重置所有提示"
                variant="ghost"
                size="sm"
                icon={<RotateCcw size={14} />}
                onClick={onResetTips}
              />
            </div>
          </div>

          <div className="guide-settings-switches">
            <Switch isDisabled={!canAdmin}
              label="无设备首次访问时自动显示新手引导"
              value={draft.guide_enabled}
              onChange={(val) => setDraft((prev) => ({ ...prev, guide_enabled: val }))}
            />
            <Switch isDisabled={!canAdmin}
              label="显示操作提示"
              value={draft.tips_enabled}
              onChange={(val) => setDraft((prev) => ({ ...prev, tips_enabled: val }))}
            />
          </div>
        </div>
      </Card>

      <Card padding={4}>
        <div className="console-col" style={{ gap: 12 }}>
          <div>
            <h3 className="panel-title">新手引导「试一下」推荐任务</h3>
            <span className="console-muted">设置向导第 4 步向新用户推荐运行的小任务</span>
          </div>
          <div className="guide-try-editor-row">
            <div style={{ minWidth: 220, flex: 1 }}>
              <Selector isDisabled={!canAdmin}
                label="推荐任务"
                size="sm"
                options={taskOptions}
                value={draft.guide_try_task.task_key}
                onChange={(key) => {
                  const spec = taskByKey.get(key);
                  setDraft((prev) => ({
                    ...prev,
                    guide_try_task: {
                      task_key: key,
                      label: spec?.name ?? prev.guide_try_task.label,
                      default_count: spec && !spec.takes_times ? 1 : prev.guide_try_task.default_count,
                    },
                  }));
                }}
              />
            </div>
            <div style={{ minWidth: 160, flex: 1 }}>
              <TextInput isDisabled={!canAdmin}
                label="卡片显示名称"
                size="sm"
                value={draft.guide_try_task.label}
                onChange={(label) =>
                  setDraft((prev) => ({
                    ...prev,
                    guide_try_task: { ...prev.guide_try_task, label },
                  }))
                }
              />
            </div>
            {trySpec?.takes_times && (
              <div style={{ width: 130 }}>
                <NumberInput isDisabled={!canAdmin}
                  label="默认次数"
                  size="sm"
                  min={1}
                  max={9999}
                  isIntegerOnly
                  hasNumberSteppers
                  value={draft.guide_try_task.default_count}
                  onChange={(val) =>
                    setDraft((prev) => ({
                      ...prev,
                      guide_try_task: { ...prev.guide_try_task, default_count: Math.max(1, val) },
                    }))
                  }
                />
              </div>
            )}
          </div>
        </div>
      </Card>

      <div className="panel-footer-actions">
        <Button
          label="恢复默认"
          variant="ghost"
          isDisabled={!canAdmin || saving}
          onClick={handleRestoreDefaults}
        />
        <Button
          label={saving ? '保存中…' : '保存设置'}
          variant="primary"
          isDisabled={!canAdmin || saving}
          onClick={() => void persistDraft(draft, '引导设置已保存')}
        />
      </div>
    </div>
  );
}
