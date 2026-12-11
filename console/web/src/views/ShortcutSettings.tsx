import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { requestJson } from '../api/client';
import type { Device, QueuePreset } from '../api/types';
import { AccountSelector } from '../components/AccountSelector';
import { InlineError, LoadingState, PanelHeader } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { copyText } from '../utils/clipboard';
import { formatActionableError } from '../utils/labels';

type Right = 'read_status' | 'trigger_preset' | 'pause_all' | 'stop_all';
type Credential = { id: string; scope: string; device_id: string; account_id: string; expires_at: string };
type Created = Credential & { token: string };
const endpoint = '/api/auth/shortcuts';
const rights: Record<Right, string> = {
  read_status: '读取设备状态', trigger_preset: '触发指定任务方案', pause_all: '暂停所有设备', stop_all: '停止所有设备',
};

function requestTemplate(credential: Created, origin: string) {
  const path = credential.scope === 'read_status' ? '/status' : credential.scope === 'pause_all' ? '/pause'
    : credential.scope === 'stop_all' ? '/stop' : '/presets/' + encodeURIComponent(credential.scope.split(':', 2)[1]);
  const url = origin + '/api/quick' + path;
  const method = path === '/status' ? 'GET' : 'POST';
  const auth = 'Authorization: Bearer ' + credential.token;
  return {
    curl: "curl -X " + method + " '" + url + "' -H '" + auth + "'",
    ios: '快捷指令 → 获取 URL 的内容\nURL · ' + url + '\n方法 · ' + method + '\n请求头 · ' + auth,
  };
}

