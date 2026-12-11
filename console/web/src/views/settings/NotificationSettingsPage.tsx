import { useCallback, useEffect, useId, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { CheckboxList, CheckboxListItem } from '@astryxdesign/core/CheckboxList';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Bell, Send } from 'lucide-react';
import { consoleApi } from '../../api/client';
import type { NotificationSettings, PushProvider } from '../../api/types';
import { InlineError, PanelHeader } from '../../components/Panel';
import { formatActionableError } from '../../utils/labels';
import {
  DEFAULT_QUIET_HOURS, DEFAULT_WEBHOOK, EMPTY_WEBHOOK_DRAFT, QuietHoursFields, WebhookFields,
  WebhookPresetSelect, quietHoursError, readWebhookHeaders, webhookFormError, webhookTemplateFor,
  type QuietTimeErrors, type WebhookDraft,
} from '../NotificationFields';
import { ChannelManager, DeliveryOptions, providerOptions } from '../ChannelManager';
import { VaultRecovery } from '../VaultRecovery';
import { requestJson } from '../../api/client';
import type { SettingsViewProps } from '../SettingsView';
import { SettingsLoadNotice } from './SettingsLoadNotice';

const PUSH_PROVIDERS: Array<{ value: PushProvider; label: string }> = [
  { value: 'wxpusher', label: 'WxPusher' },
  { value: 'pushplus', label: 'pushplus（推送加）' },
  { value: 'webhook', label: 'Webhook' },
  ...providerOptions.filter(option => ['feishu','dingtalk','telegram','bark'].includes(option.value)).map(option =>
    option.value==='bark' ? {...option, label:'Bark 推送'} : option),
];

type NotificationOptions = Pick<SettingsViewProps, 'onNotify' | 'notificationsRevision'> & { canManageLocalSettings: boolean };

