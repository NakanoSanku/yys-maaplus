import { LiveRecorder } from './LiveRecorder';
import { CaptureTourReview } from './CaptureTourReview';
import { useEffect, useRef, useState, type PointerEvent } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Slider } from '@astryxdesign/core/Slider';
import { Section } from '@astryxdesign/core/Section';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { consoleApi, requestJson } from '../api/client';
import type { Device } from '../api/types';
import { InlineError, PanelHeader } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { formatActionableError } from '../utils/labels';

type Box = [number, number, number, number];
type Match = { name: string; hit: boolean; score: number; box?: Box };
type EventPack = { event_id: string; digest: string; approved?: boolean; markers: string[] };
type Mark = { box: Box; threshold: number; text: string; png: string };
const labels = ['探索','町中','阴阳寮','庭院','百鬼夜行','斗技','町中武馆','结界卡','式神育成'];
const roles = { title:'活动标题', challenge:'挑战按钮', settlement:'结算标志', entry:'活动入口', entry_title:'入口标题' };
const defaultBox: Box = [448, 246, 234, 120];
const options = (values: string[]) => values.map((value) => ({value,label:value}));
const json = (method: string, body?: unknown) => ({method, ...(body === undefined ? {} : {body: JSON.stringify(body)})});
const bounded = (value: number, max: number) => Math.round(Math.min(max, Math.max(0,value)));

