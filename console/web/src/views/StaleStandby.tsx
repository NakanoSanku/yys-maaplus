import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { requestJson } from '../api/client';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { InlineError } from '../components/Panel';
import { formatActionableError } from '../utils/labels';
interface Stale {device_id:string;name:string;recorded_serial:string}
export function StaleStandby() {
  const [items,setItems]=useState<Stale[]>(),[selected,setSelected]=useState<Stale>(),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const url='/api/emulators/power/standby';
  const read=async()=>setItems((await requestJson<{items:Stale[]}>(url)).items);
  const work=async(fn:()=>Promise<void>)=>{setBusy(true);setError('');try{await fn();}catch(e){setError(formatActionableError(e));}finally{setBusy(false);setSelected(undefined);}};
  return <VStack gap={1}><Button label="检查过期待机记录" size="sm" variant="secondary" isDisabled={busy} onClick={()=>void work(read)}/>
    {items?.length===0&&<Text>没有过期记录。</Text>}{items?.map(i=><HStack key={i.device_id} gap={2} wrap="wrap"><Text>{i.name} · {i.recorded_serial}</Text>
      <Button label={'清除 '+i.name+' 的待机记录'} size="sm" variant="ghost" onClick={()=>setSelected(i)}/></HStack>)}
    {error&&<InlineError title={error}/>}
    <ResponsiveConfirm isOpen={Boolean(selected)} onOpenChange={o=>{if(!o&&!busy)setSelected(undefined);}} title="清除过期的待机记录？"
      description={selected?.recorded_serial || ''} cancelLabel="返回" actionLabel="确认清除" actionVariant="destructive" isActionLoading={busy}
      onAction={()=>{if(selected)void work(async()=>{await requestJson(url+'/'+encodeURIComponent(selected.device_id)+'?confirm=true',{method:'DELETE'});await read();});}}/></VStack>;
}
