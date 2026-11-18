import { useCallback, useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Switch } from '@astryxdesign/core/Switch';
import { consoleApi } from '../api/client';
import type { CleanupPolicy, CleanupResult, MaintenanceStatus } from '../api/types';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { formatActionableError } from '../utils/labels';

const GB = 1024 ** 3;

export function formatBytes(bytes: number | undefined): string {
  const value = Math.max(0, bytes ?? 0);
  if (value >= GB) return `${(value / GB).toFixed(1)} GB`;
  if (value === 0 || value >= 1024 ** 2) return `${Math.round(value / 1024 ** 2)} MB`;
  if (value >= 1024) return `${Math.round(value / 1024)} KB`;
  return `${value} B`;
}

function resultLine(result: CleanupResult): string {
  const counts = [
    result.images_removed && `${result.images_removed} 个运行的调试截图`,
    result.runs_removed && `${result.runs_removed} 个旧运行`,
    result.logs_removed && `${result.logs_removed} 个旧框架日志`,
  ].filter(Boolean);
  return `腾出 ${formatBytes(result.freed_bytes)}${counts.length ? ` · ${counts.join('、')}` : ''}`;
}

export interface StorageTabProps {
  canAdmin: boolean;
  onNotify: (msg: string, isError?: boolean) => void;
}

