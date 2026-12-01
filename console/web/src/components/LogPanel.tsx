import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Copy, Download } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { LogEntry } from '../api/types';
import type { LogHistoryState } from '../hooks/useConsoleLogs';
import { copyText } from '../utils/clipboard';
import { FailureScreenshotDialog, failureScreenshotSource } from './FailureScreenshotButton';
import { FeedbackButton } from './FeedbackButton';

export interface LogFocus {
  task: string;
  problemsOnly: boolean;
  runId?: string;
}

export interface LogPanelProps {
  deviceId: string;
  entries: LogEntry[];
  history?: LogHistoryState;
  focus?: LogFocus;
  runId?: string;
  isPhone: boolean;
  onShowAllRuns?: () => void;
}

const PROBLEM_LEVELS = new Set(['WARNING', 'ERROR', 'CRITICAL']);
const MAX_VISIBLE_LOGS = 300;
const FOLLOW_DISTANCE = 24;
const LOG_LEVELS = [
  { value: 'all', label: '全部级别' },
  { value: 'problems', label: '警告及以上' },
  ...['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'].map((level) => ({ value: level, label: level })),
];

function logTime(ts: string): string {
  const match = /T(\d{2}:\d{2}:\d{2})(\.\d{1,3})?/.exec(ts);
  return match ? `${match[1]}${match[2] ?? ''}` : ts;
}

function matchesSearch(entry: LogEntry, needle: string): boolean {
  return [entry.message, entry.logger, entry.task, entry.event, entry.run_id ?? '', entry.device_id,
    entry.kind, entry.level, entry.ts, JSON.stringify(entry.fields)].join(' ').toLowerCase().includes(needle);
}

function LogDetailDialog({ entry, isPhone, onClose, onViewShot }: {
  entry: LogEntry;
  isPhone: boolean;
  onClose: () => void;
  onViewShot?: () => void;
}) {
  const [copyStatus, setCopyStatus] = useState('');
  const { fields, ...metadata } = entry;
  const { traceback, ...context } = fields;
  const onOpenChange = (open: boolean) => { if (!open) onClose(); };

  return (
    <Dialog isOpen onOpenChange={onOpenChange} width="760px" variant={isPhone ? 'fullscreen' : 'standard'} aria-label="日志详情">
      <Layout
        header={<DialogHeader title="日志详情" onOpenChange={onOpenChange} hasDivider />}
        content={<LayoutContent>
          <div className="dialog-stack yys-log-detail-content">
            <p>{entry.message}</p>
            <div>
              <h3>记录字段</h3>
              <pre className="yys-log-code">{JSON.stringify({ ...metadata, fields: context }, null, 2)}</pre>
            </div>
            {typeof traceback === 'string' && traceback && <div>
              <h3>异常堆栈</h3>
              <pre className="yys-log-code">{traceback}</pre>
            </div>}
          </div>
        </LayoutContent>}
        footer={<LayoutFooter>
          {copyStatus && <span className="yys-muted" role="status">{copyStatus}</span>}
          {onViewShot && <Button label="查看故障截图" size="sm" variant="secondary" onClick={onViewShot} />}
          <Button label="复制记录" icon={<Copy size={14} />} size="sm" variant="secondary" onClick={(e) => {
            void copyText(JSON.stringify(entry, null, 2), e.currentTarget).then(
              () => setCopyStatus('已复制'),
              () => setCopyStatus('复制失败，请选中文本复制'),
            );
          }} />
        </LayoutFooter>}
      />
    </Dialog>
  );
}

