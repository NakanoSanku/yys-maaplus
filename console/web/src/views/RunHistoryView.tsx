import { useMemo, useRef, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter, LayoutHeader } from '@astryxdesign/core/Layout';
import { List, ListItem } from '@astryxdesign/core/List';
import { Pagination } from '@astryxdesign/core/Pagination';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Tab, TabList } from '@astryxdesign/core/TabList';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { ChevronRight, History, RefreshCw, Search, X } from 'lucide-react';
import type { Device, QueueItem, TaskCatalogEntry } from '../api/types';
import { FailureScreenshotButton, failureScreenshotSource } from '../components/FailureScreenshotButton';
import { InlineError, LoadingState, PanelHeader } from '../components/Panel';
import { describeChallengeOptions, describeConfirmedChallenge, describeRunOptions } from '../components/TaskChallengeFields';
import { useDeviceResource, type createDeviceResourceStore } from '../hooks/useDeviceResource';
import { formatTaskError, QUEUE_STATUS_META, taskProgressUnit } from '../utils/labels';
import { HistoryStatsView } from './HistoryStatsView';

const PAGE_SIZE = 20;
const RESULT_OPTIONS = [
  { value: 'all', label: '全部结果' },
  ...(['done', 'failed', 'skipped', 'cancelled'] as const).map((status) => ({
    value: status,
    label: QUEUE_STATUS_META[status].label,
  })),
];
const timestampFormat = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});

function endTime(item: QueueItem) {
  return item.finished_at || item.started_at || item.created_at;
}

function formatTimestamp(value: string) {
  const date = Date.parse(value);
  return Number.isFinite(date) ? timestampFormat.format(date) : '';
}

function duration(item: QueueItem) {
  const milliseconds = Date.parse(item.finished_at) - Date.parse(item.started_at);
  if (!Number.isFinite(milliseconds) || milliseconds < 0) return '';
  const seconds = Math.floor(milliseconds / 1000);
  if (seconds === 0) return '不足 1 秒';
  const parts = [];
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  if (hours) parts.push(`${hours} 小时`);
  if (minutes) parts.push(`${minutes} 分`);
  if (seconds % 60) parts.push(`${seconds % 60} 秒`);
  return parts.join(' ');
}

function runProgress(item: QueueItem) {
  const unit = taskProgressUnit(item.task);
  if (item.progress_target && item.progress_target > 0) return `${item.completed} / ${item.progress_target} ${unit}`;
  return item.completed > 0 ? `${item.completed} ${unit}` : '';
}

function resultReason(item: QueueItem) {
  if (item.error) return formatTaskError(item.error, item.task_name);
  const reason = item.result?.reason;
  return typeof reason === 'string' ? reason : '';
}

function optionsFor(item: QueueItem, task?: TaskCatalogEntry) {
  const configured = item.run_parameters ? describeRunOptions(task, item) : describeChallengeOptions(task, item.options);
  const confirmed = describeConfirmedChallenge(task, item);
  return { configured, confirmed };
}

function RunDetail({ item, device, task, isPhone, onClose, onOpenLogs }: {
  item: QueueItem;
  device: Device;
  task?: TaskCatalogEntry;
  isPhone: boolean;
  onClose: () => void;
  onOpenLogs: (runId: string, task?: string) => void;
}) {
  const result = QUEUE_STATUS_META[item.status];
  const { configured, confirmed } = optionsFor(item, task);
  const reason = resultReason(item);
  const progress = runProgress(item);
  const runId = item.run_id;
  const shot = failureScreenshotSource(device.id, runId, item.report_path);
  const changeOpen = (open: boolean) => { if (!open) onClose(); };
  return (
    <Dialog
      isOpen
      onOpenChange={changeOpen}
      variant={isPhone ? 'fullscreen' : 'standard'}
      width={isPhone ? undefined : 520}
      maxHeight={isPhone ? undefined : '86vh'}
    >
      <Layout
        height={isPhone ? 'fill' : 'auto'}
        defaultHasDividers
        header={<DialogHeader title={item.task_name || task?.name || item.task} subtitle={device.name} onOpenChange={changeOpen} />}
        content={
          <LayoutContent padding={4} isScrollable label="执行详情">
            <dl className="yys-run-detail">
              <div><dt>执行结果</dt><dd><Badge label={result.label} variant={result.badgeVariant} /></dd></div>
              <div><dt>耗时</dt><dd>{duration(item) || '—'}</dd></div>
              <div><dt>开始时间</dt><dd>{formatTimestamp(item.started_at) || '—'}</dd></div>
              <div><dt>结束时间</dt><dd>{formatTimestamp(item.finished_at) || '—'}</dd></div>
              {progress && <div><dt>完成进度</dt><dd>{progress}</dd></div>}
              {item.group_name && <div><dt>任务方案</dt><dd>{item.group_name}{item.round && item.rounds ? ` · 第 ${item.round} / ${item.rounds} 轮` : ''}</dd></div>}
              {configured.length > 0 && <div className="yys-run-detail-wide"><dt>运行参数</dt><dd>{configured.join(' · ')}</dd></div>}
              {confirmed.length > 0 && <div className="yys-run-detail-wide"><dt>实际挑战</dt><dd>{confirmed.join(' · ')}</dd></div>}
              {reason && <div className="yys-run-detail-wide"><dt>结果说明</dt><dd>{reason}</dd></div>}
              {runId && <div className="yys-run-detail-wide"><dt>运行编号</dt><dd className="yys-mono">{runId}</dd></div>}
            </dl>
          </LayoutContent>
        }
        footer={runId ? (
          <LayoutFooter padding={4}>
            <HStack gap={2} justify="end" wrap="wrap">
              {shot && <FailureScreenshotButton source={shot} closeLabel="返回执行详情" isPhone={isPhone} />}
              <Button label="查看日志" variant="primary" onClick={() => onOpenLogs(runId, item.task_name || undefined)} />
            </HStack>
          </LayoutFooter>
        ) : undefined}
      />
    </Dialog>
  );
}