export function StorageTab({ canAdmin, onNotify }: StorageTabProps) {
  const { isPhone } = useBreakpoint();
  const [status, setStatus] = useState<MaintenanceStatus | null>(null);
  const [enabled, setEnabled] = useState(true);
  const [policy, setPolicy] = useState<CleanupPolicy | null>(null);
  const [preview, setPreview] = useState<CleanupResult | null>(null);
  const [busy, setBusy] = useState<'' | 'load' | 'save' | 'preview' | 'run'>('load');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);

  const load = useCallback(async () => {
    setBusy('load');
    try {
      const next = await consoleApi.getMaintenance();
      setStatus(next);
      setEnabled(next.enabled);
      setPolicy(next.policy);
      setPreview(null);
      setDetailsOpen(false);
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
        {busy === 'load' ? <span className="console-muted" role="status">正在统计占用空间…</span> : (
          <div className="console-col">
            <span>暂时读不到清理设置。</span>
            <Button label="重新加载" variant="secondary" size="sm" onClick={() => void load()} />
          </div>
        )}
      </Card>
    );
  }

  const dirty = enabled !== status.enabled
    || (Object.keys(policy) as (keyof CleanupPolicy)[]).some((k) => policy[k] !== status.policy[k]);
  const disabled = !canAdmin || Boolean(busy);
  const clearPreview = () => {
    setPreview(null);
    setDetailsOpen(false);
  };
  const set = (key: keyof CleanupPolicy, value: number) => {
    setPolicy((prev) => (prev ? { ...prev, [key]: value } : prev));
    clearPreview();
  };

  const save = async () => {
    if (disabled || !dirty) return;
    setBusy('save');
    try {
      const next = await consoleApi.saveMaintenance({ enabled, policy });
      setStatus(next);
      setPolicy(next.policy);
      setEnabled(next.enabled);
      clearPreview();
      onNotify('清理设置已保存');
    } catch (error) {
      onNotify(formatActionableError(error), true);
    } finally {
      setBusy('');
    }
  };

  const runPreview = async () => {
    if (disabled || dirty) return;
    clearPreview();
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
    if (disabled || dirty || !preview?.freed_bytes) return;
    setBusy('run');
    try {
      const result = await consoleApi.runMaintenance(false);
      setConfirmOpen(false);
      clearPreview();
      onNotify(result.errors.length ? `清理完成，但有 ${result.errors.length} 项没删掉` : `清理完成，${resultLine(result)}`,
        result.errors.length > 0);
      await load();
    } catch (error) {
      onNotify(formatActionableError(error), true);
    } finally {
      setBusy('');
    }
  };

  const last = status.last_result;
  const previewActions = preview?.actions ?? [];
  const actionRow = isPhone ? 'storage-phone-actions' : 'console-row';
  const policyCard = (
    <Card key="policy" padding={4}>
      <div className="console-col" style={{ gap: 12 }}>
        <div>
          <h3 className="panel-title">自动清理</h3>
          <span className="console-muted">
            控制台开着时每天清理一次。最近 {policy.protect_hours} 小时内有写入的运行会保留。
          </span>
        </div>
        {!canAdmin && <span className="console-muted">清理设置请在电脑上操作。</span>}
        {isPhone && !canAdmin ? (
          <div className="about-info-grid">
            <div className="about-info-row"><span>自动清理</span><strong>{enabled ? '已开启' : '已关闭'}</strong></div>
            <div className="about-info-row"><span>调试截图</span><strong>{policy.images_days} 天</strong></div>
            <div className="about-info-row"><span>整条运行记录</span><strong>{policy.run_days} 天</strong></div>
            <div className="about-info-row"><span>运行容量上限</span><strong>{formatBytes(policy.runs_max_bytes)}</strong></div>
            <div className="about-info-row"><span>框架日志上限</span><strong>{policy.native_keep} 份</strong></div>
          </div>
        ) : (
          <>
            <Switch isDisabled={disabled} label="开启自动清理" value={enabled} onChange={(value) => {
              setEnabled(value);
              clearPreview();
            }} />
            <div className={isPhone ? 'storage-policy-grid is-phone' : 'storage-policy-grid'}>
              <NumberInput isDisabled={disabled} label={isPhone ? '调试截图（天）' : '调试截图保留天数'}
                size="sm" min={0} max={365} isIntegerOnly hasNumberSteppers={!isPhone} value={policy.images_days}
                onChange={(v) => set('images_days', Math.max(0, v))} />
              <NumberInput isDisabled={disabled} label={isPhone ? '运行记录（天）' : '整条运行记录保留天数'}
                size="sm" min={1} max={3650} isIntegerOnly hasNumberSteppers={!isPhone} value={policy.run_days}
                onChange={(v) => set('run_days', Math.max(1, v))} />
              <NumberInput isDisabled={disabled} label={isPhone ? '运行容量（GB）' : '运行记录最多占用（GB）'}
                size="sm" min={1} max={1000} isIntegerOnly hasNumberSteppers={!isPhone}
                value={Math.round(policy.runs_max_bytes / GB)} onChange={(v) => set('runs_max_bytes', Math.max(1, v) * GB)} />
              <NumberInput isDisabled={disabled} label={isPhone ? '框架日志（份）' : '框架日志最多保留个数'}
                size="sm" min={1} max={1000} isIntegerOnly hasNumberSteppers={!isPhone} value={policy.native_keep}
                onChange={(v) => set('native_keep', Math.max(1, v))} />
            </div>
            <div className={actionRow}>
              <Button label="保存设置" variant="primary" size="sm" isDisabled={disabled || !dirty}
                isLoading={busy === 'save'} onClick={() => void save()} />
              <Button label="恢复默认" variant="ghost" size="sm" isDisabled={disabled} onClick={() => {
                setPolicy(status.defaults);
                setEnabled(true);
                clearPreview();
              }} />
            </div>
          </>
        )}
      </div>
    </Card>
  );

  const manualCard = (canAdmin || !isPhone) && (
    <Card key="manual" padding={4}>
      <div className="console-col" style={{ gap: 12 }}>
        <h3 className="panel-title">手动清理</h3>
        <span className="console-muted">预览占用和待删除内容，确认后再清理。</span>
        <div className={actionRow}>
          <Button label="预览清理" variant="secondary" size="sm" isDisabled={disabled || dirty}
            isLoading={busy === 'preview'} onClick={() => void runPreview()} />
          <Button label="立即清理" variant="destructive" size="sm"
            isDisabled={disabled || dirty || !preview?.freed_bytes} onClick={() => setConfirmOpen(true)} />
        </div>
        {dirty && <span className="console-muted">保存设置后可预览。</span>}
        {preview && (
          <div className="console-col" data-testid="storage-preview">
            <strong role="status">{preview.freed_bytes ? `预计${resultLine(preview)}` : '目前没有需要清理的内容'}</strong>
            {previewActions.length > 0 && (
              <Button label={`查看 ${previewActions.length} 项明细`} variant="secondary" size="sm"
                isDisabled={disabled} onClick={() => setDetailsOpen(true)} />
            )}
          </div>
        )}
      </div>
    </Card>
  );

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

      {isPhone ? [manualCard, policyCard] : [policyCard, manualCard]}

      {detailsOpen && preview && (
        <Dialog isOpen onOpenChange={setDetailsOpen} variant={isPhone ? 'fullscreen' : 'standard'}
          width={isPhone ? undefined : 620} maxHeight={isPhone ? undefined : '85vh'} aria-label="清理明细">
          <Layout
            header={<DialogHeader title="清理明细" hasDivider onOpenChange={setDetailsOpen} />}
            content={<LayoutContent>
              <div className="console-col">
                <strong>预计{resultLine(preview)}</strong>
                <ul className="storage-detail-list">
                  {previewActions.map((line) => <li key={line} className="console-mono storage-action-line">{line}</li>)}
                </ul>
              </div>
            </LayoutContent>}
          />
        </Dialog>
      )}

      <ResponsiveConfirm
        isOpen={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="确认清理"
        description={preview ? `预计${resultLine(preview)}。${preview.runs_removed ? '旧运行中的失败报告和运行日志也会删除。' : ''}删除后无法恢复。` : ''}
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
