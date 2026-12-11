import { useEffect, useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Collapsible } from '@astryxdesign/core/Collapsible';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { requestJson } from '../api/client';
import type { Device } from '../api/types';
import { InlineError, LoadingState, PanelHeader } from '../components/Panel';
import { formatActionableError } from '../utils/labels';

type NumberOrMissing = number | null;
type Dungeon = {
  id: string; name: string; mean_seconds: NumberOrMissing; rounds_per_hour: NumberOrMissing;
  win_rate: NumberOrMissing; rounds: number;
  curve: { date: string; win_rate: NumberOrMissing }[];
  resources: { name: string; net: number; per_100_stamina: NumberOrMissing; per_minute: NumberOrMissing }[];
  drops?: {six_star_souls?:number; souls?:number; soul_observed_rounds?:number; six_star_rate:number|null;
    scroll_fragments?:number; scroll_observed_rounds?:number} | null;
};
type RoiReport = { dungeons: Dungeon[]; last_stamina?: { value: number; at: string } };
type Projection = {
  can_finish: boolean | null; rounds: number; seconds_required: NumberOrMissing; seconds_remaining: number;
  stamina_required: number; tickets_required: number; seconds_per_round: NumberOrMissing; from_history: boolean;
  constraints: ('stamina' | 'tickets' | 'time')[];
};

const numeric = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 });
const percent = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 });
const format = (value: NumberOrMissing) => value === null ? '待采样' : numeric.format(value);
const winRate = (value: NumberOrMissing) => value === null ? '待采样' : percent.format(value);
const limitLabels = { stamina: '体力不足', tickets: '门票不足', time: '剩余时间不足' };
const fields = {
  goal: '目标进度', progress: '当前进度', points_per_round: '每场进度', stamina: '可用体力',
  stamina_per_round: '每场体力', tickets: '可用门票', tickets_per_round: '每场门票',
};
const initial = {
  goal: '', progress: '0', points_per_round: '', stamina: '', stamina_per_round: '0', tickets: '0',
  tickets_per_round: '0',
};

function DungeonStats({ row }: { row: Dungeon }) {
  const recent = row.curve.filter((point) => point.win_rate != null).slice(-7);
  return <Card padding={3}><VStack gap={2}>
    <PanelHeader title={row.name} level={3} meta={<Text type="supporting">{row.rounds} 场</Text>} />
    <HStack gap={2} wrap="wrap">
      <Text>单场 {format(row.mean_seconds)}{row.mean_seconds !== null ? ' 秒' : ''}</Text>
      <Text type="supporting">每小时 {format(row.rounds_per_hour)}{row.rounds_per_hour !== null ? ' 场' : ''}</Text>
      <Text type="supporting">胜率 {winRate(row.win_rate)}</Text>
    </HStack>
    {!!recent.length && <Collapsible trigger="近期胜率" defaultIsOpen={false}>
      <ul className="yys-roi-rates" aria-label={row.name + '近期胜率'}>
        {recent.map((point) => <li key={point.date}>
          <Text size="sm">{point.date.slice(5)}</Text>
          <progress max={1} value={point.win_rate ?? 0} aria-label={point.date + ' 胜率'} />
          <Text size="sm">{winRate(point.win_rate)}</Text>
        </li>)}
      </ul>
    </Collapsible>}
    {row.resources.length ? row.resources.map((resource) => <Text key={resource.name} type="supporting" display="block">
      {resource.name}净变化 {resource.net > 0 ? '+' : ''}{numeric.format(resource.net)}
      {resource.name !== '体力' && ' · 每百体力 ' + format(resource.per_100_stamina)}
      {' · 每分钟 ' + format(resource.per_minute)}
    </Text>) : <Text type="supporting">暂缺该副本的成对钱包观测。</Text>}
    {!!row.drops?.soul_observed_rounds && <Text type="supporting" display="block">
      六星御魂 {row.drops.six_star_souls} / {row.drops.souls} 件 · {winRate(row.drops.six_star_rate)} · 已观测 {row.drops.soul_observed_rounds} 场
    </Text>}
    {!!row.drops?.scroll_observed_rounds && <Text type="supporting" display="block">
      绘卷碎片 {row.drops.scroll_fragments} 个 · 已观测 {row.drops.scroll_observed_rounds} 场
    </Text>}
  </VStack></Card>;
}

