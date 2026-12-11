import { lazy, Suspense, useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { consoleApi, requestJson } from '../api/client';
import type { Device, EmulatorInstance } from '../api/types';
import { InlineError } from '../components/Panel';
import { formatActionableError } from '../utils/labels';
import { encodeQrMatrix, renderQrPathD } from '../utils/qrSvg';

const Studio = lazy(() => import('./StudioView').then(module => ({default: module.StudioView})));
const steps = ['连接模拟器','检查显示与连接','选择玩家画像','标定庭院','连通体检'];
const names: Record<string,string>={starter:'新手开荒',hoarder:'屯屯鼠',duelist:'斗技冲分',guild:'寮肝帝'};
const request=(body:unknown)=>({method:'POST',body:JSON.stringify(body)});
interface Preview {revision:string;plan?:{name:string};schedule?:{time_hhmm:string};changes?:Record<string, unknown>}
interface Diagnostic {ipc_latency_ms:number|null;display:{healthy:boolean;detail:string}}
const receipt='yys-onboarding-dismissed';
function dismissed(){try{return localStorage.getItem(receipt)==='1';}catch{return false;}}
export function OnboardingWizard({devices,selectedDevice,isPhone,onConnected,onTrial}:{devices:Device[];selectedDevice?:Device|null;isPhone:boolean;
  onConnected:(id:string)=>Promise<void>;onTrial:(id:string)=>Promise<boolean>}) {
  const [open,setOpen]=useState(false),[step,setStep]=useState(0),[id,setId]=useState(''),[instances,setInstances]=useState<EmulatorInstance[]>();
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[diag,setDiag]=useState<Diagnostic>();
  const [profile,setProfile]=useState('starter'),[profiles,setProfiles]=useState<{id:string;name:string}[]>([]),[preview,setPreview]=useState<Preview>();
  const [manual,setManual]=useState(false),[allow,setAllow]=useState(false),[smoke,setSmoke]=useState<boolean>(),[qr,setQr]=useState<boolean[][]>();
  const device=devices.find(d=>d.id===id) || selectedDevice || devices[0];
  const base='/api/devices/'+encodeURIComponent(device?.id || '');
  const start=()=>{setOpen(true);setStep(0);setError('');setNotice('');setSmoke(undefined);setAllow(false);setManual(false);setPreview(undefined);setQr(undefined);setDiag(undefined);};
  useEffect(()=>{
    let active=true;
    void consoleApi.getUiConfig().then(config=>{if(active&&config.guide_enabled&&!devices.length&&!dismissed())start();}).catch(()=>{});
    const reopen=()=>start(), updated=(event:Event)=>{const next=(event as CustomEvent).detail;
      if(next?.guide_enabled&&!dismissed())start();};
    window.addEventListener('yys-open-guide',reopen);window.addEventListener('yys-ui-config',updated);
    return ()=>{active=false;window.removeEventListener('yys-open-guide',reopen);window.removeEventListener('yys-ui-config',updated);};
  },[devices.length]);
  useEffect(()=>{
    if(!open)return;
    let active=true;
    if(step===0)void consoleApi.listEmulators().then(value=>{if(active)setInstances(value.instances);}).catch(e=>{if(active)setError(formatActionableError(e));});
    if(step===2)void requestJson<{profiles:{id:string;name:string}[]}>('/api/config/profiles').then(value=>{if(active)setProfiles(value.profiles);}).catch(e=>{if(active)setError(formatActionableError(e));});
    return()=>{active=false;};
  },[open,step]);
  const close=()=>{try{localStorage.setItem(receipt,'1');}catch{}setOpen(false);};
  const work=async(fn:()=>Promise<void>)=>{setBusy(true);setError('');setNotice('');try{await fn();}catch(e){setError(formatActionableError(e));}finally{setBusy(false);}};
  const next=(i:number)=>{setStep(i);setError('');setNotice('');};
  const connect=async(instance:EmulatorInstance)=>{
    if(!instance.running)await consoleApi.launchEmulator(instance.vendor,instance.index);
    const inventory=(await consoleApi.listEmulators()).instances;setInstances(inventory);
    const found=inventory.find(i=>i.index===instance.index&&i.vendor===instance.vendor);
    if(!found?.address||!found.running)throw Error('模拟器正在启动，请稍候重新扫描');
    const existing=devices.find(d=>d.serial===found.address);
    const connected=existing || await consoleApi.addDevice({name:found.name,serial:found.address,enabled:true,safe_mode:true});
    setId(connected.id);await onConnected(connected.id);setNotice('已接入 '+connected.name);
  };
  const inspect=async()=>setDiag(await requestJson<Diagnostic>(base+'/diagnostics'));
  const useProfile=async()=>{
    const result=await requestJson<Preview>('/api/config/profiles',request({device_id:device?.id,profile,dry_run:!preview,confirmed:Boolean(preview),revision:preview?.revision}));
    if(preview){setPreview(undefined);setNotice('已套用玩家画像，推荐定时保持关闭');}
    else setPreview(result);
  };
  if(!open)return null;
  return <Dialog isOpen aria-label="新手引导" width={isPhone?undefined:570} maxHeight={isPhone?undefined:'88dvh'}
    variant={isPhone?'fullscreen':'standard'} onOpenChange={v=>{if(!v&&!busy)close();}}>
    <Layout height={isPhone?'fill':'auto'} header={<DialogHeader title={steps[step]} subtitle={`新手引导 · ${step+1} / ${steps.length}`} hasDivider/>}
      content={<LayoutContent padding={4}><VStack gap={3}>
      {step===0&&<>
        {devices.length>0&&<Selector label="引导设备" value={device?.id} options={devices.map(d=>({value:d.id,label:d.name}))}
          presentation={isPhone?'bottom-sheet':undefined} isDisabled={busy} onChange={v=>{setId(v);setDiag(undefined);setPreview(undefined);setSmoke(undefined);}}/>}
        {instances?.map(instance=><HStack key={instance.vendor+instance.index} gap={2} align="center" justify="between" wrap="wrap">
          <VStack gap={0}><Text weight="semibold">{instance.name}</Text><Text type="supporting">{instance.vendor==='mumu'?'MuMu':'雷电'} · {instance.running?'运行中':'已停止'}</Text></VStack>
          <Button label={instance.running?'接入 '+instance.name:'启动并接入 '+instance.name} variant="secondary" size="sm" isDisabled={busy} onClick={()=>void work(()=>connect(instance))}/>
        </HStack>)}
        {instances?.length===0&&<Text>尚未检测到本机实例。请确认已安装 MuMu 或雷电模拟器。</Text>}
        <Button label="重新扫描本机实例" variant="secondary" size="sm" isDisabled={busy} onClick={()=>void work(async()=>setInstances((await consoleApi.listEmulators()).instances))}/>
      </>}
      {step===1&&<><Text>检查 {device?.name} 的 ADB 响应及游戏画面尺寸。</Text>
        <Button label="检查设备连接" variant="secondary" isDisabled={busy} onClick={()=>void work(inspect)}/>
        {diag&&<><Text>{diag.display.detail} · {diag.ipc_latency_ms==null?'ADB 未连接':`ADB ${diag.ipc_latency_ms} ms`}</Text>
          {!diag.display.healthy&&<Button label="授权修复为 1280 × 720、240 dpi" variant="secondary" isDisabled={busy}
            onClick={()=>void work(async()=>{await requestJson(base+'/repair-display',request({confirm:true}));await inspect();})}/>}
          {diag.ipc_latency_ms==null&&<Button label="授权修复 ADB 连接" variant="secondary" isDisabled={busy}
            onClick={()=>void work(async()=>{await requestJson(base+'/repair-adb',request({confirm:true}));await inspect();})}/>}</>}
      </>}
      {step===2&&<><Text>画像提供玩法默认值、任务方案和待启用的定时计划。</Text>
        <div className="yys-form-columns">{(profiles.length?profiles:Object.entries(names).map(([id,name])=>({id,name}))).map(p=><Button key={p.id}
          label={p.name} variant={p.id===profile?'primary':'secondary'} isDisabled={busy} onClick={()=>{setProfile(p.id);setPreview(undefined);}}/>)}</div>
        <Text type="supporting">画像默认关闭自动登录、断线重启、双倍宝箱及自动召唤。</Text>
        {preview&&<Text>{preview.plan?.name} · 每日 {preview.schedule?.time_hhmm}</Text>}
        <Button label={preview?'确认套用画像':'预览画像设置'} variant="secondary" isDisabled={busy} onClick={()=>void work(useProfile)}/>
      </>}
      {step===3&&<><Text>请让游戏停在庭院主画面，标定探索、町中和阴阳寮入口。</Text>
        <Button label="自动标定当前庭院" variant="secondary" isDisabled={busy} onClick={()=>void work(async()=>{
          const result=await consoleApi.calibrateCourtyard(device!.id);setNotice('已标定 '+result.labels.join('、'));})}/>
        <Button label={manual?'收起手动标定':'手动框选微调'} size="sm" variant="ghost" onClick={()=>setManual(!manual)}/>
        {manual&&device&&<Suspense fallback={<Text>正在加载标定工具…</Text>}><Studio device={device} isPhone={isPhone}/></Suspense>}
      </>}
      {step===4&&<><CheckboxInput label={'允许对 '+device?.name+' 执行本次只读体检'} value={allow} onChange={setAllow} isDisabled={busy}/>
        <Button label="运行连通体检" variant="secondary" isDisabled={!allow||busy} onClick={()=>void work(async()=>{
          const res=await requestJson<{passed:boolean;error:string;status:string}>(base+'/guided-smoke',request({serial:device?.serial,confirm:true}));
          setSmoke(res.passed);if(!res.passed)throw Error(res.error||'体检未通过，请检查当前庭院和设备连接');setNotice('连通体检通过');})}/>
        {smoke===true&&<Button label={device?.safe_mode?'试运行首次邮件领奖':'运行首次邮件领奖'} size="sm" variant="secondary" isDisabled={busy} onClick={()=>void work(async()=>{
          if(await onTrial(device!.id))setNotice('首次任务已加入设备队列');})}/>}
        <Button label="显示手机配对二维码" variant="secondary" size="sm" isDisabled={busy} onClick={()=>void work(async()=>{
          const info=await consoleApi.getLanInfo();if(!info.lan||!info.urls.length)throw Error('请先启用控制台局域网监听');const matrix=encodeQrMatrix(info.urls[0]);if(!matrix)throw Error('无法生成配对二维码');setQr(matrix);})}/>
        {qr&&<svg aria-label="引导手机配对二维码" role="img" width={144} height={144} viewBox={`0 0 ${qr.length+8} ${qr.length+8}`}>
          <rect width="100%" height="100%" fill="white"/><path d={renderQrPathD(qr,4)} fill="black"/></svg>}
      </>}
      {error&&<InlineError title={error}/>} {notice&&<Text role="status">{notice}</Text>}
      </VStack></LayoutContent>} footer={<LayoutFooter padding={4} hasDivider><HStack gap={2} justify="end" wrap="wrap">
        <Button label="跳过引导" size="sm" variant="ghost" isDisabled={busy} onClick={close}/>
        {step>0&&<Button label="上一步" variant="secondary" isDisabled={busy} onClick={()=>next(step-1)}/>}
        <Button label={step===4?'完成引导':'下一步'} variant="primary" isDisabled={busy||(!device&&step===0)} onClick={()=>step===4?close():next(step+1)}/>
      </HStack></LayoutFooter>}/>
  </Dialog>;
}