interface RunHistoryProps {
  device: Device | null;
  tasks: TaskCatalogEntry[];
  history: ReturnType<typeof createDeviceResourceStore<QueueItem[], Device>>;
  isPhone: boolean;
  onOpenLogs: (runId: string, task?: string) => void;
}

type TaskFilter = { task: string; task_name: string };

export default function RunHistoryView({ device, tasks, history, isPhone, onOpenLogs }: RunHistoryProps) {
  const [tab, setTab] = useState('list');
  const [drilldown, setDrilldown] = useState<(TaskFilter & { deviceId: string })>();
  const listTab = useRef<HTMLButtonElement>(null);
  const historyState = useDeviceResource(history, tab === 'list' ? device?.id : undefined);
  const refreshHistory = () => { if (device) history.refresh(device.id); };

  return (
    <div className="yys-content-column yys-history-page">
      <div className="yys-history-heading">
        <PanelHeader title="执行记录" level={1}
          actions={tab === 'list' && device && (
            <IconButton label="刷新执行记录" tooltip="刷新执行记录" variant="ghost" size="sm"
              icon={<RefreshCw size={16} />} isDisabled={historyState.status === 'loading'} onClick={refreshHistory} />
          )} />
        <TabList aria-label="执行记录视图" value={tab} role="tablist" hasDivider onChange={(value) => {
          setDrilldown(undefined);
          setTab(value);
        }}>
          <Tab id="history-list-tab" ref={listTab} value="list" label="记录列表" panelId="history-list-panel" />
          <Tab id="history-stats-tab" value="stats" label="统计" panelId="history-stats-panel" />
        </TabList>
      </div>
      <div id="history-list-panel" role="tabpanel" aria-labelledby="history-list-tab" hidden={tab !== 'list'}>
        {tab === 'list' && (
          <RunHistoryList key={device?.id} device={device} tasks={tasks} items={historyState.value}
            status={historyState.status} isPhone={isPhone} onRefresh={refreshHistory} onOpenLogs={onOpenLogs}
            taskFilter={drilldown?.deviceId === device?.id ? drilldown : undefined}
            onClearTaskFilter={() => setDrilldown(undefined)} />
        )}
      </div>
      <div id="history-stats-panel" role="tabpanel" aria-labelledby="history-stats-tab" hidden={tab !== 'stats'}>
        {tab === 'stats' && (
          <HistoryStatsView deviceId={device?.id} isPhone={isPhone} onShowFailures={({ task, task_name }) => {
            if (!device) return;
            setDrilldown({ task, task_name, deviceId: device.id });
            setTab('list');
            listTab.current?.focus();
          }} />
        )}
      </div>
    </div>
  );
}

interface RunHistoryListProps extends Pick<RunHistoryProps, 'device' | 'tasks' | 'isPhone' | 'onOpenLogs'> {
  items?: QueueItem[];
  status: 'idle' | 'loading' | 'ready' | 'error';
  taskFilter?: TaskFilter;
  onClearTaskFilter: () => void;
  onRefresh: () => void;
}

