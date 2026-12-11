import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { VStack } from '@astryxdesign/core/Stack';
import { InlineError } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { formatActionableError } from '../utils/labels';
export function VaultRecovery({label,reset}:{label:string;reset:()=>Promise<void>}) {
  const [open,setOpen]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
  return <VStack gap={2}><InlineError title="原机密钥无法解密" description={error||'请重置凭据，再重新输入并保存。'}/>
    <Button label={'重置'+label} variant="secondary" size="sm" onClick={()=>setOpen(true)}/>
    <ResponsiveConfirm isOpen={open} onOpenChange={v=>{if(!busy)setOpen(v);}} title={'重置'+label+'？'}
      description="原来加密的设置将由空白设置替代。" cancelLabel="返回" actionLabel="确认重置" actionVariant="destructive" isActionLoading={busy}
      onAction={()=>{setBusy(true);setError('');void reset().catch(e=>setError(formatActionableError(e))).finally(()=>{setBusy(false);setOpen(false);});}}/></VStack>;
}
