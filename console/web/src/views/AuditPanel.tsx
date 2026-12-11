import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { requestJson } from '../api/client';
import { InlineError, LoadingState, PanelHeader } from '../components/Panel';
import { formatActionableError } from '../utils/labels';

type Filters = { source: string; action: string; since: string; until: string };
type AuditRow = { id: string; at: string; source: string; action: string; target: string; status: number };
type AuditPage = { items: AuditRow[]; invalid: number; next_offset: number | null };

const endpoint = '/api/audit';
const initial: Filters = { source: '', action: '', since: '', until: '' };
const pageSize = 30;

function beijingDate(value: string) {
  const match = /^(\d{4}-\d{2}-\d{2})[ T]((?:[01]\d|2[0-3]):[0-5]\d)$/.exec(value.trim());
  if (!match) return '';
  const localTime = match[1] + 'T' + match[2];
  const wall = new Date(localTime + ':00Z');
  if (Number.isNaN(wall.getTime()) || wall.toISOString().slice(0, 16) !== localTime) return '';
  return new Date(localTime + ':00+08:00').toISOString();
}

function queryFor(filters: Filters, offset: number) {
  const query = new URLSearchParams({ limit: String(pageSize), offset: String(offset) });
  if (filters.source.trim()) query.set('source', filters.source.trim());
  if (filters.action.trim()) query.set('action', filters.action.trim());
  if (filters.since.trim()) query.set('since', beijingDate(filters.since));
  if (filters.until.trim()) query.set('until', beijingDate(filters.until));
  return query;
}

const actions: Record<string, string> = {
  'config.save': '保存配置', 'config.approve': '确认高风险配置', 'queue.clear': '清空队列',
  'queue.enqueue': '任务入队', 'queue.start': '启动队列', 'device.delete': '删除设备',
  'event.approve': '审批活动', 'event.delete': '删除活动', 'journal.resolve': '核对资源账本',
  'backup.import': '导入备份', 'emulator.launch': '启动模拟器', 'emulator.stop': '停止模拟器',
};

export function AuditPanel() {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(initial);
  const [pending, setPending] = useState({ filters: initial, offset: 0 });
  const [page, setPage] = useState<AuditPage>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    setLoading(true);
    setPage(undefined);
    setError('');
    requestJson<AuditPage>(endpoint + '?' + queryFor(pending.filters, pending.offset), {
      signal: controller.signal, cache: 'no-store',
    }).then((value) => {
      if (!controller.signal.aborted) setPage(value);
    }).catch((err) => {
      if (!controller.signal.aborted) setError(formatActionableError(err, '审计记录读取失败'));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [open, pending]);

  const change = (key: keyof Filters, value: string) => setDraft((old) => ({ ...old, [key]: value }));
  const exportPage = () => {
    const query = queryFor(pending.filters, pending.offset);
    query.set('format', 'jsonl');
    const link = document.createElement('a');
    link.href = endpoint + '?' + query;
    link.download = 'yys-audit.jsonl';
    link.click();
  };
  const invalidSince = Boolean(draft.since.trim() && !beijingDate(draft.since));
  const invalidUntil = Boolean(draft.until.trim() && !beijingDate(draft.until));
  const invalidRange = Boolean(!invalidSince && !invalidUntil && draft.since.trim() && draft.until.trim()
    && beijingDate(draft.since) >= beijingDate(draft.until));
  const canSearch = !invalidSince && !invalidUntil && !invalidRange;

  return <>
    <PanelHeader title="管理审计" description="检索控制台的设备、队列与配置操作记录。"
      actions={<Button label="查看审计" variant="secondary" size="sm" onClick={() => setOpen(true)} />} />
    <Dialog isOpen={open} onOpenChange={setOpen} width={690} maxHeight="84dvh" padding={0}>
      <Layout
        header={<LayoutHeader padding={3} hasDivider><DialogHeader title="管理审计" onOpenChange={setOpen} /></LayoutHeader>}
        content={<LayoutContent padding={3}><VStack gap={3}>
          <form onSubmit={(event) => { event.preventDefault(); if (canSearch) setPending({ filters: draft, offset: 0 }); }}>
            <VStack gap={2}>
              <FormLayout>
                <TextInput label="来源" placeholder="例如 loopback 或 mcp" value={draft.source}
                  onChange={(value) => change('source', value.slice(0, 52))} />
                <TextInput label="动作" placeholder="例如 queue.clear" value={draft.action}
                  onChange={(value) => change('action', value.slice(0, 48))} />
                <TextInput label="开始时间（北京时间）" placeholder="例如 2026-12-09 09:00" value={draft.since}
                  onChange={(value) => change('since', value.slice(0, 16))} />
                <TextInput label="结束时间（北京时间）" placeholder="例如 2026-12-09 20:00" value={draft.until}
                  onChange={(value) => change('until', value.slice(0, 16))} />
              </FormLayout>
              {(invalidSince || invalidUntil) && <Text type="supporting">请依次填写年、月、日和 24 小时时间。</Text>}
              {invalidRange && <InlineError title="结束时间须晚于开始时间" />}
              <HStack gap={2}>
                <Button label="应用筛选" type="submit" variant="primary" isDisabled={!canSearch} />
                <Button label="重置" variant="ghost" onClick={() => { setDraft(initial); setPending({ filters: initial, offset: 0 }); }} />
              </HStack>
            </VStack>
          </form>
          {error && <InlineError title={error} />}
          {loading && <LoadingState>正在读取审计记录…</LoadingState>}
          {page?.invalid ? <InlineError title={String(page.invalid) + ' 条记录未通过验签'} /> : null}
          {page?.items.length === 0 && <Text type="supporting" role="status">没有符合筛选条件的操作。</Text>}
          {!!page?.items.length && <ul className="yys-audit-list" aria-label="审计记录">
            {page.items.map((item) => <li key={item.id}>
              <Text weight="semibold">{actions[item.action] ?? item.action}</Text>
              <Text type="supporting" display="block">{[
                new Date(item.at).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false }),
                item.source, item.target || undefined,
              ].filter(Boolean).join(' · ')}</Text>
            </li>)}
          </ul>}
        </VStack></LayoutContent>}
        footer={<LayoutFooter hasDivider padding={3}><HStack wrap="wrap" justify="between" gap={2}>
          <HStack gap={1}>
            <Button label="上一页" size="sm" variant="ghost" isDisabled={!page || pending.offset === 0}
              onClick={() => setPending({ ...pending, offset: Math.max(0, pending.offset - pageSize) })} />
            <Button label="下一页" size="sm" variant="ghost" isDisabled={page?.next_offset == null}
              onClick={() => { if (page?.next_offset != null) setPending({ ...pending, offset: page.next_offset }); }} />
          </HStack>
          <Button label="导出当前页" variant="secondary" size="sm" isDisabled={!page?.items.length} onClick={exportPage} />
        </HStack></LayoutFooter>}
      />
    </Dialog>
  </>;
}
