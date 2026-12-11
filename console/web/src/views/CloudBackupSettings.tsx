import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { VaultRecovery } from './VaultRecovery';
import { requestJson } from '../api/client';
import type { BackupImportResult } from '../api/types';
import { InlineError, PanelHeader } from '../components/Panel';
import { formatActionableError } from '../utils/labels';
import { BACKUP_LABELS } from '../utils/backupLabels';

const PATH = '/api/backup/cloud';
const SECRET_LABELS = { archive_password: '备份口令', username: 'WebDAV 用户名', password: 'WebDAV 密码',
  access_key: 'S3 Access Key', secret_key: 'S3 Secret Key', session_token: 'S3 临时会话令牌' } as const;
type Secret = keyof typeof SECRET_LABELS;
interface Config {
  enabled: boolean;
  provider: 'webdav' | 's3';
  url: string;
  allow_private: boolean;
  bucket: string;
  key: string;
  region: string;
  interval_minutes: number;
}
type ConfigView = Config & Partial<Record<`has_${Secret}`, boolean>> & { revision: string; last_sync_at?: string; last_error?: string; syncing?: boolean; vault_locked?: boolean };
type CloudPreview = BackupImportResult & { revision: string };

function editable({ enabled, provider, url, allow_private, bucket, key, region, interval_minutes }: ConfigView): Config {
  return { enabled, provider, url, allow_private, bucket, key, region, interval_minutes };
}