export function useNotifications({ onNotify, notificationsRevision, canManageLocalSettings }: NotificationOptions) {
  const [notif, setNotif] = useState<NotificationSettings | null>(null);
  const [savedNotif, setSavedNotif] = useState<NotificationSettings | null>(null);
  const [notifToken, setNotifToken] = useState<string | undefined>(undefined);
  const [webhookDraft, setWebhookDraft] = useState<WebhookDraft>(EMPTY_WEBHOOK_DRAFT);
  const [notifBusy, setNotifBusy] = useState<'save' | 'test' | ''>('');
  const [notifDirty, setNotifDirty] = useState(false);
  const [notifValidated, setNotifValidated] = useState(false);
  const [quietTimeErrors, setQuietTimeErrors] = useState<QuietTimeErrors>({});
  const [quietResetKey, setQuietResetKey] = useState(0);
  const [notificationError, setNotificationError] = useState('');
  const quietHours = notif?.quiet_hours ?? DEFAULT_QUIET_HOURS;
  const isWebhook = notif?.provider === 'webhook';
  const {
    method = DEFAULT_WEBHOOK.method, content_type = DEFAULT_WEBHOOK.content_type,
    body_template = DEFAULT_WEBHOOK.body_template,
  } = notif ?? {};
  const webhookTemplate = { method, content_type, body_template };
  const hasDestination = isWebhook ? Boolean(notif?.url_origin) : Boolean(notif?.has_token);
  const notifValidationError = (quietHours.enabled && (quietTimeErrors.start || quietTimeErrors.end)
    ? '请填写有效的免打扰开始和结束时间' : quietHoursError(quietHours))
    || (isWebhook ? webhookFormError(webhookTemplate, webhookDraft, hasDestination) : '');

  const updateNotif = (changes: Partial<NotificationSettings>) => {
    setNotif((current) => current && { ...current, ...changes });
    setNotifDirty(true);
  };

  const loadNotifications = useCallback(async () => {
    setNotificationError('');
    try {
      const loaded = await consoleApi.getNotificationSettings();
      setNotif(loaded);
      setSavedNotif(loaded);
      setNotifToken(undefined);
      setWebhookDraft(EMPTY_WEBHOOK_DRAFT);
      setNotifDirty(false);
      setNotifValidated(false);
    } catch (error) {
      setNotificationError(formatActionableError(error, '读取推送设置失败'));
    }
  }, []);

  useEffect(() => {
    if (!canManageLocalSettings) return;
    void loadNotifications();
  }, [canManageLocalSettings, loadNotifications, notificationsRevision]);

  const handleSaveNotif = async () => {
    if (!notif || !notifDirty || notifBusy) return;
    setNotifValidated(true);
    if (notifValidationError) return;
    setNotifBusy('save');
    try {
      const saved = await consoleApi.saveNotificationSettings({
        enabled: notif.enabled,
        provider: notif.provider,
        on_success: notif.on_success,
        on_preview: notif.on_preview ?? true,
        on_failure: notif.on_failure,
        task_keys: notif.task_keys,
        uid: isWebhook ? '' : notif.uid.trim(),
        quiet_hours: quietHours,
        ...(notif.severities ? {severities: notif.severities} : {}),
        ...(notif.lan_deep_links !== undefined ? {lan_deep_links: notif.lan_deep_links} : {}),
        ...(notif.daily_digest_at !== undefined ? {daily_digest_at: notif.daily_digest_at} : {}),
        ...(notif.signing_secret ? {signing_secret: notif.signing_secret} : {}),
        ...(isWebhook ? {
          ...webhookTemplate,
          url: webhookDraft.url.trim() || undefined,
          headers: readWebhookHeaders(webhookDraft.headers),
        } : { token: notifToken?.trim() }),
      });
      setNotif(saved);
      setSavedNotif(saved);
      setNotifToken(undefined);
      setWebhookDraft({ ...EMPTY_WEBHOOK_DRAFT, preset: webhookDraft.preset });
      setNotifDirty(false);
      setNotifValidated(false);
      onNotify(isWebhook ? '消息推送设置已保存' : '微信推送设置已保存');
    } catch (err) {
      onNotify(formatActionableError(err, '保存推送失败'), true);
    } finally {
      setNotifBusy('');
    }
  };

  const handleResetNotif = () => {
    if (!savedNotif || notifBusy) return;
    setNotif(savedNotif);
    setNotifToken(undefined);
    setWebhookDraft(EMPTY_WEBHOOK_DRAFT);
    setNotifDirty(false);
    setNotifValidated(false);
    setQuietTimeErrors({});
    setQuietResetKey((key) => key + 1);
  };

  const handleTestNotif = async () => {
    if (notifBusy) return;
    setNotifBusy('test');
    try {
      await consoleApi.testNotification();
      onNotify(isWebhook ? 'Webhook 已接收测试请求，请查看接收端' : (notif?.provider === 'wxpusher' || notif?.provider === 'pushplus' ? '测试消息已发送，请在微信查收' : '测试消息已发送'));
    } catch (err) {
      onNotify(formatActionableError(err, '发送测试失败'), true);
    } finally {
      setNotifBusy('');
    }
  };

  return {
    notif, savedNotif, setNotif, setSavedNotif, notifToken, setNotifToken, webhookDraft,
    setWebhookDraft, notifBusy, notifDirty, setNotifDirty, notifValidated, quietTimeErrors,
    setQuietTimeErrors, quietResetKey, notificationError, quietHours, isWebhook, webhookTemplate,
    hasDestination, notifValidationError, updateNotif, loadNotifications, handleSaveNotif,
    handleResetNotif, handleTestNotif,
  };
}

type NotificationPageProps = Pick<SettingsViewProps, 'isPhone' | 'tasks'> & { model: ReturnType<typeof useNotifications> };

