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
import { useBreakpoint } from '../hooks/useBreakpoint';
import { formatActionableError } from '../utils/labels';

type PushPreferences = Omit<NotificationChanges, 'token' | 'uid'>;
type ProviderFields = Pick<NotificationChanges, 'token' | 'uid'>;

const PROVIDER_OPTIONS = [
  { label: 'WxPusher', value: 'wxpusher' },
  { label: 'pushplus（推送加）', value: 'pushplus' },
];

const PROVIDER_DOCS: Record<PushProvider, string> = {
  wxpusher: 'https://wxpusher.zjiecode.com/docs/api-reference.html',
  pushplus: 'https://www.pushplus.plus/doc/guide/api.html',
};

export default function NotificationsTab({ active = true, onDraftChange }: {
  active?: boolean;
  onDraftChange?: (hasDraft: boolean) => void;
}) {
  const { isPhone } = useBreakpoint();
  const [saved, setSaved] = useState<NotificationSettings | null>(null);
  const [draft, setDraft] = useState<PushPreferences | null>(null);
  // Undefined keeps the saved token for the current provider. An empty string removes it.
  const [credentials, setCredentials] = useState<Partial<Record<PushProvider, ProviderFields>>>({});
  const [busy, setBusy] = useState<'load' | 'save' | 'test' | null>('load');
  const [notice, setNotice] = useState<{ status: 'success' | 'error'; text: string } | null>(null);

  const applySaved = (next: NotificationSettings) => {
    const { enabled, provider, on_success, on_failure, uid } = next;
    setSaved(next);
    setDraft({ enabled, provider, on_success, on_failure });
    setCredentials({ [provider]: { uid } });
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

  const { uid = '', token } = draft ? credentials[draft.provider] ?? {} : {};
  const sameProvider = draft?.provider === saved?.provider;
  const changedUid = !sameProvider || uid.trim() !== saved?.uid;
  const dirty = Boolean(saved && draft && (changedUid || token !== undefined || draft.enabled !== saved.enabled
    || draft.on_success !== saved.on_success || draft.on_failure !== saved.on_failure));
  const hasDraft = dirty || Object.entries(credentials).some(([provider, fields]) => (
    fields.token !== undefined || (fields.uid ?? '').trim() !== (provider === saved?.provider ? saved.uid : '')
  ));
  useEffect(() => { onDraftChange?.(hasDraft); }, [onDraftChange, hasDraft]);

  if (!active) return null;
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
  const usesSavedToken = sameProvider && saved.has_token;
  const hasToken = token === undefined ? usesSavedToken : Boolean(token.trim());
  const invalidUid = wxpusher && /[,，;；]/.test(uid);
  const uidNeedsCorrection = invalidUid && (changedUid || draft.enabled);
  const ready = hasToken && (!wxpusher || (Boolean(uid.trim()) && !invalidUid));
  const invalidReason = draft.enabled && !ready && !invalidUid
    ? '启用前需要填写当前服务的接收凭据。'
    : draft.enabled && !draft.on_success && !draft.on_failure ? '请选择至少一种任务结果。' : '';

  const actionHint = invalidReason || (dirty && !uidNeedsCorrection ? '有未保存的修改。' : '');

  const update = (changes: Partial<PushPreferences>) => {
    setDraft({ ...draft, ...changes });
    setNotice(null);
  };

  const updateCredentials = (changes: Partial<ProviderFields>) => {
    const { provider } = draft;
    setCredentials((previous) => ({
      ...previous,
      [provider]: { uid: '', ...previous[provider], ...changes },
    }));
    setNotice(null);
  };

  const handleSave = async () => {
    if (busy || !dirty || uidNeedsCorrection || invalidReason) return;
    setBusy('save');
    setNotice(null);
    try {
      applySaved(await consoleApi.saveNotificationSettings({
        ...draft, uid: uid.trim(), token: token?.trim(),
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
          width={isPhone ? '100%' : undefined} presentation={isPhone ? 'bottom-sheet' : undefined}
          renderOption={isPhone ? (option) => (
            <span className="phone-selector-option-label">{option.label ?? option.value}</span>
          ) : undefined}
          onChange={(value) => update({ provider: value as PushProvider })} />
        <div className="notification-credentials">
          <div className="console-col">
            <TextInput label={tokenLabel} type="password" autoComplete="off" autoCapitalize="none"
              hasAutoCorrect={false} hasSpellCheck={false} isDisabled={Boolean(busy)}
              placeholder={usesSavedToken && token !== '' ? '留空保留已保存的 Token' : '粘贴推送服务提供的 Token'}
              value={token ?? ''} onChange={(value) => updateCredentials({ token: value || undefined })} />
            {usesSavedToken && (
              <div>
                <Button label={token === '' ? '保留已保存的 Token' : '移除已保存的 Token'}
                  variant="ghost" size="sm" isDisabled={Boolean(busy)}
                  onClick={() => updateCredentials({ token: token === '' ? undefined : '' })} />
              </div>
            )}
          </div>
          {wxpusher && <TextInput label="接收人 UID" autoComplete="off" autoCapitalize="none"
            hasAutoCorrect={false} hasSpellCheck={false} hasClear placeholder="UID_…" isDisabled={Boolean(busy)}
            status={invalidUid ? { type: 'error', message: '请填写单个接收人 UID' } : undefined}
            value={uid} onChange={(value) => updateCredentials({ uid: value })} />}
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
        <div className="notification-actions">
          {notice ? <Banner status={notice.status} title={notice.text} collapsible={false} /> : (
            actionHint && <span className="console-muted" role="status">{actionHint}</span>
          )}
          <div className="console-row notification-action-buttons">
            <Button label="保存设置" variant="primary" isDisabled={Boolean(busy) || !dirty || uidNeedsCorrection || !!invalidReason}
              isLoading={busy === 'save'} onClick={() => void handleSave()} />
            <Button label="发送测试消息" variant="secondary" icon={isPhone ? undefined : <Send size={16} />}
              isDisabled={Boolean(busy) || dirty || !ready} isLoading={busy === 'test'} onClick={() => void handleTest()} />
          </div>
        </div>
      </div>
    </Card>
  );
}
