import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { requestJson } from '../api/client';
import type { SafetyWarning } from '../api/types';
import { safetyLabel } from '../utils/safetyLabels';
import { formatActionableError } from '../utils/labels';
import { InlineError } from '../components/Panel';
type Profile = {id:string;name:string};
type Preview = {diff:string;revision:string;warnings:SafetyWarning[];plan?:{name:string};schedule?:{time_hhmm:string}};
export function ProfileMigration({target,accountId,isPhone,canMigrate,disabled,onDone}:{target:{device_id?:string;config_file?:string};accountId:string;isPhone:boolean;canMigrate:boolean;disabled:boolean;onDone:()=>void}) {
  const [mode,setMode]=useState<'profile'|'migrate'>(),[profiles,setProfiles]=useState<Profile[]>([]),[key,setKey]=useState('');
  const [preview,setPreview]=useState<Preview>(),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  useEffect(()=>{if(!mode)return;const ctl=new AbortController();setPreview(undefined);setError('');setKey('');
    if(mode==='profile')void requestJson<{profiles:Profile[]}>('/api/config/profiles',{signal:ctl.signal}).then(res=>{if(!ctl.signal.aborted){setProfiles(res.profiles);setKey(res.profiles[0]?.id||'');}}).catch(e=>{if(!ctl.signal.aborted)setError(formatActionableError(e));});
    return ()=>ctl.abort();},[mode]);
  const run=async(save:boolean)=>{setBusy(true);setError('');try{const result=await requestJson<Preview>('/api/config/'+(mode==='profile'?'profiles':'migrate'),{method:'POST',body:JSON.stringify({...target,account_id:accountId,profile:key,dry_run:!save,confirmed:save,revision:save?preview?.revision:undefined})});
    if(save){setMode(undefined);onDone();}else setPreview(result);
    }catch(e){setError(formatActionableError(e));}finally{setBusy(false);}};
  return <><HStack wrap="wrap" gap={2}><Button size="sm" label="套用玩家画像" variant="secondary" isDisabled={disabled||!target.device_id} onClick={()=>setMode('profile')}/>
    {canMigrate&&<Button size="sm" label="迁移配置" variant="secondary" isDisabled={disabled} onClick={()=>setMode('migrate')}/>}</HStack>
    <Dialog isOpen={Boolean(mode)} onOpenChange={open=>{if(!open&&!busy)setMode(undefined);}} aria-label="预览配置变更" purpose="form" variant={isPhone?'fullscreen':undefined} width={isPhone?undefined:720} maxHeight={isPhone?undefined:'88vh'} padding={0}>
      <Layout height={isPhone?'fill':'auto'} header={<DialogHeader title={mode==='profile'?'套用玩家画像':'迁移配置'} hasDivider/>}
        content={<LayoutContent padding={4} isScrollable><VStack gap={2}>{mode==='profile'&&<Selector label="玩家画像" options={profiles.map(p=>({value:p.id,label:p.name}))} value={key} presentation={isPhone?'bottom-sheet':undefined} onChange={v=>{setKey(v);setPreview(undefined);}}/>}
          {preview&&<>{preview.plan&&<Text>方案 {preview.plan.name} · 每日 {preview.schedule?.time_hhmm}（导入后定时默认关闭）</Text>}
            <pre className="yys-config-diff">{preview.diff||'配置内容已是目标版本'}</pre>
            {preview.warnings.length>0&&<details><summary>需确认的自动操作 · {preview.warnings.length} 项</summary><ul>{preview.warnings.map(w=><li key={w.key}>{safetyLabel(w)}</li>)}</ul></details>}</>}
          {error&&<InlineError title={error}/>}</VStack></LayoutContent>}
        footer={<LayoutFooter padding={4} hasDivider><HStack gap={2} justify="end"><Button label="取消" variant="ghost" isDisabled={busy} onClick={()=>setMode(undefined)}/>
          <Button label={preview?'确认应用':'预览差异'} variant="primary" isLoading={busy} isDisabled={mode==='profile'&&!key} onClick={()=>void run(Boolean(preview))}/></HStack></LayoutFooter>}/></Dialog></>;
}