/** Live log for the selected device, embedded in the home workspace. */
export function LogPanel({
  deviceId,
  entries,
  history,
  focus,
  runId,
  isPhone,
  onShowAllRuns,
}: LogPanelProps) {
  const [level, setLevel] = useState(focus?.problemsOnly ? 'problems' : 'all');
  const [search, setSearch] = useState('');
  const [selection, setSelection] = useState<{ seq: number; showShot?: boolean; shotIndex?: number }>();
  const listRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLElement>(null);
  const followTail = useRef(true);

  useEffect(() => {
    setLevel(focus?.problemsOnly ? 'problems' : 'all');
    setSearch('');
    setSelection(undefined);
    if (focus) panelRef.current?.scrollIntoView?.({ block: 'nearest' });
  }, [focus, deviceId]);

  const scoped = useMemo(
    () => (runId ? entries.filter((e) => e.run_id === runId) : entries),
    [entries, runId],
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return scoped.filter((e) => {
      const matchesLevel = level === 'problems' ? PROBLEM_LEVELS.has(e.level) : level === 'all' || e.level === level;
      return matchesLevel && (!q || matchesSearch(e, q));
    });
  }, [scoped, level, search]);

  const visibleRows = filtered.slice(-MAX_VISIBLE_LOGS);
  const lastSeq = visibleRows.at(-1)?.seq;

  useLayoutEffect(() => {
    followTail.current = true;
  }, [deviceId, runId, focus, search, level]);

  useLayoutEffect(() => {
    const list = listRef.current;
    if (list && followTail.current) list.scrollTop = list.scrollHeight;
  }, [deviceId, runId, focus, search, level, lastSeq, visibleRows.length]);

  const selectedEntry = selection
    ? filtered.find((e) => e.seq === selection.seq)
    : undefined;
  const selectedShot = selectedEntry
    ? failureScreenshotSource(deviceId, selectedEntry.run_id, selectedEntry.fields.report_path)
    : undefined;

  const title = runId && focus?.task ? `${focus.task} · 开发日志` : '开发日志';
  const downloadUrl = consoleApi.logsDownloadUrl(deviceId, {
    level: level === 'problems' ? [...PROBLEM_LEVELS].join(',') : level === 'all' ? '' : level,
    search: search.trim(), run_id: runId, archive: Boolean(history?.archive),
  });

  return (
    <section className="yys-card yys-log-panel" ref={panelRef} data-testid="log-panel" aria-label="开发日志">
      <div className="yys-card-header yys-compact-header">
        <div className="yys-card-title-group">
          <h2>{title}</h2>
          <span className="yys-muted">{filtered.length > visibleRows.length ? `${visibleRows.length} / ` : ''}{filtered.length} 条</span>
        </div>
        <div className="yys-inline-actions">
          {runId && onShowAllRuns && (
            <Button label="查看全部" size="sm" variant="ghost" onClick={onShowAllRuns} />
          )}
          <IconButton label="下载日志" tooltip="下载筛选后的日志" size="sm" variant="ghost"
            icon={<Download size={15} />} href={downloadUrl} isDisabled={filtered.length === 0} />
          <FeedbackButton key={deviceId} deviceId={deviceId} isPhone={isPhone} size="sm" />
        </div>
      </div>

      <div className="yys-log-filters">
        <TextInput label="搜索日志" isLabelHidden size="sm" placeholder="搜索事件、任务或字段…"
          value={search} hasClear onChange={setSearch} />
        <Selector label="日志级别" isLabelHidden size="sm" variant="secondary" width="100%"
          options={LOG_LEVELS} value={level} onChange={setLevel} />
      </div>

      {history?.loaded === false && (
        <div className="yys-inline-actions">
          <span className="yys-muted" role="status">
            {history.error ? `读取日志失败：${history.error}` : '正在读取历史日志…'}
          </span>
          {history.error && <Button label="重试" size="sm" variant="ghost" onClick={history.onRetry} />}
        </div>
      )}

      <div
        className="yys-log-viewport"
        ref={listRef}
        data-testid="log-viewport"
        role="region"
        aria-label="日志列表"
        tabIndex={0}
        onScroll={({ currentTarget: list }) => {
          followTail.current = list.scrollHeight - list.clientHeight - list.scrollTop <= FOLLOW_DISTANCE;
        }}
      >
        {visibleRows.length === 0 ? (
          <div className="yys-log-empty">
            {scoped.length === 0 ? '暂无运行日志' : '没有匹配的日志'}
          </div>
        ) : (
          visibleRows.map((entry) => (
            <button
              key={entry.seq}
              type="button"
              className={`yys-log-row${selection?.seq === entry.seq ? ' is-selected' : ''}`}
              aria-haspopup="dialog"
              aria-expanded={selection?.seq === entry.seq}
              onClick={() => setSelection({ seq: entry.seq })}
            >
              <span className="yys-log-meta">
                <time className="yys-log-time" dateTime={entry.ts}>{logTime(entry.ts)}</time>
                <span className={`yys-log-level level-${entry.level.toLowerCase()}`}>{entry.level}</span>
                <span className="yys-log-source">{entry.event || entry.logger}</span>
                {entry.event && <span className="yys-log-source yys-muted">{entry.logger}</span>}
                {entry.task && <span className="yys-log-task">{entry.task}</span>}
              </span>
              <span className="yys-log-msg">{entry.message}</span>
            </button>
          ))
        )}
      </div>

      {selectedEntry && selection && (
        selection.showShot && selectedShot ? (
          <FailureScreenshotDialog source={selectedShot} closeLabel="返回日志" isPhone={isPhone}
            initialIndex={selection.shotIndex} onClose={(index) => setSelection({ seq: selection.seq, shotIndex: index })} />
        ) : (
          <LogDetailDialog key={selectedEntry.seq} entry={selectedEntry} isPhone={isPhone}
            onClose={() => setSelection(undefined)}
            onViewShot={selectedShot ? () => setSelection({ ...selection, showShot: true }) : undefined} />
        )
      )}
    </section>
  );
}
