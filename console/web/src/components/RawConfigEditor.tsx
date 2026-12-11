import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { TextArea } from '@astryxdesign/core/TextArea';
import { consoleApi } from '../api/client';
import type { ConfigView, SafetyWarning } from '../api/types';
import { formatActionableError } from '../utils/labels';
import { safetyLabel } from '../utils/safetyLabels';
import { InlineError } from './Panel';
import { ResponsiveConfirm } from './ResponsiveConfirm';

export function RawConfigEditor({ view, deviceId, configFile, isPhone, close, saved }: {
  view: ConfigView; deviceId?: string; configFile?: string; isPhone: boolean; close: () => void; saved: (hotReload: boolean) => void;
}) {
  const [raw, setRaw] = useState(view.raw_toml);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [warnings, setWarnings] = useState<SafetyWarning[]>([]);
  const target = { ...(deviceId ? { device_id: deviceId } : {}), ...(configFile || !deviceId ? { config_file: configFile || 'config.toml' } : {}) };
  const save = async (confirmed = false) => {
    setBusy(true);
    try {
      const result = await consoleApi.saveConfig({ ...target, raw_toml: raw, confirmed });
      if (result.requires_confirmation) setWarnings(result.warnings);
      else { saved(Boolean(result.hot_reload)); close(); }
    } catch (e) { setError(formatActionableError(e)); }
    finally { setBusy(false); }
  };
  const backup = async () => {
    setBusy(true);
    try { setRaw((await consoleApi.getConfig({ ...target, backup: true })).raw_toml); setError(''); }
    catch (e) { setError(formatActionableError(e)); }
    finally { setBusy(false); }
  };
  return <><Dialog isOpen aria-label="编辑配置源码" variant={isPhone ? 'fullscreen' : undefined} purpose="form"
    width={isPhone ? undefined : 760} maxHeight={isPhone ? undefined : '88vh'}
    onOpenChange={(open) => { if (!open && !busy) close(); }}>
    <Layout height={isPhone ? 'fill' : 'auto'} header={<DialogHeader title="编辑配置源码" hasDivider />}
      content={<LayoutContent padding={4} isScrollable>{error && <InlineError title={error} />}
        <TextArea label="配置源码" rows={18} value={raw} onChange={setRaw} width="100%" isDisabled={busy} />
      </LayoutContent>} footer={<LayoutFooter padding={4} hasDivider><div className="yys-footer-actions">
        {view.has_backup && <Button label="载入上次备份" variant="secondary" isDisabled={busy} onClick={() => void backup()} />}
        <Button label="取消" variant="ghost" isDisabled={busy} onClick={close} />
        <Button label="保存源码" variant="primary" isDisabled={busy || (view.exists && raw === view.raw_toml)} onClick={() => void save()} />
      </div></LayoutFooter>} />
  </Dialog>
    <ResponsiveConfirm isOpen={warnings.length > 0} onOpenChange={(open) => { if (!open && !busy) setWarnings([]); }}
      title="确认配置中的自动操作？" description={warnings.map(safetyLabel).join('、')}
      actionLabel="确认保存" actionVariant="destructive" cancelLabel="返回编辑" onAction={() => void save(true)} />
  </>;
}
