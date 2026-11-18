import { copyText } from '../utils/clipboard';
import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Banner } from '@astryxdesign/core/Banner';
import { Button } from '@astryxdesign/core/Button';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Download, SlidersHorizontal } from 'lucide-react';
import { consoleApi } from '../api/client';
import { FeedbackButton } from './FeedbackButton';
import { FailureScreenshotButton, failureScreenshotUrl } from './FailureScreenshotButton';
import type { LogEntry } from '../api/types';
import type { LogHistoryState } from '../hooks/useConsoleLogs';

export const LOG_ROW_HEIGHT = 24;
const OVERSCAN_ROWS = 10;
const FALLBACK_VIEWPORT_HEIGHT = 440;
const MOBILE_PAGE_SIZE = 200;
const PROBLEM_LEVELS = ['WARNING', 'ERROR', 'CRITICAL'];
const PROBLEMS = PROBLEM_LEVELS.join(',');

export interface LogFocus {
  task: string;
  problemsOnly: boolean;
  runId?: string;
}

export interface VirtualizedLogPaneProps {
  deviceId: string;
  entries: LogEntry[];
  history?: LogHistoryState;
  onClear?: () => void;
  isPhone?: boolean;
  focus?: LogFocus;
  runId?: string;
  onShowAllRuns?: () => void;
}

const LEVEL_OPTIONS = [
  { value: 'ALL', label: '全部级别' },
  { value: PROBLEMS, label: '警告与错误' },
  { value: 'INFO', label: '信息' },
  { value: 'WARNING', label: '警告' },
  { value: 'ERROR', label: '错误' },
];

const LEVEL_LABELS: Record<string, string> = { INFO: '信息', WARNING: '警告', ERROR: '错误', CRITICAL: '严重错误' };

function formatTime(ts: string): string {
  const idx = ts.indexOf('T');
  if (idx >= 0) {
    return ts.slice(idx + 1, idx + 9);
  }
  return ts.slice(0, 8);
}

function FailureImagePreview({ src }: { src: string }) {
  const [state, setState] = useState<'hidden' | 'visible' | 'unavailable'>('hidden');
  const expanded = state !== 'hidden';
  return <>
    <div className="console-row log-failure-actions">
      <Button label={expanded ? '收起截图' : '查看故障截图'} variant="secondary" size="sm"
        aria-expanded={expanded} onClick={() => setState(expanded ? 'hidden' : 'visible')} />
      {state === 'visible' && <a className="console-log-download" href={src} target="_blank" rel="noreferrer">查看原图</a>}
    </div>
    {state === 'visible' && <img className="log-failure-image" src={src} alt="故障截图"
      onError={() => setState('unavailable')} />}
    {state === 'unavailable' && <p role="status">故障截图暂不可用</p>}
  </>;
}