function ProjectionForm({ report, deviceId, accountId }: { report: RoiReport; deviceId: string; accountId: string }) {
  const [activity, setActivity] = useState('scroll');
  const [dungeon, setDungeon] = useState('');
  const [values, setValues] = useState(initial);
  const [deadline, setDeadline] = useState('');
  const [seconds, setSeconds] = useState('');
  const [result, setResult] = useState<Projection>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const stamina = values.stamina || String(report.last_stamina?.value ?? '');
  const changed = () => { setResult(undefined); setError(''); };

  async function calculate() {
    setError(''); setResult(undefined);
    const effective = { ...values, stamina };
    const end = deadline.trim().replace(' ', 'T');
    if (Object.values(effective).some((value) => !/^\d{1,9}$/.test(value))
        || Number(effective.goal) <= 0 || Number(effective.points_per_round) <= 0
        || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(end)
        || Number.isNaN(Date.parse(end + ':00+08:00'))
        || (seconds && (!Number.isFinite(Number(seconds)) || Number(seconds) <= 0))) {
      setError('请填写进度、资源和北京时间截止时间。');
      return;
    }
    setBusy(true);
    try {
      const params = new URLSearchParams({ ...effective, activity, device_id: deviceId, account_id: accountId, dungeon, deadline: end + ':00+08:00' });
      if (seconds) params.set('seconds_per_round', seconds);
      setResult(await requestJson<Projection>('/api/stats/roi/projection?' + params));
    } catch (err) {
      setError(formatActionableError(err, '无法计算活动进度'));
    } finally {
      setBusy(false);
    }
  }

  return <Card padding={3}><VStack gap={2}>
    <PanelHeader title="活动达标预测" level={3} />
    <FormLayout>
      <Selector label="活动" value={activity} onChange={(value) => { setActivity(String(value)); setDungeon(''); changed(); }}
        options={[{ label: '绘卷', value: 'scroll' }, { label: '活动爬塔', value: 'tower' }, { label: '超鬼王', value: 'ultra' }]}
        isDisabled={busy} />
      <Selector label="单场用时来源" value={dungeon} onChange={(value) => { setDungeon(String(value)); changed(); }}
        options={[{ label: '活动默认副本', value: '' }, ...report.dungeons.map((row) => ({ label: row.name, value: row.id }))]}
        isDisabled={busy} />
      {Object.entries(fields).map(([key, label]) => {
        const field = key as keyof typeof initial;
        return <TextInput key={key} label={label} inputMode="numeric" isDisabled={busy}
          value={field === 'stamina' ? stamina : values[field]}
          onChange={(value) => { setValues((previous) => ({ ...previous, [field]: value })); changed(); }} />;
      })}
      <TextInput label="单场用时（秒，可选）" placeholder="默认使用今日实测" inputMode="decimal" value={seconds}
        isDisabled={busy} onChange={(value) => { setSeconds(value); changed(); }} />
      <TextInput label="截止时间（北京时间）" placeholder="例如 2026-12-09 22:00" value={deadline}
        isDisabled={busy} onChange={(value) => { setDeadline(value); changed(); }} />
    </FormLayout>
    <HStack><Button label="计算达标预测" variant="primary" isLoading={busy} onClick={() => void calculate()} /></HStack>
    {error && <InlineError title={error} />}
    {result && <VStack gap={2} role="status">
      <Text>还需 {numeric.format(result.rounds)} 场 · 体力 {result.stamina_required} · 门票 {result.tickets_required}</Text>
      <Text type="supporting">预计 {format(result.seconds_required === null ? null : result.seconds_required / 60)} 分钟
        {' · 剩余 ' + format(result.seconds_remaining / 60) + ' 分钟' + (result.from_history ? ' · 使用今日实测用时' : '')}</Text>
      {result.constraints.length > 0
        ? <Banner status="warning" title={result.constraints.map((item) => limitLabels[item]).join('、')} />
        : <Text weight="semibold">{result.can_finish ? '按当前数据可达标' : '缺少单场用时，暂无法判断时间是否足够'}</Text>}
    </VStack>}
  </VStack></Card>;
}

export function DungeonRoiPanel({ deviceId, days, refresh, accounts, isPhone = false }: {
  deviceId: string; days: number; refresh: number; accounts?: Device['accounts']; isPhone?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState('');
  const [report, setReport] = useState<RoiReport>();
  const [error, setError] = useState('');
  const accountId = deviceId && accounts?.[selected] ? selected : '';
  const profiles = deviceId ? Object.entries(accounts ?? {}) : [];
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    setReport(undefined); setError('');
    const query = new URLSearchParams({ device_id: deviceId, days: String(days), account_id: accountId });
    void requestJson<RoiReport>('/api/stats/roi?' + query, { signal: controller.signal }).then((value) => {
      if (!controller.signal.aborted) setReport(value);
    }).catch((err) => {
      if (!controller.signal.aborted) setError(formatActionableError(err, '读取副本收益失败'));
    });
    return () => controller.abort();
  }, [open, days, deviceId, refresh, accountId]);
  return <>
    <HStack><Button label="副本收益与达标预测" size="sm" variant="secondary" onClick={() => setOpen(true)} /></HStack>
    <Dialog isOpen={open} onOpenChange={setOpen} variant={isPhone?'fullscreen':'standard'} width={isPhone?undefined:740}
      maxHeight={isPhone?undefined:'86dvh'} padding={0} aria-label="副本收益与达标预测">
      <Layout height={isPhone?'fill':'auto'} header={<LayoutHeader padding={3} hasDivider>
        <DialogHeader title="副本收益与达标预测" onOpenChange={setOpen} />
      </LayoutHeader>} content={<LayoutContent padding={3} isScrollable><VStack gap={3}>
        {profiles.length>0&&<Selector label="统计账号" value={accountId} onChange={setSelected} presentation={isPhone?'bottom-sheet':undefined}
          options={[{value:'',label:'全部账号'},...profiles.map(([value,profile])=>({value,label:profile.name}))]}/>}
        {error ? <InlineError title={error} /> : !report ? <LoadingState>正在计算副本收益…</LoadingState> : <>
          {report.dungeons.map((row) => <DungeonStats key={row.id} row={row} />)}
          {!report.dungeons.length && <Text type="supporting">这段时间没有已结算的副本数据。</Text>}
          <ProjectionForm key={`${deviceId}/${accountId}`} report={report} deviceId={deviceId} accountId={accountId} />
        </>}
      </VStack></LayoutContent>} />
    </Dialog>
  </>;
}
