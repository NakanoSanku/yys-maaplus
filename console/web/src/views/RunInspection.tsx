import { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Slider } from '@astryxdesign/core/Slider';
import { Card } from '@astryxdesign/core/Card';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { requestJson } from '../api/client';
import { PanelHeader, InlineError } from '../components/Panel';
import { formatActionableError } from '../utils/labels';

interface TraceEvent { event: string; name?: string; action?: string; scene?: string; phase?: string; roi?: number[]; box?: number[]; point?: number[]; points?: number[][]; score?: number; }
interface Frame { index: number; width: number; height: number; events: TraceEvent[]; }
interface Profile { cache_hit_rate?: number; prefilter_reject_rate?: number; latency?: Record<string, Record<string, number[]>>; }
const eventNames: Record<string, string> = { recognition:'识别', 'controller.action':'输入动作', 'battle.defeat':'战斗失败', 'navigation.scene':'识别场景', 'task.phase':'任务阶段', 'task.progress':'任务进度', 'task.done':'任务完成', 'task.failed':'任务失败', 'guard.handled':'守卫处理', 'task.guard':'任务保护', 'logic.step':'执行步骤' };
function RunPlayer({ url, query, frames }: { url: string; query: string; frames: Frame[] }) {
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const frame = frames[index];
  useEffect(() => {
    if (!playing) return;
    const tick = window.setTimeout(() => {
      if (index >= frames.length - 1) setPlaying(false);
      else setIndex(index + 1);
    }, 700);
    return () => window.clearTimeout(tick);
  }, [playing, index, frames.length]);
  const step = (next: number) => { setPlaying(false); setIndex(Math.max(0, Math.min(frames.length - 1, next))); };
  const play = () => { if (!playing && index === frames.length - 1) setIndex(0); setPlaying(!playing); };
  return <section aria-label="运行回放播放器" tabIndex={0} className="yys-replay-player" onKeyDown={(event) => {
    if (event.target instanceof HTMLInputElement || event.target instanceof HTMLButtonElement) return;
    if (event.key === 'ArrowLeft') step(index - 1);
    else if (event.key === 'ArrowRight') step(index + 1);
    else if (event.code === 'Space') play(); else return;
    event.preventDefault();
  }}>
    <svg viewBox={'0 0 ' + frame.width + ' ' + frame.height} role="img" aria-label={'回放截图，第 ' + (index + 1) + ' 帧'}>
      <defs><marker id="yys-swipe-arrow" markerWidth="7" markerHeight="7" refX="5" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6" fill="#ffdd70"/></marker></defs>
      <image href={url + '/replay-frame/' + frame.index + query} width={frame.width} height={frame.height}/>
      <svg viewBox="0 0 1280 720" width={frame.width} height={frame.height} preserveAspectRatio="none">{frame.events.map((event, i) => <g key={i} fill="none" strokeWidth="3">
        {event.roi && <rect x={event.roi[0]} y={event.roi[1]} width={event.roi[2]} height={event.roi[3]} stroke="#80cfff" strokeDasharray="9 5"/>}
        {event.box && <><rect x={event.box[0]} y={event.box[1]} width={event.box[2]} height={event.box[3]} stroke="#75ffab"/>
          <text x={event.box[0]} y={Math.max(18,event.box[1] - 5)} fontSize="17" fill="#75ffab" stroke="black" strokeWidth="2" paintOrder="stroke">{event.name} {event.score?.toFixed(2)}</text></>}
        {event.point && <circle cx={event.point[0]} cy={event.point[1]} r="13" stroke="#ffdd70"/>}
        {event.points && <polyline points={event.points.map((p) => p.join(',')).join(' ')} stroke="#ffdd70" markerEnd="url(#yys-swipe-arrow)"/>}
      </g>)}</svg>
    </svg>
    <HStack wrap="wrap" gap={2} align="center"><Button size="sm" variant="secondary" label={playing ? '暂停回放' : '播放回放'} onClick={play}/>
      <Button size="sm" variant="ghost" label="上一帧" isDisabled={!index} onClick={() => step(index - 1)}/>
      <Text type="supporting">{index + 1} / {frames.length}</Text>
      <Button size="sm" variant="ghost" label="下一帧" isDisabled={index + 1 === frames.length} onClick={() => step(index + 1)}/></HStack>
    <Slider label="回放时间轴" min={0} max={Math.max(1,frames.length - 1)} value={index} onChange={step} isDisabled={frames.length===1} formatValue={v=>`第 ${v+1} 帧`}/>
    <ul aria-label="本帧事件">{frame.events.map((event, i) => <li key={i}>{eventNames[event.event] || event.event} {event.name || event.scene || event.phase || event.action} {event.point?.join('，')} {event.score?.toFixed(2)}</li>)}</ul>
    <a href={url + '/replay-bundle' + query} download="replay.html">下载离线回放 HTML</a>
  </section>;
}
export function RunInspection({ runId, deviceId }: { runId: string; deviceId?: string }) {
  const [open, setOpen] = useState(false);
  const [frames, setFrames] = useState<Frame[]>();
  const [profile, setProfile] = useState<Profile>();
  const [errors, setErrors] = useState<string[]>([]);
  const url = '/api/runs/' + encodeURIComponent(runId);
  const query = deviceId ? '?device_id=' + encodeURIComponent(deviceId) : '';
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController(), init = { signal: controller.signal };
    setFrames(undefined); setProfile(undefined); setErrors([]);
    const fail = (error: unknown) => { if (!controller.signal.aborted) setErrors((old) => [...old, formatActionableError(error)]); };
    void requestJson<{ frames: Frame[] }>(url + '/replay-frames' + query, init).then((reply) => { if (!controller.signal.aborted) setFrames(reply.frames); }).catch(fail);
    void requestJson<Profile>(url + '/profile' + query, init).then((reply) => { if (!controller.signal.aborted) setProfile(reply); }).catch(fail);
    return () => controller.abort();
  }, [open, url, query]);
  if (!open) return <Button size="sm" variant="secondary" label="查看回放与识别耗时" onClick={() => setOpen(true)} />;
  const rows = Object.entries(profile?.latency?.recognizer ?? {}).sort((a,b) => b[1][2] - a[1][2]);
  return <VStack gap={3}><PanelHeader title="回放与识别耗时"/>
    {frames?.length ? <RunPlayer key={url + query} url={url} query={query} frames={frames}/> : null}
    {profile && <><Text type="supporting">缓存命中率 {((profile.cache_hit_rate || 0)*100).toFixed(1)}% · 预筛拒绝率 {((profile.prefilter_reject_rate || 0)*100).toFixed(1)}%</Text>
      {rows.length > 0 && <table className="yys-perf-table"><caption>识别耗时排行</caption><thead><tr>{['识别项','调用','p50 毫秒','p95 毫秒'].map((col) => <th key={col}>{col}</th>)}</tr></thead>
        <tbody>{rows.map(([name, [calls,p50,p95]]) => <tr key={name}><th scope="row">{name}</th><td>{calls}</td><td>{p50}</td><td>{p95}</td></tr>)}</tbody></table>}</>}
    {errors.map((msg,i) => <Text type="supporting" key={i}>{msg}</Text>)}
  </VStack>;
}

