import { useCallback, useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Switch } from '@astryxdesign/core/Switch';
import { consoleApi } from '../api/client';
import type { CleanupPolicy, CleanupResult, MaintenanceStatus } from '../api/types';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { formatActionableError } from '../utils/labels';

const GB = 1024 ** 3;

export function formatBytes(bytes: number | undefined): string {
  const value = Math.max(0, bytes ?? 0);
  if (value >= GB) return `${(value / GB).toFixed(1)} GB`;
  return `${Math.round(value / 1024 ** 2)} MB`;
}

function resultLine(result: CleanupResult): string {
  return `腾出 ${formatBytes(result.freed_bytes)}：${result.images_removed} 个运行的调试截图、`
    + `${result.runs_removed} 个旧运行、${result.logs_removed} 个旧框架日志`;
}

export interface StorageTabProps {
  canAdmin: boolean;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function StorageTab({ canAdmin, onNotify }: StorageTabProps) {
  const [status, setStatus] = useState<MaintenanceStatus | null>(null);
  const [enabled, setEnabled] = useState(true);
  const [policy, setPolicy] = useState<CleanupPolicy | null>(null);
  const [preview, setPreview] = useState<CleanupResult | null>(null);
  const [busy, setBusy] = useState<'' | 'load' | 'save' | 'preview' | 'run'>('load');
  const [confirmOpen, setConfirmOpen] = useState(false);

  const load = useCallback(async () => {
    setBusy('load');
    try {
      const next = await consoleApi.getMaintenance();
      setStatus(next);
      setEnabled(next.enabled);
      setPolicy(next.policy);
    } catch (error) {
      onNotify(formatActionableError(error), true);
    } finally {
      setBusy('');
    }
  }, [onNotify]);

  useEffect(() => { void load(); }, [load]);

  if (!status || !policy) {
    return (
      <Card padding={4}>
        <div className="console-muted">{busy === 'load' ? '正在统计占用空间…' : '暂时读不到清理设置，请稍后刷新。'}</div>
      </Card>
    );
  }

  const set = (key: keyof CleanupPolicy, value: number) =>
    setPolicy((prev) => (prev ? { ...prev, [key]: value } : prev));

  const save = async () => {
    setBusy('save');
    try {
      const next = await consoleApi.saveMaintenance({ enabled, policy });
      setStatus(next);
      setPreview(null);
      onNotify('清理设置已保存');
    } catch (error) {
      onNotify(formatActionableError(error), true);
    } finally {
      setBusy('');
    }
  };

  const runPreview = async () => {
    setBusy('preview');
    try {
      setPreview(await consoleApi.runMaintenance(true));
    } catch (error) {
      onNotify(formatActionableError(error), true);
    } finally {
      setBusy('');
    }
  };

  const runNow = async () => {
    setBusy('run');
    try {
      const result = await consoleApi.runMaintenance(false);
      setConfirmOpen(false);
      setPreview(null);
      onNotify(result.errors.length ? `清理完成，但有 ${result.errors.length} 项没删掉` : `清理完成，${resultLine(result)}`,
        result.errors.length > 0);
      await load();
    } catch (error) {
      onNotify(formatActionableError(error), true);
    } finally {
      setBusy('');
    }
  };

  const dirty = enabled !== status.enabled
    || (Object.keys(policy) as (keyof CleanupPolicy)[]).some((k) => policy[k] !== status.policy[k]);
  const last = status.last_result;

  return (
    <div className="console-col" style={{ gap: 16 }} data-testid="storage-tab">
      <Card padding={4}>
        <div className="console-col" style={{ gap: 12 }}>
          <h3 className="panel-title">占用空间</h3>
          <div className="about-info-grid">
            <div className="about-info-row">
              <span className="console-muted">运行记录（含调试截图）</span>
              <strong>{formatBytes(status.usage.runs)}</strong>
            </div>
            <div className="about-info-row">
              <span className="console-muted">框架日志</span>
              <strong>{formatBytes(status.usage.native)}</strong>
            </div>
            <div className="about-info-row">
              <span className="console-muted">手动截图（不会自动清理）</span>
              <strong>{formatBytes(status.usage.captures)}</strong>
            </div>
            <div className="about-info-row">
              <span className="console-muted">上次自动清理</span>
              <span>{last ? `${last.finished_at.slice(0, 16).replace('T', ' ')} · ${resultLine(last)}` : '还没有清理过'}</span>
            </div>
          </div>
        </div>
      </Card>

      <Card padding={4}>
        <div className="console-col" style={{ gap: 12 }}>
          <div>
            <h3 className="panel-title">自动清理</h3>
            <span className="console-muted">
              控制台开着时每天清理一次。失败报告和运行日志会保留更久；最近 {policy.protect_hours} 小时内有写入的运行不会动。
            </span>
          </div>
          {!canAdmin && <span className="console-muted">清理设置请在电脑上操作。</span>}
          <Switch isDisabled={!canAdmin} label="开启自动清理" value={enabled} onChange={setEnabled} />
          <div className="storage-policy-grid">
            <NumberInput isDisabled={!canAdmin} label="调试截图保留天数" size="sm" min={0} max={365}
              isIntegerOnly hasNumberSteppers value={policy.images_days}
              onChange={(v) => set('images_days', Math.max(0, v))} />
            <NumberInput isDisabled={!canAdmin} label="整条运行记录保留天数" size="sm" min={1} max={3650}
              isIntegerOnly hasNumberSteppers value={policy.run_days}
              onChange={(v) => set('run_days', Math.max(1, v))} />
            <NumberInput isDisabled={!canAdmin} label="运行记录最多占用（GB）" size="sm" min={1} max={1000}
              isIntegerOnly hasNumberSteppers value={Math.round(policy.runs_max_bytes / GB)}
              onChange={(v) => set('runs_max_bytes', Math.max(1, v) * GB)} />
            <NumberInput isDisabled={!canAdmin} label="框架日志最多保留个数" size="sm" min={1} max={1000}
              isIntegerOnly hasNumberSteppers value={policy.native_keep}
              onChange={(v) => set('native_keep', Math.max(1, v))} />
          </div>
          <div className="console-row" style={{ flexWrap: 'wrap', gap: 8 }}>
            <Button label="保存设置" variant="primary" size="sm" isDisabled={!canAdmin || !dirty}
              isLoading={busy === 'save'} onClick={() => void save()} />
            <Button label="恢复默认" variant="ghost" size="sm" isDisabled={!canAdmin}
              onClick={() => { setPolicy(status.defaults); setEnabled(true); }} />
          </div>
        </div>
      </Card>

      <Card padding={4}>
        <div className="console-col" style={{ gap: 12 }}>
          <h3 className="panel-title">手动清理</h3>
          <span className="console-muted">先预览会删掉什么，确认后再清理。删除后无法恢复。</span>
          <div className="console-row" style={{ flexWrap: 'wrap', gap: 8 }}>
            <Button label="预览清理" variant="secondary" size="sm" isDisabled={!canAdmin || dirty}
              isLoading={busy === 'preview'} onClick={() => void runPreview()} />
            <Button label="立即清理" variant="destructive" size="sm"
              isDisabled={!canAdmin || dirty || !preview || preview.freed_bytes === 0}
              onClick={() => setConfirmOpen(true)} />
          </div>
          {dirty && <span className="console-muted">设置有改动，先保存再预览。</span>}
          {preview && (
            <div className="console-col" style={{ gap: 6 }} data-testid="storage-preview">
              <strong>{preview.freed_bytes ? `预计${resultLine(preview)}` : '目前没有需要清理的内容'}</strong>
              {(preview.actions ?? []).slice(0, 12).map((line) => (
                <span key={line} className="console-mono storage-action-line">{line}</span>
              ))}
              {(preview.actions?.length ?? 0) > 12 && (
                <span className="console-muted">……共 {preview.actions?.length} 项</span>
              )}
            </div>
          )}
        </div>
      </Card>

      <ResponsiveConfirm
        isOpen={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="确认清理"
        description={preview ? `将${resultLine(preview)}。\n失败报告和运行日志保留。删除后无法恢复。` : ''}
        cancelLabel="取消"
        actionLabel="确认删除"
        actionVariant="destructive"
        isActionLoading={busy === 'run'}
        onAction={() => void runNow()}
      />
    </div>
  );
}

export default StorageTab;
