import { useEffect, useState } from 'react';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { consoleApi } from '../api/client';
import type { Device, PendingJournal } from '../api/types';
import { InlineError, PanelHeader } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { formatActionableError } from '../utils/labels';

const journals: Record<string, string> = { weekly_shop: '每周商店', barrier_synth: '结界卡合成', bet: '对弈竞猜',
  guild_daily: '阴阳寮捐献', soul_cleanup: '御魂整理', courtyard_sweep: '庭院免费奖励',
  otherworld_demon: '彼世逢魔', delegation: '式神委派', dojo: '道馆馆主' };
const detailNames: Record<string, string> = { stake: '投注额', side: '投注方', amount: '数量', materials: '材料',
  completed_batches: '已合成批数', count: '数量', candidates: '候选御魂', inventory_before: '提交前库容',
  mode: '整理方式', reward: '奖励', difficulty: '难度', stamina_cost: '预计消耗体力', attempted: '尝试次数',
  name: '委派名称', quantity: '消耗数量', boss: '馆主', preset: '阵容预设' };
type RecordRow = PendingJournal & { account_id: string };
type Decision = { row: RecordRow; outcome: 'confirmed' | 'cleared' };

export function PendingJournals({ device, isPhone, compact = false }: { device: Device; isPhone: boolean; compact?: boolean }) {
  const [rows, setRows] = useState<RecordRow[]>();
  const [open, setOpen] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [decision, setDecision] = useState<Decision>();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const ids = Object.keys(device.accounts ?? {}).sort();
  const accounts = JSON.stringify(ids.length ? ids : ['']);
  const active = Boolean(compact || open);
  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    const read = async () => {
      try {
        const batches = await Promise.all((JSON.parse(accounts) as string[]).map(async (account_id) =>
          (await consoleApi.pendingJournals(device.id, account_id, controller.signal)).items.map((row) => ({ ...row, account_id }))));
        if (!controller.signal.aborted) setRows(batches.flat());
      } catch (err) {
        if (!controller.signal.aborted) setError(formatActionableError(err, '读取账本失败'));
      }
    };
    void read();
    return () => controller.abort();
  }, [device.id, device.worker.state, accounts, active, refresh]);
  const resolve = async () => {
    if (!decision || saving) return;
    setSaving(true); setError(''); setMessage('');
    try {
      await consoleApi.resolveJournal(device.id, decision.row, decision.outcome);
      setMessage('已保存游戏内核对结果');
    } catch (err) {
      setError(formatActionableError(err, '记录可能已变更，请刷新后核对'));
    } finally { setSaving(false); setDecision(undefined); setRefresh((v) => v + 1); }
  };
  if (compact && !open && !rows?.length) return null;
  const launch = <Button label="核对消费账本" size="sm" variant="secondary" onClick={() => { setMessage(''); setError(''); setOpen(true); setRefresh((v) => v + 1); }} />;
  return <>
    {compact ? <Banner title={`有 ${rows?.length ?? 0} 条消费记录待核对`} status="warning" description="请在游戏内核对执行结果。" endContent={launch} /> : <PanelHeader title="消费账本" description={device.name} actions={launch} />}
    <Dialog isOpen={open} onOpenChange={(value) => { if (!value && !saving) { setDecision(undefined); setOpen(false); } }}
      variant={isPhone ? 'fullscreen' : 'standard'} width={isPhone ? undefined : 520} maxHeight={isPhone ? undefined : '85dvh'} aria-label="待核对消费账本">
      <Layout height={isPhone ? 'fill' : 'auto'} header={<DialogHeader title="待核对消费账本" subtitle={device.name} hasDivider />}
        content={<LayoutContent padding={4}><VStack gap={3}>
          {!rows && !error && <Text role="status">正在读取账本…</Text>}
          {rows?.length === 0 && <Text>所有消费记录均已核对。</Text>}
          {rows?.map((row) => <VStack gap={1} key={JSON.stringify([row.account_id, row.journal, row.entry])}>
            <Text weight="semibold">{journals[row.journal] || row.journal} · {row.account_id ? device.accounts?.[row.account_id]?.name || row.account_id : '设备默认账号'}</Text>
            <Text>{row.entry}</Text>
            {Object.entries(row.details).filter(([key, value]) => detailNames[key] && value != null).map(([key, value]) =>
              <Text type="supporting" key={key}>{detailNames[key]} · {typeof value === 'object' ? JSON.stringify(value) : String(value)}</Text>)}
            <HStack gap={2} wrap="wrap">{(['confirmed', 'cleared'] as const).map((outcome) => <Button key={outcome}
              size="sm" variant="secondary" label={outcome === 'confirmed' ? '已生效' : '未生效'}
              isDisabled={saving} onClick={() => setDecision({ row, outcome })} />)}</HStack>
          </VStack>)}
          {error && <InlineError title={error}/>}
          {message && <Text role="status">{message}</Text>}
        </VStack></LayoutContent>}
        footer={<LayoutFooter padding={4} hasDivider><HStack justify="end" gap={2}>
          <Button label="刷新账本" variant="ghost" isDisabled={saving} onClick={() => { setError(''); setRefresh((v) => v + 1); }} />
          <Button label="完成" variant="secondary" isDisabled={saving} onClick={() => setOpen(false)} />
        </HStack></LayoutFooter>} />
    </Dialog>
    <ResponsiveConfirm isOpen={Boolean(decision)} onOpenChange={(v) => { if (!v && !saving) setDecision(undefined); }}
      title={decision?.outcome === 'confirmed' ? '确认消费已经生效？' : '确认消费未生效？'}
      description={`请在游戏内核对「${decision?.row.entry ?? ''}」。${decision?.outcome === 'confirmed' ? '确认后将记为已完成。' : '清除后允许任务再次执行这笔操作。'}`}
      cancelLabel="返回核对" actionLabel="保存核对结果" actionVariant="destructive" isActionLoading={saving} onAction={() => void resolve()} />
  </>;
}
