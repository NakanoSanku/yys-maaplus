import { useEffect, useMemo, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Layout, LayoutContent } from '@astryxdesign/core/Layout';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { IconButton } from '@astryxdesign/core/IconButton';
import { List, ListItem } from '@astryxdesign/core/List';
import { SegmentedControl, SegmentedControlItem } from '@astryxdesign/core/SegmentedControl';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import {
  pixel, proportional, Table, useTableSortable, useTableStickyColumns, type TableColumn, type TableSortState,
} from '@astryxdesign/core/Table';
import { Text } from '@astryxdesign/core/Text';
import { BarChart3, ChevronRight, RefreshCw } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { HistoryStats, HistoryStatsDays, HistoryTaskStats } from '../api/types';
import { InlineError, LoadingState, PanelHeader } from '../components/Panel';
import { taskProgressUnit } from '../utils/labels';
import { DungeonRoiPanel } from './DungeonRoiPanel';
import type { Device } from '../api/types';

const RANGE_OPTIONS = [
  { days: 1, label: '今天' },
  { days: 7, label: '近 7 天' },
  { days: 30, label: '近 30 天' },
] as const;

const numberFormat = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 });
const percentFormat = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 });

function formatSeconds(value: number | null) {
  if (value === null) return '—';
  if (value > 0 && value < 1) return '不足 1 秒';
  if (value < 60) return `${numberFormat.format(value)} 秒`;
  const seconds = Math.round(value);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  const remainder = seconds % 60;
  if (hours) return minutes ? `${hours} 小时 ${minutes} 分` : `${hours} 小时`;
  return remainder ? `${minutes} 分 ${remainder} 秒` : `${minutes} 分`;
}

function Totals({ overview }: { overview: HistoryStats['overview'] }) {
  const metrics = [
    { label: '运行次数', value: numberFormat.format(overview.runs) },
    { label: '成功率', value: overview.success_rate === null ? '—' : percentFormat.format(overview.success_rate) },
    { label: '总运行时长', value: formatSeconds(overview.duration_seconds) },
    { label: '成功', value: numberFormat.format(overview.done), tone: 'success' },
    { label: '失败', value: numberFormat.format(overview.failed), tone: 'error' },
    { label: '跳过', value: numberFormat.format(overview.skipped) },
    { label: '取消', value: numberFormat.format(overview.cancelled) },
  ];
  return (
    <div className="yys-stats-metrics" aria-label="统计总览" role="group">
      {metrics.map(({ label, value, tone }) => (
        <Card padding={3} key={label}>
          <dl className="yys-stats-metric" data-tone={tone}>
            <dt><Text type="supporting">{label}</Text></dt>
            <dd>{value}</dd>
          </dl>
        </Card>
      ))}
    </div>
  );
}

function DailyBars({ daily, metric }: {
  daily: HistoryStats['daily'];
  metric: 'runs' | 'duration_seconds';
}) {
  const [selected, setSelected] = useState<HistoryStats['daily'][number]>();
  const isCount = metric === 'runs';
  const label = isCount ? '运行次数' : '运行时长';
  const format = (value: number) => isCount ? `${numberFormat.format(value)} 次` : formatSeconds(value);
  const max = Math.max(...daily.map((day) => day[metric]), 0);
  const columns = { gridTemplateColumns: `repeat(${daily.length}, minmax(0, 1fr))` };
  const showEveryDate = daily.length <= 7;
  const dates = showEveryDate ? daily : [daily[0], daily[daily.length - 1]];
  return (
    <figure className="yys-stats-chart" data-series={metric}>
      <figcaption>
        <HStack align="center" justify="between" gap={2}>
          <Text weight="semibold">{label}</Text>
          <Text type="supporting" hasTabularNumbers>最高 {format(max)}</Text>
        </HStack>
      </figcaption>
      <ol className="yys-stats-chart-bars" role="list" aria-label={`每日${label}`} style={columns}>
        {daily.map((day) => {
          const caption = `${day.date} · ${format(day[metric])}`;
          return (
            <li key={day.date} title={caption} aria-label={caption}>
              <button type="button" aria-label={caption} onClick={() => setSelected(day)}>
              <span aria-hidden="true" style={{ blockSize: `${max ? (day[metric] / max) * 100 : 0}%` }} />
              </button>
            </li>
          );
        })}
      </ol>
      <div className="yys-stats-chart-dates" data-daily={showEveryDate || undefined}
        style={showEveryDate ? columns : undefined} aria-hidden="true">
        {dates.map(({ date }) => <time key={date} dateTime={date}>{date.slice(5)}</time>)}
      </div>
      {selected && <Dialog isOpen onOpenChange={(open) => { if (!open) setSelected(undefined); }} width={320}>
        <Layout height="auto" header={<DialogHeader title={selected.date} onOpenChange={() => setSelected(undefined)} />}
          content={<LayoutContent padding={4}><Text>运行 {selected.runs} 次 · 耗时 {formatSeconds(selected.duration_seconds)}</Text></LayoutContent>} />
      </Dialog>}
    </figure>
  );
}

