import type { ReactNode } from 'react';
import { act, fireEvent, render, renderHook, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { LayerProvider } from '@astryxdesign/core/Layer';
import { Theme } from '@astryxdesign/core/theme';
import { afterEach, expect, it, vi } from 'vitest';
import { themes } from '../../astryx-themes.js';
import { useScheduleEditor } from '../views/useScheduleEditor';
import type { Device, NotificationSettings, ScheduleRule } from '../api/types';
import { CommandPalette } from '../components/CommandPalette';
import { BrowserAlerts } from '../components/BrowserAlerts';
import { ChannelManager } from '../views/ChannelManager';
import { CloudBackupSettings } from '../views/CloudBackupSettings';
import { EmulatorCenter } from '../views/EmulatorCenter';
import { GuildWeekDialog } from '../views/GuildWeekDialog';
import { MetricsPanel } from '../views/MetricsPanel';
import { PendingJournals } from '../views/PendingJournals';
import { PlanFlow } from '../views/PlanFlow';
import { RunInspection } from '../views/RunInspection';
import { SquadLaunch } from '../views/SquadLaunch';
import { StudioView } from '../views/StudioView';
import { LiveRecorder } from '../views/LiveRecorder';
import { CaptureTourReview } from '../views/CaptureTourReview';

const device: Device = {id:'qa',name:'测试模拟器',serial:'emulator-5554',adb_path:'',config_file:'base.toml',
  enabled:true,safe_mode:true,identity:'qa',queue_length:0,pending_count:0,next_schedule_at:'',last_error:'',
  worker:{device_id:'qa',state:'idle',last_error:'',current_item:null,has_screenshot:false,last_screenshot_at:''},
  accounts:{second:{id:'second',name:'副号',login_id:'',channel:'',server:'测试区',role:'小白',config_file:'second.toml'}}};
const button = (name: string) => screen.getByRole('button', {name});
function show(element: ReactNode) {
  return render(<Theme theme={themes.neutral} mode="light"><LayerProvider>{element}</LayerProvider></Theme>);
}
function api(handler: (url: string, method: string, body?: string) => unknown) {
  const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
    const data = handler(url, init?.method ?? 'GET', init?.body as string | undefined);
    return data instanceof Response ? data : Response.json(data);
  });
  vi.stubGlobal('fetch', fetcher);
  return fetcher;
}
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

it('StudioView calibrates the displayed device account and requires a fresh screenshot for saving a crop', async () => {
  const fetcher = api(url => url.includes('skin-profile') ? {labels:{}} : {items:[]});
  show(<StudioView device={device} isPhone={false}/>);
  expect(button('保存入口标定')).toHaveAttribute('aria-disabled','true');
  await userEvent.click(button('自动校准入口'));
  expect(await screen.findByText('自动校准已完成')).toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledWith('/api/devices/qa/calibrate-courtyard?account_id=second',expect.objectContaining({method:'POST'}));
});

it('LiveRecorder rejects drags and waits for explicit confirmation to send a click', async () => {
  const fetcher = api(url => url.endsWith('/recordings') ? {id:'draft',steps:[]} : url.endsWith('/steps')
    ? {id:'draft',steps:[{role:'title',point:[128,128],box:[120,120,16,16],roi:[100,100,52,52]}]}
    : {captured:true,captured_at:'observed'});
  show(<LiveRecorder device={device} isPhone={false} onEvent={vi.fn()}/>);
  await userEvent.click(button('实况录制器'));
  const image = await screen.findByRole('img',{name:'录制实况画面'});
  Object.assign(image,{setPointerCapture:vi.fn(),getBoundingClientRect:()=>({left:0,top:0,width:640,height:360})});
  await userEvent.click(screen.getByRole('switch',{name:'向游戏发送实际点击'}));
  const point = (type: string, x: number) => fireEvent(image, Object.assign(
    new MouseEvent(type,{bubbles:true,button:0,clientX:x,clientY:64}),{pointerId:1,isPrimary:true}));
  point('pointerdown',64); point('pointermove',120); point('pointerup',64);
  expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
  point('pointerdown',64); point('pointerup',64);
  const confirm = await screen.findByRole('alertdialog',{name:'确认实机点击？'});
  expect(fetcher.mock.calls.some(([url])=>url.endsWith('/steps'))).toBe(false);
  await userEvent.click(within(confirm).getByRole('button',{name:'确认并点击'}));
  expect(await screen.findByText('已记录第 1 步')).toBeInTheDocument();
  const inputs = fetcher.mock.calls.filter(([url])=>url.endsWith('/steps'));
  expect(inputs).toHaveLength(1);
  expect(JSON.parse(inputs[0][1]!.body as string)).toMatchObject({confirm_input:true,send_input:true,x:128,y:128});
});

