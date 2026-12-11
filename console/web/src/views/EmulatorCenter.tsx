import { useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { consoleApi, requestJson } from '../api/client';
import type { Device, EmulatorInstance } from '../api/types';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { formatActionableError } from '../utils/labels';

interface Diagnostic {
  pid:number|null; cpu_percent:number|null; memory_bytes:number|null; ipc_latency_ms:number|null;
  extras:string[]; display:{healthy:boolean;detail:string};
  graphics?: {engine:string|null; fps_limit:number|null; memory_mib:number|null};
  rendering?: {available:boolean; blackouts_7d:number; frozen_runs_7d:number; recovered_7d:number;
    recovery_rate:number|null; incidents_24h:number; warning:boolean; suggestion:string};
}
interface Row { device_id:string;device:string;account_id:string;account:string;role:string;server:string;current:boolean;state:string; }
interface Calendar {id:string;name:string;device_id:string;account_id:string;next_run_at:string;conflict:boolean;}
interface Matrix {accounts:Row[];calendar:Calendar[];}
export function AccountCalendar({onNotify}:{onNotify:(s:string,err?:boolean)=>void}){
  const [matrix,setMatrix]=useState<Matrix>(),[busy,setBusy]=useState(false);
  const read=async()=>{setBusy(true);try{setMatrix(await requestJson<Matrix>('/api/accounts/matrix'));}catch(err){onNotify(formatActionableError(err),true);}finally{setBusy(false);}};
  return <VStack gap={2}><Button label={matrix?'刷新账号矩阵':'查看账号矩阵与日历'} variant="secondary" size="sm" isLoading={busy} onClick={()=>void read()}/>
    {matrix&&<><Text weight="semibold">账号矩阵</Text><ul className="yys-account-list">{matrix.accounts.map(row=><li key={row.device_id+'/'+row.account_id}>
      <Text>{row.device} · {row.account}</Text><Text type="supporting">{[row.server,row.role].filter(Boolean).join(' / ')}</Text>{row.current&&<Badge label="当前账号" variant="info"/>}</li>)}</ul>
      <Text weight="semibold">跨账号日历</Text>{!matrix.calendar.length&&<Text type="supporting">没有待执行的定时任务</Text>}
      <ul className="yys-account-list">{matrix.calendar.map(row=>{const who=matrix.accounts.find(a=>a.device_id===row.device_id&&a.account_id===row.account_id);
        return <li key={row.id}><Text>{row.name}</Text><Text type="supporting">{new Date(row.next_run_at).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})} · {who?.device||row.device_id} · {who?.account||row.account_id||'设备账号'}</Text>
        {row.conflict&&<Badge variant="warning" label="同机跨账号时间冲突"/>}</li>;})}</ul></>}
  </VStack>;
}
export function EmulatorCenter({instances,devices,onRefresh,onNotify}:{instances:EmulatorInstance[];devices:Device[];isPhone:boolean;onRefresh:()=>Promise<void>;onNotify:(s:string,err?:boolean)=>void}){
  const [busy,setBusy]=useState(false),[pending,setPending]=useState<{title:string;name:string;url:string;body?:unknown}>(),[diag,setDiag]=useState<Record<string,Diagnostic>>({});
  const [pendingError,setPendingError]=useState('');
  const confirm=(value:NonNullable<typeof pending>)=>{setPendingError('');setPending(value);};
  const run=async(work:()=>Promise<unknown>,message?:string)=>{setBusy(true);try{await work();if(message)onNotify(message);}catch(err){onNotify(formatActionableError(err),true);}finally{setBusy(false);}};
  const post=async(url:string,body?:unknown)=>{await requestJson(url,{method:'POST',...(body?{body:JSON.stringify(body)}:{})});await onRefresh();};
  return <VStack gap={2}><ul className="yys-emulator-list" aria-label="本机实例">{instances.map(instance=>{
    const url='/api/emulators/'+encodeURIComponent(instance.vendor)+'/'+instance.index;
    const aliases=new Set([instance.address, ...(instance.aliases??[])].filter(Boolean));
    const dev=devices.find(d=>aliases.has(d.serial)), deviceUrl=dev?'/api/devices/'+encodeURIComponent(dev.id):'';
    const diagnostic = dev && diag[dev.id];
    return <li key={url}><HStack gap={2} align="center" wrap="wrap"><Text weight="semibold">{instance.name}</Text><Badge label={instance.running?'运行中':'已停止'} variant={instance.running?'success':'neutral'}/>
      <Text type="supporting">{instance.address||'等待实例启动'}</Text></HStack>
      <HStack gap={1} wrap="wrap">{!instance.running&&<><Button size="sm" variant="secondary" label={'启动 '+instance.name} isDisabled={busy} onClick={()=>void run(()=>post(url+'/launch'),'已请求启动')}/>
        <Button size="sm" variant="secondary" label="后台启动" isDisabled={busy} onClick={()=>void run(()=>post(url+'/launch',{headless:true}),'已请求后台启动')}/></>}
      {instance.running&&<>{[['重启','/restart'],['关闭实例','/stop'],['隐藏窗口','/hide'],['修复分辨率','/repair-display']].map(([title,path])=><Button key={path} size="sm" variant="secondary" label={title} isDisabled={busy}
        onClick={()=>confirm({title,name:instance.name,url:path==='/repair-display'&&dev?deviceUrl+path:url+path})}/>)}
        {dev?<Button size="sm" variant="secondary" label="修复 ADB" isDisabled={busy} onClick={()=>confirm({title:'修复 ADB',name:dev.name,url:deviceUrl+'/repair-adb'})}/>:
          <Button size="sm" label="接入控制台" variant="primary" isDisabled={!instance.address||busy} onClick={()=>void run(async()=>{await consoleApi.addDevice({name:instance.name,serial:instance.address,enabled:true,safe_mode:true});await onRefresh();},'实例已接入')}/>}</>}
      {dev&&<Button size="sm" variant="ghost" label="设备诊断" isDisabled={busy} onClick={()=>void run(async()=>{
        const reply=await requestJson<Diagnostic>(deviceUrl+'/diagnostics');
        setDiag(previous=>({...previous,[dev.id]:reply}));
      })}/>}</HStack>
      {diagnostic&&<DeviceDiagnostic diagnostic={diagnostic}/>}</li>;
  })}</ul><AccountCalendar onNotify={onNotify}/>
    <ResponsiveConfirm isOpen={Boolean(pending)} onOpenChange={o=>{if(!o&&!busy)setPending(undefined);}} title={`${pending?.title??''}？`}
      description={pendingError||pending?.name||''} actionLabel="确认执行" cancelLabel="取消" isActionLoading={busy}
      actionVariant={pending?.url.endsWith('/hide')?'secondary':'destructive'} onAction={()=>{
        if(!pending||busy)return;
        setPendingError('');
        void run(async()=>{
          try{await post(pending.url,pending.body);setPending(undefined);onNotify('已执行');}
          catch(err){setPendingError(formatActionableError(err));}
        });
      }}/>
  </VStack>;
}