type SortKey = 'runs' | 'success_rate' | 'average_seconds';
const PINNED_TASK_COLUMNS = ['task_name'];

const TASK_COLUMNS: TableColumn<HistoryTaskStats>[] = [
  { key: 'task_name', header: '任务', width: proportional(2, { minWidth: 132 }),
    renderCell: (row) => <Text type="inherit" display="block" textWrap="balance">{row.task_name}</Text> },
  { key: 'runs', header: '次数', width: proportional(1, { minWidth: 80 }), align: 'end', sortable: true,
    renderCell: (row) => numberFormat.format(row.runs) },
  { key: 'success_rate', header: '成功率', width: proportional(1, { minWidth: 98 }), align: 'end', sortable: true,
    renderCell: (row) => percentFormat.format(row.success_rate) },
  { key: 'average_seconds', header: '平均耗时', width: proportional(1, { minWidth: 112 }), align: 'end', sortable: true,
    renderCell: (row) => formatSeconds(row.average_seconds) },
  { key: 'median_seconds', header: '中位耗时', width: proportional(1, { minWidth: 108 }), align: 'end',
    renderCell: (row) => formatSeconds(row.median_seconds) },
];

const TASK_COLUMNS_WITH_UNIT: TableColumn<HistoryTaskStats>[] = [
  ...TASK_COLUMNS,
  { key: 'average_unit_seconds', header: '平均单位耗时', width: proportional(1, { minWidth: 138 }), align: 'end',
    renderCell: (row) => row.average_unit_seconds === null ? '—' :
      `${formatSeconds(row.average_unit_seconds)} / ${taskProgressUnit(row.task)}` },
];

function TaskStatsTable({ rows, isPhone }: { rows: HistoryTaskStats[]; isPhone: boolean }) {
  const [sort, setSort] = useState<TableSortState<SortKey>>([{ sortKey: 'runs', direction: 'descending' }]);
  const sortable = useTableSortable<HistoryTaskStats, SortKey>({ sort, onSortChange: setSort, allowUnsortedState: false });
  const stickyColumns = useTableStickyColumns<HistoryTaskStats>({ startKeys: isPhone ? PINNED_TASK_COLUMNS : undefined });
  const columns = rows.some((row) => row.average_unit_seconds !== null) ? TASK_COLUMNS_WITH_UNIT : TASK_COLUMNS;
  const visibleColumns = isPhone ? [{ ...columns[0], width: pixel(132) }, ...columns.slice(1)] : columns;
  const sorted = useMemo(() => {
    const [order] = sort;
    return [...rows].sort((a, b) => {
      const left = a[order.sortKey];
      const right = b[order.sortKey];
      const difference = left === null || right === null
        ? Number(left === null) - Number(right === null)
        : (left - right) * (order.direction === 'ascending' ? 1 : -1);
      return difference || a.task_name.localeCompare(b.task_name, 'zh-CN');
    });
  }, [rows, sort]);
  return <Table data={sorted} columns={visibleColumns} idKey="task" density="compact" aria-label="按任务统计"
    plugins={{ sortable, stickyColumns }} />;
}

type Failure = HistoryStats['failures'][number];

import { AnomalyMap } from './RunInspection';

