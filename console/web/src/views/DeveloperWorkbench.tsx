import { useEffect, useRef, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Camera, Code2, Crosshair, FlaskConical, Save, Upload } from 'lucide-react';
import type { Device } from '../api/types';
import { workbenchApi, type Definition, type Rect, type ScreenEntry, type ScreenPage, type TestResult, type WorkImage } from '../api/workbench';
import { formatActionableError } from '../utils/labels';
import './DeveloperWorkbench.css';

type Mode = 'view' | 'roi' | 'click' | 'crop';
const clone = <T,>(value: T): T => JSON.parse(JSON.stringify(value)) as T;
export function imagePoint(clientX: number, clientY: number, bounds: { left: number; top: number; width: number; height: number }): [number, number] {
  return [Math.max(0, Math.min(1280, Math.round((clientX - bounds.left) / bounds.width * 1280))),
    Math.max(0, Math.min(720, Math.round((clientY - bounds.top) / bounds.height * 720)))];
}
export function dragRect(a: [number, number], b: [number, number]): Rect {
  return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1])];
}
const templates = (d: Definition) => d.kind === 'template' ? d.params.template ?? [] : d.params.custom_recognition_param?.templates ?? [];
const kindName = (d: Definition) => d.kind === 'template' ? '模板匹配' : d.kind === 'ocr' ? '文字 OCR' : d.params.custom_recognition === 'LegacyMultiColor' ? '多点颜色' : '颜色模板';

function RectFields({ label, value, onChange, disabled }: { label: string; value: Rect; onChange: (r: Rect) => void; disabled: boolean }) {
  return <fieldset className="wb-coordinates" disabled={disabled}><legend>{label}</legend>
    {['X', 'Y', '宽', '高'].map((name, index) => <label key={name}>{name}<input aria-label={`${label} ${name}`} type="number" min={0}
      max={index % 2 === 0 ? 1280 : 720} value={value[index]} onChange={e => {
        const next = [...value] as Rect; next[index] = Number(e.target.value); onChange(next);
      }} /></label>)}
  </fieldset>;
}