export function NotificationSettingsPage({ model, isPhone, tasks }: NotificationPageProps) {
  const notifyHeadingId = useId();
  const {
    notif, savedNotif, setNotif, setSavedNotif, notifToken, setNotifToken, webhookDraft,
    setWebhookDraft, notifBusy, notifDirty, setNotifDirty, notifValidated, quietTimeErrors,
    setQuietTimeErrors, quietResetKey, notificationError, quietHours, isWebhook, webhookTemplate,
    hasDestination, notifValidationError, updateNotif, loadNotifications, handleSaveNotif,
    handleResetNotif, handleTestNotif,
  } = model;
  return (
    <form
      aria-labelledby={notifyHeadingId}
      onSubmit={(event) => {
        event.preventDefault();
        void handleSaveNotif();
      }}
    >
      <Card padding={0} className="yys-settings-card-shell" data-testid="notifications-section">
        <Layout
          height="auto"
          defaultHasDividers
          header={
            <LayoutHeader padding={4}>
              <PanelHeader title="消息推送" id={notifyHeadingId} level={1} icon={<Bell />}
                description="按任务结果发送通知。" />
            </LayoutHeader>
          }
          content={
            <LayoutContent padding={0} isScrollable={false}>
              <VStack>
                {!notif ? (
                  <Section variant="transparent" padding={4}>
                    <SettingsLoadNotice
                      loading="正在读取推送设置…"
                      error={notificationError}
                      onRetry={() => void loadNotifications()}
                    />
                  </Section>
                ) : (
                  <>
                    {notif.vault_locked && <Section variant="transparent" padding={4}><VaultRecovery label="推送凭据" reset={async () => {
                      const result=await requestJson<NotificationSettings>('/api/notifications',{method:'PUT',body:JSON.stringify({reset_vault:true})});
                      setNotif(result);setSavedNotif(result);
                    }}/></Section>}
                    <Section variant="transparent" padding={4} dividers={['bottom']}>
                      <FormLayout direction="vertical">
                        <CheckboxInput
                          label={notif.provider === 'wxpusher' || notif.provider === 'pushplus' ? '开启微信通知' : '启用自动推送'}
                          value={notif.enabled}
                          isDisabled={Boolean(notifBusy)}
                          onChange={(enabled) => updateNotif({ enabled })}
                        />
                        <div className="yys-form-columns">
                          <Selector
                            label="推送平台"
                            options={PUSH_PROVIDERS}
                            value={notif.provider}
                            placeholder="请选择推送平台"
                            emptyText="暂无可用平台"
                            width="100%"
                            presentation={isPhone ? 'bottom-sheet' : undefined}
                            isDisabled={Boolean(notifBusy)}
                            onChange={(provider) => {
                              if (provider === notif.provider) return;
                              setNotifToken(undefined);
                              setWebhookDraft(EMPTY_WEBHOOK_DRAFT);
                              const credentials = provider === savedNotif?.provider ? savedNotif : null;
                              updateNotif({
                                method: credentials?.method,
                                content_type: credentials?.content_type,
                                body_template: credentials?.body_template,
                                signing_secret: undefined,
                                has_signing_secret: credentials?.has_signing_secret,
                                provider: provider as PushProvider,
                                uid: credentials?.uid ?? '',
                                has_token: credentials?.has_token ?? false,
                                url_origin: credentials?.url_origin,
                                has_headers: credentials?.has_headers,
                              });
                            }}
                          />
                          {isWebhook ? (
                            <WebhookPresetSelect value={webhookDraft.preset} disabled={Boolean(notifBusy)}
                              isPhone={isPhone} onSelect={(preset) => {
                                setWebhookDraft({ ...webhookDraft, preset });
                                updateNotif(webhookTemplateFor(preset));
                              }} />
                          ) : (
                            <TextInput
                              label={notif.provider === 'wxpusher' ? '应用令牌' : '推送令牌'}
                              type="password"
                              width="100%"
                              placeholder={notif.has_token ? '已保存（留空沿用）' : '粘贴令牌'}
                              value={notifToken ?? ''}
                              isDisabled={Boolean(notifBusy)}
                              onChange={(val) => {
                                setNotifToken(val || undefined);
                                setNotifDirty(true);
                              }}
                            />
                          )}
                          {['feishu','dingtalk'].includes(notif.provider) && <TextInput type="password" label="签名密钥" value={notif.signing_secret || ''} placeholder={notif.has_signing_secret ? '已保存，留空沿用' : '可选'} onChange={signing_secret => updateNotif({signing_secret})}/>}
                          {(notif.provider === 'wxpusher' || notif.provider === 'telegram') && (
                            <TextInput
                              label={notif.provider === 'telegram' ? '聊天编号（chat_id）' : '接收人 UID'}
                              width="100%"
                              placeholder="UID_…"
                              value={notif.uid}
                              isDisabled={Boolean(notifBusy)}
                              onChange={(uid) => updateNotif({ uid })}
                            />
                          )}
                        </div>
                      </FormLayout>
                    </Section>

                    {isWebhook && (
                      <Section variant="transparent" padding={4} dividers={['bottom']}>
                        <WebhookFields
                          template={webhookTemplate}
                          draft={webhookDraft}
                          savedOrigin={notif.url_origin}
                          hasHeaders={notif.has_headers}
                          disabled={Boolean(notifBusy)}
                          isPhone={isPhone}
                          onTemplateChange={updateNotif}
                          onDraftChange={(draft) => {
                            setWebhookDraft(draft);
                            setNotifDirty(true);
                          }}
                        />
                      </Section>
                    )}

                    <Section variant="transparent" padding={4} dividers={['bottom']}>
                      <FormLayout direction="vertical">
                        <CheckboxList
                          label="推送时机"
                          isDisabled={Boolean(notifBusy)}
                          value={[
                            ...(notif.on_preview !== false ? ['on_preview'] : []),
                            ...(notif.on_success ? ['on_success'] : []),
                            ...(notif.on_failure ? ['on_failure'] : []),
                          ]}
                          onChange={(selected) => updateNotif({
                            on_preview: selected.includes('on_preview'),
                            on_success: selected.includes('on_success'),
                            on_failure: selected.includes('on_failure'),
                          })}
                        >
                          <CheckboxListItem value="on_success" label="完成时推送" />
                          <CheckboxListItem value="on_preview" label="安全预览完成时推送" />
                          <CheckboxListItem value="on_failure" label="出错时推送" />
                        </CheckboxList>
                        <details className="yys-settings-disclosure"><summary>推送任务筛选</summary>
                          <CheckboxInput label="接收全部任务" value={notif.task_keys == null} isDisabled={Boolean(notifBusy)}
                            onChange={(all) => updateNotif({ task_keys: all ? null : [] })} />
                          {notif.task_keys != null && <CheckboxList label="推送的任务" value={notif.task_keys} isDisabled={Boolean(notifBusy)}
                            onChange={(task_keys) => updateNotif({ task_keys })}>
                            {tasks.filter((task) => !task.internal).map((task) => <CheckboxListItem key={task.key} value={task.key} label={task.name} />)}
                          </CheckboxList>}
                        </details>
                      </FormLayout>
                    </Section>
                    <Section variant="transparent" padding={4}>
                      <DeliveryOptions settings={notif} onChange={updateNotif} isPhone={isPhone}/>
                      <QuietHoursFields key={quietResetKey} value={quietHours} disabled={Boolean(notifBusy)}
                        isPhone={isPhone} errors={quietTimeErrors}
                        onErrorChange={(field, invalid) => setQuietTimeErrors((errors) =>
                          errors[field] === invalid ? errors : { ...errors, [field]: invalid })}
                        onChange={(quiet_hours) => updateNotif({ quiet_hours })} />
                    </Section>
                    <ChannelManager settings={notif} tasks={tasks} isPhone={isPhone} disabled={notifDirty || Boolean(notifBusy)} onChange={(result) => {setNotif(result);setSavedNotif(result);}} />
                  </>
                )}
              </VStack>
            </LayoutContent>
          }
          footer={
            notif ? (
              <LayoutFooter padding={4} className="yys-sticky-footer">
                <VStack gap={2}>
                  {notifValidated && notifValidationError && <InlineError title={notifValidationError} />}
                  <HStack justify="between" align="center" gap={2} wrap="wrap">
                    <Text type="supporting">
                      {notifDirty ? '存在未保存的修改' : hasDestination ? '配置已保存，可发送测试消息' : '保存渠道设置后即可测试'}
                    </Text>
                    <div className="yys-footer-actions">
                      {notifDirty && (
                        <Button
                          label="取消修改"
                          size="sm"
                          variant="ghost"
                          isDisabled={Boolean(notifBusy)}
                          onClick={handleResetNotif}
                        />
                      )}
                      <Button
                        label="发测试消息"
                        size="sm"
                        variant="secondary"
                        icon={<Send size={14} />}
                        isLoading={notifBusy === 'test'}
                        isDisabled={Boolean(notifBusy) || notifDirty || !hasDestination}
                        onClick={() => void handleTestNotif()}
                      />
                      <Button
                        label="保存通知设置"
                        type="submit"
                        size="sm"
                        variant="primary"
                        isLoading={notifBusy === 'save'}
                        isDisabled={Boolean(notifBusy) || !notifDirty}
                      />
                    </div>
                  </HStack>
                </VStack>
              </LayoutFooter>
            ) : undefined
          }
        />
      </Card>
    </form>
  );
}
