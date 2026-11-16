import { copyText } from '../utils/clipboard';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Card } from '@astryxdesign/core/Card';
import { Selector } from '@astryxdesign/core/Selector';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { SlidersHorizontal } from 'lucide-react';
import { consoleApi } from '../api/client';
import { FeedbackButton } from './FeedbackButton';
import type { LogEntry } from '../api/types';

export const LOG_ROW_HEIGHT = 24;
const OVERSCAN_ROWS = 10;
const FALLBACK_VIEWPORT_HEIGHT = 440;
const MOBILE_PAGE_SIZE = 200;

export interface VirtualizedLogPaneProps {
  deviceId: string;
  entries: LogEntry[];
  onClear?: () => void;
  isPhone?: boolean;
}

const LEVEL_OPTIONS = [
  { value: 'ALL', label: '全部级别' },
  { value: 'INFO', label: 'INFO' },
  { value: 'WARNING', label: 'WARNING' },
  { value: 'ERROR', label: 'ERROR' },
];

function formatTime(ts: string): string {
  const idx = ts.indexOf('T');
  if (idx >= 0) {
    return ts.slice(idx + 1, idx + 9);
  }
  return ts.slice(0, 8);
}

export function VirtualizedLogPane({
  deviceId,
  entries,
  onClear,
  isPhone = false,
}: VirtualizedLogPaneProps) {
  const viewportRef = useRef<HTMLDivElement | null>(null);
  const programmaticTargetRef = useRef<number | null>(null);
  const autoScrollRef = useRef(true);
  const [levelFilter, setLevelFilter] = useState('ALL');
  const [taskFilter, setTaskFilter] = useState('ALL');
  const [searchText, setSearchText] = useState('');
  const [filtersExpanded, setFiltersExpanded] = useState(false);
  const [mobileLimit, setMobileLimit] = useState(MOBILE_PAGE_SIZE);
  const [autoScroll, setAutoScroll] = useState(true);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(FALLBACK_VIEWPORT_HEIGHT);
  const [copied, setCopied] = useState(false);

  autoScrollRef.current = autoScroll;

  const taskOptions = useMemo(() => {
    const unique = new Set<string>();
    for (const item of entries) {
      if (item.task) unique.add(item.task);
    }
    return [
      { value: 'ALL', label: '全部任务' },
      ...Array.from(unique)
        .sort()
        .map((task) => ({ value: task, label: task })),
    ];
  }, [entries]);

  const filtered = useMemo(() => {
    const needle = searchText.trim().toLowerCase();
    return entries.filter((item) => {
      if (levelFilter !== 'ALL' && item.level !== levelFilter) {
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
  }, [entries, levelFilter, taskFilter, searchText]);

  const filteredLengthRef = useRef(filtered.length);
  filteredLengthRef.current = filtered.length;

  const pinScrollToBottom = (count: number) => {
    const el = viewportRef.current;
    if (!el) return;
    const effectiveHeight = el.clientHeight || viewportHeight || FALLBACK_VIEWPORT_HEIGHT;
    const targetTop = isPhone
      ? Math.max(0, el.scrollHeight - effectiveHeight)
      : Math.max(0, count * LOG_ROW_HEIGHT - effectiveHeight);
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
        if (autoScrollRef.current) {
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
  }, []);

  useEffect(() => {
    if (!autoScroll) return;
    pinScrollToBottom(filtered.length);
  }, [filtered.length, autoScroll, viewportHeight]);

  const handleScroll = () => {
    const el = viewportRef.current;
    if (!el) return;
    const top = el.scrollTop;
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

    const totalHeight = isPhone ? el.scrollHeight : filtered.length * LOG_ROW_HEIGHT;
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
  });

  const hasActiveFilter =
    levelFilter !== 'ALL' || taskFilter !== 'ALL' || searchText.trim().length > 0;
  const mobileSliceStart = Math.max(0, filtered.length - mobileLimit);
  const mobileRows = filtered.slice(mobileSliceStart);

  const paneContent = (
    <div className={isPhone ? 'console-col mobile-log-pane' : 'console-col'}>
      <div className="console-row-between">
        <div className="console-row">
          {!isPhone && <strong>实时日志</strong>}
          <Badge
            label={`${filtered.length} / ${entries.length} 条`}
            variant="neutral"
          />
        </div>
        <div className="console-row">
          {isPhone ? (
            <Button
              label="筛选"
              variant={filtersExpanded || hasActiveFilter ? 'secondary' : 'ghost'}
              size="sm"
              icon={<SlidersHorizontal size={14} />}
              aria-expanded={filtersExpanded}
              onClick={() => setFiltersExpanded((prev) => !prev)}
            />
          ) : (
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
          )}
          <Button
            label={copied ? '已复制' : '复制'}
            variant="secondary"
            size="sm"
            isDisabled={filtered.length === 0}
            onClick={handleCopy}
          />
          <a href={downloadHref} download={`yys-logs-${deviceId}.txt`} style={{ textDecoration: 'none' }}>
            <Button label="下载" variant="secondary" size="sm" />
          </a>
          {isPhone && <FeedbackButton deviceId={deviceId} isPhone />}
          {onClear && (
            <Button
              label="清空"
              variant="ghost"
              size="sm"
              isDisabled={entries.length === 0}
              onClick={onClear}
            />
          )}
        </div>
      </div>

      {(!isPhone || filtersExpanded) && (
        <div className={isPhone ? 'mobile-log-filters' : 'console-row'}>
          <div style={isPhone ? undefined : { width: 130 }}>
            <Selector
              label="级别"
              isLabelHidden={!isPhone}
              size={isPhone ? 'md' : 'sm'}
              options={LEVEL_OPTIONS}
              value={levelFilter}
              onChange={setLevelFilter}
            />
          </div>
          <div style={isPhone ? undefined : { width: 160 }}>
            <Selector
              label="任务"
              isLabelHidden={!isPhone}
              size={isPhone ? 'md' : 'sm'}
              options={taskOptions}
              value={taskFilter}
              onChange={setTaskFilter}
            />
          </div>
          <div style={isPhone ? undefined : { flex: 1, minWidth: 160 }}>
            <TextInput
              label="搜索日志"
              isLabelHidden={!isPhone}
              size={isPhone ? 'md' : 'sm'}
              placeholder="筛选关键词或任务名..."
              hasClear
              value={searchText}
              onChange={setSearchText}
            />
          </div>
          {isPhone && (
            <Switch
              label="自动滚动到最新日志"
              value={autoScroll}
              onChange={(checked) => {
                setAutoScroll(checked);
                if (checked) {
                  pinScrollToBottom(filtered.length);
                }
              }}
            />
          )}
        </div>
      )}

      <div
        ref={viewportRef}
        className={`console-log-viewport${isPhone ? ' is-phone' : ''}`}
        data-testid="log-viewport"
        onScroll={handleScroll}
      >
        {filtered.length === 0 ? (
          <div style={{ padding: 24, textAlign: 'center', opacity: 0.65 }}>
            暂无匹配日志
          </div>
        ) : isPhone ? (
          <div className="console-log-mobile-list">
            {mobileSliceStart > 0 && (
              <div style={{ paddingBottom: 8 }}>
                <Button
                  label={`加载更早日志（还有 ${mobileSliceStart} 条）`}
                  variant="ghost"
                  size="sm"
                  onClick={() => setMobileLimit((prev) => prev + MOBILE_PAGE_SIZE)}
                />
              </div>
            )}
            {mobileRows.map((entry) => (
              <div
                key={entry.seq}
                className="console-log-row is-phone"
                data-testid="mobile-log-row"
              >
                <div className="console-log-mobile-meta">
                  <span style={{ opacity: 0.65 }}>{formatTime(entry.ts)}</span>
                  <span className={`console-log-level-${entry.level}`}>{entry.level}</span>
                  {(entry.task || entry.logger) && (
                    <span className="console-log-mobile-task">
                      {entry.task || entry.logger}
                    </span>
                  )}
                </div>
                <div className="console-log-msg is-phone">{entry.message}</div>
              </div>
            ))}
          </div>
        ) : (
          <div className="console-log-spacer" style={{ height: totalHeight }}>
            <div
              className="console-log-window"
              style={{ transform: `translateY(${startIdx * LOG_ROW_HEIGHT}px)` }}
            >
              {visibleRows.map((entry) => (
                <div
                  key={entry.seq}
                  className="console-log-row"
                  data-testid="virtualized-log-row"
                  title={`${entry.ts} ${entry.logger} ${entry.message}`}
                >
                  <span style={{ opacity: 0.65 }}>{formatTime(entry.ts)}</span>
                  <span className={`console-log-level-${entry.level}`}>{entry.level}</span>
                  <span style={{ opacity: 0.78, overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {entry.task || entry.logger}
                  </span>
                  <span className="console-log-msg">{entry.message}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );

  return isPhone ? paneContent : <Card padding={4}>{paneContent}</Card>;
}

export default VirtualizedLogPane;
