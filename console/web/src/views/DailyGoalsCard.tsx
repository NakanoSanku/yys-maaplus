import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { MultiSelector } from '@astryxdesign/core/MultiSelector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { Token } from '@astryxdesign/core/Token';
import { requestJson } from '../api/client';
import { InlineError, LoadingState } from '../components/Panel';
import { formatActionableError } from '../utils/labels';

type Choice = { task: string; name: string };
type Goal = Choice & {
  state: 'done' | 'queued' | 'waiting' | 'closed' | 'open';
  opens_at: string;
  closes_at: string;
};
type Report = { day: string; reset_at: string; goals: Goal[]; choices: Choice[]; configured: string[] };

const states = {
  done: { color: 'green', text: '已完成' }, queued: { color: 'blue', text: '已排队' },
  waiting: { color: 'gray', text: '待开放' }, closed: { color: 'gray', text: '已关闭' },
  open: { color: 'default', text: '待完成' },
} as const;
const beijingTime = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});

export function DailyGoalsCard({ deviceId, accountId, canAdmin = false, revision = '' }: {
  deviceId: string; accountId: string; canAdmin?: boolean; revision?: string;
}) {
  const [open, setOpen] = useState(false);
  const [report, setReport] = useState<Report>();
  const [draft, setDraft] = useState<string[]>();
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const path = '/api/stats/daily-goals?' + new URLSearchParams({ device_id: deviceId, account_id: accountId });
  const catchUp = '/api/devices/' + encodeURIComponent(deviceId) + '/queue/catch-up?'
    + new URLSearchParams({ account_id: accountId });

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    async function load() {
      try {
        const data = await requestJson<Report>(path, { signal: controller.signal, cache: 'no-store' });
        if (!controller.signal.aborted) {
          setReport(data);
          setError('');
        }
      } catch (err) {
        if (!controller.signal.aborted) setError(formatActionableError(err, '读取今日目标失败'));
      }
    }
    const timer = window.setInterval(() => void load(), 15_000);
    void load();
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [path, open, revision, refresh]);

  async function submit() {
    setError('');
    setNotice('');
    setBusy(true);
    try {
      if (draft) {
        setReport(await requestJson<Report>(path, { method: 'PUT', body: JSON.stringify({ tasks: draft }) }));
        setDraft(undefined);
        setNotice('今日目标清单已保存。');
      } else {
        const next = await requestJson<{ report: Report; added: number }>(catchUp, { method: 'POST' });
        setReport(next.report);
        setNotice(next.added ? '已加入 ' + next.added + ' 项任务。' : '当前没有可补跑的任务。');
      }
      setRefresh((n) => n + 1);
    } catch (err) {
      setError(formatActionableError(err, '今日目标操作失败'));
    } finally {
      setBusy(false);
    }
  }

  const done = report?.goals.filter((goal) => goal.state === 'done').length ?? 0;
  const addable = report?.goals.filter((goal) => goal.state === 'open').length ?? 0;
  function show(value: boolean) {
    if (busy) return;
    setOpen(value);
    if (!value) {
      setNotice('');
      setError('');
      setDraft(undefined);
    }
  }

  return <>
    <HStack gap={2} align="center">
      <Button label="今日目标" variant="secondary" size="sm" onClick={() => show(true)} />
      {report && <Text type="supporting">{done} / {report.goals.length} 已完成</Text>}
    </HStack>
    <Dialog isOpen={open} onOpenChange={show} padding={0} width={560} maxHeight="84dvh"
      purpose={busy ? 'required' : draft ? 'form' : 'info'}>
      <Layout
        header={<LayoutHeader padding={3} hasDivider><DialogHeader title="今日目标" onOpenChange={show} /></LayoutHeader>}
        content={<LayoutContent padding={3}><VStack gap={3}>
          {report && <HStack gap={2} wrap="wrap" justify="between" align="center">
            <Text>{report.day} · 北京时间 06:00 重置</Text>
            {canAdmin && !draft && <Button label="编辑清单" size="sm" variant="ghost"
              onClick={() => setDraft(report.configured)} />}
          </HStack>}
          {error && <InlineError title={error} />}
          {notice && <Text role="status">{notice}</Text>}
          {!report && !error && <LoadingState>正在读取今日目标…</LoadingState>}
          {!!draft && report
            ? <MultiSelector label="每日任务" placeholder="选择任务" value={draft} onChange={setDraft}
                options={report.choices.map((choice) => ({ value: choice.task, label: choice.name }))}
                triggerDisplay="count" formatValue={(items) => '已选择 ' + items.length + ' 项'} hasSearch />
            : report?.goals.map((goal) => <HStack key={goal.task} gap={2} justify="between" align="center">
                <VStack gap={0}>
                  <Text>{goal.name}</Text>
                  {goal.state === 'waiting' && <Text type="supporting">开放时间 {beijingTime.format(new Date(goal.opens_at))}</Text>}
                </VStack>
                <Token size="sm" color={states[goal.state].color} label={states[goal.state].text} />
              </HStack>)}
          {!draft && report?.goals.length === 0 && <Text type="supporting">清单中没有今天开放的任务。</Text>}
        </VStack></LayoutContent>}
        footer={<LayoutFooter padding={3} hasDivider><HStack gap={2} justify="end" wrap="wrap">
          {!!draft && <Button label="取消编辑" variant="ghost" isDisabled={busy} onClick={() => setDraft(undefined)} />}
          <Button label={draft ? '保存清单' : '补跑今日未完成'} variant="primary" isLoading={busy}
            isDisabled={!draft && !addable} onClick={() => void submit()} />
        </HStack></LayoutFooter>}
      />
    </Dialog>
  </>;
}
