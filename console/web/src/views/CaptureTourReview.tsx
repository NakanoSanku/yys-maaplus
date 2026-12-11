import { useEffect, useRef, useState, type PointerEvent } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { FormLayout } from '@astryxdesign/core/FormLayout';
import { Selector } from '@astryxdesign/core/Selector';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { InlineError } from '../components/Panel';
import { ResponsiveConfirm } from '../components/ResponsiveConfirm';
import { request, requestJson } from '../api/client';
import { formatActionableError } from '../utils/labels';

type Box = [number, number, number, number];
type Frame = { key: string; scene: string; image: string; status?: string; detected?: string; hits?: string[]; misses?: string[]; collisions?: string[] };
type Batch = { id: string; kind: 'tour' | 'recording'; frames: Frame[] };
type Rejection = { positive: boolean; checked: number; collision_count: number; collisions: string[]; unknown_p95_ms: number };

const scenes = {
  courtyard: '庭院', explore: '探索', delegation: '式神委派', town: '町中',
  demon_hub: '逢魔大厅', demon_encounter: '现世逢魔', guild: '阴阳寮', shrine: '神社', barrier: '结界',
  flower: '花合战', roster: '式神录', soul_inventory: '御魂', soul_cleanup: '御魂整理', shop: '商店',
};

const idFor = (batch: Batch) => `${batch.kind}/${batch.id}`;
const options = Object.entries(scenes).map(([value, label]) => ({value, label}));
function parseBox(value: string): Box | undefined {
  const parts = value.split(/[,，]/).map(part => part.trim());
  if (parts.length !== 4 || parts.some(part => !/^\d+$/.test(part))) return;
  const [x,y,w,h] = parts.map(Number);
  if (w < 8 || h < 8 || x+w > 1280 || y+h > 720) return;
  return [x,y,w,h];
}

function nearBox([x, y, w, h]: Box): Box {
  const left = Math.max(x - 10, 0), top = Math.max(y - 10, 0);
  return [left, top, Math.min(x + w + 10, 1280) - left, Math.min(y + h + 10, 720) - top];
}

