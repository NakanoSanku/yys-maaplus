import { useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { CheckboxInput } from '@astryxdesign/core/CheckboxInput';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TimeInput, type ISOTimeString } from '@astryxdesign/core/TimeInput';
import { consoleApi } from '../api/client';
import type { Device, GuildWeek, ScheduleRule } from '../api/types';
import { AccountSelector } from '../components/AccountSelector';
import { InlineError } from '../components/Panel';
import { formatActionableError } from '../utils/labels';

const timings = { boss_at: '周六首领退治', feast_at: '寮宴会', raid_at: '每日寮突破', daily_at: '每日祈愿与捐献' } as const;
const days = ['一','二','三','四','五','六','日'];
export function GuildWeekDialog({ devices, selectedDeviceId, isPhone, onRefresh, onNotify }: {
  devices: Device[]; selectedDeviceId: string; isPhone: boolean; onRefresh: () => Promise<void>; onNotify: (message: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [week, setWeek] = useState<GuildWeek>({device_id:'', account_id:'', kirin_at:'19:00', boss_at:'11:00', feast_at:'20:15', raid_at:'08:00', daily_at:'09:15', feast_weekdays:[4], block_minutes:60});
  const [preview, setPreview] = useState<ScheduleRule[]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [invalidKirinTime, setInvalidKirinTime] = useState(false);
  const change = (patch: Partial<GuildWeek>) => { setWeek(s => ({...s,...patch})); setError(''); setPreview(undefined); };
  const submit = async (apply: boolean) => {
    setBusy(true); setError('');
    try {
      const result = await consoleApi.configureGuildWeek(week, apply);
      if (result.applied) { setOpen(false); onNotify(`已安装 ${result.rules.length} 条寮周历规则`); await onRefresh(); }
      else setPreview(result.rules);
    } catch (err) { setError(formatActionableError(err)); setPreview(undefined); }
    finally { setBusy(false); }
  };
  const device = devices.find((item) => item.id === week.device_id);
  return <><Button label="安装北京时间寮周历" size="sm" variant="secondary" isDisabled={!devices.length}
    onClick={() => { change({device_id:selectedDeviceId || devices[0]?.id, account_id:''}); setOpen(true); }} />
    <Dialog isOpen={open} aria-label="安装北京时间寮周历" variant={isPhone ? 'fullscreen' : 'standard'} width={isPhone ? undefined : 560}
      maxHeight={isPhone ? undefined : '86dvh'} onOpenChange={(v) => { if (!busy) setOpen(v); }}>
      <Layout height={isPhone ? 'fill' : 'auto'} header={<DialogHeader title="安装北京时间寮周历" subtitle="按北京时间运行，各项预留 60 分钟。" hasDivider />}
        content={<LayoutContent padding={4}><VStack gap={3}><FormLayout direction="vertical">
          <Selector label="执行模拟器" value={week.device_id} options={devices.map(d => ({value:d.id,label:d.name}))} isDisabled={busy}
            presentation={isPhone ? 'bottom-sheet':undefined} onChange={device_id => change({device_id, account_id:''})} />
          <AccountSelector isPhone={isPhone} accounts={device?.accounts} value={week.account_id} onChange={account_id => change({account_id})} disabled={busy}/>
          <div className="yys-form-columns">
            <TimeInput label="鬼王麒麟" hourFormat="24h" value={week.kirin_at as ISOTimeString}
              min={'06:00' as ISOTimeString} max={'22:59' as ISOTimeString}
              presentation={isPhone ? 'native' : undefined} isDisabled={busy} onChange={kirin_at => change({kirin_at:kirin_at || ''})}
              status={invalidKirinTime ? { type: 'error', message: '请选择 06:00 至 22:59 的时间。' } : undefined}
              onEntryErrorChange={entryError => {
                setInvalidKirinTime(Boolean(entryError));
                if (entryError) setPreview(undefined);
              }} />
            {Object.entries(timings).map(([key,label]) => <TimeInput key={key} label={label} hourFormat="24h" value={week[key as keyof typeof timings] as ISOTimeString}
              presentation={isPhone ? 'native' : undefined} isDisabled={busy} onChange={value => change({[key]:value || ''})} />)}
          </div>
          <Text weight="semibold">宴会执行日</Text><HStack wrap="wrap" gap={2}>{days.map((day,i) => <CheckboxInput key={day}
            label={`周${day}`} value={week.feast_weekdays.includes(i)} isDisabled={busy} onChange={checked => change({feast_weekdays: checked ? [...week.feast_weekdays,i] : week.feast_weekdays.filter(d => d !== i)})} />)}</HStack>
        </FormLayout>
        <VStack gap={1}>
          <Text type="supporting">狩猎战周一至周四 06:00–23:00 开放。</Text>
          <Text type="supporting">阴界之门周五至周日 19:00 运行。</Text>
        </VStack>
        {error && <InlineError title={error} />}
        {preview && <VStack gap={1}><Text weight="semibold">已校验 {preview.length} 条规则</Text>{preview.map(rule =>
          <Text key={rule.id}>{rule.name} · {rule.weekdays.map(d => '周'+days[d]).join('、')} {rule.time_hhmm}</Text>)}</VStack>}
        </VStack></LayoutContent>}
        footer={<LayoutFooter padding={4} hasDivider><HStack justify="end" gap={2} wrap="wrap">
          <Button label="取消" variant="ghost" isDisabled={busy} onClick={() => setOpen(false)} />
          <Button label={preview ? '确认安装周历':'检查时段冲突'} variant="primary" isLoading={busy}
            isDisabled={!device || !week.feast_weekdays.length || !week.kirin_at || invalidKirinTime}
            onClick={() => void submit(Boolean(preview))} />
        </HStack></LayoutFooter>} />
    </Dialog></>;
}