export function StudioView({device, isPhone}: {device: Device | null; isPhone: boolean}) {
  const [mode, setMode] = useState('skin'), [account, setAccount] = useState(''), [label, setLabel] = useState('探索');
  const [role, setRole] = useState<keyof typeof roles>('title'), [method,setMethod] = useState('crop'), [text,setText] = useState('');
  const [eventId,setEventId] = useState(''), [marks,setMarks] = useState<Record<string,Mark>>({});
  const [packs,setPacks] = useState<EventPack[]>([]), [pack,setPack] = useState<EventPack>();
  const [remove,setRemove] = useState(false), [error,setError] = useState(''), [notice,setNotice] = useState('');
  const [shot,setShot] = useState<{deviceId:string; stamp:string}>(), [box,setBox] = useState<Box>(defaultBox), [threshold,setThreshold] = useState(.9);
  const [matches,setMatches] = useState<Match[]>([]), [busy,setBusy] = useState(false);
  const [stored,setStored] = useState<Record<string,{ box:Box; threshold:number }>>({});
  const [revision,setRevision] = useState(0);
  const area=useRef<SVGSVGElement>(null), source=useRef<HTMLImageElement>(null), preview=useRef<HTMLCanvasElement>(null);
  const [readyStamp,setReadyStamp] = useState('');
  const drag=useRef<{x:number;y:number;box:Box;kind:'new'|'move'|'size'} | null>(null);
  const id=device?.id || '', url='/api/devices/'+encodeURIComponent(id)+'/skin-profile';
  const accounts = device?.accounts ?? {};
  const currentAccount = device?.worker.current_item?.account_id || device?.current_account_id || '';
  const selectedAccount = accounts[account] ? account : accounts[currentAccount] ? currentAccount : Object.keys(accounts)[0] || '';
  const query='?account_id='+encodeURIComponent(selectedAccount);
  const stamp = shot?.deviceId === id ? shot.stamp : '';
  const imageReady = Boolean(stamp && readyStamp === stamp);
  const presentation = isPhone ? 'bottom-sheet' : undefined;
  const refresh = async () => {
    if (!id) return;
    const captured = await consoleApi.captureScreenshot(id, true);
    if (!captured.captured || !captured.captured_at) throw Error('未取得设备画面，请稍候刷新');
    if (captured.captured_at !== stamp) setReadyStamp('');
    setShot({deviceId:id, stamp:captured.captured_at});
  };
  const action = async (work:()=>Promise<void>) => { setBusy(true); setError(''); setNotice(''); try { await work(); } catch(e){ setError(formatActionableError(e)); } finally { setBusy(false); } };
  useEffect(() => {
    if (!id) return;
    const ctl = new AbortController(); setStored({});
    void requestJson<{labels:typeof stored}>(url+query,{signal:ctl.signal}).then((reply)=>{ if(!ctl.signal.aborted) setStored(reply.labels); }).catch((e)=>{ if(!ctl.signal.aborted) setError(formatActionableError(e)); });
    void requestJson<{items:EventPack[]}>('/api/plugins/events',{signal:ctl.signal}).then((reply)=>{if(!ctl.signal.aborted)setPacks(reply.items);}).catch((e)=>{if(!ctl.signal.aborted)setError(formatActionableError(e));});
    return ()=>ctl.abort();
  },[id,url,query,revision]);
  useEffect(()=>{const marker=mode==='skin'?stored[label]:marks[role]; setBox(marker?.box || defaultBox); setThreshold(marker?.threshold ?? .9); setMatches([]);},[stored,marks,label,role,mode]);
  useEffect(()=>{ if (!imageReady || !source.current || !preview.current) return; const [x,y,w,h]=box, canvas=preview.current;
    const size=Math.min(1,280/w,112/h);canvas.width=Math.max(1,Math.round(w*size));canvas.height=Math.max(1,Math.round(h*size));
    const img=source.current; canvas.getContext('2d')?.drawImage(img,x*img.naturalWidth/1280,y*img.naturalHeight/720,w*img.naturalWidth/1280,h*img.naturalHeight/720,0,0,canvas.width,canvas.height);
  },[box,imageReady,stamp]);
  const point=(event:PointerEvent<SVGSVGElement>)=>{const r=event.currentTarget.getBoundingClientRect();return [bounded((event.clientX-r.left)*1280/r.width,1279),bounded((event.clientY-r.top)*720/r.height,719)];};
  const move=(event:PointerEvent<SVGSVGElement>)=>{const start=drag.current;if(!start)return;const [x,y]=point(event),[left,top,w,h]=start.box;
    if(start.kind==='move')setBox([bounded(left+x-start.x,1280-w),bounded(top+y-start.y,720-h),w,h]);
    else if(start.kind==='size')setBox([left,top,Math.max(1,x-left+1),Math.max(1,y-top+1)]);
    else setBox([Math.min(x,start.x),Math.min(y,start.y),Math.abs(start.x-x)+1,Math.abs(start.y-y)+1]);};
  const captureMark=()=>{if(!source.current || !imageReady)throw Error('请先刷新画面');const canvas=document.createElement('canvas'),[x,y,w,h]=box;
    canvas.width=w;canvas.height=h;const img=source.current;canvas.getContext('2d')!.drawImage(img,x*img.naturalWidth/1280,y*img.naturalHeight/720,w*img.naturalWidth/1280,h*img.naturalHeight/720,0,0,w,h);
    if(method==='text'&&!text.trim())throw Error('请输入识别文字');
    setMarks({...marks,[role]:{box,threshold,png:method==='crop'?canvas.toDataURL('image/png').split(',')[1]:'',text:method==='text'?text.trim():''}});
    setNotice('已记录'+roles[role]);};
  const install=async()=>{if(!['title','challenge','settlement'].every((key)=>marks[key]))throw Error('请标定活动标题、挑战按钮和结算标志');
    const images:Record<string,string>={}, lines=['schema_version = 1'];
    for(const [name,m] of Object.entries(marks)){lines.push('[markers.'+name+']','roi = '+JSON.stringify(m.box),'threshold = '+m.threshold);
      if(m.text)lines.push('text = '+JSON.stringify(m.text));else{images[name+'.png']=m.png;lines.push('template = "'+name+'.png"');}}
    const next=await requestJson<EventPack>('/api/plugins/events/'+encodeURIComponent(eventId),json('PUT',{toml:lines.join('\n'),images}));
    setPack(next);setRevision((n)=>n+1);setNotice('活动包已创建，请核对摘要并在当前画面测试');};
  const packUrl='/api/plugins/events/'+encodeURIComponent(pack?.event_id || '');
  const test=async()=>{const res=await requestJson<{items:Match[]}>(mode==='skin'?url+'/test-frame'+query+'&label='+encodeURIComponent(label):packUrl+'/test-frame?device_id='+encodeURIComponent(id),json('POST'));
    setMatches(res.items);setNotice('已完成当前画面匹配');};
  if (!id) return <Card><Text>添加模拟器后可标定截图。</Text></Card>;
  return <Card padding={0}><Section padding={4} variant="transparent"><VStack gap={3}><PanelHeader title="识别标定与活动包" actions={<LiveRecorder key={id} device={device!} isPhone={isPhone} onEvent={(value) => {setMode('event');setPack(value);setRevision(n=>n+1);}}/>}/>
    <FormLayout><Selector label="标定用途" value={mode} options={[{value:'skin',label:'皮肤入口'},{value:'event',label:'月度活动包'},{value:'tour',label:'巡游与录制验收'}]} onChange={setMode} presentation={presentation} isDisabled={busy}/>
      {mode === 'skin' && Object.keys(accounts).length > 0 && <Selector label="标定账号" value={selectedAccount}
        options={Object.entries(accounts).map(([value, profile])=>({value,label:profile.name}))} onChange={setAccount} presentation={presentation} isDisabled={busy}/>}</FormLayout>
    {mode === 'tour' ? <CaptureTourReview deviceId={id} isPhone={isPhone}/> : <>
    <HStack gap={2} wrap="wrap" align="center"><Button label="刷新标定画面" variant="secondary" isDisabled={busy} onClick={()=>void action(refresh)}/>
      {mode==='skin' && <Button label="自动校准入口" variant="secondary" isDisabled={busy} onClick={()=>void action(async()=>{await requestJson('/api/devices/'+encodeURIComponent(id)+'/calibrate-courtyard'+query,json('POST'));setRevision(n=>n+1);setNotice('自动校准已完成');})}/>}</HStack>
    {stamp && <><div className="yys-roi-stage"><img key={stamp} ref={source} src={consoleApi.screenshotUrl(id,stamp)} alt="标定用设备画面" onLoad={()=>setReadyStamp(stamp)} onError={()=>{setReadyStamp('');setError('设备画面加载失败');}}/>
      <svg ref={area} viewBox="0 0 1280 720" aria-label="拖动框选识别区域" onPointerDown={event=>{if(event.button!==0)return;const [x,y]=point(event);event.currentTarget.setPointerCapture(event.pointerId);
        const part=(event.target as Element).getAttribute('data-part');drag.current={x,y,box,kind:part==='move'?'move':part==='size'?'size':'new'};setMatches([]);}} onPointerMove={move} onPointerUp={e=>{move(e);drag.current=null;}} onPointerCancel={()=>drag.current=null}>
        <rect data-part="move" x={box[0]} y={box[1]} width={box[2]} height={box[3]} fill="#58baff" fillOpacity=".16" stroke="#64cdff" strokeWidth="4" strokeDasharray="10 4"/>
        <rect data-part="size" x={box[0]+box[2]-11} y={box[1]+box[3]-11} width="22" height="22" fill="#64cdff"/>
        {matches.filter(m=>m.hit&&m.box).map(m=><rect key={m.name} x={m.box![0]} y={m.box![1]} width={m.box![2]} height={m.box![3]} fill="none" stroke="#7cff98" strokeWidth="4"/>)}
      </svg></div><HStack gap={3} wrap="wrap" align="center"><canvas ref={preview} aria-label="选区裁剪预览"/><Text type="supporting">选区 {box.join('，')}</Text></HStack></>}
    <Slider label="识别阈值" min={0.7} max={1} step={0.01} value={threshold} onChange={setThreshold} formatValue={v=>v.toFixed(2)}/>
    {mode==='skin'?<><Selector label="标定入口" value={label} options={options(labels)} onChange={setLabel} presentation={presentation} isDisabled={busy}/>
      <HStack gap={2} wrap="wrap"><Button label="保存入口标定" variant="primary" isDisabled={!imageReady||busy} onClick={()=>void action(async()=>{await requestJson(url+query,json('PUT',{label,box,threshold,captured_at:stamp}));setRevision(n=>n+1);setNotice('入口标定已保存');})}/>
        <Button label="在当前画面测试匹配" variant="secondary" isDisabled={!stored[label]||busy} onClick={()=>void action(test)}/>
        {stored[label]&&<Button label="删除入口标定" variant="ghost" onClick={()=>setRemove(true)}/>}</HStack></>:
      <><FormLayout><TextInput label="新活动编号" value={eventId} onChange={setEventId} placeholder="例如 spring_event"/>
        <Selector label="标记" value={role} options={Object.entries(roles).map(([value,label])=>({value,label:label+(marks[value]?' · 已记录':'')}))} onChange={value=>setRole(value as keyof typeof roles)} presentation={presentation}/>
        <Selector label="识别方式" value={method} options={[{value:'crop',label:'截图模板'},{value:'text',label:'文字识别'}]} onChange={setMethod} presentation={presentation}/>
        {method==='text'&&<TextInput label="识别文字" value={text} onChange={setText}/>}</FormLayout>
        <HStack gap={2} wrap="wrap"><Button label="记录当前标记" variant="secondary" isDisabled={!imageReady||busy} onClick={()=>void action(async()=>captureMark())}/>
        <Button label="打包并预览摘要" variant="primary" isDisabled={!eventId.trim()||busy} onClick={()=>void action(install)}/></HStack>
        <Selector label="已安装活动包" value={pack?.event_id||''} placeholder="选择活动包" options={packs.map(p=>({value:p.event_id,label:p.event_id+(p.approved?' · 已审批':' · 待审批')}))} onChange={v=>setPack(packs.find(p=>p.event_id===v))} presentation={presentation}/>
        {pack&&<><Text type="supporting">SHA-256</Text><code className="yys-studio-digest">{pack.digest}</code><HStack gap={2} wrap="wrap">
          <Button label="在当前画面测试匹配" variant="secondary" isDisabled={!imageReady||busy} onClick={()=>void action(test)}/>
          <Button label={pack.approved?'已审批':'审批此摘要'} variant="secondary" isDisabled={pack.approved||busy} onClick={()=>void action(async()=>{await requestJson(packUrl+'/approve',json('POST',{digest:pack.digest}));setPack({...pack,approved:true});setRevision(n=>n+1);setNotice('本机已审批此摘要');})}/>
          <Button label="删除活动包" variant="ghost" onClick={()=>setRemove(true)}/></HStack></>}</>}
    </>}
    {error&&<InlineError title={error}/>} {notice&&<Text role="status">{notice}</Text>}
    {matches.map(m=><Text key={m.name}>{m.name} · {m.hit?'命中':'未命中'} · {m.score.toFixed(3)}</Text>)}
    <ResponsiveConfirm isOpen={remove} onOpenChange={value=>{if(!busy)setRemove(value);}} title={mode==='skin'?'删除此入口标定？':'删除此活动包？'} description={mode==='skin'?label:pack?.event_id || ''} actionLabel="删除" actionVariant="destructive" cancelLabel="取消" isActionLoading={busy}
      onAction={()=>void action(async()=>{if(mode==='skin')await requestJson(url+query+'&label='+encodeURIComponent(label),json('DELETE'));else if(pack){await requestJson(packUrl+'?digest='+encodeURIComponent(pack.digest),json('DELETE'));setPack(undefined);}setRemove(false);setRevision(n=>n+1);})}/>
  </VStack></Section></Card>;
}