export default function DeveloperWorkbench({ devices, canAdmin = true }: { devices: Device[]; canAdmin?: boolean }) {
  const [screens, setScreens] = useState<ScreenEntry[]>([]);
  const [search, setSearch] = useState('');
  const [scenario, setScenario] = useState('');
  const [screenId, setScreenId] = useState('');
  const [page, setPage] = useState<ScreenPage | null>(null);
  const [key, setKey] = useState('');
  const [changes, setChanges] = useState<Record<string, Definition>>({});
  const [image, setImage] = useState<WorkImage | null>(null);
  const [fixtureId, setFixtureId] = useState('');
  const [results, setResults] = useState<TestResult | null>(null);
  const [mode, setMode] = useState<Mode>('view');
  const [selection, setSelection] = useState<Rect | null>(null);
  const [deviceId, setDeviceId] = useState('');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(false);
  const [newName, setNewName] = useState('');
  const [newKind, setNewKind] = useState<'template' | 'ocr'>('template');
  const [advanced, setAdvanced] = useState('');
  const [showAllHits, setShowAllHits] = useState(true);
  const [zoom, setZoom] = useState(1);
  const epoch = useRef(0);
  const drag = useRef<[number, number] | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const dirty = Object.keys(changes).length > 0;
  const current = changes[key] ?? page?.locators[key];
  const definitions = { ...page?.locators, ...changes };
  const disabled = Boolean(busy || loading || !canAdmin);
  const currentDevice = devices.find(d => d.id === deviceId) ?? devices[0];

  useEffect(() => {
    if (!canAdmin) return;
    let live = true;
    workbenchApi.screens().then(data => {
      if (live) { setScreens(data.screens); setScreenId(data.screens.find(s => s.id === 'mail')?.id ?? data.screens[0]?.id ?? ''); }
    }).catch(err => { if (live) setError(formatActionableError(err)); });
    return () => { live = false; epoch.current++; };
  }, [canAdmin]);

  useEffect(() => {
    if (!screenId || !canAdmin) return;
    const version = ++epoch.current;
    let active = true;
    const isCurrent = () => active && version === epoch.current;
    setLoading(true); setPage(null); setKey(''); setChanges({}); setImage(null); setFixtureId(''); setResults(null); setSelection(null); setMode('view'); setError(''); setMessage('');
    workbenchApi.page(screenId).then(async data => {
      if (!isCurrent()) return;
      setPage(data); setKey(Object.keys(data.locators)[0] ?? '');
      const fixture = data.fixtures[0];
      if (fixture) {
        const next = await workbenchApi.fixture(data.id, fixture.id);
        if (isCurrent()) useImage(next, fixture.id);
      }
    }).catch(err => { if (isCurrent()) setError(formatActionableError(err)); })
      .finally(() => { if (isCurrent()) setLoading(false); });
    return () => { active = false; };
  }, [screenId, canAdmin]);

  useEffect(() => {
    if (!dirty) return;
    const guard = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ''; };
    window.addEventListener('beforeunload', guard);
    return () => window.removeEventListener('beforeunload', guard);
  }, [dirty]);

  useEffect(() => { setAdvanced(JSON.stringify(current?.params.custom_recognition_param ?? {}, null, 2)); }, [key, current]);

  function edit(next: Definition) {
    setChanges(prev => {
      const updated = { ...prev, [key]: next };
      for (const alias of page?.aliases[key] ?? []) {
        updated[alias] = { ...clone(prev[alias] ?? page!.locators[alias]), params: clone(next.params) };
      }
      return updated;
    });
    setResults(null); setMessage('');
  }
  function param(name: string, value: unknown) {
    if (current) edit({ ...clone(current), params: { ...clone(current.params), [name]: value } });
  }
  function setTemplates(paths: string[]) {
    if (!current) return;
    if (current.kind === 'template') param('template', paths);
    else param('custom_recognition_param', { ...current.params.custom_recognition_param, templates: paths });
  }
  function uploadTemplates(files: File[]) {
    if (!page || !current) return;
    void run('正在导入模板…', async () => {
      const paths = [...templates(current)];
      if (paths.length + files.length > 32) throw new Error('每个识别项最多选择 32 张模板');
      if (files.some(file => file.size > 12 * 1024 * 1024)) throw new Error('每张模板不能超过 12 MB');
      for (const file of files) {
        const data = await new Promise<string>((resolve, reject) => {
          const reader = new FileReader(); reader.onload = () => resolve(String(reader.result).split(',')[1]);
          reader.onerror = () => reject(new Error('读取模板失败')); reader.readAsDataURL(file);
        });
        const result = await workbenchApi.uploadTemplate(page.id, data);
        if (!paths.includes(result.template)) paths.push(result.template);
      }
      setTemplates(paths);
    });
  }
  async function run(label: string, action: () => Promise<void>) {
    if (disabled) return;
    setBusy(label); setError(''); setMessage('');
    try { await action(); } catch (err) { setError(formatActionableError(err)); }
    finally { setBusy(''); }
  }
  function useImage(next: WorkImage, fixture = '') { setImage(next); setFixtureId(fixture); setResults(null); setSelection(null); setMode('view'); }
  function chooseScreen(id: string) {
    if (disabled || id === screenId) return;
    if (dirty && !window.confirm('当前画面有未保存修改。放弃修改并切换画面？')) return;
    setScreenId(id);
  }
  function chooseKey(next: string) { setKey(next); setSelection(null); setMode('view'); }
  function test(all: boolean) {
    if (!page || !image || !current) return;
    void run('正在识别…', async () => {
      const result = await workbenchApi.test(page.id, image.id, changes, all ? undefined : [key]);
      setResults(result); setMode('view');
      setMessage(`识别完成：${result.results.filter(r => r.hit).length} / ${result.results.length} 项命中，${result.elapsed_ms} ms`);
    });
  }
  function save() {
    if (!page || !dirty) return;
    void run('正在保存…', async () => {
      const next = await workbenchApi.save(page.id, page.revision, changes);
      setPage(next); setChanges({});
      setMessage('已保存到页面文件并备份。工作台使用新参数；游戏任务重启控制台服务后生效。');
      setScreens(prev => prev.map(s => s.id === next.id ? { ...s, count: Object.keys(next.locators).length } : s));
    });
  }
  function add() {
    const name = newName.trim();
    if (!/^[\p{L}][\p{L}\p{N}_]*$/u.test(name) || name.length > 100) { setError('名称请以中文或字母开头，只包含中文、字母、数字或下划线'); return; }
    if (definitions[name]) { setError('此识别项已经存在'); return; }
    const definition: Definition = { kind: newKind, params: { roi: [0, 0, 1280, 720], threshold: newKind === 'ocr' ? .85 : [.8],
      ...(newKind === 'ocr' ? { expected: [name] } : { template: [] }) }, click_area: null };
    setChanges(prev => ({ ...prev, [name]: definition })); setKey(name); setNewName(''); setResults(null); setError('');
  }
  function finishDrag(e: React.PointerEvent<SVGSVGElement>) {
    const start = drag.current; drag.current = null;
    if (!start || !current) return;
    const region = dragRect(start, imagePoint(e.clientX, e.clientY, e.currentTarget.getBoundingClientRect()));
    if (region[2] < 1 || region[3] < 1) { setSelection(null); return; }
    setSelection(region);
    if (mode === 'roi') param('roi', region);
    if (mode === 'click') edit({ ...clone(current), click_area: region });
  }
  const selectedResult = results?.results.find(r => r.key === key);
  const hitRects = results?.results.filter(r => r.hit && (showAllHits || r.key === key)) ?? [];

  if (!canAdmin) return <div className="console-page"><h2 className="console-title">开发者工作台</h2><p>请在本机电脑打开工作台。</p></div>;
  return <div className="console-page wb" data-testid="developer-workbench">
    <header className="console-section-header"><div><h2 className="console-title"><Code2 size={21} /> 开发者工作台</h2>
      <p className="console-subtitle">选择画面 → 导入截图 → 调整识别 → 测试并保存</p></div>
      <div className="console-row"><span className={`wb-status ${dirty ? 'is-dirty' : ''}`}>{dirty ? `${Object.keys(changes).length} 项未保存` : '已同步'}</span>
        <Button label="保存页面配置" icon={<Save size={16} />} size="sm" isDisabled={disabled || !dirty} onClick={save} /></div>
    </header>
    {error && <div className="wb-notice wb-error" role="alert">{error}</div>}
    {message && <div className="wb-notice" role="status">{message}</div>}
    {busy && <div role="status" className="console-muted">{busy}</div>}
    <div className="wb-layout">
      <aside className="wb-library wb-panel">
        <label className="wb-label">任务场景<select aria-label="筛选任务场景" value={scenario} onChange={e => setScenario(e.target.value)}>
          <option value="">全部场景</option>{Array.from(new Map(screens.map(s => [s.scenario, s.scenario_name]))).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
        </select></label>
        <label className="wb-label">游戏画面 <span>{screens.length}</span><input type="search" aria-label="搜索游戏画面" placeholder="搜索名称或文件名…" value={search} onChange={e => setSearch(e.target.value)} /></label>
        <div className="wb-screen-list" aria-label="游戏画面列表">
          {screens.filter(s => (!scenario || s.scenario === scenario) && `${s.name} ${s.id} ${s.scenario} ${s.scenario_name}`.toLowerCase().includes(search.toLowerCase())).map(s =>
            <button type="button" key={s.id} className={screenId === s.id ? 'is-selected' : ''} aria-pressed={screenId === s.id} disabled={disabled}
              onClick={() => chooseScreen(s.id)}><strong>{s.name}</strong><small>{s.scenario}/{s.id}.py</small><span>{s.count} 项{s.fixtures ? ' · 有截图' : ''}</span></button>)}
        </div>
      </aside>
      <section className="wb-main">
        <div className="wb-panel wb-image-tools">
          <div className="console-row">
            <input type="file" ref={fileInput} hidden accept="image/png,image/jpeg,image/bmp" aria-label="上传游戏截图" onChange={e => {
              const file = e.target.files?.[0]; e.target.value = ''; if (!file) return;
              void run('正在导入截图…', async () => {
                if (file.size > 12 * 1024 * 1024) throw new Error('截图不能超过 12 MB');
                const data = await new Promise<string>((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(String(reader.result).split(',')[1]); reader.onerror = () => reject(new Error('读取图片失败')); reader.readAsDataURL(file); });
                useImage(await workbenchApi.upload(data));
              });
            }} />
            <Button label="导入截图" icon={<Upload size={15} />} size="sm" variant="secondary" isDisabled={disabled} onClick={() => fileInput.current?.click()} />
            <select aria-label="选择测试截图" value={fixtureId} disabled={disabled || !page?.fixtures.length} onChange={e => {
              const id = e.target.value; if (id && page) void run('正在载入测试截图…', async () => useImage(await workbenchApi.fixture(page.id, id), id));
            }}><option value="">{page?.fixtures.length ? `已有截图（${page.fixtures.length}）` : '尚无关联截图'}</option>{page?.fixtures.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}</select>
          </div>
          <div className="console-row"><select aria-label="截图设备" disabled={disabled || !devices.length} value={currentDevice?.id ?? ''} onChange={e => setDeviceId(e.target.value)}>
            {!devices.length && <option value="">没有已配置设备</option>}{devices.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
            <Button label="获取设备截图" icon={<Camera size={15} />} size="sm" variant="secondary" isDisabled={disabled || !currentDevice} onClick={() => void run('正在获取设备截图…', async () => useImage(await workbenchApi.capture(currentDevice!.id)))} /></div>
        </div>
        <div className="wb-panel wb-stage-panel">
          <div className="wb-canvas-toolbar"><div className="console-row" role="group" aria-label="框选工具">{([['view', '查看'], ['roi', '框选识别区'], ['click', '框选点击区'], ['crop', '裁剪模板']] as const).map(([value, label]) =>
            <button type="button" key={value} aria-pressed={mode === value} disabled={disabled || !image || !current || value === 'crop' && !(current.kind === 'template' || current.params.custom_recognition === 'LegacyColorTemplate')} onClick={() => { setMode(value); setSelection(null); }}>{label}</button>)}</div>
            <select aria-label="截图缩放" value={zoom} onChange={e => setZoom(Number(e.target.value))}><option value={1}>适应宽度</option><option value={1.5}>150%</option><option value={2}>200%</option></select></div>
          {image ? <div className="wb-canvas-scroll"><svg className={`wb-canvas mode-${mode}`} style={{ width: `${zoom * 100}%` }} viewBox="0 0 1280 720" aria-label="游戏截图与识别区域"
            onPointerDown={e => { if (mode === 'view' || disabled || !current) return; e.preventDefault(); drag.current = imagePoint(e.clientX, e.clientY, e.currentTarget.getBoundingClientRect()); e.currentTarget.setPointerCapture?.(e.pointerId); setSelection(null); }}
            onPointerMove={e => { if (drag.current) setSelection(dragRect(drag.current, imagePoint(e.clientX, e.clientY, e.currentTarget.getBoundingClientRect()))); }}
            onPointerUp={finishDrag} onPointerCancel={() => { drag.current = null; setSelection(null); }}>
            <image href={image.url} width={1280} height={720} />
            {current && <rect className="wb-roi" x={current.params.roi[0]} y={current.params.roi[1]} width={current.params.roi[2] || 1280} height={current.params.roi[3] || 720} />}
            {current?.click_area && <rect className="wb-click" x={current.click_area[0]} y={current.click_area[1]} width={current.click_area[2]} height={current.click_area[3]} />}
            {hitRects.flatMap(r => (r.boxes.length ? r.boxes : r.box ? [r.box] : []).map((box, index) => <g key={`${r.key}-${index}`}><rect className="wb-hit" x={box[0]} y={box[1]} width={box[2]} height={box[3]} /><text className="wb-hit-label" x={box[0]+4} y={Math.max(18, box[1]-5)}>{r.key}</text></g>))}
            {selection && mode !== 'view' && <rect className="wb-selection" x={selection[0]} y={selection[1]} width={selection[2]} height={selection[3]} />}
          </svg></div> : <div className="wb-empty"><Crosshair size={40} /><strong>用一张游戏截图开始</strong><p>导入 1280 × 720 完整截图，或从已连接设备获取。</p><small>测试使用真实识别引擎，只读图片，不向游戏发送操作。</small></div>}
          <div className="wb-legend"><span className="roi">蓝色 · 识别区域</span><span className="click">黄色 · 点击区域</span><span className="hit">绿色 · 命中结果</span></div>
          {mode === 'crop' && selection && <div className="wb-crop-actions"><span>选区 {selection.join(', ')}</span><Button label="使用选区创建模板" size="sm" isDisabled={disabled || !current || current.kind === 'ocr'} onClick={() => void run('正在保存模板…', async () => {
            if (!page || !image || !current || !selection) return;
            const result = await workbenchApi.crop(page.id, image.id, selection);
            if (current.kind === 'template') param('template', [result.template]);
            else param('custom_recognition_param', { ...current.params.custom_recognition_param, templates: [result.template] });
            setMode('view'); setMessage('模板已创建并放入草稿，请测试后保存页面配置。');
          })} /></div>}
        </div>
        <div className="wb-panel wb-results"><div className="console-section-header"><h3>识别测试</h3><div className="console-row">
          <Button label="测试当前项" icon={<FlaskConical size={15} />} size="sm" isDisabled={disabled || !image || !current} onClick={() => test(false)} />
          <Button label="测试整个画面" size="sm" variant="secondary" isDisabled={disabled || !image || !current} onClick={() => test(true)} /></div></div>
          <label className="wb-checkbox"><input type="checkbox" checked={showAllHits} onChange={e => setShowAllHits(e.target.checked)} />显示所有命中框</label>
          {results ? <div className="wb-table-wrap"><table><thead><tr><th>识别项</th><th>结果</th><th>置信度</th><th>文字 / 坐标</th><th>耗时</th></tr></thead><tbody>
            {results.results.map(r => <tr key={r.key} className={key === r.key ? 'is-selected' : ''}><td><button type="button" onClick={() => chooseKey(r.key)}>{r.key}</button></td><td className={r.hit ? 'wb-pass' : ''}>{r.hit ? '命中' : '未命中'}</td><td>{r.score === null ? '—' : r.score.toFixed(3)}</td><td>{r.texts.length ? r.texts.join(' / ') : r.text || r.box?.join(', ') || '—'}</td><td>{r.elapsed_ms} ms</td></tr>)}
          </tbody></table></div> : <p className="console-muted">运行测试后，这里会显示匹配结果、文字、坐标和耗时。</p>}
        </div>
      </section>
      <aside className="wb-inspector wb-panel">
        {loading ? <p role="status">正在加载画面…</p> : page && <>
          <h3>{page.name}</h3><code className="wb-source">{page.source}</code>
          <label className="wb-label">识别项<select aria-label="选择识别项" value={key} disabled={disabled} onChange={e => chooseKey(e.target.value)}>{Object.keys(definitions).map(name => <option key={name} value={name}>{changes[name] ? '● ' : ''}{name}</option>)}</select></label>
          {current && <><div className="wb-item-kind">{kindName(current)}{selectedResult && <span>{selectedResult.hit ? ' · 已命中' : ' · 未命中'}</span>}</div>
            {page.aliases[key]?.length > 0 && <p className="wb-help">同一识别对象：{page.aliases[key].join('、')}。参数会同步更新。</p>}
            <RectFields label="识别区域" value={current.params.roi} onChange={r => param('roi', r)} disabled={disabled} />
            <label className="wb-checkbox"><input type="checkbox" checked={current.click_area !== null} disabled={disabled} onChange={e => edit({ ...clone(current), click_area: e.target.checked ? [...current.params.roi] as Rect : null })} />使用单独的点击区域</label>
            {current.click_area && <RectFields label="点击区域" value={current.click_area} onChange={r => edit({ ...clone(current), click_area: r })} disabled={disabled} />}
            {current.kind !== 'custom' && <label className="wb-label">识别阈值<input aria-label="识别阈值" type="number" min={0} max={1} step={.01} disabled={disabled} value={Array.isArray(current.params.threshold) ? current.params.threshold[0] : current.params.threshold ?? .8}
              onChange={e => param('threshold', current.kind === 'ocr' ? Number(e.target.value) : [Number(e.target.value)])} /></label>}
            {current.kind === 'ocr' ? <label className="wb-label">文字 / 正则表达式<textarea aria-label="OCR 文字" rows={3} value={current.params.expected?.join('\n') ?? ''} disabled={disabled} onChange={e => param('expected', e.target.value.split('\n'))} /><small>每行一项，支持正则表达式。</small></label> : <>
              {(current.kind === 'template' || current.params.custom_recognition === 'LegacyColorTemplate') && <TemplatePicker key={`${page.id}/${key}`} value={templates(current)} disabled={disabled} onChange={setTemplates} onUpload={uploadTemplates} />}
              {current.kind === 'custom' && <><label className="wb-label">颜色识别参数<textarea aria-label="颜色识别参数" rows={9} spellCheck={false} disabled={disabled} value={advanced} onChange={e => setAdvanced(e.target.value)} /></label><Button label="应用颜色参数到草稿" size="sm" variant="secondary" isDisabled={disabled} onClick={() => {
                try { const value = JSON.parse(advanced); if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('请输入 JSON 对象'); param('custom_recognition_param', value); setError(''); }
                catch (err) { setError(formatActionableError(err)); }
              }} /></>}
            </>}
          </>}
          <details className="wb-add"><summary>新增识别项</summary><label className="wb-label">名称<input aria-label="新识别项名称" value={newName} disabled={disabled} onChange={e => setNewName(e.target.value)} /></label>
            <label className="wb-label">类型<select aria-label="新识别项类型" value={newKind} disabled={disabled} onChange={e => setNewKind(e.target.value as 'template' | 'ocr')}><option value="template">模板匹配</option><option value="ocr">文字 OCR</option></select></label>
            <Button label="添加到草稿" size="sm" variant="secondary" isDisabled={disabled || !newName.trim()} onClick={add} /></details>
          <Button label="放弃本页未保存修改" size="sm" variant="secondary" isDisabled={disabled || !dirty} onClick={() => {
            if (window.confirm('放弃本页所有未保存修改？')) { setChanges({}); setResults(null); setKey(Object.keys(page.locators)[0] ?? ''); }
          }} />
          <p className="wb-help">保存写入本画面的人工校正区，并自动备份。重新导入旧资源会保留这些设置；游戏任务重启服务后生效。</p>
        </>}
      </aside>
    </div>
  </div>;
}

function TemplatePicker({ value, disabled, onChange, onUpload }: {
  value: string[]; disabled: boolean; onChange: (paths: string[]) => void; onUpload: (files: File[]) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [paths, setPaths] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!open) return;
    let active = true;
    setLoading(true); setError('');
    workbenchApi.templates().then(data => { if (active) setPaths(data.templates); })
      .catch(err => { if (active) setError(formatActionableError(err)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [open]);
  const matches = paths.filter(path => path.toLowerCase().includes(query.toLowerCase()));
  return <section className="wb-template-picker" aria-label="模板图片">
    <h3>模板图片</h3>
    <div className="console-row">
      <Button label="选择模板文件" size="sm" variant="secondary" isDisabled={disabled || value.length >= 32} onClick={() => input.current?.click()} />
      <Button label={open ? '收起模板库' : '从模板库选择'} size="sm" variant="secondary" isDisabled={disabled} onClick={() => setOpen(!open)} />
    </div>
    <input ref={input} type="file" hidden multiple accept="image/png,image/jpeg,image/bmp" aria-label="选择本地模板文件" disabled={disabled} onChange={e => {
      const files = Array.from(e.target.files ?? []); e.target.value = ''; if (files.length) onUpload(files);
    }} />
    <p className="wb-help">支持多张图片。选择本地文件后自动导入模板库，保存页面配置后生效。</p>
    <div className="wb-templates">{value.map(path => <figure key={path}>
      <img src={workbenchApi.templateUrl(path)} alt={`模板 ${path}`} />
      <figcaption title={path}>{path}</figcaption>
      <button type="button" disabled={disabled} aria-label={`移除模板 ${path}`} onClick={() => onChange(value.filter(item => item !== path))}>移除</button>
    </figure>)}</div>
    {open && <div className="wb-template-library">
      <label className="wb-label">搜索模板<input type="search" aria-label="搜索模板文件" placeholder="按文件名或目录搜索…" value={query} onChange={e => setQuery(e.target.value)} /></label>
      {loading ? <p role="status">正在加载模板库…</p> : error ? <p role="alert">{error}</p> : <>
        <p className="wb-help">{matches.length} 个文件{matches.length > 60 ? '，显示前 60 个，请搜索缩小范围' : ''}</p>
        <div className="wb-template-options">{matches.slice(0, 60).map(path => <button type="button" key={path} disabled={disabled || value.includes(path) || value.length >= 32}
          aria-label={`添加模板 ${path}`} onClick={() => onChange([...value, path])}>
          <img loading="lazy" src={workbenchApi.templateUrl(path)} alt="" /><span>{path}</span>
        </button>)}</div>
      </>}
    </div>}
  </section>;
}
