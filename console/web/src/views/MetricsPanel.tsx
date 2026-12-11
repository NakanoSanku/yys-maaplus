import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { consoleApi } from '../api/client';
import { InlineError, PanelHeader } from '../components/Panel';
import { formatActionableError } from '../utils/labels';

const counters = { yys_ticks_total: '执行步数', yys_task_outcomes_total: '任务结束次数',
  yys_guard_triggers_total: '守卫触发次数', yys_adb_repairs_total: 'ADB 修复次数' };
function parseCounters(raw: string) {
  const values: Record<string, number> = Object.fromEntries(Object.keys(counters).map((key) => [key, 0]));
  for (const line of raw.split('\n')) {
    const match = /^(\w+)(?:\{.*\})?\s+([-+\d.eE]+)(?:\s+\d+)?\s*$/.exec(line);
    if (match && Object.hasOwn(values, match[1]) && Number.isFinite(Number(match[2]))) values[match[1]] += Number(match[2]);
  }
  return values;
}
export function MetricsPanel() {
  const [status, setStatus] = useState<'loading'|'enabled'|'off'|'error'>('loading');
  const [values, setValues] = useState<Record<string, number>>({});
  const [error, setError] = useState('');
  const [version, setVersion] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    async function read() {
      try {
        const raw = await consoleApi.readMetrics(controller.signal);
        if (!controller.signal.aborted) { setValues(parseCounters(raw)); setStatus('enabled'); }
      } catch (err) {
        if (controller.signal.aborted) return;
        if ((err as {status?: number})?.status === 404) setStatus('off');
        else { setError(formatActionableError(err, '指标读取失败')); setStatus('error'); }
      }
    }
    void read();
    return () => controller.abort();
  }, [version]);
  return <VStack gap={2}>
    <PanelHeader title="Prometheus 指标" actions={<Button label="刷新指标" size="sm" variant="secondary" onClick={() => { setStatus('loading'); setVersion(v => v + 1); }} />} />
    <Text role="status">{status === 'enabled' ? '已启用指标导出' : status === 'loading' ? '正在读取指标…' : status === 'off' ? '当前地址未启用指标导出' : '指标暂不可用'}</Text>
    <Text type="supporting">抓取地址 · {new URL('/metrics', window.location.href).href}</Text>
    {status === 'enabled' && <dl className="yys-run-detail">{Object.entries(counters).map(([key, label]) =>
      <div key={key}><dt>{label}</dt><dd>{values[key]?.toLocaleString()}</dd></div>)}</dl>}
    {status === 'error' && <InlineError title={error} />}
  </VStack>;
}
