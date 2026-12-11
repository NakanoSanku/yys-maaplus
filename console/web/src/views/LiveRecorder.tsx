import { useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { NumberInput } from '@astryxdesign/core/NumberInput';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Switch } from '@astryxdesign/core/Switch';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { consoleApi, requestJson } from '../api/client';
import type { Device } from '../api/types';
import { InlineError } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { formatActionableError } from '../utils/labels';

const roles = {title:'活动标题',entry:'活动入口',entry_title:'入口页面标题',challenge:'挑战按钮',settlement:'结算标志',
  no_tickets:'次数用尽',locked:'未解锁',unlocked:'已解锁',failure:'失败标志',limit:'达到上限',fatigue:'疲劳提示',preset_entry:'阵容预设入口'};
const tapThreshold = 6;
interface Step {role:string; point:number[]; box:number[]; roi:number[]; has_after?:boolean; warning?:string}
interface Session {id:string;steps:Step[];repository_export?:boolean}
interface Pack {event_id:string;digest:string;markers:string[]}
interface FixtureExport {scene:string;path:string;frames:number}
interface Mark {x:number;y:number;role:string;captured_at:string;request_id:string;settle_ms:number}
const post = (body: unknown) => ({method:'POST',body:JSON.stringify(body)});
const numberList = (value: string) => value.split(/[,，\s]+/).filter(Boolean).map(Number);
export function LiveRecorder({device,isPhone,onEvent}:{device:Device;isPhone:boolean;onEvent:(event:Pack)=>void}) {
  const [open,setOpen]=useState(false),[session,setSession]=useState<Session>(),[stamp,setStamp]=useState(''),[busy,setBusy]=useState(false);
  const [index,setIndex]=useState(-1),[phase,setPhase]=useState('before'),[role,setRole]=useState('title'),[send,setSend]=useState(false);
  const [box,setBox]=useState(''),[roi,setRoi]=useState(''),[name,setName]=useState(''),[error,setError]=useState(''),[note,setNote]=useState('');
  const [settleMs, setSettleMs] = useState(1800);
  const [invalidSettle, setInvalidSettle] = useState(false);
  const [target, setTarget] = useState('workspace');
  const [fixture, setFixture] = useState<FixtureExport>();
  const [confirmation, setConfirmation] = useState<Mark>();
  const pointer = useRef<{ id:number; x:number; y:number } | null>(null);
  const inFlight = useRef(false);
  const base='/api/devices/'+encodeURIComponent(device.id)+'/recordings',url=base+'/'+session?.id;
  const selected=session?.steps[index], opts=Object.entries(roles).map(([value,label])=>({value,label}));
  const current=index<0, presentation=isPhone?'bottom-sheet':undefined;
  const action=async(fn:()=>Promise<void>)=>{
    if(inFlight.current)return;
    inFlight.current=true;setBusy(true);setError('');
    try{await fn();}catch(e){setError(formatActionableError(e));}finally{inFlight.current=false;setBusy(false);}
  };
  const refresh=async()=>{
    const shot=await consoleApi.captureScreenshot(device.id);
    if (!shot.captured || !shot.captured_at) throw Error('未取得录制截图，请刷新画面');
    setStamp(shot.captured_at);
  };
  const select=(value:number,list=session)=>{setIndex(value);setPhase('before');const item=list?.steps[value];
    if(item){setRole(item.role);setBox(item.box.join(', '));setRoi(item.roi.join(', '));}
    else setRole((['title','challenge','settlement'] as const)[list?.steps.length??0] || 'no_tickets');};
  const begin=()=>{setOpen(true);setNote('');setSend(false);void action(async()=>{
    const next=await requestJson<Session>(base,post({}));
    if (!next.repository_export) setTarget('workspace');
    setSession(next);select(-1,next);await refresh();
  });};
  const record=(mark:Mark,live:boolean)=>action(async()=>{
    const next=await requestJson<Session>(url+'/steps',post({...mark,send_input:live,confirm_input:live}));
    setSession(next);select(-1,next);setConfirmation(undefined);
    setNote(next.steps.at(-1)?.warning || '已记录第 '+next.steps.length+' 步');
    if(live){setStamp('');await refresh();}
  });
  const add=(x:number,y:number)=>{
    if(busy||!current||!stamp||!session||(send&&invalidSettle))return;
    const mark={x,y,role,captured_at:stamp,request_id:crypto.randomUUID(),settle_ms:send?settleMs:0};
    if(send){setError('');setConfirmation(mark);}else void record(mark,false);
  };
  const save=()=>action(async()=>{const next=await requestJson<Session>(url+'/steps/'+index,{method:'PUT',
    body:JSON.stringify({role,box:numberList(box),roi:numberList(roi)})});setSession(next);select(index,next);setNote('选框已保存');});
  const dirty=Boolean(selected&&(role!==selected.role||JSON.stringify(numberList(box))!==JSON.stringify(selected.box)||JSON.stringify(numberList(roi))!==JSON.stringify(selected.roi)));
  const exportKind=(kind:'event'|'fixture')=>action(async()=>{
    if(kind==='event'){
      const result=await requestJson<Pack>(url+'/export',post({kind,name}));
      onEvent(result);setNote('活动包草稿已生成，请在 Studio 测试匹配后审批。');
    } else {
      const result=await requestJson<FixtureExport>(url+'/export',post({kind,name,target}));
      setFixture(result);setNote('已导出 '+result.frames+' 帧至 '+result.path);
    }
  });
  const end=()=>action(async()=>{if(session)await requestJson(url,{method:'DELETE'});setOpen(false);setSession(undefined);setStamp('');setFixture(undefined);});
  const shot=current?(stamp?consoleApi.screenshotUrl(device.id,stamp):''):url+'/steps/'+index+'/'+phase;
  return <><Button label="实况录制器" variant="secondary" size="sm" onClick={begin}/>
    <Dialog isOpen={open} aria-label="实况录制器" variant={isPhone?'fullscreen':'standard'} width={isPhone?undefined:700}
      maxHeight={isPhone?undefined:'90dvh'} onOpenChange={v=>{if(!v&&!busy)setOpen(false);}}>
      <Layout height="fill" header={<DialogHeader title="实况录制器" subtitle={device.name} hasDivider/>}
        content={<LayoutContent padding={4} isScrollable label="录制与导出"><VStack gap={3}>
          {session&&<><Selector label="录制画面" value={String(index)} isDisabled={busy||dirty} presentation={presentation}
            options={[{value:'-1',label:'当前实况'},...session.steps.map((s,i)=>({value:String(i),label:`第 ${i+1} 步 · ${roles[s.role as keyof typeof roles]||s.role}`}))]} onChange={v=>select(Number(v))}/>
          {selected&&<Selector label="录制帧" value={phase} options={[{value:'before',label:'操作前'},
            ...(selected.has_after===false?[]:[{value:'after',label:'操作后'}])]} onChange={setPhase} presentation={presentation}/>}
          {shot&&<svg viewBox="0 0 1280 720" width="100%" style={{display:'block',touchAction:'manipulation'}} role="img" aria-label={current?'录制实况画面':'已录制画面'}
            onPointerDown={e=>{
              if(e.button!==0||!e.isPrimary||busy||!current)return;
              pointer.current={id:e.pointerId,x:e.clientX,y:e.clientY};
              e.currentTarget.setPointerCapture(e.pointerId);
            }}
            onPointerMove={e=>{
              const start=pointer.current;
              if(start?.id===e.pointerId&&Math.hypot(e.clientX-start.x,e.clientY-start.y)>tapThreshold)pointer.current=null;
            }}
            onPointerCancel={()=>{pointer.current=null;}}
            onLostPointerCapture={()=>{pointer.current=null;}}
            onPointerUp={e=>{
              const start=pointer.current;pointer.current=null;
              if(start?.id!==e.pointerId||Math.hypot(e.clientX-start.x,e.clientY-start.y)>tapThreshold)return;
              const rect=e.currentTarget.getBoundingClientRect();
              const x=Math.floor((e.clientX-rect.left)*1280/rect.width),y=Math.floor((e.clientY-rect.top)*720/rect.height);
              if(x>=0&&x<1280&&y>=0&&y<720)add(x,y);
            }}>
            <image href={shot} width="1280" height="720"/>{selected&&<><rect x={selected.roi[0]} y={selected.roi[1]} width={selected.roi[2]} height={selected.roi[3]} fill="none" stroke="white" strokeDasharray="7 5" strokeWidth={4}/>
            <rect x={selected.box[0]} y={selected.box[1]} width={selected.box[2]} height={selected.box[3]} fill="none" stroke="orange" strokeWidth={4}/></>}</svg>}
          <FormLayout><Selector label="标点用途" value={role} options={opts} onChange={setRole} isDisabled={busy} presentation={presentation}/>
          {current?<><Switch label="向游戏发送实际点击" value={send} onChange={setSend} isDisabled={busy}/>
            <Text type="supporting">{send?'点按画面选择位置，确认后发送到游戏。':'点按画面添加只读标点。'}</Text>
            {send&&<NumberInput label="点击后等待" value={settleMs} onChange={setSettleMs} isIntegerOnly min={0} max={5000}
              step={100} units="毫秒" isDisabled={busy} onEntryErrorChange={entryError=>setInvalidSettle(Boolean(entryError))}
              status={invalidSettle ? {type:'error',message:'请填写 0 至 5000 毫秒的整数。'} : undefined}/>}
            <Button label="刷新录制画面" size="sm" variant="secondary" isDisabled={busy} onClick={()=>void action(refresh)}/></>:
            <><TextInput label="模板框（左、上、宽、高）" value={box} onChange={setBox} isDisabled={busy}/><TextInput label="搜索范围（左、上、宽、高）" value={roi} onChange={setRoi} isDisabled={busy}/>
            <Button label="保存选框" size="sm" variant="secondary" isDisabled={busy||!dirty} onClick={()=>void save()}/></>}</FormLayout>
          {session.steps.length>0&&<><FormLayout>
            <TextInput label="草稿编号" value={name} onChange={setName} placeholder="例如 autumn_event" isDisabled={busy}/>
            {session.repository_export&&<Selector label="回归样本目录" value={target} onChange={setTarget} presentation={presentation}
              isDisabled={busy} options={[{value:'workspace',label:'工作区录制目录'},{value:'repository',label:'仓库样本草稿目录'}]}/>}
          </FormLayout>
            <HStack gap={2} wrap="wrap"><Button label="导出活动包草稿" variant="secondary" isDisabled={busy||dirty||!name} onClick={()=>void exportKind('event')}/>
              <Button label="导出回归样本" variant="secondary" isDisabled={busy||dirty||!name} onClick={()=>void exportKind('fixture')}/>
              {fixture&&<Button label="下载样本 ZIP" variant="secondary" href={url+'/exports/'+encodeURIComponent(fixture.scene)}/>}</HStack></>}</>}
          {error&&<InlineError title={error}/>} {note&&<Text role="status">{note}</Text>}
        </VStack></LayoutContent>} footer={<LayoutFooter padding={3} hasDivider><HStack gap={2} justify="end">
          <Button label="收起录制器" variant="ghost" isDisabled={busy} onClick={()=>setOpen(false)}/>
          <Button label="结束录制" variant="secondary" isDisabled={busy||!session} onClick={()=>void end()}/>
        </HStack></LayoutFooter>} />
    </Dialog>
    <ResponsiveConfirm isOpen={Boolean(confirmation)} onOpenChange={value=>{if(!value&&!busy)setConfirmation(undefined);}}
      title="确认实机点击？" description={error||`将在「${device.name}」点击画面坐标（${confirmation?.x??0}，${confirmation?.y??0}）。游戏会执行该位置对应的操作。`}
      cancelLabel="返回画面" actionLabel="确认并点击" isActionLoading={busy}
      onAction={()=>{if(confirmation)void record(confirmation,true);}}/>
  </>;
}
