import { useCallback, useEffect, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ExternalLink, Send } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { NotificationChanges, NotificationSettings, PushProvider } from '../api/types';
import { formatActionableError } from '../utils/labels';

const PROVIDER_OPTIONS = [
  { label: 'WxPusher', value: 'wxpusher' },
  { label: 'pushplus（推送加）', value: 'pushplus' },
];

const PROVIDER_DOCS: Record<PushProvider, string> = {
  wxpusher: 'https://wxpusher.zjiecode.com/docs/api-reference.html',
  pushplus: 'https://www.pushplus.plus/doc/guide/api.html',
};

export default function NotificationsTab() {
  const [saved, setSaved] = useState<NotificationSettings | null>(null);
  const [draft, setDraft] = useState<NotificationChanges | null>(null);
  // Undefined keeps the saved token for the current provider. An empty string removes it.
  const [token, setToken] = useState<string | undefined>();
  const [busy, setBusy] = useState<'load' | 'save' | 'test' | null>('load');
  const [notice, setNotice] = useState<{ status: 'success' | 'error'; text: string } | null>(null);

  const applySaved = (next: NotificationSettings) => {
    const { enabled, provider, on_success, on_failure, uid } = next;
    setSaved(next);
    setDraft({ enabled, provider, on_success, on_failure, uid });
    setToken(undefined);
  };

  const load = useCallback(async () => {
    setBusy('load');
    setNotice(null);
    try {
      applySaved(await consoleApi.getNotificationSettings());
    } catch (error) {
      setNotice({ status: 'error', text: formatActionableError(error, '无法读取推送设置') });
    } finally {
      setBusy(null);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  if (!saved || !draft) {
    return (
      <Card padding={4} data-testid="notifications-tab">
        {busy === 'load' ? <span role="status">正在读取推送设置…</span> : (
          <div className="console-col">
            <Banner status="error" title={notice?.text ?? '无法读取推送设置'} />
            <div><Button label="重新加载" variant="secondary" size="sm" onClick={() => void load()} /></div>
          </div>
        )}
      </Card>
    );
  }

  const wxpusher = draft.provider === 'wxpusher';
  const tokenLabel = wxpusher ? 'WxPusher AppToken' : 'pushplus Token';
  const sameProvider = draft.provider === saved.provider;
  const usesSavedToken = sameProvider && saved.has_token;
  const hasToken = token === undefined ? usesSavedToken : Boolean(token.trim());
  const ready = hasToken && (!wxpusher || Boolean(draft.uid.trim()));
  const dirty = !sameProvider || token !== undefined || draft.enabled !== saved.enabled
    || draft.uid.trim() !== saved.uid || draft.on_success !== saved.on_success || draft.on_failure !== saved.on_failure;
  const invalidReason = draft.enabled && !ready
    ? '启用前需要填写当前服务的接收凭据。'
    : draft.enabled && !draft.on_success && !draft.on_failure ? '请选择至少一种任务结果。' : '';

  const update = (changes: Partial<NotificationChanges>) => {
    setDraft({ ...draft, ...changes });
    setNotice(null);
  };

  const handleSave = async () => {
    if (busy || !dirty || invalidReason) return;
    setBusy('save');
    setNotice(null);
    try {
      applySaved(await consoleApi.saveNotificationSettings({
        ...draft, uid: draft.uid.trim(), token: token?.trim(),
      }));
      setNotice({ status: 'success', text: '推送设置已保存' });
    } catch (error) {
      setNotice({ status: 'error', text: formatActionableError(error, '无法保存推送设置') });
    } finally {
      setBusy(null);
    }
  };

  const handleTest = async () => {
    if (busy || dirty || !ready) return;
    setBusy('test');
    setNotice(null);
    try {
      await consoleApi.testNotification();
      setNotice({ status: 'success', text: '推送服务已受理测试消息，请在微信查收。' });
    } catch (error) {
      setNotice({ status: 'error', text: formatActionableError(error, '无法发送测试消息') });
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card padding={4} data-testid="notifications-tab">
      <div className="notification-settings">
        <div className="console-row-between">
          <h3 className="panel-title">任务消息推送</h3>
          <Badge label={saved.enabled ? '自动推送已开启' : '自动推送已关闭'}
            variant={saved.enabled ? 'success' : 'neutral'} />
        </div>
        <Selector label="推送服务" value={draft.provider} options={PROVIDER_OPTIONS} isDisabled={Boolean(busy)}
          onChange={(value) => {
            const provider = value as PushProvider;
            update({ provider, uid: provider === saved.provider ? saved.uid : '' });
            setToken(undefined);
          }} />
        <div className="notification-credentials">
          <div className="console-col">
            <TextInput label={tokenLabel} type="password" autoComplete="off" isDisabled={Boolean(busy)}
              placeholder={usesSavedToken && token !== '' ? '留空保留已保存的 Token' : '粘贴推送服务提供的 Token'}
              value={token ?? ''} onChange={(value) => { setToken(value || undefined); setNotice(null); }} />
            {usesSavedToken && (
              <div>
                <Button label={token === '' ? '保留已保存的 Token' : '移除已保存的 Token'}
                  variant="ghost" size="sm" isDisabled={Boolean(busy)}
                  onClick={() => { setToken(token === '' ? undefined : ''); setNotice(null); }} />
              </div>
            )}
          </div>
          {wxpusher && <TextInput label="接收人 UID" autoComplete="off" placeholder="UID_…" isDisabled={Boolean(busy)}
            value={draft.uid} onChange={(uid) => update({ uid })} />}
        </div>
        <a className="notification-doc-link" href={PROVIDER_DOCS[draft.provider]} target="_blank" rel="noreferrer">
          查看凭据获取方式 <ExternalLink size={13} aria-hidden="true" />
        </a>
        <div className="notification-events">
          <Switch label="启用自动推送" value={draft.enabled} isDisabled={Boolean(busy)}
            onChange={(enabled) => update({ enabled })} />
          <div className="console-row" role="group" aria-label="推送时机">
            <Switch label="任务完成" value={draft.on_success} isDisabled={Boolean(busy)}
              onChange={(on_success) => update({ on_success })} />
            <Switch label="任务失败" value={draft.on_failure} isDisabled={Boolean(busy)}
              onChange={(on_failure) => update({ on_failure })} />
          </div>
        </div>
        {invalidReason && <span className="console-muted" role="status">{invalidReason}</span>}
        <div className="console-row">
          <Button label="保存设置" variant="primary" isDisabled={Boolean(busy) || !dirty || !!invalidReason}
            isLoading={busy === 'save'} onClick={() => void handleSave()} />
          <Button label="发送测试消息" variant="secondary" icon={<Send size={16} />}
            isDisabled={Boolean(busy) || dirty || !ready} isLoading={busy === 'test'} onClick={() => void handleTest()} />
        </div>
        {!notice && dirty && ready && <span className="console-muted">保存后可用当前凭据发送测试消息。</span>}
        {notice && <Banner status={notice.status} title={notice.text} collapsible={false} />}
      </div>
    </Card>
  );
}