it('CaptureTourReview switches to the new batch, and validates integer rectangles', async () => {
  const frame = {key:'courtyard',scene:'庭院',image:'yard.png'};
  const initial = {id:'old',kind:'tour',frames:[frame]};
  let started = false;
  const fetcher = api(url => {
    if (url.endsWith('/capture-tour')) { started=true; return {id:'fresh',returned_to_courtyard:true}; }
    return {items:started?[initial,{...initial,id:'fresh'}]:[initial]};
  });
  show(<CaptureTourReview deviceId={device.id} isPhone={false}/>);
  expect(await screen.findByRole('img',{name:'庭院'})).toBeInTheDocument();
  await userEvent.click(button('运行只读巡游'));
  expect(fetcher.mock.calls.some(([url])=>url.endsWith('/capture-tour'))).toBe(false);
  await userEvent.click(button('开始巡游'));
  expect(await screen.findByText('巡游结束，设备已回到庭院。')).toBeInTheDocument();
  expect(screen.getByRole('combobox',{name:'采录批次'})).toHaveTextContent('fresh');
  fireEvent.change(screen.getByRole('textbox',{name:'定位器名称'}),{target:{value:'marker'}});
  fireEvent.change(screen.getByRole('textbox',{name:/模板选区/}),{target:{value:'10,10,20,20,'}});
  fireEvent.change(screen.getByRole('textbox',{name:/搜索区域/}),{target:{value:'0,0,40,40'}});
  expect(button('跨全库防碰撞校验并导出')).toHaveAttribute('aria-disabled','true');
  fireEvent.change(screen.getByRole('textbox',{name:/模板选区/}),{target:{value:'10,10,20,20'}});
  expect(button('跨全库防碰撞校验并导出')).not.toHaveAttribute('aria-disabled','true');
});

it('SquadLaunch prevents dispatch from a trial-mode device, even with a registered account', async () => {
  const fetcher = api(() => ({}));
  show(<SquadLaunch devices={[device]} isPhone={false} onLaunched={vi.fn()}/>);
  await userEvent.click(button('协作组队'));
  expect(await screen.findByText('至少需要两台启用且已登记账号的设备')).toBeInTheDocument();
  expect(button('发起协作组队')).toHaveAttribute('aria-disabled','true');
  expect(fetcher).not.toHaveBeenCalled();
});

it('EmulatorCenter sends a restart to the selected instance only after confirmation', async () => {
  const fetcher=api(() => ({accounts:[],calendar:[]}));
  const refresh=vi.fn(async()=>{});
  show(<EmulatorCenter instances={[{vendor:'ldplayer',index:3,running:true,name:'测试实例',address:device.serial}]}
    devices={[device]} onNotify={vi.fn()} onRefresh={refresh} isPhone={false}/>);
  await userEvent.click(button('重启'));
  expect(fetcher.mock.calls.some(([path]) => path.endsWith('/restart'))).toBe(false);
  await userEvent.click(button('确认执行'));
  await waitFor(()=>expect(refresh).toHaveBeenCalledTimes(1));
  expect(fetcher).toHaveBeenCalledWith('/api/emulators/ldplayer/3/restart',expect.objectContaining({method:'POST'}));
});