export function HistoryStatsView({ deviceId, accounts, isPhone, onShowFailures }: {
  deviceId?: string;
  accounts?: Device['accounts'];
  isPhone: boolean;
  onShowFailures: (failure: Failure) => void;
}) {
  const [days, setDays] = useState<HistoryStatsDays>(7);
  const [refresh, setRefresh] = useState(0);
  const [reply, setReply] = useState<{ key: string; stats?: HistoryStats }>();
  const key = `${deviceId}/${days}/${refresh}`;
  const currentReply = reply?.key === key ? reply : undefined;
  const loading = deviceId !== undefined && !currentReply;
  const stats = currentReply?.stats;

  useEffect(() => {
    if (deviceId === undefined) return;
    const request = new AbortController();
    void consoleApi.getHistoryStats(days, deviceId, request.signal).then((data) => {
      if (!request.signal.aborted) setReply({ key, stats: data });
    }).catch(() => {
      if (!request.signal.aborted) setReply({ key });
    });
    return () => request.abort();
  }, [days, deviceId, key]);

  const reload = () => setRefresh((value) => value + 1);
  return (
    <VStack gap={4}>
      {deviceId !== undefined && (
        <div className="yys-stats-toolbar">
          <SegmentedControl label="统计范围" value={String(days)} size={isPhone ? 'lg' : 'md'}
            onChange={(value) => { setDays(Number(value) as HistoryStatsDays); reload(); }}>
            {RANGE_OPTIONS.map((range) => <SegmentedControlItem key={range.days} value={String(range.days)} label={range.label} />)}
          </SegmentedControl>
          <IconButton label="刷新统计" tooltip="刷新统计" variant="ghost" size={isPhone ? 'lg' : 'sm'}
            icon={<RefreshCw size={16} />} isDisabled={loading} onClick={reload} />
        </div>
      )}
      {deviceId !== undefined && <DungeonRoiPanel key={deviceId} deviceId={deviceId} days={days} refresh={refresh}
        accounts={accounts} isPhone={isPhone} />}
      {deviceId === undefined ? (
        <Card><EmptyState icon={<BarChart3 size={22} aria-hidden="true" />} title="暂无模拟器"
          description="添加模拟器后可查看它的挂机统计。" isCompact /></Card>
      ) : loading ? (
        <LoadingState>正在读取挂机统计…</LoadingState>
      ) : !stats ? (
        <InlineError title="读取挂机统计失败"
          endContent={<Button label="重试" size="sm" variant="secondary" onClick={reload} />} />
      ) : stats.overview.runs === 0 ? (
        <Card><EmptyState icon={<BarChart3 size={22} aria-hidden="true" />} title="暂无统计数据"
          description="该模拟器在所选范围内没有结束的任务。" isCompact /></Card>
      ) : (
        <>
          <Totals overview={stats.overview} />
          <section className="yys-stats-section" aria-label="每日趋势">
            <PanelHeader title="每日趋势" />
            <div className="yys-stats-charts">
              <DailyBars daily={stats.daily} metric="runs" />
              <DailyBars daily={stats.daily} metric="duration_seconds" />
            </div>
          </section>
          <section className="yys-stats-section" aria-label="按任务">
            <PanelHeader title="按任务" />
            {stats.tasks.length > 0 ? <TaskStatsTable rows={stats.tasks} isPhone={isPhone} /> : <Text type="supporting">暂无任务明细</Text>}
          </section>
          <section className="yys-stats-section" aria-label="常见失败原因">
            <PanelHeader title="常见失败原因" />
            {stats.failures.length === 0 ? (
              <Text type="supporting">所选范围内没有已记录的失败原因。</Text>
            ) : (
              <List hasDividers density="balanced" edge="flush" aria-label="常见失败原因">
                {stats.failures.map((failure) => (
                  <ListItem key={`${failure.task}/${failure.reason}`} label={<Text weight="semibold">{failure.task_name}</Text>}
                    description={
                      <span className="yys-stats-failure-reason">
                        <span>{failure.reason}</span>
                        <time dateTime={failure.last_at}>最近 {failure.last_at.slice(0, 16).replace('T', ' ')}</time>
                      </span>
                    }
                    onClick={() => onShowFailures(failure)}
                    endContent={<HStack gap={2} align="center">
                      <Badge label={`${numberFormat.format(failure.count)} 次`} variant="neutral" />
                      <ChevronRight className="yys-muted" size={16} aria-hidden="true" />
                    </HStack>} />
                ))}
              </List>
            )}
          </section>
        </>
      )}
      {deviceId !== undefined && <AnomalyMap deviceId={deviceId} days={days} refresh={refresh} />}
    </VStack>
  );
}
