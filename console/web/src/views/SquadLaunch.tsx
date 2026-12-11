import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { requestJson } from '../api/client';
import type { Device } from '../api/types';
import { AccountSelector } from '../components/AccountSelector';
import { InlineError } from '../components/Panel';
import { formatActionableError } from '../utils/labels';

const EMPTY = { device_id: '', account_id: '' };
const ROLES = ['司机', '第一名队员', '第二名队员'];

export function SquadLaunch({ devices, isPhone, onLaunched }: {
  devices: Device[]; isPhone: boolean; onLaunched: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [task, setTask] = useState('team');
  const [count, setCount] = useState('2');
  const [times, setTimes] = useState('1');
  const [rows, setRows] = useState(() => [EMPTY, EMPTY, EMPTY]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const eligible = devices.filter((device) => device.enabled && !device.safe_mode && Object.keys(device.accounts ?? {}).length);
  const selected = rows.slice(0, task === 'qiling' ? 2 : Number(count));
  const ready = selected.every((member) => eligible.find((device) => device.id === member.device_id)?.accounts?.[member.account_id])
    && new Set(selected.map((member) => member.device_id)).size === selected.length
    && /^[1-9]\d*$/.test(times) && Number.isSafeInteger(Number(times));
  const setMember = (index: number, member: typeof EMPTY) => {
    setRows((previous) => previous.map((row, i) => i === index ? member : row));
    setError('');
  };
  const close = (next: boolean) => { if (!busy) setOpen(next); };
  const launch = async () => {
    if (!ready || busy) return;
    setBusy(true); setError('');
    try {
      await requestJson('/api/squads/launch', { method: 'POST', body: JSON.stringify({ task, times: Number(times), members: selected }) });
      setOpen(false);
      setRows([EMPTY, EMPTY, EMPTY]);
      onLaunched();
    } catch (err) { setError(formatActionableError(err, '无法发起协作组队')); }
    finally { setBusy(false); }
  };
  return <>
    <Button label="协作组队" size="sm" variant="secondary" onClick={() => setOpen(true)} />
    <Dialog isOpen={open} onOpenChange={close} width={540} maxHeight="84dvh" padding={0} purpose={busy ? 'required' : 'form'}>
      <Layout header={<LayoutHeader padding={3} hasDivider><DialogHeader title="协作组队" onOpenChange={close} /></LayoutHeader>}
        content={<LayoutContent padding={3}><VStack gap={3}>
          <Text type="supporting">各设备须已登记账号，并配置相同关卡与可信好友名单。</Text>
          {eligible.length < 2 && <InlineError title="至少需要两台启用且已登记账号的设备" />}
          <FormLayout>
            <Selector label="组队任务" value={task} onChange={setTask} isDisabled={busy} options={[
              { value: 'team', label: '组队副本' }, { value: 'qiling', label: '契灵' },
            ]} presentation={isPhone ? 'bottom-sheet' : undefined} />
            {task === 'team' && <Selector label="队伍人数" value={count} onChange={setCount} isDisabled={busy} options={[
              { value: '2', label: '两人队' }, { value: '3', label: '三人队' },
            ]} presentation={isPhone ? 'bottom-sheet' : undefined} />}
            <TextInput label="挑战次数" width={120} inputMode="numeric" value={times} onChange={setTimes} isDisabled={busy} />
          </FormLayout>
          {selected.map((member, i) => <FormLayout key={ROLES[i]}>
            <Selector label={`${ROLES[i]}设备`} value={member.device_id} placeholder="选择设备" isDisabled={busy}
              options={eligible.filter((device) => !selected.some((other, j) => i !== j && other.device_id === device.id))
                .map((device) => ({ value: device.id, label: device.name }))}
              onChange={(device_id) => setMember(i, { device_id, account_id: '' })}
              presentation={isPhone ? 'bottom-sheet' : undefined} />
            <AccountSelector label={`${ROLES[i]}账号`} inherited="选择账号" accounts={eligible.find((device) => device.id === member.device_id)?.accounts}
              value={member.account_id} onChange={(account_id) => setMember(i, { ...member, account_id })} isPhone={isPhone} disabled={busy} />
          </FormLayout>)}
          {error && <InlineError title={error} />}
        </VStack></LayoutContent>}
        footer={<LayoutFooter padding={3} hasDivider><HStack gap={2} justify="end">
          <Button label="取消" variant="ghost" isDisabled={busy} onClick={() => close(false)} />
          <Button label="发起协作组队" variant="primary" isLoading={busy} isDisabled={!ready} onClick={() => void launch()} />
        </HStack></LayoutFooter>} />
    </Dialog>
  </>;
}
