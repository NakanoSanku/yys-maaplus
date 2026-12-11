import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { TimeInput, type ISOTimeString } from '@astryxdesign/core/TimeInput';
import { consoleApi, requestJson } from '../api/client';
import type { NotificationSettings, PushProvider, TaskCatalogEntry } from '../api/types';
import { InlineError, PanelHeader } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { formatActionableError } from '../utils/labels';
import { DEFAULT_QUIET_HOURS, DEFAULT_WEBHOOK, EMPTY_WEBHOOK_DRAFT, QuietHoursFields, WebhookFields, readWebhookHeaders, webhookFormError, type WebhookDraft } from './NotificationFields';

export const providerOptions: {value:PushProvider;label:string}[] = [{value:'feishu',label:'飞书'},{value:'dingtalk',label:'钉钉'},{value:'telegram',label:'Telegram'},{value:'bark',label:'Bark'},{value:'wxpusher',label:'WxPusher'},{value:'pushplus',label:'PushPlus'},{value:'webhook',label:'Webhook'}];
const levels: Record<string,string> = { INFO:'普通',ACTION_REQUIRED:'需要处理',CRITICAL:'严重' };
export function DeliveryOptions({settings,onChange,isPhone}:{settings:NotificationSettings;onChange:(patch:Partial<NotificationSettings>)=>void;isPhone:boolean}) {
  const selected=settings.severities || Object.keys(levels);
  return <FormLayout><CheckboxInput label="附上局域网运行链接" value={Boolean(settings.lan_deep_links)} onChange={lan_deep_links=>onChange({lan_deep_links})}/>
    <CheckboxInput label="定时发送每日战报" value={Boolean(settings.daily_digest_at)} onChange={enabled=>onChange({daily_digest_at:enabled?'20:00':''})}/>
    {settings.daily_digest_at && <TimeInput label="每日战报推送时间" placeholder="关闭" hourFormat="24h" value={(settings.daily_digest_at || undefined) as ISOTimeString | undefined}
      presentation={isPhone?'bottom-sheet':undefined} onChange={v=>onChange({daily_digest_at:v||''})}/>}
    <HStack gap={2} wrap="wrap">{Object.entries(levels).map(([key,label])=><CheckboxInput key={key} label={label} value={selected.includes(key)} onChange={checked=>onChange({severities:checked?[...selected,key]:selected.filter(k=>k!==key)})}/>)}</HStack>
  </FormLayout>;
}
const blank=():NotificationSettings=>({enabled:false,provider:'feishu',on_failure:true,on_success:true,task_keys:null,uid:'',has_token:false});
export function ChannelManager({settings,tasks,isPhone,disabled,onChange}:{settings:NotificationSettings;tasks:TaskCatalogEntry[];isPhone:boolean;disabled:boolean;onChange:(result:NotificationSettings)=>void}) {
  const [editing,setEditing]=useState<string|null>(null),[name,setName]=useState(''),[draft,setDraft]=useState<NotificationSettings>(blank);
  const [token,setToken]=useState(''),[secret,setSecret]=useState(''),[web,setWeb]=useState<WebhookDraft>(EMPTY_WEBHOOK_DRAFT),[deleting,setDeleting]=useState('');
  const [error,setError]=useState(''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  const channels=settings.channels||{}, p=draft.provider, template={method:draft.method||DEFAULT_WEBHOOK.method,content_type:draft.content_type||DEFAULT_WEBHOOK.content_type,body_template:draft.body_template??DEFAULT_WEBHOOK.body_template};
  const open=(key:string)=>{setEditing(key);setName(key);setDraft({...channels[key]||blank()});setToken('');setSecret('');setWeb(EMPTY_WEBHOOK_DRAFT);setError('');};
  const update=(patch:Partial<NotificationSettings>)=>setDraft(d=>({...d,...patch}));
  const run=async(work:()=>Promise<void>)=>{setBusy(true);setError('');setMessage('');try{await work();}catch(e){setError(formatActionableError(e));}finally{setBusy(false);}};
  const put=async(patches:Record<string,unknown>)=>{onChange(await requestJson<NotificationSettings>('/api/notifications',{method:'PUT',body:JSON.stringify({channels:patches})}));};
  const save=()=>run(async()=>{const key=name.trim();if(!key||key.length>40||(!editing&&channels[key]))throw Error('请填写唯一的通道名称（最多 40 字）');
    if(p==='webhook'){const err=webhookFormError(template,web,Boolean(draft.url_origin));if(err)throw Error(err);}
    await put({[key]:{provider:p,enabled:draft.enabled,uid:draft.uid,task_keys:draft.task_keys,on_success:draft.on_success,on_failure:draft.on_failure,
      severities:draft.severities||Object.keys(levels),quiet_hours:draft.quiet_hours||DEFAULT_QUIET_HOURS,lan_deep_links:Boolean(draft.lan_deep_links),
      daily_digest_at:draft.daily_digest_at||'',...(token?{token}:{}),...(secret?{signing_secret:secret}:{}),
      ...(p==='webhook'?{...template,url:web.url.trim()||undefined,headers:readWebhookHeaders(web.headers)}:{})}});
    setEditing(null);setMessage('通道已保存');});
  const test=(channel?:string)=>run(async()=>{await consoleApi.testNotification(channel,true);setMessage('已发送图文测试请求');});
  return <Section variant="transparent" padding={4}><VStack gap={2}><PanelHeader title="命名推送通道" actions={<Button label="新增通道" variant="secondary" size="sm" isDisabled={disabled||busy} onClick={()=>open('')}/>}/>
    {Object.entries(channels).map(([key,channel])=><HStack key={key} gap={2} wrap="wrap" align="center"><Text weight="semibold">{key}</Text><Text type="supporting">{providerOptions.find(x=>x.value===channel.provider)?.label} · {channel.enabled?'已启用':'已停用'}</Text>
      <Button label={'编辑 '+key} size="sm" variant="ghost" isDisabled={disabled||busy} onClick={()=>open(key)}/>
      <Button label={'测试 '+key} size="sm" variant="secondary" isDisabled={disabled||busy} onClick={()=>void test(key)}/>
      <Button label={'删除 '+key} size="sm" variant="ghost" isDisabled={disabled||busy} onClick={()=>setDeleting(key)}/></HStack>)}
    {!Object.keys(channels).length&&<Button label="发送默认渠道图文测试" size="sm" variant="secondary" isDisabled={disabled||busy||!(settings.has_token||settings.url_origin)} onClick={()=>void test()}/>}
    {error&&editing===null&&<InlineError title={error}/>} {message&&<Text role="status">{message}</Text>}
    <Dialog isOpen={editing!==null} onOpenChange={v=>{if(!v&&!busy)setEditing(null);}} aria-label="推送通道" variant={isPhone?'fullscreen':undefined} width={isPhone?undefined:650} maxHeight={isPhone?undefined:'88vh'} purpose="form" padding={0}>
      <Layout height={isPhone?'fill':'auto'} header={<DialogHeader title={editing?'编辑推送通道':'新增推送通道'} hasDivider/>}
        content={<LayoutContent padding={4} isScrollable><FormLayout direction="vertical"><TextInput label="通道名称" value={name} isDisabled={Boolean(editing)} onChange={setName}/>
          <Selector label="通道平台" value={p} options={providerOptions} presentation={isPhone?'bottom-sheet':undefined} onChange={provider=>{setToken('');setSecret('');setWeb(EMPTY_WEBHOOK_DRAFT);setDraft({...blank(),provider:provider as PushProvider});}}/>
          <CheckboxInput label="启用此通道" value={draft.enabled} onChange={enabled=>update({enabled})}/>
          {p==='webhook'?<WebhookFields template={template} draft={web} isPhone={isPhone} disabled={busy} savedOrigin={draft.url_origin} hasHeaders={draft.has_headers} onDraftChange={setWeb} onTemplateChange={update}/>:
            <TextInput label="通道令牌" type="password" value={token} onChange={setToken} placeholder={draft.has_token?'已保存，留空沿用':'输入令牌'}/>}
          {(p==='feishu'||p==='dingtalk')&&<TextInput label="通道签名密钥" type="password" value={secret} onChange={setSecret} placeholder={draft.has_signing_secret?'已保存，留空沿用':'可选'}/>}
          {(p==='telegram'||p==='wxpusher')&&<TextInput label={p==='telegram'?'聊天编号（chat_id）':'通道接收人 UID'} value={draft.uid} onChange={uid=>update({uid})}/>}
          <DeliveryOptions settings={draft} isPhone={isPhone} onChange={update}/><QuietHoursFields value={draft.quiet_hours||DEFAULT_QUIET_HOURS} disabled={busy} isPhone={isPhone} errors={{}} onErrorChange={()=>{}} onChange={quiet_hours=>update({quiet_hours})}/>
          <CheckboxInput label="接收所有任务" value={draft.task_keys==null} onChange={all=>update({task_keys:all?null:[]})}/>
          {draft.task_keys&&<div className="yys-form-columns">{tasks.map(task=><CheckboxInput key={task.key} label={task.name} value={draft.task_keys!.includes(task.key)}
            onChange={yes=>update({task_keys:yes?[...draft.task_keys!,task.key]:draft.task_keys!.filter(k=>k!==task.key)})}/>)}</div>}
          {error&&<InlineError title={error}/>}</FormLayout></LayoutContent>}
        footer={<LayoutFooter padding={4} hasDivider><HStack gap={2} justify="end"><Button label="取消" variant="ghost" isDisabled={busy} onClick={()=>setEditing(null)}/><Button label="保存通道" variant="primary" isLoading={busy} onClick={()=>void save()}/></HStack></LayoutFooter>}/></Dialog>
    <ResponsiveConfirm isOpen={Boolean(deleting)} onOpenChange={v=>{if(!v)setDeleting('');}} title="删除推送通道？" description={deleting} actionLabel="删除" cancelLabel="保留" actionVariant="destructive" onAction={()=>void run(async()=>{await put({[deleting]:null});setDeleting('');setMessage('通道已删除');})}/>
  </VStack></Section>;
}