it('CloudBackupSettings shows last failure and resets the unreadable credential vault only after confirmation', async () => {
  const cloud={enabled:false,provider:'webdav',url:'',allow_private:false,bucket:'',key:'',region:'',interval_minutes:90,
    revision:'old',last_error:'连接超时',vault_locked:true};
  const fetcher=api((_url,method)=>({...cloud,vault_locked:method!=='PUT'}));
  show(<CloudBackupSettings importBlocked={false} onRefresh={vi.fn()}/>);
  await userEvent.click(button('配置云同步'));
  expect(await screen.findByText('连接超时')).toBeInTheDocument();
  await userEvent.click(button('重置云同步凭据'));
  expect(fetcher.mock.calls.every(([,init])=>init?.method!=='PUT')).toBe(true);
  await userEvent.click(button('确认重置'));
  expect(await screen.findByText('已重置，请重新输入云端凭据')).toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledWith('/api/backup/cloud',expect.objectContaining({method:'PUT',body:JSON.stringify({reset_vault:true})}));
});

it('ChannelManager requests a test for the selected named channel and includes the image flag',async()=>{
  const channel:NotificationSettings={provider:'feishu',enabled:true,on_success:true,on_failure:true,task_keys:null,uid:'',has_token:true};
  const fetcher=api(()=>({accepted:true}));
  show(<ChannelManager settings={{...channel,channels:{日报:channel}}} tasks={[]} isPhone={false} disabled={false} onChange={vi.fn()}/>);
  await userEvent.click(button('测试 日报'));
  expect(await screen.findByText('已发送图文测试请求')).toBeInTheDocument();
  const call=fetcher.mock.calls.find(([url])=>url==='/api/notifications/test');
  expect(JSON.parse(call?.[1]?.body as string)).toEqual({channel:'日报',image:true});
});

it('RunInspection steps through the original device-scoped frames and links the matching offline replay',async()=>{
  api(url=>url.includes('replay-frames') ? {frames:[0,1].map(index=>({index,width:1280,height:720,events:[{event:'task.phase',phase:'阶段'+index}]}))}
    : {cache_hit_rate:.75,latency:{recognizer:{界面:[2,10,80]}}});
  show(<RunInspection runId="run 42" deviceId="手机 2"/>);
  await userEvent.click(button('查看回放与识别耗时'));
  expect(await screen.findByRole('img',{name:'回放截图，第 1 帧'})).toBeInTheDocument();
  await userEvent.click(button('下一帧'));
  expect(within(screen.getByRole('list',{name:'本帧事件'})).getByText(/阶段1/)).toBeInTheDocument();
  expect(screen.getByRole('link',{name:'下载离线回放 HTML'})).toHaveAttribute('href','/api/runs/run%2042/replay-bundle?device_id='+encodeURIComponent('手机 2'));
});

it('PlanFlow calculates the round budget and shows the account change and per-step condition',()=>{
  show(<PlanFlow items={[{task:'探索',times:2,stamina_cost:3},{task:'挑战',account_id:'second',only_if:'previous_success',stamina_cost:2}]}
    tasks={[]} accounts={device.accounts} rounds={3} budget={20} stamina="skip_stamina_tasks" failure="continue"/>);
  expect(screen.getByText('预计体力 24 / 20')).toBeInTheDocument();
  expect(screen.getByText('超出预算')).toBeInTheDocument();
  expect(screen.getByText('切号 · 设备账号 → 副号')).toBeInTheDocument();
  expect(screen.getByText('仅当上步成功')).toBeInTheDocument();
});

it('CommandPalette selects a matching command from the keyboard and closes after running',async()=>{
  const first=vi.fn(),second=vi.fn(),close=vi.fn();
  show(<CommandPalette open onOpenChange={close} commands={[{id:'a',label:'打开首页',keywords:'home',run:first},
    {id:'b',label:'打开设置',keywords:'settings',run:second}]}/>);
  const input=screen.getByLabelText('搜索命令');
  await userEvent.type(input,'打开');
  await userEvent.keyboard('{ArrowDown}{Enter}');
  expect(second).toHaveBeenCalledTimes(1);expect(first).not.toHaveBeenCalled();expect(close).toHaveBeenCalledWith(false);
});

it('BrowserAlerts preserves the disabled preference when the browser denies notification permission',async()=>{
  const requestPermission=vi.fn().mockResolvedValue('denied');
  vi.stubGlobal('Notification',{requestPermission});vi.stubGlobal('isSecureContext',true);
  show(<BrowserAlerts open onOpenChange={vi.fn()}/>);
  await userEvent.click(screen.getByRole('switch',{name:'系统通知'}));
  expect(await screen.findByText('浏览器未授予通知权限')).toBeInTheDocument();
  expect(requestPermission).toHaveBeenCalledTimes(1);
  expect(JSON.parse(localStorage.getItem('yys.console.browser-alerts.v1')||'{}').desktop).not.toBe(true);
});