function DeviceDiagnostic({diagnostic}: {diagnostic: Diagnostic}) {
  const {pid, cpu_percent, memory_bytes, ipc_latency_ms, display, extras, graphics, rendering} = diagnostic;
  const runtime = ['进程 '+(pid??'未知'), 'CPU '+(cpu_percent==null?'未知':cpu_percent+'%'),
    '内存 '+(memory_bytes==null?'未知':Math.round(memory_bytes/1048576)+' MB'),
    'IPC '+(ipc_latency_ms==null?'未连接':ipc_latency_ms+' ms'), display.detail, '扩展 '+(extras.join('、')||'未启用')];
  return <VStack gap={2}>
    <Text type="supporting">{runtime.join(' · ')}</Text>
    {graphics&&<Text type="supporting">渲染后端 {graphics.engine??'未知'} · 帧率上限 {graphics.fps_limit!=null?`${graphics.fps_limit}\u00a0FPS`:'未知'} · 分配内存 {graphics.memory_mib!=null?`${graphics.memory_mib}\u00a0MiB`:'未知'}</Text>}
    {rendering?.available&&<Text type="supporting">近 7 天 3D 黑屏 {rendering.blackouts_7d} 次 · 冻屏 {rendering.frozen_runs_7d} 次
      {rendering.recovery_rate!=null&&` · 已确认恢复 ${rendering.recovered_7d} 次（${Math.round(rendering.recovery_rate*100)}%）`}</Text>}
    {rendering?.warning&&<Banner status="warning" role="status" title={`近 24 小时黑屏或冻屏 ${rendering.incidents_24h} 次`}
      description={rendering.suggestion}/>}
  </VStack>;
}