const causes: Record<string,string> = { INPUT_INEFFECTIVE:'点击未生效', SCREEN_FROZEN_NO_INPUT:'画面卡死', LOADING_OR_NETWORK:'加载或网络等待', UNRECOGNIZED_SCENE_OR_POPUP:'未识别场景或弹窗' };
interface Anomalies { classifications: Record<string, number>; ineffective_clicks: { x: number; y: number; width: number; height: number; count: number }[]; unrecognized_scenes: Record<string, number>; }
export function AnomalyMap({ deviceId, days, refresh }: { deviceId: string; days: number; refresh: number }) {
  const [data, setData] = useState<Anomalies>();
  const [failure, setFailure] = useState('');
  const [active, setActive] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    setData(undefined); setFailure(''); setActive('');
    void requestJson<Anomalies>('/api/stats/anomalies?' + new URLSearchParams({ days: String(days), device_id: deviceId }), {signal:controller.signal})
      .then((reply) => { if (!controller.signal.aborted) setData(reply); }).catch((error) => { if (!controller.signal.aborted) setFailure(formatActionableError(error)); });
    return () => controller.abort();
  }, [deviceId, days, refresh]);
  const cells = data?.ineffective_clicks || [];
  const max = Math.max(1,...cells.map((cell) => cell.count));
  return <Card padding={3}><VStack gap={2}><PanelHeader title="异常点击热力图"/>
    {failure ? <InlineError title={failure}/> : !data ? <Text type="supporting">正在读取异常分布…</Text> : <>
    <svg className="yys-anomaly-map" viewBox="0 0 1280 720" role="img" aria-label="1280 × 720 无效点击分布">
      <defs><pattern id="anomaly-grid" width="80" height="80" patternUnits="userSpaceOnUse"><path d="M 80 0 L 0 0 0 80" fill="none" stroke="currentColor" opacity=".24"/></pattern></defs>
      <rect width="1280" height="720" fill="url(#anomaly-grid)"/>{cells.map(({x,y,width,height,count}) => {
        const title = '坐标 ' + x + '，' + y + ' · ' + count + ' 次';
        return <rect key={x + ',' + y} x={x} y={y} width={width} height={height} tabIndex={0} fill="#df6b33" fillOpacity={0.3+0.7*count/max}
          onPointerEnter={() => setActive(title)} onFocus={() => setActive(title)} onClick={() => setActive(title)}><title>{title}</title></rect>;
      })}
    </svg><Text type="supporting">{active || (cells.length ? '选中方格查看次数' : '此时段没有无效点击')}</Text>
    <div className="yys-form-columns">{[['卡死类型分布',data.classifications],['未识别场景排行',data.unrecognized_scenes]].map(([heading,values]) => <div key={String(heading)}><Text weight="semibold">{String(heading)}</Text>
      <ul>{Object.entries(values).sort((a,b) => b[1]-a[1]).slice(0,10).map(([key,count]) => <li key={key}>{causes[key] || key} · {count} 次</li>)}</ul></div>)}</div></>}
  </VStack></Card>;
}