function RunHistoryList({
  device, tasks, items, status, isPhone, taskFilter, onClearTaskFilter, onRefresh, onOpenLogs,
}: RunHistoryListProps) {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(taskFilter ? 'failed' : 'all');
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState('');
  const panel = useRef<HTMLDivElement>(null);
  const taskByKey = useMemo(() => new Map(tasks.map((task) => [task.key, task])), [tasks]);
  const sorted = useMemo(() => [...(items ?? [])].sort(
    (a, b) => (Date.parse(endTime(b)) || 0) - (Date.parse(endTime(a)) || 0),
  ), [items]);
  const filtered = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase();
    return sorted.filter((item) => {
      if (result !== 'all' && item.status !== result) return false;
      if (taskFilter && item.task !== taskFilter.task) return false;
      if (!needle) return true;
      const task = taskByKey.get(item.task);
      const { configured, confirmed } = optionsFor(item, task);
      return [item.task_name, task?.name, item.task, item.run_id, item.group_name, resultReason(item),
        ...configured, ...confirmed].some((text) => text?.toLocaleLowerCase().includes(needle));
    });
  }, [query, result, sorted, taskByKey, taskFilter]);
  const currentPage = Math.min(page, Math.max(1, Math.ceil(filtered.length / PAGE_SIZE)));
  const from = (currentPage - 1) * PAGE_SIZE;
  const selected = items?.find((item) => item.id === openId);
  return (
    <div ref={panel}>
      <Card padding={0}>
        <Layout
          height="auto"
          defaultHasDividers
          header={(Boolean(items?.length) || taskFilter) && (
            <LayoutHeader padding={4}>
              <VStack gap={2}>
                <div className="yys-run-history-filters">
                  <TextInput label="搜索执行记录" isLabelHidden width="100%" placeholder="搜索任务或编号"
                    startIcon={<Search size={16} aria-hidden="true" />} value={query} hasClear
                    onChange={(value) => { setQuery(value); setPage(1); }} />
                  <Selector label="筛选执行结果" isLabelHidden width="100%" options={RESULT_OPTIONS} value={result}
                    presentation={isPhone ? 'bottom-sheet' : undefined}
                    onChange={(value) => { setResult(value); setPage(1); }} />
                </div>
                {taskFilter && (
                  <HStack>
                    <Button label={taskFilter.task_name} aria-label={`清除任务筛选 ${taskFilter.task_name}`}
                      tooltip="清除任务筛选" icon={<X size={14} />} variant="secondary" size="sm"
                      onClick={() => { onClearTaskFilter(); setPage(1); }} />
                  </HStack>
                )}
              </VStack>
            </LayoutHeader>
          )}
          content={
            <LayoutContent padding={4} isScrollable={false}>
              {status === 'error' && <InlineError title="读取执行记录失败"
                endContent={<Button label="重试" size="sm" variant="secondary" onClick={onRefresh} />} />}
              {!device ? (
                <EmptyState icon={<History size={22} aria-hidden="true" />} title="暂无模拟器"
                  description="添加模拟器后可查看它的执行记录。" isCompact />
              ) : !items ? (
                status === 'loading' && <LoadingState>正在读取执行记录…</LoadingState>
              ) : items.length === 0 ? (
                <EmptyState icon={<History size={22} aria-hidden="true" />} title="暂无执行记录"
                  description="该模拟器的任务结束后，结果会显示在这里。" isCompact />
              ) : filtered.length === 0 ? (
                <EmptyState icon={<Search size={22} aria-hidden="true" />} title="没有匹配的记录"
                  description="试试其他关键词或执行结果。" isCompact />
              ) : (
                <List hasDividers density="balanced" edge="flush" aria-label="任务执行记录">
                  {filtered.slice(from, from + PAGE_SIZE).map((item) => {
                    const state = QUEUE_STATUS_META[item.status];
                    const name = item.task_name || taskByKey.get(item.task)?.name || item.task;
                    const summary = [formatTimestamp(endTime(item)), duration(item), runProgress(item)].filter(Boolean);
                    return (
                      <ListItem key={item.id} label={<Text weight="semibold">{name}</Text>}
                        description={summary.length > 0 ? (
                          <span className="yys-run-history-summary">
                            {summary.map((part, index) => <span key={index}>{part}</span>)}
                          </span>
                        ) : undefined}
                        onClick={() => setOpenId(item.id)}
                        endContent={<HStack gap={2} align="center">
                          <Badge label={state.label} variant={state.badgeVariant} />
                          <ChevronRight className="yys-muted" size={16} aria-hidden="true" />
                        </HStack>} />
                    );
                  })}
                </List>
              )}
            </LayoutContent>
          }
          footer={filtered.length > 0 && (
            <LayoutFooter padding={4}>
              <HStack gap={2} justify="between" align="center" wrap="wrap">
                <Text type="supporting">共 {filtered.length} 条</Text>
                {filtered.length > PAGE_SIZE && <Pagination label="执行记录分页" variant={isPhone ? 'compact' : 'count'}
                  totalItems={filtered.length} pageSize={PAGE_SIZE} page={currentPage} size="sm" onChange={(next) => {
                    setPage(next);
                    panel.current?.scrollIntoView({ block: 'start' });
                  }} />}
              </HStack>
            </LayoutFooter>
          )}
        />
      </Card>
      {device && selected && <RunDetail item={selected} device={device} task={taskByKey.get(selected.task)}
        isPhone={isPhone} onClose={() => setOpenId('')} onOpenLogs={onOpenLogs} />}
    </div>
  );
}
