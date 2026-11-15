import { useEffect, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Drawer } from '@astryxdesign/core/Drawer';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import type { BadgeVariant } from '@astryxdesign/core/Badge';
import { DrawerHeader } from '@astryxdesign/core/Drawer';
import { Layout, LayoutContent } from '@astryxdesign/core/Layout';
import { Table, pixel, proportional, type TableColumn } from '@astryxdesign/core/Table';
import { consoleApi } from '../api/client';
import type { HistoryItem } from '../api/types';
import { FailureReportContent } from '../components/FailureReportContent';
import { useBreakpoint } from '../hooks/useBreakpoint';

type HistoryRow = HistoryItem & Record<string, unknown>;

export interface HistoryViewProps {
  onNotify: (msg: string, isError?: boolean) => void;
}

const OUTCOME_BADGE: Record<string, { label: string; variant: BadgeVariant }> = {
  done: { label: '完成', variant: 'success' },
  failed: { label: '失败', variant: 'error' },
  cancelled: { label: '已取消', variant: 'orange' },
  skipped: { label: '已跳过', variant: 'purple' },
  recorded: { label: '已记录', variant: 'info' },
};

export function HistoryView({ onNotify }: HistoryViewProps) {
  const { isPhone } = useBreakpoint();
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState<HistoryItem | null>(null);

  const loadHistory = async () => {
    setLoading(true);
    try {
      const res = await consoleApi.listHistory(100);
      setItems(res.items);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : '加载历史记录失败', true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHistory();
  }, []);

  const columns: TableColumn<HistoryRow>[] = [
    {
      key: 'timestamp',
      header: '时间',
      width: pixel(175),
      renderCell: (row) => <span className="console-mono">{row.timestamp || '-'}</span>,
    },
    {
      key: 'task_name',
      header: '任务 / 运行目录',
      width: proportional(1.4, { minWidth: 140 }),
      renderCell: (row) => (
        <div className="console-col" style={{ gap: 2 }}>
          <strong>{row.task_name}</strong>
          <span className="console-mono console-muted">
            {row.device_name || (row.run_id ? `run:${row.run_id}` : row.source)}
          </span>
        </div>
      ),
    },
    {
      key: 'outcome',
      header: '结果',
      width: pixel(110),
      renderCell: (row) => {
        const meta = OUTCOME_BADGE[row.outcome] ?? {
          label: row.outcome || '未知',
          variant: 'neutral' as BadgeVariant,
        };
        return <Badge label={meta.label} variant={meta.variant} />;
      },
    },
    {
      key: 'progress',
      header: '进度 / 失败报告',
      width: proportional(1.2, { minWidth: 140 }),
      renderCell: (row) => (
        <div className="console-col" style={{ gap: 2 }}>
          <span className="console-mono">
            {row.times ? `${row.completed} / ${row.times}` : `完成 ${row.completed}`}
            {row.failures.length > 0 ? ` · ${row.failures.length} 份失败报告` : ''}
          </span>
          {row.error && (
            <span style={{ color: 'var(--color-danger, #dc2626)', fontSize: 12 }}>
              {row.error}
            </span>
          )}
        </div>
      ),
    },
    {
      key: 'actions',
      header: '详情',
      width: pixel(110),
      align: 'end',
      renderCell: (row) => (
        <Button
          label={row.failures.length > 0 ? '查看报告' : '详情'}
          size="sm"
          variant={row.failures.length > 0 ? 'secondary' : 'ghost'}
          onClick={() => setSelected(row)}
        />
      ),
    },
  ];

  return (
    <div className="console-page">
      <div className="console-section-header">
        <div>
          <h2 className="console-title">执行记录</h2>
          <p className="console-subtitle">
            汇总任务执行结果与出错时的现场截图和详情，方便排查原因
          </p>
        </div>
        <Button label="刷新列表" size="sm" variant="secondary" isLoading={loading} onClick={loadHistory} />
      </div>

      <Card padding={4}>
        {isPhone ? (
          items.length === 0 ? (
            <EmptyState
              title="暂无执行记录"
              description="运行过任务后会在这里留下结果记录和问题截图。"
              isCompact
            />
          ) : (
            <div className="mobile-card-list" data-testid="mobile-history-list">
              {items.map((row) => {
                const meta = OUTCOME_BADGE[row.outcome] ?? {
                  label: row.outcome || '未知',
                  variant: 'neutral' as BadgeVariant,
                };
                return (
                  <div key={row.id} className="mobile-record-card">
                    <div className="console-row-between">
                      <strong>{row.task_name}</strong>
                      <Badge label={meta.label} variant={meta.variant} />
                    </div>
                    <div className="console-mono console-muted">{row.timestamp || '-'}</div>
                    <div className="console-muted">
                      {row.device_name || (row.run_id ? `run:${row.run_id}` : row.source)} ·{' '}
                      {row.times ? `${row.completed}/${row.times}` : `完成 ${row.completed}`}
                      {row.failures.length > 0 ? ` · ${row.failures.length} 份失败报告` : ''}
                    </div>
                    {row.error && <div className="queue-row-error">{row.error}</div>}
                    <div>
                      <Button
                        label={row.failures.length > 0 ? '查看报告' : '详情'}
                        size="sm"
                        variant={row.failures.length > 0 ? 'secondary' : 'ghost'}
                        onClick={() => setSelected(row)}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )
        ) : (
          <Table<HistoryRow>
            data={items as HistoryRow[]}
            columns={columns}
            idKey="id"
            density="compact"
            dividers="rows"
            emptyState={
              <EmptyState
                title="暂无执行记录"
                description="运行过任务后会在这里留下结果记录和问题截图。"
                isCompact
              />
            }
          />
        )}
      </Card>

      <Drawer
        isOpen={Boolean(selected)}
        onOpenChange={(open) => {
          if (!open) setSelected(null);
        }}
        label="运行与失败报告详情"
        width={isPhone ? '100%' : 680}
        experimental={{ isFullWidthOnMobile: true }}
        side="end"
      >
        {selected && (
          <Layout
            header={
              <DrawerHeader
                title={`${selected.task_name} (${selected.outcome})`}
                subtitle={selected.timestamp}
                onOpenChange={(open) => {
                  if (!open) setSelected(null);
                }}
              />
            }
            content={
              <LayoutContent>
                <div className="console-col" style={{ gap: 16 }}>
                  <div className="console-muted console-mono">
                    Run ID: {selected.run_id || '无'} · Report: {selected.report_path || '无'}
                  </div>

                  <FailureReportContent
                    runId={selected.run_id}
                    error={selected.error}
                    failures={selected.failures}
                  />
                </div>
              </LayoutContent>
            }
          />
        )}
      </Drawer>
    </div>
  );
}

export default HistoryView;