export function ShortcutSettings({ devices, lanUrl, isPhone }: { devices: Device[]; lanUrl: string; isPhone: boolean }) {
  const [open, setOpen] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [rows, setRows] = useState<Credential[]>([]);
  const [plans, setPlans] = useState<QueuePreset[]>([]);
  const [right, setRight] = useState<Right>('read_status');
  const [hours, setHours] = useState('24');
  const [deviceId, setDeviceId] = useState('');
  const [accountId, setAccountId] = useState('');
  const [preset, setPreset] = useState('');
  const [created, setCreated] = useState<Created>();
  const [revoking, setRevoking] = useState<Credential>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const target = devices.find((row) => row.id === deviceId);
  const isPreset = right === 'trigger_preset';
  const origin = lanUrl ? new URL(lanUrl, window.location.href).origin : window.location.origin;

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    setLoaded(false);
    Promise.all([
      requestJson<{ items: Credential[] }>(endpoint, { signal: controller.signal, cache: 'no-store' }),
      requestJson<{ presets: QueuePreset[] }>('/api/presets', { signal: controller.signal }),
    ]).then(([tokens, response]) => {
      if (!controller.signal.aborted) { setRows(tokens.items); setPlans(response.presets); setLoaded(true); }
    }).catch((err) => {
      if (!controller.signal.aborted) { setError(formatActionableError(err, '读取快捷令牌失败')); setLoaded(true); }
    });
    return () => controller.abort();
  }, [open]);

  async function issue() {
    setBusy(true); setError(''); setNotice('');
    try {
      const credential = await requestJson<Created>(endpoint, { method: 'POST', cache: 'no-store', body: JSON.stringify({
        scope: isPreset ? 'trigger_preset:' + preset : right,
        hours: Number(hours),
        ...(isPreset ? { device_id: deviceId, account_id: accountId } : {}),
      }) });
      setCreated(credential);
      const { token, ...metadata } = credential;
      setRows((current) => [metadata, ...current]);
    } catch (err) {
      setError(formatActionableError(err, '签发快捷令牌失败'));
    } finally {
      setBusy(false);
    }
  }

  async function revoke() {
    if (!revoking) return;
    setBusy(true); setError('');
    try {
      await requestJson(endpoint + '/' + encodeURIComponent(revoking.id), { method: 'DELETE' });
      setRows((current) => current.filter((row) => row.id !== revoking.id));
      if (created?.id === revoking.id) setCreated(undefined);
      setNotice('已撤销快捷令牌。');
      setRevoking(undefined);
    } catch (err) {
      setError(formatActionableError(err, '撤销快捷令牌失败'));
      setRevoking(undefined);
    } finally {
      setBusy(false);
    }
  }

  async function copy(value: string) {
    try {
      await copyText(value);
      setNotice('已复制调用模板。');
    } catch {
      setError('无法复制模板，请检查浏览器的剪贴板权限。');
    }
  }

  function toggle(value: boolean) {
    if (busy) return;
    setOpen(value);
    if (!value) { setCreated(undefined); setError(''); setNotice(''); }
  }

  function scopeLabel(scope: string) {
    const [kind, plan] = scope.split(':', 2);
    return plan ? '方案 · ' + (plans.find((row) => row.id === plan)?.name ?? plan) : rights[kind as Right];
  }
  const validExpiry = /^\d{1,4}$/.test(hours) && Number(hours) >= 1 && Number(hours) <= 2160;
  const snippets = created ? requestTemplate(created, origin) : undefined;
  return <>
    <PanelHeader title="移动端快捷令牌" description="为快捷指令或 Tasker 指定单项权限和有效期。"
      actions={<Button label="管理快捷令牌" size="sm" variant="secondary" onClick={() => toggle(true)} />} />
    <Dialog isOpen={open} onOpenChange={toggle} width={600} maxHeight="84dvh" padding={0}
      purpose={busy ? 'required' : 'form'}>
      <Layout
        header={<LayoutHeader padding={3} hasDivider><DialogHeader title="移动端快捷令牌" onOpenChange={toggle} /></LayoutHeader>}
        content={<LayoutContent padding={3}><VStack gap={3}>
          {!loaded && <LoadingState>正在读取快捷令牌…</LoadingState>}
          {error && <InlineError title={error} />}
          {notice && <Text role="status">{notice}</Text>}
          {loaded && (snippets ? <VStack gap={2}>
            <Text weight="semibold">令牌已生成，关闭前请复制所需模板。</Text>
            <Text type="supporting">{origin}</Text>
            {!lanUrl && <Text type="supporting">在手机调用时，请换成控制台的局域网地址。</Text>}
            <HStack gap={2} wrap="wrap">
              <Button label="复制 iOS 快捷指令模板" size="sm" variant="secondary" onClick={() => void copy(snippets.ios)} />
              <Button label="复制 curl 命令" size="sm" variant="secondary" onClick={() => void copy(snippets.curl)} />
            </HStack>
          </VStack> : <FormLayout>
            <Selector label="允许的操作" value={right} onChange={(value) => setRight(value as Right)}
              options={Object.entries(rights).map(([value, label]) => ({ value, label }))} />
            {isPreset && <>
              <Selector label="任务方案" value={preset} onChange={(value) => setPreset(String(value))}
                placeholder="选择任务方案" options={plans.map((row) => ({ value: row.id, label: row.name }))} />
              <Selector label="目标模拟器" value={deviceId} onChange={(value) => { setDeviceId(String(value)); setAccountId(''); }}
                placeholder="选择模拟器" options={devices.filter((row) => row.enabled).map((row) => ({ value: row.id, label: row.name }))} />
              <AccountSelector accounts={target?.accounts} label="目标账号" value={accountId} isPhone={isPhone} onChange={setAccountId} />
            </>}
            <TextInput label="有效期（小时）" description="1 至 2160 小时" value={hours} inputMode="numeric"
              onChange={(value) => setHours(value)} />
          </FormLayout>)}
          {!!rows.length && <VStack gap={2}>
            <Text weight="semibold">已签发的令牌</Text>
            {rows.map((row) => <HStack key={row.id} gap={2} justify="between" align="center" wrap="wrap">
              <VStack gap={0}><Text>{scopeLabel(row.scope)}</Text>
                <Text type="supporting">到期 · {new Date(row.expires_at).toLocaleString('zh-CN', { hour12: false })}</Text></VStack>
              <Button label="撤销" size="sm" variant="ghost" isDisabled={busy} onClick={() => setRevoking(row)} />
            </HStack>)}
          </VStack>}
        </VStack></LayoutContent>}
        footer={<LayoutFooter padding={3} hasDivider><HStack justify="end">
          {created ? <Button label="完成" variant="primary" onClick={() => toggle(false)} />
            : <Button label="签发令牌" variant="primary" isLoading={busy}
                isDisabled={!loaded || !validExpiry || (isPreset && (!preset || !deviceId
                  || (Object.keys(target?.accounts ?? {}).length > 1 && !accountId)))}
                onClick={() => void issue()} />}
        </HStack></LayoutFooter>}
      />
    </Dialog>
    {revoking && <ResponsiveConfirm isOpen title="撤销此快捷令牌？"
      description="使用该令牌的快捷指令会立即失效。" actionLabel="撤销令牌" isActionLoading={busy}
      onOpenChange={(value) => { if (!value && !busy) setRevoking(undefined); }} onAction={() => void revoke()} />}
  </>;
}
