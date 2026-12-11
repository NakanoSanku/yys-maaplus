import { useDeferredValue, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { EmptyState } from '@astryxdesign/core/EmptyState';
import { Heading } from '@astryxdesign/core/Heading';
import { IconButton } from '@astryxdesign/core/IconButton';
import { Layout, LayoutContent, LayoutFooter } from '@astryxdesign/core/Layout';
import { Selector } from '@astryxdesign/core/Selector';
import { VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Copy, Download, ScrollText } from 'lucide-react';
import { consoleApi } from '../api/client';
import type { LogEntry } from '../api/types';
import { useConsoleLogs, type ConsoleLogStore, type LogHistoryState } from '../hooks/useConsoleLogs';
import { ResponsiveConfirm } from './ResponsiveConfirm';
import { copyText } from '../utils/clipboard';
import { FailureScreenshotDialog, failureScreenshotSource } from './FailureScreenshotButton';
import { FeedbackButton } from './FeedbackButton';
import { InlineError, LoadingState, PanelHeader } from './Panel';

export interface LogFocus {
  task: string;
  problemsOnly: boolean;
  runId?: string;
}

export interface LogPanelProps {
  mode?: 'step' | 'all';
  onLevelChange?: (level: string) => void;
  onModeChange?: (mode: 'step' | 'all') => void;
  onClear?: () => Promise<void>;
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
const LEVEL_LABELS: Record<string, string> = {
  DEBUG: '调试', INFO: '信息', WARNING: '警告', ERROR: '错误', CRITICAL: '严重',
};
const LOG_LEVELS = [
  { value: 'all', label: '全部级别' },
  { value: 'problems', label: '警告及以上' },
  ...Object.entries(LEVEL_LABELS).map(([value, label]) => ({ value, label })),
];

function logTime(ts: string): string {
  const match = /T(\d{2}:\d{2}:\d{2})(\.\d{1,3})?/.exec(ts);
  return match ? `${match[1]}${match[2] ?? ''}` : ts;
}

const searchIndex = new WeakMap<LogEntry, string>();
function matchesSearch(entry: LogEntry, needle: string): boolean {
  let text = searchIndex.get(entry);
  if (text === undefined) {
    text = [entry.message, entry.logger, entry.task, entry.event, entry.run_id ?? '', entry.device_id,
      entry.kind, entry.level, LEVEL_LABELS[entry.level], entry.ts, JSON.stringify(entry.fields)].join(' ').toLowerCase();
    searchIndex.set(entry, text);
  }
  return text.includes(needle);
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
        content={<LayoutContent padding={4} label="日志详情">
          <VStack gap={3}>
            <Text display="block" textWrap="pretty">{entry.message}</Text>
            <VStack gap={2}>
              <Heading level={3}>记录字段</Heading>
              <pre className="yys-log-code">{JSON.stringify({ ...metadata, fields: context }, null, 2)}</pre>
            </VStack>
            {typeof traceback === 'string' && traceback && <VStack gap={2}>
              <Heading level={3}>异常堆栈</Heading>
              <pre className="yys-log-code">{traceback}</pre>
            </VStack>}
          </VStack>
        </LayoutContent>}
        footer={<LayoutFooter padding={4} hasDivider>
          <div className="yys-footer-actions">
            {copyStatus && <span className="yys-muted" role="status">{copyStatus}</span>}
            {onViewShot && <Button label="查看故障截图" size="sm" variant="secondary" onClick={onViewShot} />}
            <Button label="复制记录" icon={<Copy size={16} />} size="sm" variant="secondary" onClick={(e) => {
              void copyText(JSON.stringify(entry, null, 2), e.currentTarget).then(
                () => setCopyStatus('已复制'),
                () => setCopyStatus('复制失败，请选中文本复制'),
              );
            }} />
          </div>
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
  mode, onModeChange, onLevelChange, onClear,
}: LogPanelProps) {
  const [level, setLevel] = useState(focus?.problemsOnly ? 'problems' : 'all');
  useEffect(() => onLevelChange?.(level === 'all' ? '' : level === 'problems' ? [...PROBLEM_LEVELS].join(',') : level), [level, onLevelChange]);
  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [page, setPage] = useState(0);
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearError, setClearError] = useState('');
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
    const q = deferredSearch.trim().toLowerCase();
    return scoped.filter((e) => {
      const matchesLevel = level === 'problems' ? PROBLEM_LEVELS.has(e.level) : level === 'all' || e.level === level;
      return matchesLevel && (mode !== 'step' || e.kind === 'step' || PROBLEM_LEVELS.has(e.level)) && (!q || matchesSearch(e, q));
    });
  }, [scoped, level, deferredSearch, mode]);

  useEffect(() => setPage(0), [deviceId, runId, mode, level, deferredSearch]);
  const lastPage = Math.max(0, Math.ceil(filtered.length / MAX_VISIBLE_LOGS) - 1);
  const end = filtered.length - Math.min(page, lastPage) * MAX_VISIBLE_LOGS;
  const visibleRows = filtered.slice(Math.max(0, end - MAX_VISIBLE_LOGS), end);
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
    ...(mode === 'step' ? { kind: 'step' } : {}), search: search.trim(), run_id: runId, archive: Boolean(history?.archive),
  });

  return (
    <section className="yys-card yys-log-panel" ref={panelRef} data-testid="log-panel" aria-label="开发日志">
      <PanelHeader title={title}
        meta={<Text type="supporting" hasTabularNumbers>
          {filtered.length > visibleRows.length ? `${visibleRows.length} / ` : ''}{filtered.length} 条
        </Text>}
        actions={<>
          {onClear && <Button label="清空日志" variant="ghost" size="sm" isDisabled={entries.length === 0}
            onClick={() => setConfirmClear(true)} />}
          {runId && onShowAllRuns && (
            <Button label="查看全部" size="sm" variant="ghost" onClick={onShowAllRuns} />
          )}
          <IconButton label="下载日志" tooltip="下载筛选后的日志" size="sm" variant="ghost"
            icon={<Download size={16} />} href={downloadUrl} isDisabled={filtered.length === 0} />
          <FeedbackButton key={deviceId} deviceId={deviceId} isPhone={isPhone} size="sm" />
        </>}
      />

      <div className="yys-log-filters">
        {onModeChange && <Selector label="日志内容" isLabelHidden size="sm" value={mode} onChange={(v) => onModeChange(v as 'step' | 'all')}
          options={[{ value: 'step', label: '关键步骤' }, { value: 'all', label: '全部开发日志' }]} />}
        <TextInput label="搜索日志" isLabelHidden size="sm" placeholder="搜索事件、任务或字段…"
          value={search} hasClear onChange={setSearch} />
        <Selector label="日志级别" isLabelHidden size="sm" variant="secondary" width="100%"
          options={LOG_LEVELS} value={level} onChange={setLevel} />
      </div>

      {lastPage > 0 && <div className="yys-panel-actions">
        <Button label="较早记录" size="sm" variant="ghost" isDisabled={page >= lastPage} onClick={() => setPage(page + 1)} />
        <Button label="较新记录" size="sm" variant="ghost" isDisabled={page <= 0} onClick={() => setPage(page - 1)} />
      </div>}
      <ResponsiveConfirm isOpen={confirmClear} onOpenChange={setConfirmClear} title="清空此设备的日志？"
        description="已保存的运行报告仍可从执行记录查看。" actionLabel="清空日志" cancelLabel="取消" actionVariant="destructive"
        onAction={() => { void onClear?.().then(() => { setClearError(''); setConfirmClear(false); },
          (e: Error) => { setClearError(e.message); setConfirmClear(false); }); }} />
      {clearError && <InlineError title={clearError} />}
      {history?.loaded === false && (
        history.error ? <InlineError title="读取日志失败" description={history.error}
          endContent={<Button label="重试" size="sm" variant="secondary" onClick={history.onRetry} />} />
          : <LoadingState>正在读取历史日志…</LoadingState>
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
          <EmptyState className="yys-log-empty" title={scoped.length === 0 ? '暂无运行日志' : '没有匹配的日志'}
            icon={<ScrollText size={20} />} isCompact />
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
                <span className={`yys-log-level level-${entry.level.toLowerCase()}`}>{LEVEL_LABELS[entry.level] ?? '其他'}</span>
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

export function ConnectedLogPanel({ store, ...props }: Omit<LogPanelProps, 'entries' | 'history'> & { store: ConsoleLogStore }) {
  const focusKey = props.focus?.runId || props.runId || '';
  const [choice, setChoice] = useState<{ key: string; mode: 'step' | 'all' }>();
  const [level, setLevel] = useState('');
  const selectedMode = choice?.key === focusKey ? choice.mode : props.focus || props.runId ? 'all' : 'step';
  const { entries, history } = useConsoleLogs(store, props.deviceId, props.runId, props.focus?.task, selectedMode, level);
  return <LogPanel {...props} entries={entries} history={history} mode={selectedMode} onModeChange={(mode) => setChoice({ key: focusKey, mode })} onLevelChange={setLevel}
    onClear={() => store.clear(props.deviceId)} />;
}