export function CaptureTourReview({deviceId, isPhone}: {deviceId: string; isPhone: boolean}) {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [batchId, setBatchId] = useState(''), [filename, setFilename] = useState('');
  const [scene, setScene] = useState(''), [marker, setMarker] = useState('');
  const [box, setBox] = useState<Box>(), [cropText, setCropText] = useState(''), [roi, setRoi] = useState('');
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [notice, setNotice] = useState('');
  const [confirmTour, setConfirmTour] = useState(false);
  const [rejection, setRejection] = useState<Rejection>();
  const drag = useRef<[number, number] | null>(null);
  const loadRevision = useRef(0);
  const inFlight = useRef(false);
  const batch = batches.find(item => idFor(item) === batchId);
  const frame = batch?.frames.find(item => item.image === filename);
  const search = parseBox(roi);
  const validSearch = Boolean(box && box[2]>=8 && box[3]>=8 && search && search[0]<=box[0] && search[1]<=box[1]
    && search[0]+search[2]>=box[0]+box[2] && search[1]+search[3]>=box[1]+box[3]);
  const presentation = isPhone ? 'bottom-sheet' : undefined;

  function updateFrame(next?: Frame) {
    setFilename(next?.image ?? '');
    setScene(next && next.key in scenes ? next.key : '');
    setBox(undefined); setCropText(''); setRoi(''); setRejection(undefined); setNotice('');
  }

  async function load(preferred?: string, signal?: AbortSignal) {
    const revision = ++loadRevision.current;
    const reply = await requestJson<{items: Batch[]}>('/api/studio/tour-batches', {signal});
    if (loadRevision.current !== revision) return;
    setBatches(reply.items);
    const current = reply.items.find(item => idFor(item) === preferred)
      ?? reply.items.find(item => idFor(item) === batchId) ?? reply.items[0];
    setBatchId(current ? idFor(current) : '');
    if (current && idFor(current) === batchId && current.frames.some(item => item.image === filename)) return;
    updateFrame(current?.frames[0]);
  }

  useEffect(() => {
    const controller = new AbortController();
    void load(undefined,controller.signal).catch(e => {if(!controller.signal.aborted)setError(formatActionableError(e));});
    return () => { controller.abort(); loadRevision.current += 1; };
  }, [deviceId]);

  function point(event: PointerEvent<SVGSVGElement>): [number, number] {
    const rect = event.currentTarget.getBoundingClientRect();
    return [Math.round(Math.min(1279, Math.max(0, (event.clientX - rect.left) * 1280 / rect.width))),
      Math.round(Math.min(719, Math.max(0, (event.clientY - rect.top) * 720 / rect.height)))];
  }

  function finishSelection(event: PointerEvent<SVGSVGElement>, commit = false) {
    if (busy || !drag.current) return;
    const [x, y] = point(event), [fromX, fromY] = drag.current;
    const next: Box = [Math.min(x, fromX), Math.min(y, fromY), Math.abs(x - fromX) + 1, Math.abs(y - fromY) + 1];
    setBox(next);
    setCropText(next.join(','));
    if (commit) { setRoi(nearBox(next).join(',')); drag.current = null; }
  }

  async function act(fn: () => Promise<void>) {
    if(inFlight.current)return;
    inFlight.current=true;drag.current=null;
    setError(''); setNotice(''); setRejection(undefined); setBusy(true);
    try { await fn(); } catch (e) { setError(formatActionableError(e)); } finally { inFlight.current=false;setBusy(false); }
  }

  async function exportCandidate() {
    if (!batch || !frame || !box || !validSearch) return;
    const reply = await request('/api/studio/tour-promotion', { method: 'POST',
      body: JSON.stringify({kind: batch.kind, id: batch.id, image: frame.image, scene, marker: marker.trim(), crop: box, roi: search}) });
    if (!reply.headers.get('Content-Type')?.includes('application/zip')) {
      setRejection(await reply.json() as Rejection);
      return;
    }
    const url = URL.createObjectURL(await reply.blob());
    const download = document.createElement('a');
    download.href = url; download.download = `${marker.trim()}-fixture.zip`; download.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    setNotice(`已导出。检查 ${reply.headers.get('X-YYS-Checked')} 张检验帧，未知场景 p95 ${reply.headers.get('X-YYS-Unknown-P95')} ms。`);
  }

  return <VStack gap={3}>
    <HStack gap={2} wrap="wrap">
      <Button label="运行只读巡游" variant="secondary" isDisabled={busy} onClick={() => {setError('');setConfirmTour(true);}}/>
      <Button label="刷新采录批次" variant="ghost" isDisabled={busy} onClick={() => void act(() => load())}/>
    </HStack>
    {batches.length === 0 ? <Text type="supporting">暂无巡游或录制截图。</Text> : <FormLayout>
      <Selector label="采录批次" value={batchId} options={batches.map(item => ({value: idFor(item),
        label: `${item.kind === 'tour' ? '实机巡游' : '实况录制'} · ${item.id}`}))} presentation={presentation} isDisabled={busy}
        onChange={value => { setBatchId(value); updateFrame(batches.find(item => idFor(item) === value)?.frames[0]); }}/>
      <Selector label="截图" value={filename} options={batch?.frames.map(item => ({value: item.image,
        label: item.scene + (item.status==='mismatch'?' · 识别不符':'')})) ?? []}
        presentation={presentation} isDisabled={busy} onChange={value => updateFrame(batch?.frames.find(item => item.image === value))}/>
    </FormLayout>}
    {batch && frame && <>
      <div className="yys-roi-stage">
        <img src={`/api/studio/tour-batches/${idFor(batch)}/${encodeURIComponent(frame.image)}`} alt={frame.scene}/>
        <svg viewBox="0 0 1280 720" aria-label="框选实拍模板" onPointerDown={event => {
          if (busy || event.button !== 0) return;
          event.currentTarget.setPointerCapture(event.pointerId);
          drag.current = point(event); setRejection(undefined);
        }} onPointerMove={event => finishSelection(event)} onPointerUp={event => finishSelection(event, true)}
          onPointerCancel={() => { drag.current = null; }}>
          {search && <rect x={search[0]} y={search[1]} width={search[2]} height={search[3]} fill="none" stroke="white" strokeDasharray="10 6" strokeWidth="4"/>}
          {box && <rect x={box[0]} y={box[1]} width={box[2]} height={box[3]} fill="#58baff" fillOpacity=".16" stroke="#64cdff" strokeWidth="4"/>}
        </svg>
      </div>
      {frame.status==='mismatch'&&<InlineError title="场景识别不符" description={`识别结果 · ${frame.detected || '未知界面'}`}/>}
      {frame.misses?.length ? <InlineError title="漏检定位器" description={frame.misses.join('、')}/> : null}
      {frame.collisions?.length ? <InlineError title="跨场景命中" description={frame.collisions.join('、')}/> : null}
      <FormLayout>
        <Selector label="期望场景" value={scene} options={options} presentation={presentation} onChange={setScene} isDisabled={busy}/>
        <TextInput label="定位器名称" value={marker} onChange={setMarker} placeholder="例如 demon_hub_title" isDisabled={busy}/>
        <TextInput label="模板选区 x,y,宽,高" value={cropText} isDisabled={busy} onChange={value => {
          setCropText(value);
          setBox(parseBox(value));
        }}/>
        <TextInput label="搜索区域 x,y,宽,高" value={roi} onChange={setRoi} isDisabled={busy}/>
      </FormLayout>
      <Button label="跨全库防碰撞校验并导出" variant="primary" isDisabled={busy || !validSearch || !scene || !marker.trim()}
        isLoading={busy} onClick={() => void act(exportCandidate)}/>
    </>}
    {rejection && <InlineError title={rejection.collision_count ? `发现 ${rejection.collision_count} 处跨场景命中` : '模板未通过验收'}
      description={`${rejection.positive ? '' : '源画面未确认所选场景或模板。'}${rejection.collisions.slice(0, 4).join('、')} p95 ${rejection.unknown_p95_ms} ms`}/>}
    {error && <InlineError title={error}/>} {notice && <Text role="status">{notice}</Text>}
    <ResponsiveConfirm isOpen={confirmTour} onOpenChange={value=>{if(!busy)setConfirmTour(value);}}
      title="运行只读巡游？" description={error||'巡游会在当前模拟器内打开菜单并采集截图，期间将独占设备输入。遇到购买、邀请或推广弹窗时会停下。'}
      cancelLabel="取消" actionLabel="开始巡游" actionVariant="primary" isActionLoading={busy} onAction={()=>void act(async()=>{
        const result = await requestJson<{id:string;returned_to_courtyard:boolean}>(`/api/devices/${encodeURIComponent(deviceId)}/capture-tour`,
          {method:'POST',body:JSON.stringify({scenes:'all'})});
        await load(`tour/${result.id}`);
        setConfirmTour(false);
        setNotice(result.returned_to_courtyard?'巡游结束，设备已回到庭院。':'巡游记录已保存，设备等待确认当前位置。');
      })}/>
  </VStack>;
}