export function CloudBackupSettings({ importBlocked, onRefresh }: { importBlocked: boolean; onRefresh: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const [saved, setSaved] = useState<ConfigView>();
  const [draft, setDraft] = useState<Config>();
  const [secrets, setSecrets] = useState<Partial<Record<Secret, string>>>({});
  const [interval, setInterval] = useState('360');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [preview, setPreview] = useState<CloudPreview>();
  const [confirmWebhook, setConfirmWebhook] = useState(false);
  const dirty = Boolean(saved && draft && (JSON.stringify(editable(saved)) !== JSON.stringify(draft)
    || String(saved.interval_minutes) !== interval || Object.values(secrets).some(Boolean)));

  const action = async (fn: () => Promise<void>) => {
    setBusy(true); setError(''); setMessage('');
    try { await fn(); }
    catch (err) { setError(formatActionableError(err)); }
    finally { setBusy(false); }
  };
  const accept = (view: ConfigView) => { setSaved(view); setDraft(editable(view)); setInterval(String(view.interval_minutes)); };
  const close = (next: boolean) => {
    if (!next && !busy) { setOpen(false); setSecrets({}); setPreview(undefined); setConfirmWebhook(false); }
  };
  const edit = <K extends keyof Config>(key: K, value: Config[K]) => {
    setDraft((current) => current && { ...current, [key]: value });
    setPreview(undefined);
  };
  const secret = (key: Secret) => <TextInput key={key} label={SECRET_LABELS[key]} value={secrets[key] ?? ''}
    type={key === 'username' ? 'text' : 'password'} autoComplete={key === 'username' ? 'off' : 'new-password'}
    placeholder={saved?.[`has_${key}`] ? '已保存 · 留空保留已保存值' : undefined}
    onChange={(value) => { setSecrets((values) => ({ ...values, [key]: value })); setPreview(undefined); }}
    isDisabled={busy} />;
  const save = () => action(async () => {
    if (!draft) return;
    const fields = Object.fromEntries(Object.entries(secrets).filter(([, value]) => Boolean(value)));
    const updated = await requestJson<ConfigView>(PATH, { method: 'PUT',
      body: JSON.stringify({ ...draft, ...fields, interval_minutes: Number(interval) }) });
    accept(updated);
    setSecrets({});
    setMessage('已保存同步设置');
  });
  const sync = () => action(async () => {
    const { revision } = await requestJson<{ revision: string }>(`${PATH}/push`, { method: 'POST' });
    const current = await requestJson<ConfigView>(PATH);
    setSaved({ ...current, revision });
    setPreview(undefined);
    setMessage('加密备份已同步');
  });
  const restore = (dryRun: boolean) => action(async () => {
    const result = await requestJson<CloudPreview>(`${PATH}/restore`, { method: 'POST', body: JSON.stringify({
      dry_run: dryRun, ...(dryRun ? {} : { revision: preview?.revision, confirm_webhook: confirmWebhook }),
    }) });
    setPreview(dryRun ? result : undefined);
    setConfirmWebhook(false);
    if (!dryRun) {
      setSaved((view) => view && { ...view, revision: result.revision });
      setMessage('已合并云端备份');
      await onRefresh();
    }
  });

  return <>
    <Section variant="transparent" padding={4} dividers={['top']}><VStack gap={3}>
      <PanelHeader title="加密云同步" description="使用自己的 WebDAV、S3 或 R2 存储。" />
      <HStack><Button label="配置云同步" variant="secondary" onClick={() => {
        setOpen(true); void action(async () => accept(await requestJson<ConfigView>(PATH)));
      }} /></HStack>
    </VStack></Section>
    <Dialog isOpen={open} onOpenChange={close} width={580} maxHeight="84dvh" padding={0} purpose={busy ? 'required' : 'form'}>
      <Layout header={<LayoutHeader padding={3} hasDivider><DialogHeader title="加密云同步"
        onOpenChange={close} />
      </LayoutHeader>} content={<LayoutContent padding={3}><VStack gap={3}>
        {saved && <VStack gap={1}>
          <Text weight="semibold">{saved.syncing ? '正在同步' : '同步状态'}</Text>
          <Text type="supporting">上次同步 · {saved.last_sync_at ? new Date(saved.last_sync_at).toLocaleString('zh-CN') : '暂无记录'}</Text>
          {saved.last_error && <InlineError title="最近同步失败" description={saved.last_error}/>}
          {saved.vault_locked && <VaultRecovery label="云同步凭据" reset={async () => {
            const result=await requestJson<ConfigView>(PATH,{method:'PUT',body:JSON.stringify({reset_vault:true})});
            accept(result);setSecrets({});setMessage('已重置，请重新输入云端凭据');
          }}/>}
        </VStack>}
        {draft && <FormLayout>
          <Selector label="存储类型" value={draft.provider} options={[{ value: 'webdav', label: 'WebDAV' }, { value: 's3', label: 'S3 / R2' }]}
            isDisabled={busy} onChange={(value) => { edit('provider', value === 's3' ? 's3' : 'webdav'); edit('url', ''); }} />
          <TextInput label={draft.provider === 's3' ? 'S3 兼容服务地址（可选）' : 'WebDAV 备份文件地址'} type="url"
            value={draft.url} onChange={(value) => edit('url', value)} isDisabled={busy} />
          {draft.provider === 'webdav' ? <>
            {secret('username')}{secret('password')}
            <CheckboxInput label="允许本地私网 WebDAV" value={draft.allow_private} onChange={(value) => edit('allow_private', value)} />
          </> : <>
            <TextInput label="存储桶" value={draft.bucket} onChange={(value) => edit('bucket', value)} />
            <TextInput label="对象名称" value={draft.key} onChange={(value) => edit('key', value)} />
            <TextInput label="区域" value={draft.region} onChange={(value) => edit('region', value)} />
            {secret('access_key')}{secret('secret_key')}{secret('session_token')}
          </>}
          {secret('archive_password')}
          <CheckboxInput label="自动同步" value={draft.enabled} onChange={(value) => edit('enabled', value)} />
          <TextInput label="同步间隔（分钟）" inputMode="numeric" value={interval}
            onChange={(value) => { setInterval(value); setPreview(undefined); }} />
        </FormLayout>}
        {preview && <VStack gap={2}>
          <Text weight="semibold">云端备份合并预览</Text>
          {Object.entries(preview.categories).filter(([, counts]) => counts.selected).map(([category, counts]) =>
            <Text key={category} type="supporting">{BACKUP_LABELS[category as keyof typeof BACKUP_LABELS]} · 新增 {counts.added} · 覆盖 {counts.overwritten} · 跳过 {counts.skipped}</Text>)}
          {[...preview.conflicts, ...preview.warnings].map((line, i) => <Text key={i} type="supporting">{line}</Text>)}
          {preview.requires_webhook_confirmation && <CheckboxInput label="确认恢复备份中的 Webhook 目标和凭证"
            value={confirmWebhook} onChange={setConfirmWebhook} />}
          <HStack><Button label="确认合并云端备份" variant="primary" isDisabled={busy || dirty || importBlocked
            || (preview.requires_webhook_confirmation && !confirmWebhook)} onClick={() => void restore(false)} /></HStack>
        </VStack>}
        {error && <InlineError title={error} />}
        {message && <Text role="status">{message}</Text>}
      </VStack></LayoutContent>} footer={<LayoutFooter padding={3} hasDivider><HStack gap={2} wrap="wrap" justify="end">
        <Button label="立即同步" variant="ghost" isDisabled={busy || dirty || !saved?.has_archive_password} onClick={() => void sync()} />
        <Button label="预览云端恢复" variant="secondary" isDisabled={busy || dirty || !saved?.has_archive_password || importBlocked}
          onClick={() => void restore(true)} />
        <Button label="保存同步设置" variant="primary" isDisabled={busy || !dirty} onClick={() => void save()} />
      </HStack></LayoutFooter>} />
    </Dialog>
  </>;
}