export function VirtualizedLogPane({
  deviceId,
  entries,
  history,
  onClear,
  isPhone = false,
  focus,
  runId,
  onShowAllRuns,
}: VirtualizedLogPaneProps) {
  const viewportRef = useRef<HTMLDivElement | null>(null);
  const programmaticTargetRef = useRef<number | null>(null);
  const autoScrollRef = useRef(true);
  const detailRef = useRef<HTMLElement | null>(null);
  const focusDetail = useRef(false);
  const returnToLogRow = useRef<HTMLButtonElement | null>(null);
  const mobileScrollEdge = useRef<'top' | 'bottom' | null>(null);
  const [levelFilter, setLevelFilter] = useState(focus?.problemsOnly ? PROBLEMS : 'ALL');
  const [taskFilter, setTaskFilter] = useState(focus?.task || 'ALL');
  const [localRunFilter, setLocalRunFilter] = useState(focus?.runId || '');
  const runFilter = runId ?? localRunFilter;
  const [searchText, setSearchText] = useState('');
  const [mobilePanel, setMobilePanel] = useState<'filters' | 'actions' | null>(null);
  const [mobilePage, setMobilePage] = useState<{ first: number; last: number } | null>(null);
  const [autoScroll, setAutoScroll] = useState(true);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(FALLBACK_VIEWPORT_HEIGHT);
  const [copied, setCopied] = useState(false);
  const [selectedSeq, setSelectedSeq] = useState<number | null>(null);
  const filtersExpanded = mobilePanel === 'filters';
  const showingArchive = Boolean(history?.archive);

  autoScrollRef.current = autoScroll;

  useEffect(() => {
    if (!focus) return;
    setLevelFilter(focus.problemsOnly ? PROBLEMS : 'ALL');
    setTaskFilter(focus.task || 'ALL');
    setLocalRunFilter(focus.runId || '');
    setSearchText('');
    setSelectedSeq(null);
    setMobilePanel(null);
    setMobilePage(null);
    setAutoScroll(true);
  }, [focus]);

  useEffect(() => {
    setSelectedSeq(null);
    setMobilePage(null);
  }, [runFilter, showingArchive]);

  const scopedEntries = useMemo(
    () => runFilter ? entries.filter((entry) => entry.run_id === runFilter) : entries,
    [entries, runFilter],
  );
  const taskOptions = useMemo(() => {
    if (isPhone && !filtersExpanded) return [];
    const unique = new Set<string>();
    if (taskFilter !== 'ALL') unique.add(taskFilter);
    for (const item of scopedEntries) {
      if (item.task) unique.add(item.task);
    }
    return [
      { value: 'ALL', label: '全部任务' },
      ...Array.from(unique)
        .sort()
        .map((task) => ({ value: task, label: task })),
    ];
  }, [scopedEntries, taskFilter, isPhone, filtersExpanded]);

  const filtered = useMemo(() => {
    const needle = searchText.trim().toLowerCase();
    const acceptedLevels = levelFilter === 'ALL' ? null : levelFilter.split(',');
    if (!acceptedLevels && taskFilter === 'ALL' && !needle) return scopedEntries;
    return scopedEntries.filter((item) => {
      if (acceptedLevels && !acceptedLevels.includes(item.level)) {
        return false;
      }
      if (taskFilter !== 'ALL' && item.task !== taskFilter) {
        return false;
      }
      if (needle) {
        const haystack = `${item.message} ${item.logger} ${item.task} ${item.event}`.toLowerCase();
        if (!haystack.includes(needle)) {
          return false;
        }
      }
      return true;
    });
  }, [scopedEntries, levelFilter, taskFilter, searchText]);

  const failureIndex = useMemo(() => {
    if (!isPhone || !runFilter) return -1;
    for (let i = filtered.length - 1; i >= 0; i -= 1) {
      const { event, fields, level } = filtered[i];
      if (fields.retry_scheduled) continue;
      if (event === 'task.failed' || event === 'task.fail'
          || ((level === 'ERROR' || level === 'CRITICAL') && fields.report_path)) return i;
    }
    return -1;
  }, [filtered, isPhone, runFilter]);

  const [mobileStart, mobileEnd] = useMemo(() => {
    if (!isPhone) return [0, 0];
    const latest = [Math.max(0, filtered.length - MOBILE_PAGE_SIZE), filtered.length];
    if (!mobilePage) return latest;
    // Sequence bounds hold the reading position as live logs arrive or the buffer rolls.
    const start = filtered.findIndex((entry) => entry.seq >= mobilePage.first);
    if (start < 0) return latest;
    const next = filtered.findIndex((entry) => entry.seq > mobilePage.last);
    return [start, Math.min(start + MOBILE_PAGE_SIZE, next > start ? next : filtered.length)];
  }, [filtered, isPhone, mobilePage]);
  const mobileRows = useMemo(() => isPhone ? filtered.slice(mobileStart, mobileEnd) : [],
    [filtered, isPhone, mobileStart, mobileEnd]);

  const showMobilePage = (start: number, end: number, edge?: 'top' | 'bottom') => {
    if (start >= end) return;
    mobileScrollEdge.current = edge ?? null;
    setMobilePage({ first: filtered[start].seq, last: filtered[end - 1].seq });
    if (edge) setSelectedSeq(null);
  };
  const followMobileLogs = () => {
    mobileScrollEdge.current = 'bottom';
    setMobilePage(null);
    setSelectedSeq(null);
  };
  const resetMobileFilter = () => {
    if (isPhone) followMobileLogs();
  };

  useLayoutEffect(() => {
    const el = viewportRef.current;
    if (!isPhone || !el) return;
    const edge = mobileScrollEdge.current;
    mobileScrollEdge.current = null;
    if (edge === 'top') el.scrollTop = 0;
    else if (edge === 'bottom' || !mobilePage) el.scrollTop = el.scrollHeight - el.clientHeight;
  }, [isPhone, mobilePage, mobileRows, viewportHeight]);

  const selectedLog = selectedSeq === null ? undefined
    : (isPhone ? mobileRows : filtered).find((entry) => entry.seq === selectedSeq);
  const locateFailure = () => {
    const entry = filtered[failureIndex];
    if (failureIndex < mobileStart || failureIndex >= mobileEnd) {
      const start = Math.max(0, Math.min(failureIndex - MOBILE_PAGE_SIZE / 2, filtered.length - MOBILE_PAGE_SIZE));
      showMobilePage(start, Math.min(start + MOBILE_PAGE_SIZE, filtered.length));
    } else if (!mobilePage) {
      showMobilePage(mobileStart, mobileEnd);
    }
    setMobilePanel(null);
    if (selectedSeq === entry.seq) {
      detailRef.current?.scrollIntoView?.({ block: 'nearest' });
      detailRef.current?.focus({ preventScroll: true });
    } else {
      focusDetail.current = true;
      setSelectedSeq(entry.seq);
    }
  };
  useEffect(() => {
    if (selectedSeq === null) return;
    detailRef.current?.scrollIntoView?.({ block: 'nearest' });
    if (focusDetail.current) {
      focusDetail.current = false;
      detailRef.current?.focus({ preventScroll: true });
    }
  }, [selectedSeq]);

  const closeDetail = () => {
    const row = detailRef.current?.previousElementSibling;
    if (isPhone && row instanceof HTMLButtonElement) returnToLogRow.current = row;
    setSelectedSeq(null);
  };

  useLayoutEffect(() => {
    if (selectedSeq !== null) return;
    const row = returnToLogRow.current;
    returnToLogRow.current = null;
    if (!row?.isConnected) return;
    row.focus({ preventScroll: true });
    row.scrollIntoView?.({ block: 'nearest' });
  }, [selectedSeq]);

  const filteredLengthRef = useRef(filtered.length);
  filteredLengthRef.current = filtered.length;

  const pinScrollToBottom = (count: number) => {
    const el = viewportRef.current;
    if (!el) return;
    const effectiveHeight = el.clientHeight || viewportHeight || FALLBACK_VIEWPORT_HEIGHT;
    const targetTop = Math.max(0, count * LOG_ROW_HEIGHT - effectiveHeight);
    if (Math.abs(el.scrollTop - targetTop) > 1) {
      programmaticTargetRef.current = targetTop;
      el.scrollTop = targetTop;
    }
    setScrollTop(targetTop);
  };

  useEffect(() => {
    const el = viewportRef.current;
    if (!el) return;
    const syncSize = () => {
      const measured = el.clientHeight;
      if (measured > 0) {
        setViewportHeight(measured);
        if (!isPhone && autoScrollRef.current) {
          pinScrollToBottom(filteredLengthRef.current);
        }
      }
    };
    syncSize();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => {
      syncSize();
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [isPhone]);

  useEffect(() => {
    if (isPhone || !autoScroll) return;
    pinScrollToBottom(filtered.length);
  }, [filtered.length, autoScroll, isPhone, viewportHeight]);

  const handleScroll = () => {
    const el = viewportRef.current;
    if (!el) return;
    const top = el.scrollTop;
    if (isPhone) {
      if (!mobilePage && el.scrollHeight - el.clientHeight - top > LOG_ROW_HEIGHT * 2) {
        showMobilePage(mobileStart, mobileEnd);
      }
      return;
    }
    const measuredHeight = el.clientHeight;
    const height = measuredHeight || FALLBACK_VIEWPORT_HEIGHT;
    setScrollTop(top);
    if (measuredHeight > 0) {
      setViewportHeight(measuredHeight);
    }

    if (
      programmaticTargetRef.current !== null &&
      Math.abs(top - programmaticTargetRef.current) <= 4
    ) {
      programmaticTargetRef.current = null;
      return;
    }
    programmaticTargetRef.current = null;
    const totalHeight = filtered.length * LOG_ROW_HEIGHT;
    if (totalHeight <= height) {
      if (!autoScroll) setAutoScroll(true);
      return;
    }

    const distanceFromBottom = totalHeight - (top + height);
    if (distanceFromBottom > LOG_ROW_HEIGHT * 2) {
      if (autoScroll) setAutoScroll(false);
    } else if (!autoScroll) {
      setAutoScroll(true);
    }
  };

  useEffect(() => {
    if (isPhone) return;
    const el = viewportRef.current;
    if (!el) return;
    const maximum = Math.max(0, filtered.length * LOG_ROW_HEIGHT - viewportHeight);
    if (el.scrollTop > maximum) {
      el.scrollTop = maximum;
      setScrollTop(maximum);
    }
  }, [filtered.length, viewportHeight, isPhone]);

  const totalHeight = filtered.length * LOG_ROW_HEIGHT;
  const visibleCount = Math.max(1, Math.ceil(viewportHeight / LOG_ROW_HEIGHT));
  const startIdx = Math.max(0, Math.min(Math.floor(scrollTop / LOG_ROW_HEIGHT), Math.max(0, filtered.length - visibleCount)) - OVERSCAN_ROWS);
  const endIdx = Math.min(
    filtered.length,
    startIdx + visibleCount + OVERSCAN_ROWS * 2,
  );
  const visibleRows = filtered.slice(startIdx, endIdx);

  const handleCopy = async () => {
    const text = filtered
      .map((entry) => {
        const tag = entry.task ? `[${entry.task}] ` : '';
        return `${entry.ts} ${entry.level.padEnd(7)} ${entry.logger} ${tag}${entry.message}`;
      })
      .join('\n');
    try {
      await copyText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const downloadHref = consoleApi.logsDownloadUrl(deviceId, {
    level: levelFilter === 'ALL' ? '' : levelFilter,
    task: taskFilter === 'ALL' ? '' : taskFilter,
    search: searchText,
    ...(runFilter ? { run_id: runFilter } : {}),
    ...(showingArchive ? { archive: true } : {}),
  });

  const searchTerm = searchText.trim();
  const hasActiveFilter = levelFilter !== 'ALL' || taskFilter !== 'ALL' || searchTerm.length > 0;
  const onlyProblems = levelFilter === PROBLEMS;
  const selectorLayout = isPhone ? {
    size: 'md' as const,
    width: '100%',
    presentation: 'bottom-sheet' as const,
    renderOption: (option: { label?: string }) => <span className="phone-selector-option-label">{option.label}</span>,
  } : { size: 'sm' as const };
  const mobileFilterSummary = isPhone && !filtersExpanded ? [
    levelFilter !== 'ALL' && !onlyProblems && LEVEL_LABELS[levelFilter],
    taskFilter !== 'ALL' && !(runId && taskFilter === focus?.task) && taskFilter,
    searchTerm && `“${searchTerm}”`,
  ].filter(Boolean).join(' · ') : '';
  const failureImage = failureScreenshotUrl(deviceId, selectedLog?.run_id, selectedLog?.fields.report_path);
  const logDetail = selectedLog && (
    <section className="console-log-detail" ref={detailRef} aria-label="日志详情" tabIndex={isPhone ? -1 : undefined}>
      <div className="console-row-between console-log-detail-header">
        <span><strong>{selectedLog.task || selectedLog.logger}</strong> · <time dateTime={selectedLog.ts}>{formatTime(selectedLog.ts)}</time></span>
        <Button label="收起详情" variant="ghost" size="sm" onClick={closeDetail} />
      </div>
      <p>{selectedLog.message}</p>
      {failureImage && (isPhone
        ? <div className="console-row log-failure-actions">
          <FailureScreenshotButton key={failureImage} src={failureImage} closeLabel="返回日志" />
        </div>
        : <FailureImagePreview key={failureImage} src={failureImage} />)}
      {typeof selectedLog.fields.traceback === 'string' && (
        <details><summary>异常堆栈</summary><pre>{selectedLog.fields.traceback}</pre></details>
      )}
    </section>
  );
  const renderRow = (entry: LogEntry) => (
    <Fragment key={entry.seq}>
      <button
        type="button"
        className={`console-log-row${isPhone ? ' is-phone' : ''}`}
        data-testid={isPhone ? 'mobile-log-row' : 'virtualized-log-row'}
        aria-pressed={entry.seq === selectedSeq}
        onClick={() => {
          if (isPhone && selectedSeq !== entry.seq) {
            if (!mobilePage) showMobilePage(mobileStart, mobileEnd);
            setMobilePanel(null);
          }
          setSelectedSeq((current) => current === entry.seq ? null : entry.seq);
        }}
        title={isPhone ? undefined : entry.message}
      >
        <span className="console-log-meta">
          <time dateTime={entry.ts} className="console-log-time">{formatTime(entry.ts)}</time>
          <span className={`console-log-level-${entry.level}`}>{LEVEL_LABELS[entry.level] ?? entry.level}</span>
          {(entry.task || entry.logger) && <span className="console-log-task">{entry.task || entry.logger}</span>}
        </span>
        <span className={`console-log-msg${isPhone ? ' is-phone' : ''}`}>{entry.message}</span>
      </button>
      {isPhone && entry.seq === selectedSeq && logDetail}
    </Fragment>
  );

  const awaitingHistory = history?.loaded === false;
  const countBadge = !awaitingHistory && <Badge
    label={filtered.length < scopedEntries.length
      ? `${filtered.length} / ${scopedEntries.length} 条` : `${scopedEntries.length} 条`}
    variant="neutral"
  />;
  const showOtherRuns = (
    <Button label={showingArchive ? '查看实时日志' : '查看全部运行'} variant="ghost" size="sm" className={isPhone ? 'mobile-log-run-all' : undefined} onClick={() => {
      onShowAllRuns?.();
      setLocalRunFilter('');
      setSelectedSeq(null);
      resetMobileFilter();
      setAutoScroll(true);
    }} />
  );
  const runControls = runFilter && <>
    <Badge label={showingArchive ? '归档日志' : '本次运行'} variant="info" />
    {failureIndex >= 0 ? (
      <div className="mobile-log-run-actions">
        <Button label="定位故障" variant="secondary" size="sm" className="touch-target-btn" onClick={locateFailure} />
        {showOtherRuns}
      </div>
    ) : showOtherRuns}
  </>;
  const problemToggle = <Button
    label="仅看异常"
    variant={onlyProblems ? 'secondary' : 'ghost'}
    size="sm"
    aria-pressed={onlyProblems}
    onClick={() => {
      setLevelFilter(onlyProblems ? 'ALL' : PROBLEMS);
      resetMobileFilter();
    }}
  />;
  const logActions = <>
    <Button
      label={copied ? '已复制' : '复制'}
      variant="secondary"
      size="sm"
      isDisabled={filtered.length === 0}
      onClick={handleCopy}
    />
    <a className="console-log-download" href={downloadHref} download={`yys-logs-${deviceId}.txt`}>
      <Download size={14} aria-hidden="true" /> 下载
    </a>
    {isPhone && <FeedbackButton deviceId={deviceId} isPhone />}
    {onClear && !showingArchive && (
      <Button
        label={isPhone || runFilter ? '清空设备日志' : '清空'}
        variant="ghost"
        size="sm"
        isDisabled={entries.length === 0}
        onClick={onClear}
      />
    )}
  </>;

  const paneContent = (
    <div className={isPhone ? 'console-col mobile-log-pane' : 'console-col'}>
      {isPhone ? (
        <div className="mobile-log-toolbar">
          <div className="console-row mobile-log-context">
            {countBadge}
            {runControls}
          </div>
          <div className="mobile-log-toolbar-buttons">
            {problemToggle}
            <Button
              label="筛选"
              variant={filtersExpanded || hasActiveFilter ? 'secondary' : 'ghost'}
              size="sm"
              icon={<SlidersHorizontal size={14} />}
              aria-expanded={filtersExpanded}
              onClick={() => setMobilePanel(filtersExpanded ? null : 'filters')}
            />
            <Button label="日志操作" size="sm" variant={mobilePanel === 'actions' ? 'secondary' : 'ghost'}
              aria-expanded={mobilePanel === 'actions'}
              onClick={() => setMobilePanel(mobilePanel === 'actions' ? null : 'actions')} />
          </div>
          {mobileFilterSummary && (
            <div className="mobile-log-applied-filters">
              <span className="console-muted" title={mobileFilterSummary}>{mobileFilterSummary}</span>
              <Button label="清除" aria-label="清除筛选" size="sm" variant="ghost" onClick={() => {
                setLevelFilter('ALL');
                setTaskFilter('ALL');
                setSearchText('');
                resetMobileFilter();
              }} />
            </div>
          )}
          {mobilePanel === 'actions' && <div className="console-row mobile-log-extra-actions">{logActions}</div>}
        </div>
      ) : (
        <div className="console-row-between">
          <div className="console-row">
            {countBadge}
            {runControls}
            {problemToggle}
          </div>
          <div className="console-row">
            <Switch
              label="自动滚动"
              value={autoScroll}
              onChange={(checked) => {
                setAutoScroll(checked);
                if (checked) {
                  pinScrollToBottom(filtered.length);
                }
              }}
            />
            {logActions}
          </div>
        </div>
      )}

      {(!isPhone || filtersExpanded) && (
        <div className={isPhone ? 'mobile-log-filters' : 'console-row'}>
          <div style={isPhone ? undefined : { width: 130 }}>
            <Selector
              {...selectorLayout}
              label="级别"
              isLabelHidden={!isPhone}
              options={LEVEL_OPTIONS}
              value={levelFilter}
              onChange={(value) => {
                setLevelFilter(value);
                resetMobileFilter();
              }}
            />
          </div>
          <div style={isPhone ? undefined : { width: 160 }}>
            <Selector
              {...selectorLayout}
              label="任务"
              isLabelHidden={!isPhone}
              options={taskOptions}
              value={taskFilter}
              hasSearch={isPhone}
              searchPlaceholder="搜索任务名称"
              emptySearchText="没有匹配的任务"
              onChange={(value) => {
                setTaskFilter(value);
                resetMobileFilter();
              }}
            />
          </div>
          <div className={isPhone ? 'mobile-log-search' : undefined} style={isPhone ? undefined : { flex: 1, minWidth: 160 }}>
            <TextInput
              label="搜索日志"
              isLabelHidden={!isPhone}
              size={isPhone ? 'md' : 'sm'}
              placeholder="筛选关键词或任务名..."
              hasClear
              value={searchText}
              onChange={(value) => {
                setSearchText(value);
                resetMobileFilter();
              }}
            />
          </div>
          {isPhone && (
            <Switch className="mobile-log-autoscroll"
              label="自动滚动到最新日志"
              value={mobilePage === null}
              isDisabled={filtered.length === 0}
              onChange={(checked) => {
                if (checked) followMobileLogs();
                else showMobilePage(mobileStart, mobileEnd);
              }}
            />
          )}
        </div>
      )}

      {awaitingHistory && (
        history.error
          ? <Banner status="error" role="alert" title="历史日志读取失败" description={history.error}
              endContent={<Button label="重试读取" size="sm" variant="secondary" onClick={history.onRetry} />} />
          : <p className="console-muted log-history-loading" role="status">
              {runFilter ? '正在读取本次运行日志…' : '正在读取历史日志…'}
            </p>
      )}

      <div
        ref={viewportRef}
        className={`console-log-viewport${isPhone ? ' is-phone' : ''}`}
        style={isPhone ? undefined : { '--log-content-height': `${Math.max(88, totalHeight + 2)}px` } as CSSProperties}
        data-testid="log-viewport"
        onScroll={handleScroll}
      >
        {filtered.length === 0 ? (
          !awaitingHistory && <div style={{ padding: 24, textAlign: 'center', opacity: 0.65 }}>
            {scopedEntries.length === 0 ? (runFilter ? '暂无本次运行的日志' : '暂无任务日志') : '暂无匹配日志'}
          </div>
        ) : isPhone ? (
          <div className="console-log-mobile-list">{mobileRows.map(renderRow)}</div>
        ) : (
          <div className="console-log-spacer" style={{ height: totalHeight }}>
            <div
              className="console-log-window"
              style={{ transform: `translateY(${startIdx * LOG_ROW_HEIGHT}px)` }}
            >
              {visibleRows.map(renderRow)}
            </div>
          </div>
        )}
      </div>
      {isPhone && mobileRows.length > 0 && (filtered.length > MOBILE_PAGE_SIZE || mobilePage) && (
        <nav className="mobile-log-pager" aria-label="日志翻页">
          <div className="mobile-log-page-summary">
            <span>第 {mobileStart + 1 === mobileEnd ? mobileEnd : `${mobileStart + 1}–${mobileEnd}`} 条</span>
            <span className="console-muted">{mobilePage ? '已暂停跟随' : '实时跟随'}</span>
          </div>
          <div className="mobile-log-page-buttons">
            <Button label="更早" aria-label="更早日志" size="sm" variant="ghost" isDisabled={mobileStart === 0}
              onClick={() => showMobilePage(Math.max(0, mobileStart - MOBILE_PAGE_SIZE), mobileStart, 'bottom')} />
            <Button label="较新" aria-label="较新日志" size="sm" variant="ghost" isDisabled={mobileEnd === filtered.length}
              onClick={() => showMobilePage(mobileEnd, Math.min(mobileEnd + MOBILE_PAGE_SIZE, filtered.length), 'top')} />
            {mobilePage && <Button label="回到最新" size="sm" variant="secondary" onClick={followMobileLogs} />}
          </div>
        </nav>
      )}
      {!isPhone && logDetail}
    </div>
  );

  return paneContent;
}

export default VirtualizedLogPane;
