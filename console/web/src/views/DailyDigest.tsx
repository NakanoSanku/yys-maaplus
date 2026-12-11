import { useEffect, useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Collapsible } from '@astryxdesign/core/Collapsible';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { consoleApi } from '../api/client';
import { AccountSelector } from '../components/AccountSelector';
import type { Device, TaskCatalogEntry } from '../api/types';
import { formatActionableError } from '../utils/labels';
import { InlineError, LoadingState, PanelHeader } from '../components/Panel';
import { DailyGoalsCard } from './DailyGoalsCard';

export function DailyDigest({ device, tasks, isPhone, canAdmin = false }: {
  device: Device; tasks: TaskCatalogEntry[]; isPhone: boolean; canAdmin?: boolean;
}) {
  const deviceId = device.id;
  const [chosenAccount, setAccount] = useState('');
  const account = device.accounts?.[chosenAccount] ? chosenAccount : '';
  const [version, setVersion] = useState(0);
  const [report, setReport] = useState<Awaited<ReturnType<typeof consoleApi.getDigest>>>();
  const [error, setError] = useState('');
  useEffect(() => {
    const req = new AbortController();
    setReport(undefined); setError('');
    void consoleApi.getDigest(deviceId, req.signal, account).then((data) => {
      if (!req.signal.aborted) setReport(data);
    }).catch((err) => { if (!req.signal.aborted) setError(formatActionableError(err)); });
    return () => req.abort();
  }, [deviceId, version, account]);
  const capacity = report?.soul_capacity;
  const group = (rows: Record<string, number>) => Object.entries(rows).map(([name, count]) => `${name} ×${count}`).join('、');
  return <Card padding={4}><VStack gap={3}>
    <PanelHeader title="每日资源战报" meta={report?.day} actions={<Button label="刷新战报" variant="secondary" size="sm"
      onClick={() => setVersion((n) => n + 1)} />} />
    <AccountSelector accounts={device.accounts} label="战报账号" value={account} onChange={setAccount} isPhone={isPhone} />
    <DailyGoalsCard key={deviceId + '/' + account} deviceId={deviceId} accountId={account} canAdmin={canAdmin} />
    {error ? <InlineError title={error} /> : !report ? <LoadingState>正在读取战报…</LoadingState> : <>
      <Text>{report.wins} 胜 · {report.losses} 负 · 运行 {Math.floor(report.seconds / 60)} 分</Text>
      {capacity?.warning ? <Banner status="warning" title={capacity.warning}
        description={`上次实测 ${capacity.current}/${capacity.maximum} · 预计 ${capacity.projected}/${capacity.maximum}`} />
        : capacity && <Text hasTabularNumbers>御魂库容 · {capacity.estimated}/{capacity.maximum}</Text>}
      {Object.entries(report.resources).map(([name, value]) => <HStack key={name} gap={2} justify="between">
        <Text>{name}</Text><Text hasTabularNumbers>{Math.max(value.first.precision, value.last.precision) > 1 ? '约 ' : ''}
          {value.first.value.toLocaleString()} → {value.last.value.toLocaleString()}（{value.delta > 0 ? '+' : ''}{value.delta.toLocaleString()}）</Text>
      </HStack>)}
      {Object.entries({ 购买: report.purchases, 商店消耗: report.spent ?? {}, 寄养: report.foster_cards,
        寄养预计收益: report.estimated_yields ?? {}, 异常: report.errors }).map(([label, rows]) =>
        Object.keys(rows).length > 0 && <Text key={label}>{label} · {group(rows)}</Text>)}
      {Object.keys(report.tasks ?? {}).length > 0 && <Collapsible trigger="各任务执行情况">
        <VStack gap={2}>{Object.entries(report.tasks ?? {}).map(([key, count]) => {
          const battle = report.battles?.[key];
          return <HStack key={key} justify="between" gap={2}><Text>{tasks.find((task) => task.key === key)?.name ?? key}</Text>
            <Text hasTabularNumbers>{count} 次{battle && ` · ${battle.wins} 胜 ${battle.losses} 负`}</Text></HStack>;
        })}</VStack>
      </Collapsible>}
    </>}
  </VStack></Card>;
}