it('PendingJournals confirms the exact account and revision after a manual decision',async()=>{
  const row={journal:'bet',entry:'第二场',revision:'rev17',details:{stake:5}};
  const fetcher=api((_url,method)=>method==='GET'?{items:[row]}:{});
  show(<PendingJournals device={device} isPhone={false}/>);
  await userEvent.click(button('核对消费账本'));
  await userEvent.click(await screen.findByRole('button',{name:'未生效'}));
  expect(fetcher.mock.calls.filter(([,init])=>init?.method==='POST')).toHaveLength(0);
  await userEvent.click(button('保存核对结果'));
  await waitFor(()=>expect(fetcher).toHaveBeenCalledWith('/api/devices/qa/journals/pending?account_id=second',
    expect.objectContaining({method:'POST',body:JSON.stringify({journal:'bet',entry:'第二场',revision:'rev17',outcome:'cleared',confirm:true})})));
});

it('GuildWeekDialog invalidates a successful preview when the feast days change',async()=>{
  const fetcher=api(()=>({rules:[],applied:false}));
  show(<GuildWeekDialog devices={[device]} selectedDeviceId={device.id} isPhone={false} onRefresh={vi.fn()} onNotify={vi.fn()}/>);
  await userEvent.click(button('安装北京时间寮周历'));
  await userEvent.click(button('检查时段冲突'));
  expect(await screen.findByText('已校验 0 条规则')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('checkbox',{name:'周一'}));
  expect(screen.queryByRole('button',{name:'确认安装周历'})).not.toBeInTheDocument();
  expect(button('检查时段冲突')).toBeInTheDocument();
  expect(JSON.parse(fetcher.mock.calls[0][1]?.body as string)).toMatchObject({device_id:'qa',apply:false});
});

it.each([true, false])('schedule edits preserve or clear an explicit priority, default=%s', async isDefault => {
  const rule: ScheduleRule = {id:'schedule-1', name:'日常', device_id:device.id, kind:'daily', time_hhmm:'09:00',
    weekdays:[0], interval_minutes:60, run_at:'', target_type:'preset', target_key:'plan', times:null, options:{},
    auto_start:true, enabled:true, retry_limit:0, retry_delay_minutes:5, retry:null,
    last_run_at:'',next_run_at:'',missed_at:'',missed_reason:'',last_error:'',priority:2,priority_is_default:isDefault};
  const fetcher = api(() => rule);
  const {result} = renderHook(() => useScheduleEditor({tasks:[], presets:[], schedules:{rules:[rule],missed:[]},
    onNotify:vi.fn(),onRefresh:vi.fn(),onRuleCreated:vi.fn(),activeDeviceId:device.id,deviceNameById:new Map([[device.id,device.name]]),
    taskByKey:new Map(),presetById:new Map(),isDefaultCutIn:()=>false}));
  act(() => result.current.openEdit(rule));
  expect(result.current.priority).toBe(isDefault ? 'auto' : '2');
  act(() => result.current.setPriority('auto'));
  await act(async () => { await result.current.handleSaveRule(); });
  const body = JSON.parse(fetcher.mock.calls.find(([url]) => url === '/api/schedules')?.[1]?.body as string);
  if (isDefault) expect(body).not.toHaveProperty('priority');
  else expect(body.priority).toBeNull();
});

it('MetricsPanel distinguishes a disabled endpoint and aggregates label series on refresh',async()=>{
  let enabled=false;
  api(()=>enabled?new Response('yys_ticks_total{device="a"} 3\nyys_ticks_total{device="b"} 7\nother_metric 17\n')
    :new Response('',{status:404}));
  show(<MetricsPanel/>);
  expect(await screen.findByText('当前地址未启用指标导出')).toBeInTheDocument();
  enabled=true;fireEvent.click(button('刷新指标'));
  expect(await screen.findByText('已启用指标导出')).toBeInTheDocument();
  expect(screen.getByText('10')).toBeInTheDocument();
});
